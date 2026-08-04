# 🛡️ SecureOne — Unified OTP + QR Identity & Fraud Prevention Platform

> AI & IoT-ready multi-sector identity verification system — Mobile OTP registration, QR-based identity cards, and real-time fraud detection across Hospital, PDS, HomeGuard, and Airport modules (combination of web platform + planned biometric hardware).

![Version](https://img.shields.io/badge/version-1.0.0-0FA4AF?style=flat-square)
![Status](https://img.shields.io/badge/status-Third%20Year%20Project-964734?style=flat-square)
![Flask](https://img.shields.io/badge/Flask-Python-000000?style=flat-square&logo=flask)
![Streamlit](https://img.shields.io/badge/Dashboard-Streamlit-FF4B4B?style=flat-square&logo=streamlit)
![SQLite](https://img.shields.io/badge/Database-SQLite-024950?style=flat-square&logo=sqlite)
![QRCode](https://img.shields.io/badge/Identity-QR%20Code-0FA4AF?style=flat-square)
![ESP32](<https://img.shields.io/badge/hardware-ESP32%20(planned)-AFDDE5?style=flat-square>)
![License](https://img.shields.io/badge/license-MIT-lightgrey?style=flat-square)

A full-stack identity & fraud-prevention platform — Flask backend with mobile-OTP authentication, auto-generated QR identity cards, webcam/QR scan verification, a Streamlit admin analytics dashboard, and a planned ESP32 + fingerprint hardware extension for physical access points.

---

## ⚡ Features Built

| Feature                 | What It Does                                                                    |
| ----------------------- | ------------------------------------------------------------------------------- |
| 🔐 Account Auth         | Email + password signup/login with mobile OTP verification (2-minute expiry)    |
| 🏥 HealthSecure         | Patient registration via mobile OTP, unique HSP ID, QR identity card            |
| 🌾 PublicSecure (PDS)   | Ration beneficiary registration, category (APL/BPL/AAY), duplicate-ration guard |
| 🏠 HomeGuard            | Resident registration, flat-linked QR ID, gate entry scan verification          |
| ✈️ AirSecure            | Passenger registration, blacklist screening, duplicate-ticket detection         |
| 📷 QR Scan Verification | Dedicated scan page per module — instantly pulls up the registered identity     |
| 📊 Admin Dashboard      | Streamlit dashboard — live stats, fraud logs, and Excel export per module       |
| 🚨 Fraud Detection      | Duplicate ration/ticket blocking, blacklist alerts, phone-OTP mismatch guards   |

---

## 📁 Project Structure

```
SecureOne/
│
├── app.py                     ← Main Flask app (auth + all 4 module routes)
├── database.py                ← SQLite schema + connection helpers
├── requirements.txt
│
├── dashboard/
│   └── admin_dashboard.py     ← Streamlit admin analytics dashboard
│
├── static/
│   ├── css/style.css          ← App-wide theme (single source of truth)
│   ├── js/
│   └── img/
│
├── templates/
│   ├── base.html
│   ├── home.html
│   ├── auth/                  ← login.html, signup.html
│   ├── hospital/               ← index.html, scan.html
│   ├── pds/                    ← index.html, scan.html
│   ├── home_security/          ← index.html, scan.html
│   └── airport/                ← index.html, scan.html
│
├── SecureOne_ESP32/
│   └── SecureOne_ESP32.ino    ← Planned hardware extension (see below)
│
├── docs/
│   └── images/                 ✅ Folder
│       ├── 01-login.png
│       ├── 02-signup-otp.png
│       ├── 03-home-dashboard.png
│       ├── 04-hospital-register.png
│       ├── 05-pds-register.png
│       ├── 06-homeguard-register.png
│       ├── 07-airport-register.png
│       ├── 08-qr-scan-verify.png
│       ├── 09-admin-dashboard.png
│       └── 10-esp32-hardware.png
│
└── README.md
```

---

## 🚀 Run Steps

### 1. Install Python

Download from [python.org](https://python.org) — Python 3.9+ recommended.

### 2. Install dependencies

```bash
cd SecureOne
pip install -r requirements.txt
```

### 3. Start the Flask web app

```bash
python app.py
```

Open **http://127.0.0.1:5000**

### 4. Run the admin dashboard (separate terminal)

```bash
cd dashboard
streamlit run admin_dashboard.py
```

Open **http://localhost:8501**

### 5. Flash the ESP32 _(planned hardware — optional)_

Open `SecureOne_ESP32/SecureOne_ESP32.ino` in Arduino IDE or PlatformIO, fill in your WiFi/server credentials at the top of the file, and upload to the board. See [Hardware Extension](#-hardware-extension-planned) below — this is not yet wired into the live OTP/QR flow.

---

## 🛠️ Scripts

| Command                            | Action                              |
| ---------------------------------- | ----------------------------------- |
| `python app.py`                    | Runs the Flask web app on port 5000 |
| `streamlit run admin_dashboard.py` | Runs the admin analytics dashboard  |
| `pip install -r requirements.txt`  | Installs all backend dependencies   |

---

## 🖼️ Screenshots

<table>
  <tr>
    <td width="50%"><img src="docs/images/01-login.png" alt="Login page" /><br/><sub align="center">1. Login</sub></td>
    <td width="50%"><img src="docs/images/02-signup-otp.png" alt="Signup with OTP verification step" /><br/><sub align="center">2. Signup — OTP Verification</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/03-home-dashboard.png" alt="Home dashboard with module cards" /><br/><sub align="center">3. Home — Module Overview</sub></td>
    <td width="50%"><img src="docs/images/04-hospital-register.png" alt="Hospital patient registration with OTP" /><br/><sub align="center">4. HealthSecure — Patient Registration</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/05-pds-register.png" alt="PDS beneficiary registration" /><br/><sub align="center">5. PublicSecure (PDS) — Registration</sub></td>
    <td width="50%"><img src="docs/images/06-homeguard-register.png" alt="HomeGuard resident registration" /><br/><sub align="center">6. HomeGuard — Resident Registration</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/07-airport-register.png" alt="Airport passenger registration" /><br/><sub align="center">7. AirSecure — Passenger Registration</sub></td>
    <td width="50%"><img src="docs/images/08-qr-scan-verify.png" alt="QR scan verification page" /><br/><sub align="center">8. QR Scan Verification</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/09-admin-dashboard.png" alt="Streamlit admin dashboard" /><br/><sub align="center">9. Admin Dashboard</sub></td>
    <td width="50%"><img src="docs/images/10-esp32-hardware.png" alt="ESP32 hardware prototype" /><br/><sub align="center">10. ESP32 Hardware (Planned)</sub></td>
  </tr>
</table>

> Add your own screenshots to `docs/images/` using the filenames above.

---

## ⚙️ System Architecture

```
Browser (User)
    → Flask App (app.py)
        → OTP generation + session verification
        → QR code generation (per module)
        → SQLite Database (database.db)

Browser (Admin)
    → Streamlit Dashboard (admin_dashboard.py)
        → Reads SQLite Database (read-only queries)
        → Excel export (openpyxl)

ESP32 + Fingerprint Sensor (planned)
    → WiFi → Flask API (/nodemcu routes)
    → Queued enrollment/verification jobs
    → Reports back to SQLite Database
```

---

## 🔐 Identity & Fraud Detection Logic

- **Mobile OTP:** 6-digit OTP generated per registration, valid for 2 minutes, tied to the exact phone number submitted (mismatch = rejected)
- **QR Identity Card:** Auto-generated on successful registration, encodes module + unique ID (e.g. `HSP0001`, `PDS0002`, `AIR0003`) for instant scan lookup
- **Duplicate Ration Guard (PDS):** Blocks a second ration distribution to the same ID on the same day, logs a fraud alert
- **Duplicate Ticket Guard (Airport):** Blocks re-use of the same ticket ID, logs a fraud alert
- **Blacklist Screening (Airport):** Flags blacklisted passengers at verification and raises a security alert
- **SMS Gateway:** Uses Fast2SMS when `FAST2SMS_KEY` is set; falls back to a console/demo OTP mode otherwise

---

## 🛠️ Tech Stack

| Layer      | Technology                                                    |
| ---------- | ------------------------------------------------------------- |
| Backend    | Python 3.9+, Flask 3, Werkzeug (password hashing)             |
| Database   | SQLite                                                        |
| Identity   | `qrcode` (QR generation), session-based OTP verification      |
| Dashboard  | Streamlit, Pandas, Matplotlib, OpenPyXL (Excel export)        |
| Frontend   | Jinja2 templates, vanilla CSS (CSS custom properties) + JS    |
| Hardware   | ESP32, R307/R503 fingerprint sensor, SSD1306 OLED _(planned)_ |
| Deployment | Render (Flask backend), Streamlit Community Cloud (dashboard) |

---

## 🚀 Deployment

### Flask App → Render

1. Go to [render.com](https://render.com), sign in with GitHub → **New → Web Service**.
2. Connect your repo (root directory: project root).
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn app:app`
5. Add environment variables: `SECRET_KEY` (required), `FAST2SMS_KEY` (optional — leave unset for demo/console OTP mode).
6. Click **Create Web Service** — you get a live API/web URL.

> Free tier disk is not persistent — `database.db` resets on redeploy/restart. Use a managed Postgres or a paid persistent disk for real data.

### Admin Dashboard → Streamlit Community Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io) → **New app**.
2. Select your repo and branch.
3. Main file path: `dashboard/admin_dashboard.py`
4. Click **Deploy** — you get a live dashboard URL.

### ESP32 Firmware _(planned)_

No cloud deployment needed — flash `SecureOne_ESP32/SecureOne_ESP32.ino` directly to the board via Arduino IDE or PlatformIO with your real WiFi/server credentials (kept out of git).

---

## 🔩 Hardware Extension (Planned)

The repo includes an ESP32 + fingerprint sensor sketch (`SecureOne_ESP32/SecureOne_ESP32.ino`) designed to talk to a `/nodemcu` polling API for physical enrollment/verification at gates and counters. This hardware layer is **not yet wired into the live OTP/QR web flow** — the current app is fully functional using phone OTP + QR codes alone. The fingerprint hardware is planned as a future physical-access upgrade for the HomeGuard and Airport modules.

---

## 🔗 Live Links

- 🌐 **Live Web App:** _[add your Render URL here]_
- 📊 **Live Admin Dashboard:** _[add your Streamlit URL here]_
- 📦 **GitHub Repo:** _[add your repo URL here]_

> Note: if hosted on Render's free tier, the backend spins down after inactivity — the first request after idle time can take ~50 seconds to respond.

---

## 🏆 Third Year Project Details

**Title:** SecureOne — Unified OTP + QR Identity Verification and Fraud Prevention Platform

**College:** _[Add your college name]_

**Department:** _[Add your department]_

**Domain:** Web Security + Identity Verification + IoT (planned)

---

## 📄 Published Paper _(optional)_

> If this project has been published as a paper, add the title, journal name, year, and a screenshot at `docs/images/published-paper.png` here — same format as the certificate section below.

## 🏅 Certificate of Achievement _(optional)_

> Add your certificate image as `docs/images/certificate.png` and reference it here if applicable.

---

## 📜 License

MIT License — Free to use for academic and educational purposes.

---

## 👤 Author

**_[Priya G]_** — _[Your Degree/Branch]_ | Full-Stack + IoT Developer

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Connect-0A66C2?style=flat-square&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/priya-g-07422429a)
[![GitHub](https://img.shields.io/badge/GitHub-Follow-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/priyagowda11-jpg)
[![Email](https://img.shields.io/badge/Email-Contact-D14836?style=flat-square&logo=gmail&logoColor=white)](mailto:priyag11032005@gmail.com)

---

⭐ **If you found this project useful, please star the repository!**

---

_Built with 🛡️ for Third Year Project_
