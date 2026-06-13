from datetime import datetime, timedelta
from collections import defaultdict
from modules.database import db

class AccountLockManager:
    def __init__(self):
        self.locked_accounts = {}  # username -> unlock_time
        self.failed_attempts = defaultdict(int)
    
    def record_failed_attempt(self, username):
        """Record a failed login attempt"""
        self.failed_attempts[username] += 1
        
        # Check if should lock account
        if self.failed_attempts[username] >= 5:
            self.lock_account(username, minutes=15)
            return True
        return False
    
    def lock_account(self, username, minutes=15):
        """Lock account for specified minutes"""
        unlock_time = datetime.now() + timedelta(minutes=minutes)
        self.locked_accounts[username] = unlock_time
        
        # Also log to database
        db.log_failed_attempt(username, 'system', 'account_locked')
        return unlock_time
    
    def is_account_locked(self, username):
        """Check if account is locked"""
        if username in self.locked_accounts:
            if datetime.now() < self.locked_accounts[username]:
                return True, self.locked_accounts[username]
            else:
                # Lock expired
                del self.locked_accounts[username]
                self.failed_attempts[username] = 0
        return False, None
    
    def unlock_account(self, username):
        """Manually unlock account"""
        if username in self.locked_accounts:
            del self.locked_accounts[username]
        self.failed_attempts[username] = 0
        return True
    
    def reset_failed_attempts(self, username):
        """Reset failed attempts counter"""
        self.failed_attempts[username] = 0
    
    def get_lock_remaining(self, username):
        """Get remaining lock time in seconds"""
        if username in self.locked_accounts:
            remaining = (self.locked_accounts[username] - datetime.now()).total_seconds()
            return max(0, remaining)
        return 0

account_lock = AccountLockManager()