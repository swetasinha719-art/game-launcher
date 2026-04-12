#!/usr/bin/env python3
"""
Test script to verify SQLite schema migration works correctly.
This script simulates an old database and verifies the migration.
"""

import sqlite3
import os
import shutil
from datetime import datetime

# Setup test database
TEST_DB = "test_launcher.db"

def create_old_schema():
    """Create an old schema without the new columns"""
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)
    
    conn = sqlite3.connect(TEST_DB)
    c = conn.cursor()
    
    # Old users table WITHOUT email, is_active, refresh_token, created_at, updated_at
    c.execute("""
    CREATE TABLE users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT DEFAULT 'free',
        favorites TEXT DEFAULT '[]',
        recent TEXT DEFAULT '[]',
        settings TEXT DEFAULT '{}',
        theme TEXT DEFAULT 'dark',
        launch_count INTEGER DEFAULT 0,
        last_login TEXT,
        refresh_token_expiry TEXT,
        email_verified INTEGER DEFAULT 0
    )
    """)
    
    # Insert test users
    c.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
              ("testuser1", "hashed_password", "free"))
    c.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
              ("testuser2", "hashed_password", "paid"))
    
    conn.commit()
    conn.close()
    print("✓ Old schema database created")

def check_columns_before():
    """Check which columns exist before migration"""
    conn = sqlite3.connect(TEST_DB)
    c = conn.cursor()
    c.execute("PRAGMA table_info(users)")
    columns = {row[1] for row in c.fetchall()}
    conn.close()
    return columns

def run_migration():
    """Run the migration on the test database"""
    conn = sqlite3.connect(TEST_DB)
    c = conn.cursor()
    
    # Get current table structure
    c.execute("PRAGMA table_info(users)")
    existing_columns = {row[1] for row in c.fetchall()}
    
    print("\n✓ Columns before migration:", existing_columns)
    
    migrations_applied = []
    
    # Define required columns with their SQL definitions
    required_columns = {
        'email': 'TEXT',
        'is_active': 'INTEGER DEFAULT 1',
        'refresh_token': 'TEXT',
        'created_at': 'TEXT',
        'updated_at': 'TEXT'
    }
    
    # Check and add missing columns
    for column_name, column_def in required_columns.items():
        if column_name not in existing_columns:
            try:
                alter_query = f"ALTER TABLE users ADD COLUMN {column_name} {column_def}"
                c.execute(alter_query)
                migrations_applied.append(column_name)
                print(f"✓ Migrated: Added column 'users.{column_name}' ({column_def})")
            except sqlite3.OperationalError as e:
                print(f"✗ Migration failed for column '{column_name}': {e}")
    
    conn.commit()
    conn.close()
    
    if migrations_applied:
        print(f"\n✓ Schema migration completed. Columns added: {', '.join(migrations_applied)}")
    else:
        print("\n✓ Users table schema is up-to-date. No migrations needed.")
    
    return migrations_applied

def check_data_preserved():
    """Verify that data was preserved after migration"""
    conn = sqlite3.connect(TEST_DB)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    c.execute("SELECT * FROM users")
    users = c.fetchall()
    conn.close()
    
    print("\n✓ Users after migration:")
    for user in users:
        print(f"  - {user['username']} (role: {user['role']}, is_active: {user['is_active']})")
    
    return len(users)

def check_columns_after():
    """Check which columns exist after migration"""
    conn = sqlite3.connect(TEST_DB)
    c = conn.cursor()
    c.execute("PRAGMA table_info(users)")
    columns = {row[1] for row in c.fetchall()}
    conn.close()
    return columns

def main():
    print("=" * 60)
    print("SQLite Schema Migration Test")
    print("=" * 60)
    
    try:
        # Step 1: Create old schema
        print("\n[Step 1] Creating old database schema...")
        create_old_schema()
        
        # Step 2: Check columns before
        before = check_columns_before()
        print(f"  Columns in 'users' table: {len(before)}")
        
        # Step 3: Run migration
        print("\n[Step 2] Running migration...")
        migrations = run_migration()
        
        # Step 4: Verify data preserved
        print("\n[Step 3] Verifying data preservation...")
        user_count = check_data_preserved()
        print(f"  ✓ {user_count} users preserved")
        
        # Step 5: Check columns after
        print("\n[Step 4] Checking final schema...")
        after = check_columns_after()
        print(f"  ✓ Columns in 'users' table: {len(after)}")
        
        # Step 6: Summary
        print("\n" + "=" * 60)
        print("Migration Test Results:")
        print("=" * 60)
        print(f"Before: {len(before)} columns")
        print(f"After:  {len(after)} columns")
        print(f"Added:  {len(migrations)} columns")
        print(f"Data Preserved: {user_count} users")
        
        # Verify all required columns are present
        required = {'email', 'is_active', 'refresh_token', 'created_at', 'updated_at'}
        missing = required - after
        if missing:
            print(f"\n✗ ERROR: Missing columns after migration: {missing}")
            return False
        else:
            print("\n✓ SUCCESS: All required columns present!")
            print("✓ Schema migration is working correctly!")
            return True
        
    except Exception as e:
        print(f"\n✗ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    finally:
        # Cleanup
        if os.path.exists(TEST_DB):
            os.remove(TEST_DB)
            print(f"\n✓ Cleanup: Removed test database")

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
