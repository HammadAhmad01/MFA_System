import secrets
import hashlib
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import io
import base64
import random
import string
from datetime import datetime, timedelta
import os

class CaptchaManager:
    def __init__(self):
        self.captcha_store = {}
        self.captcha_expiry = 300  # 5 minutes
    
    def generate_captcha(self):
        """Generate CAPTCHA text and image - only uppercase letters and digits"""
        # Generate random text (6 characters - only uppercase letters and digits)
        characters = string.ascii_uppercase + string.digits
        # Remove confusing characters like 0, O, 1, I
        characters = characters.replace('0', '').replace('O', '').replace('1', '').replace('I', '')
        captcha_text = ''.join(random.choices(characters, k=6))
        
        # Create image with better visibility
        width, height = 350, 120
        image = Image.new('RGB', (width, height), color=(255, 255, 255))
        draw = ImageDraw.Draw(image)
        
        # Draw light background pattern
        for _ in range(500):
            x = random.randint(0, width)
            y = random.randint(0, height)
            draw.point((x, y), fill=(200, 200, 200))
        
        # Draw subtle lines
        for _ in range(3):
            x1 = random.randint(0, width)
            y1 = random.randint(0, height)
            x2 = random.randint(0, width)
            y2 = random.randint(0, height)
            draw.line((x1, y1, x2, y2), fill=(180, 180, 180), width=1)
        
        # Try to use a clear font
        font = None
        font_paths = [
            "C:/Windows/Fonts/Arial.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/calibri.ttf",
            "C:/Windows/Fonts/verdana.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/System/Library/Fonts/Helvetica.ttc"
        ]
        
        for font_path in font_paths:
            if os.path.exists(font_path):
                try:
                    font = ImageFont.truetype(font_path, 55)
                    break
                except:
                    continue
        
        if font is None:
            font = ImageFont.load_default()
        
        # Draw text clearly
        total_width = 0
        char_widths = []
        for char in captcha_text:
            bbox = draw.textbbox((0, 0), char, font=font)
            char_width = bbox[2] - bbox[0]
            char_widths.append(char_width)
            total_width += char_width
        
        # Center the text
        start_x = (width - total_width) // 2
        
        for i, char in enumerate(captcha_text):
            # Calculate position
            x = start_x + sum(char_widths[:i])
            y = (height - 60) // 2 + random.randint(-5, 5)
            
            # Random dark color for better visibility
            color = (random.randint(30, 80), random.randint(30, 80), random.randint(30, 80))
            draw.text((x, y), char, fill=color, font=font)
        
        # Add slight blur for better readability
        image = image.filter(ImageFilter.SMOOTH)
        
        # Generate hash ID
        captcha_id = secrets.token_hex(16)
        hashed_text = hashlib.sha256(captcha_text.encode()).hexdigest()
        
        # Store with expiry
        self.captcha_store[captcha_id] = {
            'hash': hashed_text,
            'expires': datetime.now() + timedelta(seconds=self.captcha_expiry)
        }
        
        # Convert to base64
        buffered = io.BytesIO()
        image.save(buffered, format="PNG")
        img_str = base64.b64encode(buffered.getvalue()).decode()
        
        return {
            'captcha_id': captcha_id,
            'image': f"data:image/png;base64,{img_str}"
        }
    
    def verify_captcha(self, captcha_id, user_input):
        """Verify CAPTCHA input"""
        if not captcha_id or not user_input:
            return False
            
        if captcha_id not in self.captcha_store:
            return False
        
        captcha_data = self.captcha_store[captcha_id]
        
        # Check expiry
        if datetime.now() > captcha_data['expires']:
            del self.captcha_store[captcha_id]
            return False
        
        # Convert to uppercase for comparison
        user_input = user_input.upper().strip()
        
        # Verify
        hashed_input = hashlib.sha256(user_input.encode()).hexdigest()
        is_valid = hashed_input == captcha_data['hash']
        
        # Remove after use
        del self.captcha_store[captcha_id]
        
        return is_valid
    
    def clear_expired(self):
        """Clear expired CAPTCHAs"""
        now = datetime.now()
        expired = [cid for cid, data in self.captcha_store.items() 
                  if data['expires'] < now]
        for cid in expired:
            del self.captcha_store[cid]

captcha_manager = CaptchaManager()