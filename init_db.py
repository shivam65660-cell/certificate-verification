"""
init_db.py
Initialize SQLite database (certs.db) with tables and sample data.
Run:
    python init_db.py
"""

import sqlite3
from werkzeug.security import generate_password_hash
from datetime import datetime
import os

DB = 'certs.db'

schema = """
CREATE TABLE IF NOT EXISTS admins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS certificates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cert_no TEXT UNIQUE,
    name TEXT NOT NULL,
    year TEXT,
    department TEXT,
    course TEXT,
    duration TEXT,
    grade TEXT,
    issued_date TEXT,
    issued_by TEXT,
    extra TEXT,
    qr_path TEXT,
    created_at TEXT
);
"""

def init_db():
    conn = sqlite3.connect(DB)
    cur = conn.cursor()
    cur.executescript(schema)
    conn.commit()

    # create default admin if not exists
    admin_email = 'admin@example.com'
    admin_pass = 'adminpass'  # change after first login in real deployment
    hashed = generate_password_hash(admin_pass)

    try:
        cur.execute('INSERT INTO admins (email, password_hash) VALUES (?, ?)', (admin_email, hashed))
    except Exception:
        # assume already exists
        pass

    # sample certificate (matches screenshots you showed)
    sample_cert = {
        'cert_no': 'MGAHV/NSS/2024/12',
        'name': 'shivam patel',
        'year': '2022-2024',
        'department': 'भाषा प्रौद्योगिकी एवं भाषा अभियांत्रिकी विभाग',
        'course': 'BCA',
        'duration': '240 hours',
        'grade': 'A',
        'issued_date': '2024-03-15',
        'issued_by': 'NSS Cell, Mahatma Gandhi Antarrashtriya Hindi Vishwavidyalaya, Wardha',
        'extra': ''
    }

    try:
        cur.execute('''
            INSERT INTO certificates (cert_no,name,year,department,course,duration,grade,issued_date,issued_by,extra,created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)
        ''', (
            sample_cert['cert_no'],
            sample_cert['name'],
            sample_cert['year'],
            sample_cert['department'],
            sample_cert['course'],
            sample_cert['duration'],
            sample_cert['grade'],
            sample_cert['issued_date'],
            sample_cert['issued_by'],
            sample_cert['extra'],
            datetime.utcnow().isoformat()
        ))
    except Exception:
        # likely already exists
        pass

    conn.commit()
    conn.close()
    print(f"Initialized {DB} with sample data. Admin: {admin_email} / {admin_pass}")

if __name__ == "__main__":
    # ensure static/qr exists
    if not os.path.exists(os.path.join('static', 'qr')):
        os.makedirs(os.path.join('static', 'qr'))
    init_db()