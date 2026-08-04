import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), 'database.db')

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        phone TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS hospital_registry (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        module_id TEXT UNIQUE NOT NULL,
        aadhaar TEXT,
        name TEXT NOT NULL,
        dob TEXT NOT NULL,
        blood_group TEXT,
        phone TEXT NOT NULL,
        insurance_id TEXT,
        qr_code TEXT,
        registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS hospital_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        module_id TEXT,
        visit_date TEXT NOT NULL,
        diagnosis TEXT,
        doctor TEXT,
        insurance_claimed INTEGER DEFAULT 0,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS hospital_fraud_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        module_id TEXT,
        phone TEXT,
        fraud_type TEXT NOT NULL,
        details TEXT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS pds_registry (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        module_id TEXT UNIQUE NOT NULL,
        aadhaar TEXT,
        name TEXT NOT NULL,
        phone TEXT NOT NULL,
        location TEXT NOT NULL,
        family_size INTEGER DEFAULT 1,
        category TEXT DEFAULT 'APL',
        qr_code TEXT,
        registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS pds_transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        module_id TEXT NOT NULL,
        item TEXT NOT NULL,
        quantity REAL NOT NULL,
        unit TEXT NOT NULL,
        distribution_date TEXT NOT NULL,
        location TEXT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS pds_fraud_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        module_id TEXT,
        phone TEXT,
        fraud_type TEXT NOT NULL,
        details TEXT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS home_registry (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        module_id TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        flat_number TEXT NOT NULL,
        phone TEXT NOT NULL,
        qr_code TEXT,
        is_resident INTEGER DEFAULT 1,
        registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS home_entries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        person_id INTEGER,
        name TEXT,
        flat_number TEXT,
        entry_type TEXT DEFAULT 'RESIDENT',
        status TEXT DEFAULT 'GRANTED',
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS home_fraud_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        module_id TEXT,
        fraud_type TEXT NOT NULL,
        details TEXT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS airport_registry (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        module_id TEXT UNIQUE NOT NULL,
        aadhaar TEXT,
        name TEXT NOT NULL,
        passport_no TEXT UNIQUE NOT NULL,
        dob TEXT NOT NULL,
        nationality TEXT,
        phone TEXT NOT NULL,
        is_blacklisted INTEGER DEFAULT 0,
        qr_code TEXT,
        registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS airport_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        module_id TEXT NOT NULL,
        flight_no TEXT,
        ticket_id TEXT,
        status TEXT DEFAULT 'PENDING',
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS airport_fraud_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        module_id TEXT,
        fraud_type TEXT NOT NULL,
        details TEXT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    conn.commit()
    conn.close()

def migrate_db():
    conn = get_db()
    c = conn.cursor()
    cols = [
        ("hospital_registry","module_id","TEXT"),
        ("hospital_registry","qr_code","TEXT"),
        ("hospital_registry","phone","TEXT DEFAULT ''"),
        ("pds_registry","module_id","TEXT"),
        ("pds_registry","qr_code","TEXT"),
        ("home_registry","module_id","TEXT"),
        ("home_registry","qr_code","TEXT"),
        ("airport_registry","module_id","TEXT"),
        ("airport_registry","qr_code","TEXT"),
        ("airport_registry","phone","TEXT DEFAULT ''"),
    ]
    for tbl,col,dtype in cols:
        try:
            c.execute(f"ALTER TABLE {tbl} ADD COLUMN {col} {dtype}")
        except Exception:
            pass
    conn.commit()
    conn.close()

if __name__ == '__main__':
    init_db()
    migrate_db()
