from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import sqlite3
import json
import secrets
import pyotp
import qrcode
import io
import base64
import random
import string
import hashlib
from datetime import datetime, timedelta
import os
from PIL import Image, ImageDraw, ImageFont
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

app = Flask(__name__)
app.secret_key = 'mfa-super-secret-key-2024'

# ============ EMAIL CONFIG ============
EMAIL_ADDRESS = "your-email@gmail.com"
EMAIL_PASSWORD = "your-app-password"

def send_email(to_email, otp_code):
    print(f"\n{'='*50}")
    print(f"📧 OTP FOR: {to_email}")
    print(f"🔑 CODE: {otp_code}")
    print(f"⏰ Valid for 5 minutes")
    print(f"{'='*50}\n")
    return True

# ============ DATABASE ============
def get_db():
    conn = sqlite3.connect('mfa.db')
    conn.row_factory = sqlite3.Row
    return conn

with get_db() as conn:
    conn.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        email TEXT UNIQUE,
        password_hash TEXT,
        totp_secret TEXT,
        hotp_secret TEXT,
        hotp_counter INTEGER DEFAULT 0,
        backup_codes TEXT,
        is_admin INTEGER DEFAULT 0,
        is_active INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    conn.execute('''CREATE TABLE IF NOT EXISTS otp_codes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT,
        code TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        used INTEGER DEFAULT 0
    )''')
    
    conn.execute('''CREATE TABLE IF NOT EXISTS login_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        ip TEXT,
        method TEXT,
        time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    admin = conn.execute("SELECT * FROM users WHERE username='admin'").fetchone()
    if not admin:
        admin_hash = generate_password_hash('Admin123!')
        conn.execute("INSERT INTO users (username, email, password_hash, is_admin) VALUES (?, ?, ?, ?)",
                   ('admin', 'admin@test.com', admin_hash, 1))
        codes = [secrets.token_hex(4).upper() for _ in range(10)]
        uid = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.execute("UPDATE users SET backup_codes=? WHERE id=?", (json.dumps(codes), uid))
    conn.commit()

print("✅ Database ready!")

# ============ CAPTCHA ============
captcha_store = {}

def generate_captcha():
    chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    text = ''.join(random.choices(chars, k=5))
    img = Image.new('RGB', (280, 80), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    for _ in range(3):
        draw.line((random.randint(0,280), random.randint(0,80), random.randint(0,280), random.randint(0,80)), fill=(100,100,100), width=2)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 36)
    except:
        font = ImageFont.load_default()
    for i, ch in enumerate(text):
        draw.text((20 + i * 48, 22), ch, fill=(0,0,0), font=font)
    cid = secrets.token_hex(8)
    captcha_store[cid] = text
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return {'id': cid, 'image': f"data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}"}

def verify_captcha(cid, inp):
    if cid not in captcha_store:
        return False
    val = captcha_store[cid]
    del captcha_store[cid]
    return inp.upper().strip() == val

# ============ OTP FUNCTIONS - SIMPLE WORKING ============
# Store OTP in memory (simple, works every time)
otp_memory = {}

def generate_otp():
    return f"{random.randint(100000, 999999)}"

def save_otp(email, otp):
    otp_memory[email] = {
        'code': otp,
        'expires': datetime.now() + timedelta(minutes=5)
    }
    print(f"[SAVED] {email} -> {otp}")

def verify_otp(email, otp):
    if email not in otp_memory:
        print(f"[VERIFY] No OTP found for {email}")
        return False
    
    data = otp_memory[email]
    if data['code'] == otp and datetime.now() < data['expires']:
        del otp_memory[email]
        print(f"[VERIFY] ✅ SUCCESS for {email}")
        return True
    
    print(f"[VERIFY] ❌ FAILED for {email}: stored={data['code']}, received={otp}, expired={datetime.now() > data['expires']}")
    return False

# ============ USER FUNCTIONS ============
def get_user(username=None, user_id=None, email=None):
    with get_db() as conn:
        if username:
            return conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if user_id:
            return conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if email:
            return conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    return None

def get_all_users():
    with get_db() as conn:
        return conn.execute("SELECT id, username, email, is_admin, is_active, created_at FROM users").fetchall()

def toggle_user_status(user_id):
    with get_db() as conn:
        conn.execute("UPDATE users SET is_active = NOT is_active WHERE id=?", (user_id,))
        conn.commit()

def make_admin(user_id):
    with get_db() as conn:
        conn.execute("UPDATE users SET is_admin = 1 WHERE id=?", (user_id,))
        conn.commit()

def create_user(username, email, pwd_hash):
    try:
        with get_db() as conn:
            conn.execute("INSERT INTO users (username, email, password_hash) VALUES (?,?,?)", (username, email, pwd_hash))
            uid = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
            codes = [secrets.token_hex(4).upper() for _ in range(10)]
            conn.execute("UPDATE users SET backup_codes=? WHERE id=?", (json.dumps(codes), uid))
            conn.commit()
            return True
    except:
        return False

def update_totp(uid, secret):
    with get_db() as conn:
        conn.execute("UPDATE users SET totp_secret=? WHERE id=?", (secret, uid))
        conn.commit()

def update_hotp(uid, secret):
    with get_db() as conn:
        conn.execute("UPDATE users SET hotp_secret=?, hotp_counter=0 WHERE id=?", (secret, uid))
        conn.commit()

def inc_hotp(uid):
    with get_db() as conn:
        conn.execute("UPDATE users SET hotp_counter=hotp_counter+1 WHERE id=?", (uid,))
        conn.commit()

def get_backup(uid):
    with get_db() as conn:
        u = conn.execute("SELECT backup_codes FROM users WHERE id=?", (uid,)).fetchone()
        if u and u['backup_codes']:
            return json.loads(u['backup_codes'])
    return [secrets.token_hex(4).upper() for _ in range(10)]

def verify_backup(uid, code):
    with get_db() as conn:
        u = conn.execute("SELECT backup_codes FROM users WHERE id=?", (uid,)).fetchone()
        if u and u['backup_codes']:
            codes = json.loads(u['backup_codes'])
            if code in codes:
                codes.remove(code)
                conn.execute("UPDATE users SET backup_codes=? WHERE id=?", (json.dumps(codes), uid))
                conn.commit()
                return True
    return False

def add_log(username, ip, method):
    with get_db() as conn:
        conn.execute("INSERT INTO login_logs (username, ip, method) VALUES (?,?,?)", (username, ip, method))
        conn.commit()

def get_logs(username):
    with get_db() as conn:
        return conn.execute("SELECT * FROM login_logs WHERE username=? ORDER BY time DESC LIMIT 20", (username,)).fetchall()

def get_all_logs():
    with get_db() as conn:
        return conn.execute("SELECT * FROM login_logs ORDER BY time DESC LIMIT 100").fetchall()

# ============ FLASK LOGIN ============
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login_page'

class User(UserMixin):
    def __init__(self, data):
        self.id = data['id']
        self.username = data['username']
        self.email = data['email']
        self._is_admin = data['is_admin']
        self._is_active = data['is_active']
        self.totp_secret = data['totp_secret']
        self.hotp_secret = data['hotp_secret']
    
    @property
    def is_admin(self):
        return self._is_admin
    
    @property
    def is_active(self):
        return self._is_active
    
    @property
    def totp_enabled(self):
        return bool(self.totp_secret)
    
    @property
    def hotp_enabled(self):
        return bool(self.hotp_secret)
    
    def get_id(self):
        return str(self.id)

@login_manager.user_loader
def load_user(uid):
    d = get_user(user_id=uid)
    return User(d) if d else None

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        return f(*args, **kwargs)
    return decorated

# ============ ROUTES ============
@app.route('/')
def index():
    return redirect(url_for('login_page'))

@app.route('/login')
def login_page():
    return render_template('login.html')

@app.route('/signup')
def signup_page():
    return render_template('signup.html')

@app.route('/verify')
def verify_page():
    if 'pending_id' not in session:
        return redirect(url_for('login_page'))
    return render_template('verify.html')

@app.route('/dashboard')
@login_required
def dashboard():
    logs = get_logs(current_user.username)
    return render_template('dashboard.html', user=current_user, logs=logs)

@app.route('/admin')
@login_required
@admin_required
def admin_panel():
    users = get_all_users()
    logs = get_all_logs()
    return render_template('admin.html', users=users, logs=logs)

# ============ API ROUTES ============
@app.route('/api/captcha')
def api_captcha():
    return jsonify(generate_captcha())

@app.route('/api/signup', methods=['POST'])
def api_signup():
    data = request.json
    if not verify_captcha(data.get('captcha_id'), data.get('captcha')):
        return jsonify({'success': False, 'error': 'Invalid CAPTCHA'}), 400
    if get_user(email=data.get('email')):
        return jsonify({'success': False, 'error': 'Email already exists'}), 400
    if len(data.get('password', '')) < 8:
        return jsonify({'success': False, 'error': 'Password must be 8+ characters'}), 400
    if create_user(data['username'], data['email'], generate_password_hash(data['password'])):
        return jsonify({'success': True})
    return jsonify({'success': False, 'error': 'Username exists'}), 400

@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.json
    if not verify_captcha(data.get('captcha_id'), data.get('captcha')):
        return jsonify({'success': False, 'error': 'Invalid CAPTCHA'}), 401
    user = get_user(username=data.get('username'))
    if not user or not check_password_hash(user['password_hash'], data.get('password')):
        return jsonify({'success': False, 'error': 'Invalid username or password'}), 401
    if not user['is_active']:
        return jsonify({'success': False, 'error': 'Account disabled'}), 401
    
    otp = generate_otp()
    save_otp(user['email'], otp)
    send_email(user['email'], otp)
    session['pending_id'] = user['id']
    session['pending_email'] = user['email']
    session['pending_username'] = user['username']
    return jsonify({'success': True})

@app.route('/api/verify-email', methods=['POST'])
def verify_email():
    code = request.json.get('code')
    uid = session.get('pending_id')
    if not uid:
        return jsonify({'success': False, 'error': 'Session expired'}), 401
    user = get_user(user_id=uid)
    if not user:
        return jsonify({'success': False, 'error': 'User not found'}), 401
    
    print(f"\n[VERIFY] Email: {user['email']}")
    print(f"[VERIFY] Code entered: {code}")
    
    if verify_otp(user['email'], code):
        login_user(User(user))
        add_log(user['username'], request.remote_addr, 'Email OTP')
        session.pop('pending_id', None)
        session.pop('pending_email', None)
        return jsonify({'success': True, 'redirect': '/dashboard'})
    
    return jsonify({'success': False, 'error': 'Invalid or expired OTP'}), 401

@app.route('/api/verify-totp', methods=['POST'])
def verify_totp():
    code = request.json.get('code')
    uid = session.get('pending_id')
    if not uid:
        return jsonify({'success': False, 'error': 'Session expired'}), 401
    user = get_user(user_id=uid)
    if user and user['totp_secret']:
        if pyotp.TOTP(user['totp_secret']).verify(code):
            login_user(User(user))
            add_log(user['username'], request.remote_addr, 'TOTP')
            session.pop('pending_id', None)
            return jsonify({'success': True, 'redirect': '/dashboard'})
    return jsonify({'success': False, 'error': 'Invalid TOTP code'}), 401

@app.route('/api/verify-hotp', methods=['POST'])
def verify_hotp():
    code = request.json.get('code')
    uid = session.get('pending_id')
    if not uid:
        return jsonify({'success': False, 'error': 'Session expired'}), 401
    user = get_user(user_id=uid)
    if user and user['hotp_secret']:
        hotp = pyotp.HOTP(user['hotp_secret'])
        if hotp.verify(code, user['hotp_counter']):
            inc_hotp(uid)
            login_user(User(user))
            add_log(user['username'], request.remote_addr, 'HOTP')
            session.pop('pending_id', None)
            return jsonify({'success': True, 'redirect': '/dashboard'})
    return jsonify({'success': False, 'error': 'Invalid HOTP code'}), 401

@app.route('/api/verify-backup', methods=['POST'])
def verify_backup():
    code = request.json.get('code')
    uid = session.get('pending_id')
    if not uid:
        return jsonify({'success': False, 'error': 'Session expired'}), 401
    if verify_backup(uid, code):
        user = get_user(user_id=uid)
        login_user(User(user))
        add_log(user['username'], request.remote_addr, 'Backup Code')
        session.pop('pending_id', None)
        return jsonify({'success': True, 'redirect': '/dashboard'})
    return jsonify({'success': False, 'error': 'Invalid backup code'}), 401

@app.route('/api/resend-otp', methods=['POST'])
def resend_otp():
    uid = session.get('pending_id')
    if not uid:
        return jsonify({'success': False, 'error': 'Session expired'}), 401
    user = get_user(user_id=uid)
    if user:
        otp = generate_otp()
        save_otp(user['email'], otp)
        send_email(user['email'], otp)
        return jsonify({'success': True})
    return jsonify({'success': False}), 404

@app.route('/api/setup-totp')
def setup_totp():
    uid = session.get('pending_id')
    if not uid:
        return jsonify({'error': 'Not authorized'}), 401
    secret = pyotp.random_base32()
    update_totp(uid, secret)
    username = session.get('pending_username', 'user')
    uri = pyotp.TOTP(secret).provisioning_uri(username, issuer_name="MFA")
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return jsonify({'secret': secret, 'qr_code': f"data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}"})

@app.route('/api/setup-hotp')
def setup_hotp():
    uid = session.get('pending_id')
    if not uid:
        return jsonify({'error': 'Not authorized'}), 401
    secret = pyotp.random_base32()
    update_hotp(uid, secret)
    return jsonify({'secret': secret, 'first_token': pyotp.HOTP(secret).at(0)})

@app.route('/api/backup-codes')
def backup_codes():
    uid = session.get('pending_id')
    if not uid:
        return jsonify({'error': 'Not authorized'}), 401
    codes = get_backup(uid)
    return jsonify({'codes': codes})

@app.route('/api/admin/users', methods=['GET'])
@login_required
@admin_required
def admin_users():
    users = get_all_users()
    return jsonify([dict(u) for u in users])

@app.route('/api/admin/toggle/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def admin_toggle(user_id):
    toggle_user_status(user_id)
    return jsonify({'success': True})

@app.route('/api/admin/make-admin/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def admin_make(user_id):
    make_admin(user_id)
    return jsonify({'success': True})

@app.route('/api/admin/logs', methods=['GET'])
@login_required
@admin_required
def admin_logs():
    logs = get_all_logs()
    return jsonify([dict(l) for l in logs])

@app.route('/logout')
@login_required
def logout():
    session.clear()
    logout_user()
    return redirect(url_for('login_page'))

if __name__ == '__main__':
    print("\n" + "="*50)
    print("🌟 MFA SYSTEM READY")
    print("="*50)
    print("📍 http://localhost:5000")
    print("👤 Admin: admin / Admin123!")
    print("📧 OTP will appear in TERMINAL")
    print("="*50 + "\n")
    app.run(debug=True, host='127.0.0.1', port=5000)