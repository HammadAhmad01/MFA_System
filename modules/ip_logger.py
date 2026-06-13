import geoip2.database
import socket
import requests
from datetime import datetime
from config import Config
import json

class IPLogger:
    def __init__(self):
        self.geoip_reader = None
        try:
            # Download GeoLite2 database or use local
            self.geoip_reader = geoip2.database.Reader('./GeoLite2-City.mmdb')
        except:
            print("GeoIP database not found. Using IP API fallback.")
            self.geoip_reader = None
    
    def get_location_from_ip(self, ip_address):
        """Get location information from IP address"""
        if ip_address in ['127.0.0.1', 'localhost']:
            return {
                'country': 'Local',
                'city': 'Localhost',
                'latitude': 0,
                'longitude': 0
            }
        
        # Try GeoIP database first
        if self.geoip_reader:
            try:
                response = self.geoip_reader.city(ip_address)
                return {
                    'country': response.country.iso_code,
                    'country_name': response.country.name,
                    'city': response.city.name,
                    'latitude': response.location.latitude,
                    'longitude': response.location.longitude,
                    'timezone': response.location.time_zone
                }
            except:
                pass
        
        # Fallback to IP API
        try:
            response = requests.get(f'http://ip-api.com/json/{ip_address}', timeout=5)
            data = response.json()
            if data.get('status') == 'success':
                return {
                    'country': data.get('countryCode'),
                    'country_name': data.get('country'),
                    'city': data.get('city'),
                    'latitude': data.get('lat'),
                    'longitude': data.get('lon'),
                    'timezone': data.get('timezone')
                }
        except:
            pass
        
        return {
            'country': 'Unknown',
            'city': 'Unknown',
            'latitude': 0,
            'longitude': 0
        }
    
    def is_suspicious_location(self, ip_address, user_id=None):
        """Check if login from suspicious location"""
        location = self.get_location_from_ip(ip_address)
        
        # Check blocked countries
        if location.get('country') in Config.BLOCKED_COUNTRIES:
            return True, "Login from blocked country"
        
        # Check for impossible travel (would need previous login location)
        if user_id:
            from modules.database import db
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT ip_address, location, timestamp 
                    FROM auth_logs 
                    WHERE user_id = ? AND success = 1 
                    ORDER BY timestamp DESC LIMIT 1
                ''', (user_id,))
                last_login = cursor.fetchone()
                
                if last_login and last_login['location']:
                    try:
                        last_location = json.loads(last_login['location'])
                        # Calculate distance (simplified - would need proper geocalc)
                        # For now, just alert if different country
                        if last_location.get('country') != location.get('country'):
                            return True, f"Location changed: {last_location.get('country')} → {location.get('country')}"
                    except:
                        pass
        
        return False, None
    
    def get_client_ip(self, request):
        """Get client IP address from request"""
        # Check for proxy headers
        if request.headers.get('X-Forwarded-For'):
            ip = request.headers.get('X-Forwarded-For').split(',')[0]
        elif request.headers.get('X-Real-IP'):
            ip = request.headers.get('X-Real-IP')
        else:
            ip = request.remote_addr
        
        return ip

ip_logger = IPLogger()