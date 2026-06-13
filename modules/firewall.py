from modules.database import db
from datetime import datetime, timedelta
import ipaddress

class FirewallManager:
    def __init__(self):
        self.blocked_ips = {}  # ip -> block_until
        self.load_ip_rules()
    
    def load_ip_rules(self):
        """Load IP rules from database"""
        with db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT ip_address, rule_type FROM ip_rules WHERE rule_type = 'block'")
            rules = cursor.fetchall()
            for rule in rules:
                self.blocked_ips[rule['ip_address']] = datetime.max
    
    def block_ip(self, ip_address, reason="Manual block", minutes=60):
        """Block IP address"""
        block_until = datetime.now() + timedelta(minutes=minutes)
        self.blocked_ips[ip_address] = block_until
        
        # Save to database
        with db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO ip_rules (ip_address, rule_type, reason)
                VALUES (?, 'block', ?)
            ''', (ip_address, reason))
        
        return block_until
    
    def unblock_ip(self, ip_address):
        """Unblock IP address"""
        if ip_address in self.blocked_ips:
            del self.blocked_ips[ip_address]
        
        with db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM ip_rules WHERE ip_address = ?", (ip_address,))
    
    def is_blocked(self, ip_address):
        """Check if IP is blocked"""
        # Check exact match
        if ip_address in self.blocked_ips:
            if datetime.now() < self.blocked_ips[ip_address]:
                return True, "IP is blocked"
            else:
                # Block expired
                del self.blocked_ips[ip_address]
        
        # Check CIDR ranges
        try:
            ip_obj = ipaddress.ip_address(ip_address)
            for blocked_ip, until in self.blocked_ips.items():
                if '/' in blocked_ip:
                    try:
                        network = ipaddress.ip_network(blocked_ip, strict=False)
                        if ip_obj in network and datetime.now() < until:
                            return True, f"IP in blocked range {blocked_ip}"
                    except:
                        pass
        except:
            pass
        
        return False, None
    
    def whitelist_ip(self, ip_address, reason="Manual whitelist"):
        """Whitelist IP address"""
        with db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO ip_rules (ip_address, rule_type, reason)
                VALUES (?, 'allow', ?)
            ''', (ip_address, reason))
    
    def auto_block_suspicious(self, ip_address, reason="Suspicious activity detected"):
        """Auto block IP for suspicious activity"""
        # Check recent failed attempts
        with db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT COUNT(*) as count FROM failed_attempts
                WHERE ip_address = ? AND timestamp > datetime('now', '-10 minutes')
            ''', (ip_address,))
            result = cursor.fetchone()
            
            if result and result['count'] > 10:
                self.block_ip(ip_address, reason, minutes=30)
                return True
        return False

firewall = FirewallManager()