"""
app.py
Main Flask application for certificate verification + admin panel + QR generation.
Run with:
    flask run
(or python app.py for debug mode)
"""

import sqlite3
import os
from flask import Flask, make_response, render_template, request, redirect, url_for, flash, send_from_directory, session
from werkzeug.security import check_password_hash
from datetime import datetime
import qrcode
from io import StringIO
import csv

# Configuration
DB = 'certs.db'
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
QR_DIR = os.path.join(BASE_DIR, 'static', 'qr')
if not os.path.exists(QR_DIR):
    os.makedirs(QR_DIR)

app = Flask(__name__)
app.secret_key = 'replace-with-a-secure-random-secret'  # change this before deploy

# -------------------------
# Helper: DB connection
# -------------------------
def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

# -------------------------
# Public verify route
# -------------------------
@app.route('/', methods=['GET'])
@app.route('/verify', methods=['GET'])
def verify():
    cert_no = request.args.get('cert_no')
    if cert_no:
        cert_no = cert_no.strip()
        conn = get_db()
        cur = conn.cursor()
        cur.execute('SELECT * FROM certificates WHERE cert_no = ?', (cert_no,))
        row = cur.fetchone()
        conn.close()
        if row:
            result = dict(row)
            result['verified_by'] = 'Mahatma Gandhi Antarrashtriya Hindi Vishwavidyalaya (Portal)'
            result['verified_at'] = datetime.utcnow().strftime('%Y-%m-%d %H:%M:%SZ')
            return render_template('result.html', certificate=result)
        else:
            flash('Invalid Certificate Number', 'danger')
            return redirect(url_for('verify'))
    return render_template('verify.html')

# -------------------------
@app.route('/about')
def about():
    return render_template('about.html')
# -------------------------
# Admin authentication
# -------------------------
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        conn = get_db()
        cur = conn.cursor()
        cur.execute('SELECT * FROM admins WHERE email = ?', (email,))
        admin = cur.fetchone()
        conn.close()
        if admin and check_password_hash(admin['password_hash'], password):
            session['admin'] = email
            flash('Logged in', 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid credentials', 'danger')
            return redirect(url_for('admin_login'))
    return render_template('admin_login.html')
# ---------logout----------------
@app.route('/admin/logout')
def admin_logout():
    session.pop('admin', None)
    flash('Logged out', 'info')
    return redirect(url_for('verify'))   # redirect to home (verify) instead of admin_login
# -------------------------
def admin_required(fn):
    from functools import wraps
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get('admin'):
            flash('Please login as admin', 'warning')
            return redirect(url_for('admin_login'))
        return fn(*args, **kwargs)
    return wrapper

# -------------------------
# Admin Dashboard
# -------------------------
# ===== Replace your existing admin_dashboard route with this (app.py) =====
@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    """
    Admin dashboard (client-side full DB search).
    WARNING: This returns ALL certificates to the template so client-side JS can filter them.
    If your DB grows large (1000s of rows) this may become slow. Consider server-side search/pagination then.
    """
    conn = get_db()
    cur = conn.cursor()
    cur.execute('SELECT * FROM certificates ORDER BY id DESC')
    rows = cur.fetchall()
    conn.close()

    # Convert rows to list so Jinja can iterate; rows are sqlite3.Row objects which are iterable already.
    return render_template('admin_dashboard.html', certificates=rows)
# =========================================================================

#--edit---
@app.route('/admin/edit/<int:cert_id>', methods=['GET', 'POST'])
@admin_required
def admin_edit(cert_id):
    conn = get_db()
    cur = conn.cursor()
    if request.method == 'POST':
        # collect fields (same names as add form)
        cert_no = request.form.get('cert_no') or None
        name = request.form.get('name') or ''
        year = request.form.get('year') or ''
        department = request.form.get('department') or ''
        program_name = request.form.get('program_name') or request.form.get('program_name_program') or ''
        duration = request.form.get('duration') or ''
        marks = request.form.get('marks') or ''
        role = request.form.get('role') or ''
        role_text = request.form.get('role_text') or ''
        issued_date = request.form.get('issued_date') or ''
        issued_by = request.form.get('issued_by') or ''
        extra = request.form.get('extra') or ''
        qr_only = 1 if request.form.get('qr_only') == '1' else 0

        try:
            cur.execute('''
                UPDATE certificates SET
                    cert_no=?, name=?, year=?, department=?, course=?, duration=?, grade=?, issued_date=?, issued_by=?, extra=?,
                    role=?, program_name=?, marks=?, role_text=?, qr_only=?
                WHERE id=?
            ''', (
                cert_no, name, year, department, program_name, duration, marks, issued_date, issued_by, extra,
                role, program_name, marks, role_text, qr_only, cert_id
            ))
            conn.commit()
            flash('Certificate updated', 'success')
            return redirect(url_for('admin_dashboard'))
        except Exception as e:
            flash('Error updating certificate: ' + str(e), 'danger')
    # GET -> load certificate and render form prefilled
    cur.execute('SELECT * FROM certificates WHERE id = ?', (cert_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        flash('Certificate not found', 'warning')
        return redirect(url_for('admin_dashboard'))
    # pass row as 'certificate' to reuse add_certificate.html (prefill)
    return render_template('add_certificate.html', certificate=row)

#-----delete---- 
@app.route('/admin/delete/<int:cert_id>', methods=['POST'])
@admin_required
def admin_delete(cert_id):
    conn = get_db()
    cur = conn.cursor()
    try:
        # optionally remove QR file from disk if exists
        cur.execute('SELECT qr_path FROM certificates WHERE id = ?', (cert_id,))
        r = cur.fetchone()
        if r and r['qr_path']:
            import os
            fp = os.path.join('static', r['qr_path'])
            try:
                if os.path.exists(fp):
                    os.remove(fp)
            except Exception:
                pass
        cur.execute('DELETE FROM certificates WHERE id = ?', (cert_id,))
        conn.commit()
        flash('Certificate deleted', 'success')
    except Exception as e:
        flash('Error deleting certificate: ' + str(e), 'danger')
    finally:
        conn.close()
    return redirect(url_for('admin_dashboard'))


# Add certificate
@app.route('/admin/add', methods=['GET', 'POST'])
@admin_required
def admin_add():
    if request.method == 'POST':
        cert_no = request.form.get('cert_no') or None
        name = request.form.get('name') or ''
        year = request.form.get('year') or ''
        department = request.form.get('department') or ''
        # unified program_name & marks fields (JS normalizes names)
        program_name = request.form.get('program_name') or ''
        duration = request.form.get('duration') or ''
        marks = request.form.get('marks') or ''   # used for grade/marks
        role = request.form.get('role') or 'nss'
        role_text = request.form.get('role_text') or ''  # extra role text for achievement/other
        issued_date = request.form.get('issued_date') or ''
        issued_by = request.form.get('issued_by') or ''
        extra = request.form.get('extra') or ''
        qr_only = 1 if request.form.get('qr_only') == '1' else 0

        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute('''
                INSERT INTO certificates
                (cert_no, name, year, department, course, duration, grade, issued_date, issued_by, extra, qr_path, created_at,
                 role, program_name, marks, role_text, qr_only)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ''', (
                cert_no,
                name,
                year,
                department,
                program_name,     # storing program_name into course column for backward compatibility
                duration,
                marks,
                issued_date,
                issued_by,
                extra,
                None,
                datetime.utcnow().isoformat(),
                role,
                program_name,
                marks,
                role_text,
                qr_only
            ))
            conn.commit()
            flash('Certificate added', 'success')
            return redirect(url_for('admin_dashboard'))
        except sqlite3.IntegrityError as e:
            flash('Error: certificate number must be unique or required fields missing. ' + str(e), 'danger')
        except Exception as e:
            flash('Error adding certificate: ' + str(e), 'danger')
        finally:
            conn.close()
    return render_template('add_certificate.html')

# Generate QR for a certificate (encodes verification URL)
@app.route('/admin/generate_qr/<int:cert_id>')
@admin_required
def generate_qr(cert_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute('SELECT cert_no FROM certificates WHERE id = ?', (cert_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        flash('Certificate not found', 'danger')
        return redirect(url_for('admin_dashboard'))

    cert_no = row['cert_no']
    # Build full URL for verification
    base_url = request.url_root.rstrip('/')
    verify_path = url_for('verify')
    # If cert_no is None, QR could encode only the ID or some unique token; here we expect cert_no.
    url = f"{base_url}{verify_path}?cert_no={cert_no}"

    # create QR
    img = qrcode.make(url)
    safe_name = (cert_no or f"cert_{cert_id}").replace('/', '_').replace(' ', '_')
    filename = f"qr_{safe_name}.png"
    path = os.path.join(QR_DIR, filename)
    img.save(path)

    # save path in db (relative to static folder)
    rel_path = f"qr/{filename}"
    cur.execute('UPDATE certificates SET qr_path = ? WHERE id = ?', (rel_path, cert_id))
    conn.commit()
    conn.close()

    flash('QR generated', 'success')
    return redirect(url_for('admin_dashboard'))

# Download QR
@app.route('/admin/download_qr/<int:cert_id>')
@admin_required
def download_qr(cert_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute('SELECT qr_path FROM certificates WHERE id = ?', (cert_id,))
    row = cur.fetchone()
    conn.close()
    if not row or not row['qr_path']:
        flash('QR not found - generate it first', 'warning')
        return redirect(url_for('admin_dashboard'))
    filename = os.path.basename(row['qr_path'])
    return send_from_directory(QR_DIR, filename, as_attachment=True)

# Serve QR directly (optional route)
@app.route('/qr/<filename>')
def serve_qr(filename):
    return send_from_directory(QR_DIR, filename)

# --------------- CSV export ---------------
@app.route('/admin/export_csv')
@admin_required
def export_csv():
    """
    Export all certificates as CSV (download).
    """
    conn = get_db()
    cur = conn.cursor()
    cur.execute('SELECT * FROM certificates ORDER BY id DESC')
    rows = cur.fetchall()
    conn.close()

    si = StringIO()
    writer = csv.writer(si)
    # header
    writer.writerow(['id', 'cert_no', 'name', 'role', 'program_name', 'marks', 'department', 'course', 'duration', 'grade', 'issued_date', 'issued_by', 'qr_path', 'created_at', 'extra', 'qr_only'])
    for r in rows:
        writer.writerow([
            r['id'], r['cert_no'], r['name'], r['role'], r['program_name'], r['marks'],
            r['department'], r['course'], r['duration'], r['grade'], r['issued_date'],
            r['issued_by'], r['qr_path'], r['created_at'], r['extra'], r['qr_only']
        ])

    output = make_response(si.getvalue())
    output.headers["Content-Disposition"] = "attachment; filename=certificates_export.csv"
    output.headers["Content-type"] = "text/csv; charset=utf-8"
    return output

# --------------- App start: ensure DB exists (calls init_db.py if not) ---------------
if __name__ == '__main__':
    # If DB missing, try to run init_db.py to create it (init_db.py should exist)
    if not os.path.exists(DB):
        print("Database not found - attempting to initialize with init_db.py")
        init_script = os.path.join(BASE_DIR, 'init_db.py')
        if os.path.exists(init_script):
            os.system(f'"{os.environ.get("PYTHON", "python")}" "{init_script}"')
        else:
            raise RuntimeError("Database not found and init_db.py missing. Please create the DB manually or add init_db.py.")
    app.run(debug=True)