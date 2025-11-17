# migrate_db.py
import sqlite3

DB = 'certs.db'
conn = sqlite3.connect(DB)
cur = conn.cursor()

new_cols = {
    'role': 'TEXT',
    'program_name': 'TEXT',
    'marks': 'TEXT',
    'role_text': 'TEXT',
    'qr_only': 'INTEGER DEFAULT 0'
}

for col, coltype in new_cols.items():
    try:
        cur.execute(f"ALTER TABLE certificates ADD COLUMN {col} {coltype}")
        print(f"Added column {col}")
    except sqlite3.OperationalError as e:
        # likely column exists
        print(f"Could not add {col}: {e}")

conn.commit()
conn.close()
print("Migration finished.")
