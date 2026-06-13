import pyotp
import qrcode
import io
import base64
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.hmac import HMAC
import secrets
import os
import sys

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import Config

class OTPManager:
    def __init__(self):
        self.totp_interval = Config.TOTP_INTERVAL
        self.totp_digits = Config.TOTP_DIGITS
        self.hotp_digits = Config.HOTP_DIGITS
    
    def generate_totp_secret(self):
        """Generate TOTP secret key"""
        return pyotp.random_base32()
    
    def get_totp_uri(self, secret, username, issuer="MFA Server"):
        """Generate TOTP provisioning URI"""
        totp = pyotp.TOTP(secret, interval=self.totp_interval, digits=self.totp_digits)
        return totp.provisioning_uri(username, issuer_name=issuer)
    
    def generate_qr_code(self, uri):
        """Generate QR code as base64 image"""
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(uri)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        
        # Convert to base64
        buffered = io.BytesIO()
        img.save(buffered, format="PNG")
        img_str = base64.b64encode(buffered.getvalue()).decode()
        
        return f"data:image/png;base64,{img_str}"
    
    def verify_totp(self, secret, token):
        """Verify TOTP token"""
        if not secret or not token:
            return False
        totp = pyotp.TOTP(secret, interval=self.totp_interval, digits=self.totp_digits)
        return totp.verify(token, valid_window=1)
    
    def generate_hotp_secret(self):
        """Generate HOTP secret key"""
        return pyotp.random_base32()
    
    def generate_hotp(self, secret, counter):
        """Generate HOTP token"""
        hotp = pyotp.HOTP(secret, digits=self.hotp_digits)
        return hotp.at(counter)
    
    def verify_hotp(self, secret, token, counter):
        """Verify HOTP token and return new counter if valid"""
        hotp = pyotp.HOTP(secret, digits=self.hotp_digits)
        if hotp.verify(token, counter):
            return counter + 1
        return None
    
    def generate_backup_codes(self, count=10):
        """Generate backup codes"""
        codes = []
        for i in range(count):
            # Generate 8-character alphanumeric code
            code = secrets.token_hex(4).upper()
            codes.append(code)
        return codes
    
    def generate_push_id(self):
        """Generate unique push notification ID"""
        return secrets.token_urlsafe(32)

otp_manager = OTPManager()