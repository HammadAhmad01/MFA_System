from datetime import datetime, timedelta
from collections import defaultdict
import time
import threading

class RateLimiter:
    def __init__(self):
        self.attempts = defaultdict(list)
        self.lock = threading.Lock()
    
    def is_rate_limited(self, key, max_attempts, window_seconds):
        """Check if key is rate limited"""
        with self.lock:
            now = time.time()
            # Clean old attempts
            self.attempts[key] = [t for t in self.attempts[key] 
                                  if t > now - window_seconds]
            
            if len(self.attempts[key]) >= max_attempts:
                return True
            
            self.attempts[key].append(now)
            return False
    
    def get_remaining_attempts(self, key, max_attempts, window_seconds):
        """Get remaining attempts before rate limit"""
        with self.lock:
            now = time.time()
            self.attempts[key] = [t for t in self.attempts[key] 
                                  if t > now - window_seconds]
            return max_attempts - len(self.attempts[key])
    
    def get_reset_time(self, key, window_seconds):
        """Get time when rate limit resets"""
        with self.lock:
            if self.attempts[key]:
                oldest = min(self.attempts[key])
                return oldest + window_seconds
            return time.time()
    
    def clear_key(self, key):
        """Clear rate limit for a key"""
        with self.lock:
            if key in self.attempts:
                del self.attempts[key]

# Specific rate limiters for different operations
login_limiter = RateLimiter()
otp_limiter = RateLimiter()
api_limiter = RateLimiter()

def login_rate_limit(identifier):
    """Check login rate limit"""
    return login_limiter.is_rate_limited(identifier, max_attempts=5, window_seconds=300)

def otp_rate_limit(identifier):
    """Check OTP rate limit"""
    return otp_limiter.is_rate_limited(identifier, max_attempts=3, window_seconds=60)

def api_rate_limit(identifier):
    """Check API rate limit"""
    return api_limiter.is_rate_limited(identifier, max_attempts=100, window_seconds=60)