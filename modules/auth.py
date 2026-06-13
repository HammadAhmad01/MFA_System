from werkzeug.security import generate_password_hash, check_password_hash
import os
import sys
import json
import secrets

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from modules.database import db
from modules.otp import otp_manager
from modules.ip_logger import ip_logger
from modules.rate_limit import login_rate_limit, otp_rate_limit
from modules.account_lock import account_lock
from modules.captcha import captcha_manager
from config import Config

class AuthenticationManager:
    def __init__(self):
        self.session_tokens = {}
    
    def register_user(self, username, email, password):
        """Register new user"""
        # Validate input
        if not username or not email or not password:
            return False, "All fields are required"
        
        if len(password) < 8:
            return False, "Password must be at least 8 characters"
        
        # Hash password
        password_hash = generate_password_hash(password)
        
        # Create user
        user_id = db.create_user(username, email, password_hash)
        
        if user_id:
            return True, user_id
        else:
            return False, "Username or email already exists"
    
    def authenticate_user(self, username, password, ip_address, user_agent, 
                          require_captcha=False, captcha_id=None, captcha_input=None):
        """Authenticate user with password"""
        
        # Check rate limit
        if login_rate_limit(ip_address):
            return False, "Too many login attempts. Please try again later."
        
        # Check account lock
        is_locked, unlock_time = account_lock.is_account_locked(username)
        if is_locked:
            remaining = account_lock.get_lock_remaining(username)
            return False, f"Account is locked. Please try again in {int(remaining/60)} minutes."
        
        # Verify CAPTCHA if required
        if require_captcha:
            if not captcha_manager.verify_captcha(captcha_id, captcha_input):
                return False, "Invalid CAPTCHA"
        
        # Get user
        user = db.get_user(username=username)
        if not user or not check_password_hash(user['password_hash'], password):
            account_lock.record_failed_attempt(username)
            db.log_failed_attempt(username, ip_address, 'invalid_password')
            return False, "Invalid username or password"
        
        if not user['is_active']:
            return False, "Account is disabled"
        
        # Check suspicious location
        is_suspicious, reason = ip_logger.is_suspicious_location(ip_address, user['id'])
        if is_suspicious:
            db.log_auth_attempt(
                user['id'], username, ip_address, 
                json.dumps(ip_logger.get_location_from_ip(ip_address)),
                user_agent, 'password', False, reason
            )
            return False, f"Suspicious login detected: {reason}"
        
        # Reset failed attempts on successful login
        account_lock.reset_failed_attempts(username)
        
        # Log successful login
        db.log_auth_attempt(
            user['id'], username, ip_address,
            json.dumps(ip_logger.get_location_from_ip(ip_address)),
            user_agent, 'password', True, None
        )
        
        return True, user
    
    def verify_totp(self, user_id, token):
        """Verify TOTP token"""
        user = db.get_user(user_id=user_id)
        if not user or not user['totp_secret']:
            return False
        
        return otp_manager.verify_totp(user['totp_secret'], token)
    
    def verify_hotp(self, user_id, token):
        """Verify HOTP token"""
        user = db.get_user(user_id=user_id)
        if not user or not user['hotp_secret']:
            return False
        
        new_counter = otp_manager.verify_hotp(user['hotp_secret'], token, user['hotp_counter'])
        if new_counter:
            # Update counter
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('UPDATE users SET hotp_counter = ? WHERE id = ?', 
                             (new_counter, user_id))
            return True
        return False
    
    def setup_totp(self, user_id, username):
        """Setup TOTP for user"""
        secret = otp_manager.generate_totp_secret()
        db.update_user_mfa(user_id, totp_secret=secret)
        
        uri = otp_manager.get_totp_uri(secret, username)
        qr_code = otp_manager.generate_qr_code(uri)
        
        return {
            'secret': secret,
            'qr_code': qr_code,
            'uri': uri
        }
    
    def setup_hotp(self, user_id):
        """Setup HOTP for user"""
        secret = otp_manager.generate_hotp_secret()
        db.update_user_mfa(user_id, hotp_secret=secret)
        
        # Generate first token
        first_token = otp_manager.generate_hotp(secret, 0)
        
        return {
            'secret': secret,
            'first_token': first_token
        }
    
    def generate_backup_codes(self, user_id):
        """Generate backup codes for user"""
        codes = otp_manager.generate_backup_codes()
        db.save_backup_codes(user_id, codes)
        return codes

auth_manager = AuthenticationManager()