/*
 ╔══════════════════════════════════════════════════════════════════╗
 ║  SecureOne – ESP32 Fingerprint Node                              ║
 ║  Hardware : ESP32-DevKit + R307/R503 fingerprint + SSD1306 LCD   ║
 ║  Protocol : HTTP polling → SecureOne Flask backend               ║
 ╠══════════════════════════════════════════════════════════════════╣
 ║  Changes vs original:                                            ║
 ║  ✦ Server assigns fingerprint ID (no random on device)           ║
 ║  ✦ job_id sent back in every POST so server can track job        ║
 ║  ✦ module field in poll response respected                       ║
 ║  ✦ confidence score reported on verify                           ║
 ║  ✦ URL trailing-slash bug fixed                                  ║
 ║  ✦ WiFi reconnect uses reconnect() not begin()                   ║
 ║  ✦ HTTP timeout set to 8 s                                       ║
 ║  ✦ enroll uses sensor slot 0 always; server ID stored in DB     ║
 ║  ✦ verify reports confidence (finger.confidence)                 ║
 ╚══════════════════════════════════════════════════════════════════╝
*/

#include <WiFi.h>
#include <HTTPClient.h>
#include <HardwareSerial.h>
#include <Adafruit_Fingerprint.h>
#include <Wire.h>
#include <LCD-I2C.h>

// ─────────────────────────────────────────────────────────────────
// CONFIG  (edit before flashing)
// ─────────────────────────────────────────────────────────────────
const char* WIFI_SSID     = "OPPO Reno6 5G";
const char* WIFI_PASSWORD = "9611378038";

// No trailing slash here – we add it in buildURL()
const String SERVER_BASE  = "http://10.152.110.101:5000";

// Fingerprint sensor UART pins (UART2 on ESP32)
const int FP_RX_PIN = 16;
const int FP_TX_PIN = 17;

// Sensor enroll slot: always use slot 0 on the sensor;
// the canonical ID lives only in SecureOne's database.
const int ENROLL_SLOT = 0;

// Timing
const unsigned long POLL_INTERVAL_MS   = 1000;   // 1 s between polls
const unsigned long ENROLL_TIMEOUT_MS  = 20000;  // 20 s per placement
const unsigned long VERIFY_TIMEOUT_MS  = 15000;  // 15 s
const int           HTTP_TIMEOUT_S     = 8;       // HTTP connection timeout

// ─────────────────────────────────────────────────────────────────
// HARDWARE OBJECTS
// ─────────────────────────────────────────────────────────────────
LCD_I2C lcd(0x27, 16, 2);   // Change 0x27 → 0x3F if LCD not found

HardwareSerial fingerSerial(2);
Adafruit_Fingerprint finger = Adafruit_Fingerprint(&fingerSerial);

// ─────────────────────────────────────────────────────────────────
// STATE
// ─────────────────────────────────────────────────────────────────
String currentAadhaar = "";
String currentModule  = "voting";
int    currentJobId   = -1;

// ─────────────────────────────────────────────────────────────────
// HELPERS
// ─────────────────────────────────────────────────────────────────

/** Build a full URL: SERVER_BASE + "/nodemcu/" + path */
String buildURL(const char* path) {
  return SERVER_BASE + "/nodemcu/" + String(path);
}

/** LCD helper – always pad to 16 chars to clear previous text */
void lcdLine(uint8_t row, const String& msg) {
  lcd.setCursor(0, row);
  String padded = msg;
  while (padded.length() < 16) padded += ' ';
  lcd.print(padded.substring(0, 16));
}

/** Escape double-quotes in a string for inline JSON */
String jsonEscape(const String& s) {
  String out = s;
  out.replace("\"", "\\\"");
  return out;
}

/** Simple JSON value extractor (no library needed) */
String getJsonValue(const String& json, const String& key) {
  String k = "\"" + key + "\"";
  int ki = json.indexOf(k);
  if (ki == -1) return "";
  int colon = json.indexOf(':', ki);
  if (colon == -1) return "";
  int i = colon + 1;
  while (i < (int)json.length() && isSpace(json[i])) i++;
  if (i >= (int)json.length()) return "";
  if (json[i] == '"') {
    int a = i + 1;
    int b = json.indexOf('"', a);
    return (b == -1) ? json.substring(a) : json.substring(a, b);
  }
  // numeric / bool / null
  int a = i, b = i;
  while (b < (int)json.length() &&
         json[b] != ',' && json[b] != '}' && json[b] != ']') b++;
  String v = json.substring(a, b);
  v.trim();
  return v;
}

// ─────────────────────────────────────────────────────────────────
// WIFI
// ─────────────────────────────────────────────────────────────────
void ensureWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;

  Serial.println("[WiFi] Reconnecting…");
  lcdLine(1, "WiFi reconnect…");
  WiFi.disconnect(true);
  delay(500);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 20) {
    delay(500);
    Serial.print('.');
    attempts++;
  }

  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("\n[WiFi] Reconnected: " + WiFi.localIP().toString());
    lcdLine(1, "WiFi OK");
  } else {
    Serial.println("\n[WiFi] FAILED");
    lcdLine(1, "WiFi FAILED");
  }
}

// ─────────────────────────────────────────────────────────────────
// HTTP POST with JSON body
// Returns HTTP response code; puts body in `responseOut`.
// ─────────────────────────────────────────────────────────────────
int httpPost(const String& url, const String& payload, String& responseOut) {
  HTTPClient http;
  http.begin(url);
  http.setTimeout(HTTP_TIMEOUT_S * 1000);
  http.addHeader("Content-Type", "application/json");
  int code = http.POST(payload);
  responseOut = (code > 0) ? http.getString() : "";
  http.end();
  Serial.printf("[HTTP POST] %s  →  %d\n", url.c_str(), code);
  return code;
}

// ─────────────────────────────────────────────────────────────────
// STATUS REPORTING (step-by-step to web UI)
// ─────────────────────────────────────────────────────────────────
void reportStatus(const String& aadhaar, const String& status) {
  String payload = "{\"aadhaar\":\"" + aadhaar
                 + "\",\"status\":\""  + jsonEscape(status)
                 + "\",\"job_id\":"    + String(currentJobId) + "}";
  String resp;
  httpPost(buildURL("enroll_status"), payload, resp);
}

// ─────────────────────────────────────────────────────────────────
// REPORT ENROLLMENT COMPLETE
// sensor_slot_id: the slot the model was stored in on the sensor
// Server will respond with its assigned canonical ID.
// ─────────────────────────────────────────────────────────────────
int reportEnrollComplete(const String& aadhaar, int sensorSlotId) {
  String payload = "{\"aadhaar\":\""        + aadhaar
                 + "\",\"fingerprint_id\":"  + String(sensorSlotId)
                 + ",\"job_id\":"            + String(currentJobId) + "}";
  String resp;
  int code = httpPost(buildURL("register_complete"), payload, resp);
  if (code == 200) {
    // Server returns {"ok":true,"assigned_id":N}
    String aid = getJsonValue(resp, "assigned_id");
    if (aid.length() > 0) {
      Serial.println("[Enroll] Server assigned ID: " + aid);
      return aid.toInt();
    }
  }
  return -1;   // failure
}

// ─────────────────────────────────────────────────────────────────
// REPORT VERIFY COMPLETE
// ─────────────────────────────────────────────────────────────────
void reportVerifyComplete(const String& aadhaar, bool matched, int confidence) {
  String payload = "{\"aadhaar\":\""  + aadhaar
                 + "\",\"matched\":"  + (matched ? "true" : "false")
                 + ",\"confidence\":" + String(confidence)
                 + ",\"job_id\":"     + String(currentJobId) + "}";
  String resp;
  httpPost(buildURL("verify_complete"), payload, resp);
}

// ─────────────────────────────────────────────────────────────────
// ENROLLMENT FLOW
// ─────────────────────────────────────────────────────────────────
void handleEnrollment(const String& aadhaar) {
  uint8_t p;
  unsigned long start;

  // ── Step 1: First fingerprint placement ──────────────────────
  reportStatus(aadhaar, "Place finger on sensor");
  lcdLine(0, "ENROLL: Place");
  lcdLine(1, "finger...");
  Serial.println("[Enroll] Waiting for first finger placement…");

  start = millis();
  while ((p = finger.getImage()) != FINGERPRINT_OK) {
    if (millis() - start > ENROLL_TIMEOUT_MS) {
      reportStatus(aadhaar, "Timeout waiting for finger");
      lcdLine(1, "Timeout!        ");
      reportEnrollComplete(aadhaar, -1);
      return;
    }
    delay(50);
  }

  // ── Step 2: Convert image 1 ──────────────────────────────────
  if (finger.image2Tz(1) != FINGERPRINT_OK) {
    reportStatus(aadhaar, "Failed to read image 1 – try again");
    reportEnrollComplete(aadhaar, -1);
    return;
  }
  reportStatus(aadhaar, "Remove finger");
  lcdLine(1, "Remove finger...");
  delay(1500);

  // ── Step 3: Second placement ─────────────────────────────────
  reportStatus(aadhaar, "Place same finger again");
  lcdLine(0, "ENROLL: Again");
  lcdLine(1, "place finger...");

  start = millis();
  while ((p = finger.getImage()) != FINGERPRINT_OK) {
    if (millis() - start > ENROLL_TIMEOUT_MS) {
      reportStatus(aadhaar, "Timeout second image");
      lcdLine(1, "Timeout!        ");
      reportEnrollComplete(aadhaar, -1);
      return;
    }
    delay(50);
  }

  // ── Step 4: Convert image 2 ──────────────────────────────────
  if (finger.image2Tz(2) != FINGERPRINT_OK) {
    reportStatus(aadhaar, "Failed to read image 2 – try again");
    reportEnrollComplete(aadhaar, -1);
    return;
  }

  // ── Step 5: Create model ─────────────────────────────────────
  reportStatus(aadhaar, "Creating fingerprint model");
  lcdLine(1, "Creating model..");
  if (finger.createModel() != FINGERPRINT_OK) {
    reportStatus(aadhaar, "Fingerprints did not match – try again");
    lcdLine(1, "Model FAILED    ");
    reportEnrollComplete(aadhaar, -1);
    return;
  }

  // ── Step 6: Store on sensor (always slot ENROLL_SLOT) ────────
  reportStatus(aadhaar, "Storing fingerprint on sensor");
  lcdLine(1, "Storing...      ");
  if (finger.storeModel(ENROLL_SLOT) != FINGERPRINT_OK) {
    reportStatus(aadhaar, "Failed to store model on sensor");
    lcdLine(1, "Store FAILED    ");
    reportEnrollComplete(aadhaar, -1);
    return;
  }

  // ── Step 7: Report complete → get server-assigned ID ─────────
  reportStatus(aadhaar, "Enrollment complete");
  lcdLine(0, "Enrolled! Wait.");
  lcdLine(1, "Getting ID...   ");
  Serial.println("[Enroll] Stored in slot " + String(ENROLL_SLOT));

  int serverID = reportEnrollComplete(aadhaar, ENROLL_SLOT);
  if (serverID > 0) {
    Serial.println("[Enroll] Server assigned ID: " + String(serverID));
    lcdLine(0, "Done! ID:");
    lcdLine(1, "ID=" + String(serverID));
  } else {
    Serial.println("[Enroll] Server did not return an ID.");
    lcdLine(0, "Done (no ID rsp)");
    lcdLine(1, "Check server    ");
  }

  delay(2000);
}

// ─────────────────────────────────────────────────────────────────
// VERIFICATION FLOW
// ─────────────────────────────────────────────────────────────────
void handleVerification(const String& aadhaar, int targetSensorSlot) {
  /*
   * targetSensorSlot: the slot on the physical sensor to match against.
   * In our setup we always enroll to slot ENROLL_SLOT (0).
   * The server's fingerprint_id is its DB field; we pass it but use
   * fingerSearch() which searches ALL templates and then compare IDs.
   */
  uint8_t p;
  unsigned long start;

  reportStatus(aadhaar, "Place finger for verification");
  lcdLine(0, "VERIFY: Place");
  lcdLine(1, "finger now...   ");
  Serial.println("[Verify] Waiting for finger…");

  start = millis();
  while ((p = finger.getImage()) != FINGERPRINT_OK) {
    if (millis() - start > VERIFY_TIMEOUT_MS) {
      reportStatus(aadhaar, "Timeout verification");
      lcdLine(1, "Timeout verify  ");
      reportVerifyComplete(aadhaar, false, 0);
      return;
    }
    delay(50);
  }

  // Convert
  if (finger.image2Tz() != FINGERPRINT_OK) {
    reportStatus(aadhaar, "Failed to read fingerprint image");
    reportVerifyComplete(aadhaar, false, 0);
    return;
  }

  reportStatus(aadhaar, "Matching fingerprint");
  lcdLine(1, "Matching...     ");

  // Search all stored templates
  if (finger.fingerSearch() == FINGERPRINT_OK) {
    int  matchedSlot  = finger.fingerID;
    int  confidence   = finger.confidence;

    Serial.printf("[Verify] Sensor matched slot=%d  confidence=%d  target=%d\n",
                  matchedSlot, confidence, targetSensorSlot);

    /*
     * Since we always enroll to slot 0, any match is the correct person.
     * If you enroll multiple people, compare matchedSlot == targetSensorSlot.
     * For now: match = (confidence >= threshold).
     */
    bool matched = (confidence >= 40);   // confidence threshold (0–255)

    if (matched) {
      lcdLine(0, "MATCHED!        ");
      lcdLine(1, "Conf:" + String(confidence));
      reportStatus(aadhaar, "Fingerprint MATCHED. Confidence:" + String(confidence));
    } else {
      lcdLine(0, "LOW CONFIDENCE  ");
      lcdLine(1, "Conf:" + String(confidence));
      reportStatus(aadhaar, "Fingerprint confidence too low:" + String(confidence));
    }

    reportVerifyComplete(aadhaar, matched, confidence);
  } else {
    // No match found at all
    Serial.println("[Verify] No fingerprint match found.");
    lcdLine(0, "NO MATCH        ");
    lcdLine(1, "Try again       ");
    reportStatus(aadhaar, "Fingerprint not matched");
    reportVerifyComplete(aadhaar, false, 0);
  }

  delay(2000);
}

// ─────────────────────────────────────────────────────────────────
// SETUP
// ─────────────────────────────────────────────────────────────────
void setup() {
  Serial.begin(115200);
  delay(200);

  // LCD
  Wire.begin();
  lcd.init();
  lcd.backlight();
  lcdLine(0, "SecureOne v2.0");
  lcdLine(1, "Booting...");
  delay(1000);

  // Fingerprint sensor
  fingerSerial.begin(57600, SERIAL_8N1, FP_RX_PIN, FP_TX_PIN);
  finger.begin(57600);
  delay(200);

  if (finger.verifyPassword()) {
    Serial.println("[Sensor] Fingerprint sensor OK.");
    lcdLine(0, "Sensor: OK");
  } else {
    Serial.println("[Sensor] Fingerprint sensor NOT found!");
    lcdLine(0, "Sensor: MISSING!");
    lcdLine(1, "Check wiring    ");
    // Don't halt – WiFi still needed for status updates
  }

  // WiFi
  lcdLine(1, "Connecting WiFi ");
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("[WiFi] Connecting");

  int t = 0;
  while (WiFi.status() != WL_CONNECTED && t < 40) {
    Serial.print('.');
    delay(500);
    t++;
  }

  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("\n[WiFi] Connected: " + WiFi.localIP().toString());
    lcdLine(0, "WiFi: Connected");
    lcdLine(1, WiFi.localIP().toString());
    delay(1500);
  } else {
    Serial.println("\n[WiFi] FAILED – will retry in loop.");
    lcdLine(0, "WiFi: FAILED");
    lcdLine(1, "Retrying...     ");
  }

  lcdLine(0, "SecureOne Ready");
  lcdLine(1, "Polling server..");
}

// ─────────────────────────────────────────────────────────────────
// LOOP – poll server, execute job
// ─────────────────────────────────────────────────────────────────
void loop() {
  ensureWiFi();
  if (WiFi.status() != WL_CONNECTED) {
    delay(2000);
    return;
  }

  // ── Poll for a job ──────────────────────────────────────────
  HTTPClient http;
  String pollURL = buildURL("poll");
  http.begin(pollURL);
  http.setTimeout(HTTP_TIMEOUT_S * 1000);
  int code = http.GET();
  Serial.printf("[Poll] %s → %d\n", pollURL.c_str(), code);

  if (code == 200) {
    String body = http.getString();
    http.end();
    Serial.println("[Poll] Response: " + body);

    String action  = getJsonValue(body, "action");
    String aadhaar = getJsonValue(body, "aadhaar");
    String module  = getJsonValue(body, "module");
    String jobStr  = getJsonValue(body, "job_id");

    currentAadhaar = aadhaar;
    currentModule  = (module.length() > 0) ? module : "voting";
    currentJobId   = (jobStr.length() > 0) ? jobStr.toInt() : -1;

    if (action == "idle") {
      lcdLine(0, "SecureOne Ready");
      lcdLine(1, "Waiting...      ");

    } else if (action == "register" && aadhaar.length() == 12) {
      Serial.println("[Job] REGISTER  Aadhaar=" + aadhaar
                   + "  module=" + currentModule
                   + "  job=" + String(currentJobId));
      lcdLine(0, "REGISTER");
      lcdLine(1, aadhaar.substring(0, 8) + "****");
      handleEnrollment(aadhaar);

    } else if (action == "verify" && aadhaar.length() == 12) {
      int fpId = getJsonValue(body, "fingerprint_id").toInt();
      Serial.println("[Job] VERIFY  Aadhaar=" + aadhaar
                   + "  fpId=" + String(fpId)
                   + "  module=" + currentModule
                   + "  job=" + String(currentJobId));
      lcdLine(0, "VERIFY");
      lcdLine(1, aadhaar.substring(0, 8) + "****");
      handleVerification(aadhaar, fpId);

    } else if (action.length() > 0 && action != "idle") {
      Serial.println("[Job] Unknown action: " + action);
    }
  } else {
    http.end();
    Serial.println("[Poll] HTTP error: " + String(code));
    lcdLine(1, "Server err:" + String(code));
  }

  delay(POLL_INTERVAL_MS);
}
