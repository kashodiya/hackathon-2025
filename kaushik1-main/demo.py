


#!/usr/bin/env python3
"""
Demonstration script for the SQLite to DynamoDB migration tool.

This script provides a complete demonstration of the migration tool's
capabilities using the Chinook sample database.
"""

import os
import sys
import time
import subprocess
from pathlib import Path

def run_command(cmd, description=""):
    """Run a command and display output."""
    print(f"\n{'='*60}")
    print(f"DEMO: {description}")
    print(f"Command: {cmd}")
    print(f"{'='*60}")
    
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        
        if result.stdout:
            print("STDOUT:")
            print(result.stdout)
        
        if result.stderr:
            print("STDERR:")
            print(result.stderr)
        
        if result.returncode != 0:
            print(f"Command failed with return code: {result.returncode}")
            return False
        
        return True
        
    except Exception as e:
        print(f"Error running command: {e}")
        return False

def check_prerequisites():
    """Check if prerequisites are met."""
    print("Checking prerequisites...")
    
    # Check Python version
    if sys.version_info < (3, 7):
        print("ERROR: Python 3.7 or higher is required")
        return False
    
    # Check if SQLite database exists
    db_path = Path("data/Chinook_Sqlite.sqlite")
    if not db_path.exists():
        print(f"ERROR: Database file not found: {db_path}")
        print("Please ensure the Chinook database is downloaded to data/Chinook_Sqlite.sqlite")
        return False
    
    # Check AWS credentials (basic check)
    aws_access_key = os.environ.get('AWS_ACCESS_KEY_ID')
    aws_secret_key = os.environ.get('AWS_SECRET_ACCESS_KEY')
    
    if not aws_access_key or not aws_secret_key:
        print("WARNING: AWS credentials not found in environment variables")
        print("Make sure AWS credentials are configured via:")
        print("  - Environment variables (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY)")
        print("  - AWS CLI (aws configure)")
        print("  - IAM roles (for EC2 instances)")
        print("  - AWS credentials file (~/.aws/credentials)")
        
        response = input("Continue anyway? (y/N): ")
        if response.lower() != 'y':
            return False
    
    print("Prerequisites check completed.")
    return True

def main():
    """Run the complete demonstration."""
    print("SQLite to DynamoDB Migration Tool - DEMONSTRATION")
    print("=" * 60)
    
    # Check prerequisites
    if not check_prerequisites():
        print("Prerequisites not met. Exiting.")
        sys.exit(1)
    
    # Clean up any existing migration state
    print("\nCleaning up any existing migration state...")
    if Path(".migration").exists():
        run_command("python -m migrator.cli reset --force", "Clean up existing state")
    
    # Step 1: Initialize configuration
    success = run_command(
        "python -m migrator.cli init --source-db data/Chinook_Sqlite.sqlite --aws-region us-east-1 --batch-size 10",
        "Initialize migration configuration"
    )
    
    if not success:
        print("Failed to initialize configuration. Exiting.")
        sys.exit(1)
    
    # Step 2: Show what would be migrated (dry run)
    run_command(
        "python -m migrator.cli migrate --full --dry-run",
        "Show migration plan (dry run)"
    )
    
    # Step 3: Start migration
    print("\nStarting actual migration...")
    print("NOTE: This will create DynamoDB tables in your AWS account.")
    
    response = input("Continue with actual migration? (y/N): ")
    if response.lower() != 'y':
        print("Migration cancelled by user.")
        sys.exit(0)
    
    success = run_command(
        "python -m migrator.cli migrate --full",
        "Execute full migration"
    )
    
    if not success:
        print("Migration failed. Checking status...")
        run_command("python -m migrator.cli status --detailed", "Check migration status")
        
        # Try to resume
        print("Attempting to resume migration...")
        run_command("python -m migrator.cli migrate --resume", "Resume migration")
    
    # Step 4: Check migration status
    run_command(
        "python -m migrator.cli status --detailed",
        "Check detailed migration status"
    )
    
    # Step 5: Validate migration
    run_command(
        "python -m migrator.cli validate --quick",
        "Quick validation (count check)"
    )
    
    # Step 6: Detailed validation with sampling
    run_command(
        "python -m migrator.cli validate --sample-size 50",
        "Detailed validation with sampling"
    )
    
    # Step 7: Show final status
    run_command(
        "python -m migrator.cli status --json",
        "Final status in JSON format"
    )
    
    print("\n" + "=" * 60)
    print("DEMONSTRATION COMPLETED")
    print("=" * 60)
    print("\nWhat was demonstrated:")
    print("1. Configuration initialization")
    print("2. Migration planning (dry run)")
    print("3. Full data migration")
    print("4. Progress monitoring")
    print("5. Data validation")
    print("6. Status reporting")
    
    print("\nDynamoDB tables created:")
    print("- chinook_artists")
    print("- chinook_albums") 
    print("- chinook_tracks")
    print("- chinook_customers")
    print("- chinook_customer_orders")
    print("- chinook_playlist_tracks")
    print("- chinook_music_catalog")
    
    print("\nTo clean up AWS resources:")
    print("python -m migrator.cli reset --clean-dynamodb --force")
    
    print("\nFor more information, see the README.md file.")

if __name__ == "__main__":
    main()


