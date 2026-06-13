# init_db.py
import sys
import os

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from modules.database import db

if __name__ == '__main__':
    print("Initializing database...")
    db.init_db()
    print("Database initialization complete!")