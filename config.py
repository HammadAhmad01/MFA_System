import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'your-secret-key-here-change-in-production'
    
    # Database
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    DATABASE_PATH = os.path.join(BASE_DIR, 'mfa.db')
    
    # Session
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)
    SESSION_COOKIE_SECURE = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    
    # Rate Limiting
    MAX_LOGIN_ATTEMPTS = 5
    LOCKOUT_TIME_MINUTES = 15
    MAX_OTP_ATTEMPTS = 3
    OTP_WINDOW = 30
    
    # TOTP Settings
    TOTP_INTERVAL = 30
    TOTP_DIGITS = 6
    
    # HOTP Settings
    HOTP_COUNTER_START = 0
    HOTP_DIGITS = 6
    
    # Email OTP Settings
    EMAIL_OTP_EXPIRY = 300
    EMAIL_OTP_LENGTH = 6
    
    # ✅ YAHAN APNA GMAIL AUR APP PASSWORD DALO
    MAIL_SERVER = 'smtp.gmail.com'
    MAIL_PORT = 587
    MAIL_USE_TLS = True
    MAIL_USERNAME = 'f2020332003@umt.edu.pk'  # ← Apna Gmail
    MAIL_PASSWORD = 'vgxi finx uhzy mrsy'       # ← App Password (spaces hatao ya rahne do)
    
    # Security
    BCRYPT_ROUNDS = 12
    BACKUP_CODES_COUNT = 10

config = {
    'development': Config,
    'production': Config,
    'default': Config
}