"""
Database Setup Script
Create database manually if automatic creation fails
"""

import sys
import os

# Add the current directory to Python path for imports
sys.path.append(os.path.dirname(__file__))

from src.config.settings import Config
from src.database.handler import EurostatDatabase


def create_database_manually():
    """Manually create the database."""
    print("Manual Database Creation")
    print("=" * 40)
    
    try:
        # Get database config
        db_config = Config.get_database_config()
        
        print(f"Target database: {db_config['database']}")
        print(f"Connecting to: {db_config['host']}:{db_config['port']}")
        
        # Initialize database handler (this will create the database if needed)
        database = EurostatDatabase(db_config)
        
        # Create the schema
        database.create_schema()
        
        print(f"\n✅ Database '{db_config['database']}' is ready!")
        print("You can now run the energy pipeline.")
        
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        print("\nManual steps:")
        print("1. Connect to PostgreSQL as superuser")
        print(f"2. Run: CREATE DATABASE \"{Config.get_database_config()['database']}\";")
        print(f"3. Grant permissions: GRANT ALL PRIVILEGES ON DATABASE \"{Config.get_database_config()['database']}\" TO {Config.get_database_config()['user']};")
        return False


if __name__ == "__main__":
    create_database_manually()
