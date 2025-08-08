#!/usr/bin/env python3
"""
Manual database creation script
Run this if the automatic database creation fails
"""

import psycopg2
import os
import sys
sys.path.append('.')

from src.config.settings import Config

def create_database_manually():
    """Manually create the database."""
    print("Manual Database Creation")
    print("=" * 40)
    
    # Get database config
    db_config = Config.get_database_config()
    target_db = db_config['database']
    
    # Connect to postgres default database
    temp_config = db_config.copy()
    temp_config['database'] = 'postgres'
    
    print(f"Target database: {target_db}")
    print(f"Connecting to: {temp_config['host']}:{temp_config['port']}")
    
    try:
        # Direct connection for CREATE DATABASE
        conn = psycopg2.connect(**temp_config)
        conn.autocommit = True
        
        cursor = conn.cursor()
        
        # Check if exists
        cursor.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s",
            (target_db,)
        )
        
        if cursor.fetchone():
            print(f"✓ Database '{target_db}' already exists")
        else:
            # Create database
            cursor.execute(f'CREATE DATABASE "{target_db}"')
            print(f"✓ Created database '{target_db}' successfully")
        
        cursor.close()
        conn.close()
        
        # Test connection to new database
        print(f"\nTesting connection to '{target_db}'...")
        test_conn = psycopg2.connect(**db_config)
        test_cursor = test_conn.cursor()
        test_cursor.execute("SELECT version();")
        version = test_cursor.fetchone()[0]
        print(f"✓ Connection successful: {version}")
        test_cursor.close()
        test_conn.close()
        
        print(f"\n✅ Database '{target_db}' is ready!")
        print("You can now run the energy pipeline.")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        print("\nManual steps:")
        print("1. Connect to PostgreSQL as superuser")
        print(f"2. Run: CREATE DATABASE \"{target_db}\";")
        print(f"3. Grant permissions: GRANT ALL PRIVILEGES ON DATABASE \"{target_db}\" TO {db_config['user']};")
        return False
    
    return True

if __name__ == "__main__":
    create_database_manually()
