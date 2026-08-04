from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from werkzeug.security import generate_password_hash, check_password_hash
from database import init_db, get_db, migrate_db
from datetime import datetime, date
import random, re, os, time, base64, qrcode, requests as http_req
from io import BytesIO

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "secureone-secret-2024-change-in-prod")

# ─────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────
def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

def validate_password(pw):
    if len(pw) < 8: return False, "Password must be at least 8 characters."
    if not re.search(r"[A-Z]", pw): return False, "Password must contain an uppercase letter."
    if not re.search(r"[0-9]", pw): return False, "Password must contain a number."
    if not re.search(r"[!@#$%^&*]", pw): return False, "Password must contain a special character (!@#$%^&*)."
    return True, ""

def send_otp_sms(phone, otp):
    api_key = os.environ.get("FAST2SMS_KEY", "")
    if not api_key:
        print(f"[OTP SIMULATION] Phone: {phone} | OTP: {otp}")
        return True, "OTP sent (demo mode — check terminal)"
    try:
        r = http_req.post(
            "https://www.fast2sms.com/dev/bulkV2",
            json={"route": "otp", "variables_values": str(otp), "numbers": phone, "flash": 0},
            headers={"authorization": api_key, "Content-Type": "application/json"},
            timeout=10
        )
        data = r.json()
        if data.get("return"):
            return True, "OTP sent to your mobile number."
        return False, data.get("message", "SMS failed. Try again.")
    except Exception as e:
        print(f"SMS error: {e}")
        return False, "SMS service unavailable. Try again."

def generate_module_id(prefix, table):
    conn = get_db()
    count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    conn.close()
    return f"{prefix}{str(count + 1).zfill(4)}"

def generate_qr(content):
    qr = qrcode.QRCode(version=1, box_size=8, border=4)
    qr.add_data(content)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#09090D", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()

def check_otp(prefix, entered):
    k_otp  = f"{prefix}_otp"
    k_exp  = f"{prefix}_otp_expiry"
    k_phone = f"{prefix}_otp_phone"
    stored = session.get(k_otp)
    expiry = session.get(k_exp, 0)
    if not stored:
        return False, "No OTP found. Please request a new one."
    if time.time() > expiry:
        return False, "OTP expired (2 min limit). Request a new one."
    if entered != stored:
        return False, "Incorrect OTP."
    return True, ""

# ─────────────────────────────────────────────────────────────
# AUTH
# ─────────────────────────────────────────────────────────────
@app.route("/")
def index():
    if "user_id" in session: return redirect(url_for("home"))
    return redirect(url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            return redirect(url_for("home"))
        flash("Invalid email or password.", "danger")
    return render_template("auth/login.html")

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        step = request.form.get("step", "1")
        if step == "1":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip()
            phone = request.form.get("phone", "").strip()
            password = request.form.get("password", "")
            valid, msg = validate_password(password)
            if not valid:
                flash(msg, "danger")
                return render_template("auth/signup.html", step="1", form_data=request.form)
            if not re.match(r"^\d{10}$", phone):
                flash("Phone number must be exactly 10 digits.", "danger")
                return render_template("auth/signup.html", step="1", form_data=request.form)
            otp = str(random.randint(100000, 999999))
            session["signup_otp"] = otp
            session["signup_data"] = {"name": name, "email": email, "phone": phone, "password": password}
            print(f"[OTP SIMULATION] Your OTP is: {otp}")
            flash(f"OTP sent! (Demo: {otp})", "info")
            return render_template("auth/signup.html", step="2", otp_hint=otp)
        elif step == "2":
            entered = request.form.get("otp", "").strip()
            if entered == session.get("signup_otp"):
                data = session.get("signup_data", {})
                conn = get_db()
                try:
                    conn.execute(
                        "INSERT INTO users (name, email, phone, password_hash) VALUES (?,?,?,?)",
                        (data["name"], data["email"], data["phone"], generate_password_hash(data["password"]))
                    )
                    conn.commit()
                    flash("Account created! Please login.", "success")
                    session.pop("signup_otp", None)
                    session.pop("signup_data", None)
                    return redirect(url_for("login"))
                except Exception:
                    flash("Email or phone already registered.", "danger")
                    return render_template("auth/signup.html", step="1")
                finally:
                    conn.close()
            else:
                flash("Incorrect OTP. Please try again.", "danger")
                return render_template("auth/signup.html", step="2")
    return render_template("auth/signup.html", step="1")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/home")
@login_required
def home():
    return render_template("home.html", user_name=session.get("user_name"))

# ─────────────────────────────────────────────────────────────
# HOSPITAL MODULE
# ─────────────────────────────────────────────────────────────
@app.route("/hospital")
@login_required
def hospital():
    return render_template("hospital/index.html", section="overview")

@app.route("/hospital/send-otp", methods=["POST"])
@login_required
def hospital_send_otp():
    data = request.get_json()
    phone = (data or {}).get("phone", "").strip()
    if not re.match(r"^\d{10}$", phone):
        return jsonify({"success": False, "error": "Enter a valid 10-digit mobile number."})
    conn = get_db()
    existing = conn.execute("SELECT id FROM hospital_registry WHERE phone=?", (phone,)).fetchone()
    conn.close()
    if existing:
        return jsonify({"success": False, "error": "This phone number is already registered."})
    otp = str(random.randint(100000, 999999))
    session["hosp_otp"] = otp
    session["hosp_otp_expiry"] = time.time() + 120
    session["hosp_otp_phone"] = phone
    ok, msg = send_otp_sms(phone, otp)
    return jsonify({"success": ok, "message": msg, "error": msg if not ok else ""})

@app.route("/hospital/register", methods=["GET", "POST"])
@login_required
def hospital_register():
    message = None; msg_type = None; qr_data = None; new_id = None
    if request.method == "POST":
        name     = request.form.get("name", "").strip()
        dob      = request.form.get("dob", "").strip()
        blood    = request.form.get("blood_group", "").strip()
        phone    = request.form.get("phone", "").strip()
        insurance= request.form.get("insurance_id", "").strip()
        entered_otp = request.form.get("otp", "").strip()
        valid, err = check_otp("hosp", entered_otp)
        if not valid:
            message = err; msg_type = "error"
        elif session.get("hosp_otp_phone") != phone:
            message = "Phone number does not match OTP request."; msg_type = "error"
        else:
            mid = generate_module_id("HSP", "hospital_registry")
            qr_content = f"SECUREONE|MODULE:HOSPITAL|ID:{mid}|NAME:{name}|PHONE:{phone}"
            qr_b64 = generate_qr(qr_content)
            conn = get_db()
            conn.execute(
                "INSERT INTO hospital_registry (module_id, name, dob, blood_group, phone, insurance_id, qr_code) VALUES (?,?,?,?,?,?,?)",
                (mid, name, dob, blood, phone, insurance, qr_b64)
            )
            conn.commit(); conn.close()
            session.pop("hosp_otp", None); session.pop("hosp_otp_expiry", None); session.pop("hosp_otp_phone", None)
            message = f"Patient {name} registered successfully!"; msg_type = "success"
            qr_data = qr_b64; new_id = mid
    return render_template("hospital/index.html", section="register", message=message, msg_type=msg_type, qr_data=qr_data, new_id=new_id)

@app.route("/hospital/verify", methods=["GET", "POST"])
@login_required
def hospital_verify():
    result = None
    if request.method == "POST":
        mid = request.form.get("module_id", "").strip().upper()
        conn = get_db()
        patient = conn.execute("SELECT * FROM hospital_registry WHERE module_id=?", (mid,)).fetchone()
        conn.close()
        result = {"status": "VERIFIED", "patient": dict(patient)} if patient else {"status": "NOT_FOUND"}
    return render_template("hospital/index.html", section="verify", result=result)

@app.route("/hospital/scan")
def hospital_scan():
    return render_template("hospital/scan.html")

@app.route("/hospital/scan/verify")
def hospital_scan_verify():
    qr_text = request.args.get("id", "").strip()
    # Parse QR: SECUREONE|MODULE:HOSPITAL|ID:HSP0001|...
    mid = None
    for part in qr_text.split("|"):
        if part.startswith("ID:"):
            mid = part[3:]
    if not mid:
        mid = qr_text  # fallback: raw ID
    conn = get_db()
    row = conn.execute("SELECT module_id, name, dob, blood_group, phone, insurance_id, registered_at FROM hospital_registry WHERE module_id=?", (mid.upper(),)).fetchone()
    conn.close()
    if row:
        return jsonify({"found": True, "data": dict(row)})
    return jsonify({"found": False})

# ─────────────────────────────────────────────────────────────
# PDS MODULE
# ─────────────────────────────────────────────────────────────
@app.route("/pds")
@login_required
def pds():
    return render_template("pds/index.html", section="overview")

@app.route("/pds/send-otp", methods=["POST"])
@login_required
def pds_send_otp():
    data = request.get_json()
    phone = (data or {}).get("phone", "").strip()
    if not re.match(r"^\d{10}$", phone):
        return jsonify({"success": False, "error": "Enter a valid 10-digit mobile number."})
    conn = get_db()
    existing = conn.execute("SELECT id FROM pds_registry WHERE phone=?", (phone,)).fetchone()
    conn.close()
    if existing:
        return jsonify({"success": False, "error": "This phone number is already registered."})
    otp = str(random.randint(100000, 999999))
    session["pds_otp"] = otp
    session["pds_otp_expiry"] = time.time() + 120
    session["pds_otp_phone"] = phone
    ok, msg = send_otp_sms(phone, otp)
    return jsonify({"success": ok, "message": msg, "error": msg if not ok else ""})

@app.route("/pds/register", methods=["GET", "POST"])
@login_required
def pds_register():
    message = None; msg_type = None; qr_data = None; new_id = None
    if request.method == "POST":
        name        = request.form.get("name", "").strip()
        phone       = request.form.get("phone", "").strip()
        location    = request.form.get("location", "").strip()
        family_size = request.form.get("family_size", "1")
        category    = request.form.get("category", "APL")
        entered_otp = request.form.get("otp", "").strip()
        valid, err = check_otp("pds", entered_otp)
        if not valid:
            message = err; msg_type = "error"
        elif session.get("pds_otp_phone") != phone:
            message = "Phone number does not match OTP request."; msg_type = "error"
        else:
            mid = generate_module_id("PDS", "pds_registry")
            qr_content = f"SECUREONE|MODULE:PDS|ID:{mid}|NAME:{name}|PHONE:{phone}"
            qr_b64 = generate_qr(qr_content)
            conn = get_db()
            conn.execute(
                "INSERT INTO pds_registry (module_id, name, phone, location, family_size, category, qr_code) VALUES (?,?,?,?,?,?,?)",
                (mid, name, phone, location, family_size, category, qr_b64)
            )
            conn.commit(); conn.close()
            session.pop("pds_otp", None); session.pop("pds_otp_expiry", None); session.pop("pds_otp_phone", None)
            message = f"Beneficiary {name} registered under {category}."; msg_type = "success"
            qr_data = qr_b64; new_id = mid
    return render_template("pds/index.html", section="register", message=message, msg_type=msg_type, qr_data=qr_data, new_id=new_id)

@app.route("/pds/distribution", methods=["GET", "POST"])
@login_required
def pds_distribution():
    message = None; msg_type = None
    if request.method == "POST":
        mid = request.form.get("module_id", "").strip().upper()
        today = date.today().isoformat()
        conn = get_db()
        dup = conn.execute("SELECT id FROM pds_transactions WHERE module_id=? AND distribution_date=?", (mid, today)).fetchone()
        if dup:
            conn.execute("INSERT INTO pds_fraud_logs (module_id, fraud_type, details) VALUES (?,?,?)",
                         (mid, "DUPLICATE_RATION", f"Second ration attempt on {today}"))
            conn.commit(); conn.close()
            message = "Fraud Alert: Duplicate ration attempt detected for today!"; msg_type = "error"
        else:
            beneficiary = conn.execute("SELECT * FROM pds_registry WHERE module_id=?", (mid,)).fetchone()
            if beneficiary:
                conn.execute(
                    "INSERT INTO pds_transactions (module_id, item, quantity, unit, distribution_date, location) VALUES (?,?,?,?,?,?)",
                    (mid, "Rice", 5 * beneficiary["family_size"], "kg", today, beneficiary["location"])
                )
                conn.commit()
                message = f'Distribution successful for {beneficiary["name"]}.'; msg_type = "success"
            else:
                message = "PDS ID not found in registry."; msg_type = "error"
            conn.close()
    return render_template("pds/index.html", section="distribution", message=message, msg_type=msg_type)

@app.route("/pds/scan")
def pds_scan():
    return render_template("pds/scan.html")

@app.route("/pds/scan/verify")
def pds_scan_verify():
    qr_text = request.args.get("id", "").strip()
    mid = None
    for part in qr_text.split("|"):
        if part.startswith("ID:"): mid = part[3:]
    if not mid: mid = qr_text
    conn = get_db()
    row = conn.execute("SELECT module_id, name, phone, location, family_size, category, registered_at FROM pds_registry WHERE module_id=?", (mid.upper(),)).fetchone()
    conn.close()
    if row: return jsonify({"found": True, "data": dict(row)})
    return jsonify({"found": False})

# ─────────────────────────────────────────────────────────────
# HOME SECURITY MODULE
# ─────────────────────────────────────────────────────────────
@app.route("/home-security")
@login_required
def home_security():
    return render_template("home_security/index.html", section="overview")

@app.route("/home-security/send-otp", methods=["POST"])
@login_required
def home_security_send_otp():
    data = request.get_json()
    phone = (data or {}).get("phone", "").strip()
    if not re.match(r"^\d{10}$", phone):
        return jsonify({"success": False, "error": "Enter a valid 10-digit mobile number."})
    conn = get_db()
    existing = conn.execute("SELECT id FROM home_registry WHERE phone=?", (phone,)).fetchone()
    conn.close()
    if existing:
        return jsonify({"success": False, "error": "This phone number is already registered."})
    otp = str(random.randint(100000, 999999))
    session["hg_otp"] = otp
    session["hg_otp_expiry"] = time.time() + 120
    session["hg_otp_phone"] = phone
    ok, msg = send_otp_sms(phone, otp)
    return jsonify({"success": ok, "message": msg, "error": msg if not ok else ""})

@app.route("/home-security/register", methods=["GET", "POST"])
@login_required
def home_security_register():
    message = None; msg_type = None; qr_data = None; new_id = None
    if request.method == "POST":
        name        = request.form.get("name", "").strip()
        flat        = request.form.get("flat_number", "").strip()
        phone       = request.form.get("phone", "").strip()
        entered_otp = request.form.get("otp", "").strip()
        valid, err = check_otp("hg", entered_otp)
        if not valid:
            message = err; msg_type = "error"
        elif session.get("hg_otp_phone") != phone:
            message = "Phone number does not match OTP request."; msg_type = "error"
        else:
            mid = generate_module_id("HG", "home_registry")
            qr_content = f"SECUREONE|MODULE:HOMEGUARD|ID:{mid}|NAME:{name}|FLAT:{flat}|PHONE:{phone}"
            qr_b64 = generate_qr(qr_content)
            conn = get_db()
            conn.execute(
                "INSERT INTO home_registry (module_id, name, flat_number, phone, qr_code) VALUES (?,?,?,?,?)",
                (mid, name, flat, phone, qr_b64)
            )
            conn.commit(); conn.close()
            session.pop("hg_otp", None); session.pop("hg_otp_expiry", None); session.pop("hg_otp_phone", None)
            message = f"Resident {name} registered successfully!"; msg_type = "success"
            qr_data = qr_b64; new_id = mid

    conn = get_db()
    residents = conn.execute("SELECT * FROM home_registry ORDER BY registered_at DESC LIMIT 20").fetchall()
    conn.close()
    return render_template("home_security/index.html", section="register", message=message, msg_type=msg_type, residents=residents, qr_data=qr_data, new_id=new_id)

@app.route("/home-security/logs")
@login_required
def home_security_logs():
    conn = get_db()
    entries = conn.execute("SELECT * FROM home_entries ORDER BY timestamp DESC LIMIT 50").fetchall()
    alerts  = conn.execute("SELECT * FROM home_fraud_logs ORDER BY timestamp DESC LIMIT 20").fetchall()
    conn.close()
    return render_template("home_security/index.html", section="logs", entries=entries, alerts=alerts)

@app.route("/home-security/scan")
def home_security_scan():
    return render_template("home_security/scan.html")

@app.route("/home-security/scan/verify")
def home_security_scan_verify():
    qr_text = request.args.get("id", "").strip()
    mid = None
    for part in qr_text.split("|"):
        if part.startswith("ID:"): mid = part[3:]
    if not mid: mid = qr_text
    conn = get_db()
    row = conn.execute("SELECT module_id, name, flat_number, phone, registered_at FROM home_registry WHERE module_id=?", (mid.upper(),)).fetchone()
    conn.close()
    if row: return jsonify({"found": True, "data": dict(row)})
    return jsonify({"found": False})

# ─────────────────────────────────────────────────────────────
# AIRPORT MODULE
# ─────────────────────────────────────────────────────────────
@app.route("/airport")
@login_required
def airport():
    return render_template("airport/index.html", section="overview")

@app.route("/airport/send-otp", methods=["POST"])
@login_required
def airport_send_otp():
    data = request.get_json()
    phone = (data or {}).get("phone", "").strip()
    if not re.match(r"^\d{10}$", phone):
        return jsonify({"success": False, "error": "Enter a valid 10-digit mobile number."})
    otp = str(random.randint(100000, 999999))
    session["air_otp"] = otp
    session["air_otp_expiry"] = time.time() + 120
    session["air_otp_phone"] = phone
    ok, msg = send_otp_sms(phone, otp)
    return jsonify({"success": ok, "message": msg, "error": msg if not ok else ""})

@app.route("/airport/register", methods=["GET", "POST"])
@login_required
def airport_register():
    message = None; msg_type = None; qr_data = None; new_id = None
    if request.method == "POST":
        name        = request.form.get("name", "").strip()
        passport    = request.form.get("passport_no", "").strip()
        dob         = request.form.get("dob", "").strip()
        nationality = request.form.get("nationality", "Indian").strip()
        phone       = request.form.get("phone", "").strip()
        entered_otp = request.form.get("otp", "").strip()
        valid, err = check_otp("air", entered_otp)
        if not valid:
            message = err; msg_type = "error"
        elif session.get("air_otp_phone") != phone:
            message = "Phone number does not match OTP request."; msg_type = "error"
        else:
            mid = generate_module_id("AIR", "airport_registry")
            qr_content = f"SECUREONE|MODULE:AIRPORT|ID:{mid}|NAME:{name}|PASSPORT:{passport}|PHONE:{phone}"
            qr_b64 = generate_qr(qr_content)
            conn = get_db()
            try:
                conn.execute(
                    "INSERT INTO airport_registry (module_id, name, passport_no, dob, nationality, phone, qr_code) VALUES (?,?,?,?,?,?,?)",
                    (mid, name, passport, dob, nationality, phone, qr_b64)
                )
                conn.commit()
                message = f"Passenger {name} registered successfully!"; msg_type = "success"
                qr_data = qr_b64; new_id = mid
                session.pop("air_otp", None); session.pop("air_otp_expiry", None); session.pop("air_otp_phone", None)
            except Exception:
                message = "Passport number already registered."; msg_type = "error"
            finally:
                conn.close()
    return render_template("airport/index.html", section="register", message=message, msg_type=msg_type, qr_data=qr_data, new_id=new_id)

@app.route("/airport/verify", methods=["GET", "POST"])
@login_required
def airport_verify():
    result = None
    if request.method == "POST":
        mid       = request.form.get("module_id", "").strip().upper()
        ticket_id = request.form.get("ticket_id", "").strip()
        flight_no = request.form.get("flight_no", "").strip()
        conn = get_db()
        passenger = conn.execute("SELECT * FROM airport_registry WHERE module_id=?", (mid,)).fetchone()
        if not passenger:
            result = {"status": "NOT_FOUND", "message": "Passenger ID not found in registry."}
        elif passenger["is_blacklisted"]:
            conn.execute("INSERT INTO airport_fraud_logs (module_id, fraud_type, details) VALUES (?,?,?)",
                         (mid, "BLACKLISTED_PASSENGER", f"Ticket: {ticket_id}"))
            conn.commit()
            result = {"status": "BLACKLISTED", "message": "Passenger is blacklisted. Security alert raised!"}
        else:
            dup = conn.execute("SELECT id FROM airport_logs WHERE ticket_id=?", (ticket_id,)).fetchone()
            if dup:
                conn.execute("INSERT INTO airport_fraud_logs (module_id, fraud_type, details) VALUES (?,?,?)",
                             (mid, "DUPLICATE_TICKET", f"Ticket {ticket_id} already used"))
                conn.commit()
                result = {"status": "DUPLICATE_TICKET", "message": "Duplicate ticket detected!"}
            else:
                conn.execute("INSERT INTO airport_logs (module_id, flight_no, ticket_id, status) VALUES (?,?,?,?)",
                             (mid, flight_no, ticket_id, "CLEARED"))
                conn.commit()
                result = {"status": "CLEARED", "passenger": dict(passenger)}
        conn.close()
    return render_template("airport/index.html", section="verify", result=result)

@app.route("/airport/scan")
def airport_scan():
    return render_template("airport/scan.html")

@app.route("/airport/scan/verify")
def airport_scan_verify():
    qr_text = request.args.get("id", "").strip()
    mid = None
    for part in qr_text.split("|"):
        if part.startswith("ID:"): mid = part[3:]
    if not mid: mid = qr_text
    conn = get_db()
    row = conn.execute("SELECT module_id, name, passport_no, dob, nationality, phone, is_blacklisted, registered_at FROM airport_registry WHERE module_id=?", (mid.upper(),)).fetchone()
    conn.close()
    if row: return jsonify({"found": True, "data": dict(row)})
    return jsonify({"found": False})

# ─────────────────────────────────────────────────────────────
# ADMIN & API
# ─────────────────────────────────────────────────────────────
@app.route("/admin")
@login_required
def admin_redirect():
    return render_template("admin_redirect.html")

@app.route("/api/stats")
def api_stats():
    conn = get_db()
    stats = {
        "hospital": {
            "total_patients": conn.execute("SELECT COUNT(*) FROM hospital_registry").fetchone()[0],
            "fraud_alerts":   conn.execute("SELECT COUNT(*) FROM hospital_fraud_logs").fetchone()[0],
        },
        "pds": {
            "total_beneficiaries": conn.execute("SELECT COUNT(*) FROM pds_registry").fetchone()[0],
            "fraud_attempts":      conn.execute("SELECT COUNT(*) FROM pds_fraud_logs").fetchone()[0],
        },
        "home_security": {
            "total_residents": conn.execute("SELECT COUNT(*) FROM home_registry").fetchone()[0],
            "alerts":          conn.execute("SELECT COUNT(*) FROM home_fraud_logs").fetchone()[0],
        },
        "airport": {
            "total_passengers": conn.execute("SELECT COUNT(*) FROM airport_registry").fetchone()[0],
            "cleared":          conn.execute("SELECT COUNT(*) FROM airport_logs WHERE status='CLEARED'").fetchone()[0],
            "alerts":           conn.execute("SELECT COUNT(*) FROM airport_fraud_logs").fetchone()[0],
        },
    }
    conn.close()
    return jsonify(stats)

if __name__ == "__main__":
    init_db()
    migrate_db()
    app.run(debug=True)
