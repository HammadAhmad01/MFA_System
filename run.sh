#!/bin/bash

echo "========================================"
echo "   MFA SYSTEM WITH 5 FIREWALLS"
echo "========================================"
echo ""

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 not found! Please install Python"
    exit 1
fi
echo "✅ Python3 installed"

# Check/Install Flask
if ! python3 -c "import flask" &> /dev/null; then
    echo "❌ Installing Flask..."
    pip3 install flask
else
    echo "✅ Flask already installed"
fi

# Get IP
IP=$(ifconfig | grep "inet " | grep -v 127.0.0.1 | head -1 | awk '{print $2}')

echo ""
echo "========================================"
echo "   Access at: http://localhost:5000"
echo "   Network: http://$IP:5000"
echo "========================================"
echo ""

python3 app.py