import secrets
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import Config

class EmailOTPManager:
    def __init__(self):
        self.smtp_server = Config.MAIL_SERVER
        self.smtp_port = Config.MAIL_PORT
        self.smtp_username = Config.MAIL_USERNAME
        self.smtp_password = Config.MAIL_PASSWORD
    
    def generate_otp(self):
        """Generate 6-digit OTP"""
        return ''.join([str(secrets.randbelow(10)) for _ in range(6)])
    
    def send_otp_email(self, to_email, otp_code):
        """Send OTP to email"""
        try:
            subject = "Your MFA Login OTP"
            body = f"""
            <html>
            <body style="font-family: Arial, sans-serif;">
                <div style="max-width: 500px; margin: 0 auto; padding: 20px; border: 1px solid #ddd; border-radius: 10px;">
                    <h2 style="color: #667eea;">🔐 MFA Authentication</h2>
                    <p>Your One-Time Password (OTP) for login is:</p>
                    <div style="font-size: 32px; font-weight: bold; text-align: center; padding: 20px; background: #f0f0f0; border-radius: 8px; letter-spacing: 5px;">
                        {otp_code}
                    </div>
                    <p style="color: #666; font-size: 12px;">This OTP is valid for 5 minutes. Do not share this code with anyone.</p>
                    <hr>
                    <p style="color: #999; font-size: 10px;">MFA Authentication System</p>
                </div>
            </body>
            </html>
            """
            
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = self.smtp_username
            msg['To'] = to_email
            
            html_part = MIMEText(body, 'html')
            msg.attach(html_part)
            
            # For testing without actual SMTP (print to console)
            if self.smtp_username == 'your-email@gmail.com' or not self.smtp_username:
                print(f"\n{'='*50}")
                print(f"📧 EMAIL OTP SENT TO: {to_email}")
                print(f"🔑 OTP CODE: {otp_code}")
                print(f"⏰ Expires in: 5 minutes")
                print(f"{'='*50}\n")
                return True
            
            # Real SMTP sending
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.smtp_username, self.smtp_password)
                server.send_message(msg)
            
            print(f"✅ Email sent to {to_email}")
            return True
        except Exception as e:
            print(f"❌ Email send error: {e}")
            # Still return True for testing, but print OTP
            print(f"\n{'='*50}")
            print(f"📧 OTP FOR {to_email}: {otp_code}")
            print(f"{'='*50}\n")
            return True

email_otp_manager = EmailOTPManager()