@echo off
echo Installing dependencies...
pip install Flask Flask-Login Flask-WTF pyotp qrcode Pillow cryptography python-dotenv requests email-validator bleach webauthn Werkzeug

echo.
echo Initializing database...
python init_db.py

echo.
echo Starting MFA Server...
echo.
echo Access the application at: http://localhost:5000
echo.
python app.py

pause