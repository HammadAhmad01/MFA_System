import sqlite3
import json
from contextlib import contextmanager
from datetime import datetime
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import Config

class Database:
    def __init__(self):
        self.db_path = Config.DATABASE_PATH
        self.init_db()
    
    @contextmanager
    def get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def init_db(self):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Users table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    totp_secret TEXT,
                    hotp_secret TEXT,
                    hotp_counter INTEGER DEFAULT 0,
                    backup_codes TEXT,
                    is_admin BOOLEAN DEFAULT 0,
                    is_active BOOLEAN DEFAULT 1,
                    email_verified BOOLEAN DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Email OTPs table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS email_otps (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT NOT NULL,
                    otp_code TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    expires_at TIMESTAMP NOT NULL,
                    used BOOLEAN DEFAULT 0
                )
            ''')
            
            # Authentication logs table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS auth_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    username TEXT,
                    ip_address TEXT,
                    user_agent TEXT,
                    auth_type TEXT,
                    success BOOLEAN,
                    failure_reason TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Create admin user
            cursor.execute("SELECT * FROM users WHERE username = 'admin'")
            if not cursor.fetchone():
                from werkzeug.security import generate_password_hash
                admin_hash = generate_password_hash('Admin123!')
                cursor.execute('''
                    INSERT INTO users (username, email, password_hash, is_admin, email_verified)
                    VALUES (?, ?, ?, ?, ?)
                ''', ('admin', 'admin@mfa.local', admin_hash, 1, 1))
            
            print("Database initialized successfully")
    
    def get_user(self, username=None, user_id=None, email=None):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if username:
                cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
            elif user_id:
                cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
            elif email:
                cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
            else:
                return None
            return cursor.fetchone()
    
    def create_user(self, username, email, password_hash):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT INTO users (username, email, password_hash)
                    VALUES (?, ?, ?)
                ''', (username, email, password_hash))
                return cursor.lastrowid
            except sqlite3.IntegrityError:
                return None
    
    def update_user_mfa(self, user_id, totp_secret=None, hotp_secret=None):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if totp_secret:
                cursor.execute('UPDATE users SET totp_secret = ? WHERE id = ?', (totp_secret, user_id))
            if hotp_secret:
                cursor.execute('UPDATE users SET hotp_secret = ? WHERE id = ?', (hotp_secret, user_id))
    
    def save_email_otp(self, email, otp_code, expires_minutes=5):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO email_otps (email, otp_code, expires_at)
                VALUES (?, ?, datetime('now', ?))
            ''', (email, otp_code, f'+{expires_minutes} minutes'))
            return cursor.lastrowid
    
    def verify_email_otp(self, email, otp_code):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM email_otps 
                WHERE email = ? AND otp_code = ? AND used = 0 
                AND expires_at > datetime('now')
                ORDER BY created_at DESC LIMIT 1
            ''', (email, otp_code))
            otp = cursor.fetchone()
            if otp:
                cursor.execute('UPDATE email_otps SET used = 1 WHERE id = ?', (otp['id'],))
                return True
            return False
    
    def save_backup_codes(self, user_id, codes):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('UPDATE users SET backup_codes = ? WHERE id = ?', (json.dumps(codes), user_id))
    
    def verify_backup_code(self, user_id, code):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            user = cursor.execute('SELECT backup_codes FROM users WHERE id = ?', (user_id,)).fetchone()
            if user and user['backup_codes']:
                codes = json.loads(user['backup_codes'])
                if code in codes:
                    codes.remove(code)
                    self.save_backup_codes(user_id, codes)
                    return True
            return False
    
    def log_auth_attempt(self, user_id, username, ip_address, user_agent, auth_type, success, failure_reason=None):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO auth_logs (user_id, username, ip_address, user_agent, auth_type, success, failure_reason)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, username, ip_address, user_agent, auth_type, success, failure_reason))

db = Database()