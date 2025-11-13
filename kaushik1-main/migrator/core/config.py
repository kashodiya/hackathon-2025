
"""
Configuration management for the migration tool.

This module handles loading, saving, and validating configuration settings
for the SQLite to DynamoDB migration process.
"""

import json
import os
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

from migrator.core.state_manager import StateManager
from migrator.utils.logger import get_logger

logger = get_logger(__name__)


class ConfigManager:
    """Manages configuration files and settings for the migration tool."""
    
    def __init__(self, config_dir: str = '.migration'):
        """
        Initialize the configuration manager.
        
        Args:
            config_dir: Directory to store configuration and state files
        """
        self.config_dir = Path(config_dir)
        self.config_file = self.config_dir / 'config.json'
        self._config = None
        self._state_manager = None
    
    def config_exists(self) -> bool:
        """Check if configuration file exists."""
        return self.config_file.exists()
    
    def load_config(self) -> Dict[str, Any]:
        """
        Load configuration from file.
        
        Returns:
            Configuration dictionary
            
        Raises:
            FileNotFoundError: If configuration file doesn't exist
            ValueError: If configuration is invalid
        """
        if not self.config_exists():
            raise FileNotFoundError(f"Configuration file not found: {self.config_file}")
        
        try:
            with open(self.config_file, 'r') as f:
                self._config = json.load(f)
            
            # Validate configuration
            self._validate_config(self._config)
            
            logger.info(f"Configuration loaded from {self.config_file}")
            return self._config
            
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in configuration file: {e}")
        except Exception as e:
            raise ValueError(f"Failed to load configuration: {e}")
    
    def save_config(self, config: Dict[str, Any]) -> None:
        """
        Save configuration to file.
        
        Args:
            config: Configuration dictionary to save
            
        Raises:
            ValueError: If configuration is invalid
        """
        # Validate configuration before saving
        self._validate_config(config)
        
        # Ensure config directory exists
        self.config_dir.mkdir(exist_ok=True)
        
        # Add metadata
        config['updated_at'] = datetime.now().isoformat()
        
        try:
            with open(self.config_file, 'w') as f:
                json.dump(config, f, indent=2)
            
            self._config = config
            logger.info(f"Configuration saved to {self.config_file}")
            
        except Exception as e:
            raise ValueError(f"Failed to save configuration: {e}")
    
    def get_config(self) -> Dict[str, Any]:
        """
        Get current configuration, loading from file if necessary.
        
        Returns:
            Configuration dictionary
        """
        if self._config is None:
            self._config = self.load_config()
        return self._config
    
    def get_state_manager(self) -> StateManager:
        """
        Get state manager instance.
        
        Returns:
            StateManager instance
        """
        if self._state_manager is None:
            self._state_manager = StateManager(str(self.config_dir))
        return self._state_manager
    
    def _validate_config(self, config: Dict[str, Any]) -> None:
        """
        Validate configuration dictionary.
        
        Args:
            config: Configuration to validate
            
        Raises:
            ValueError: If configuration is invalid
        """
        required_fields = [
            'source_database',
            'aws_region',
            'batch_size'
        ]
        
        for field in required_fields:
            if field not in config:
                raise ValueError(f"Missing required configuration field: {field}")
        
        # Validate source database exists
        source_db = config['source_database']
        if not os.path.exists(source_db):
            raise ValueError(f"Source database file not found: {source_db}")
        
        # Validate batch size
        batch_size = config['batch_size']
        if not isinstance(batch_size, int) or batch_size < 1 or batch_size > 25:
            raise ValueError("Batch size must be an integer between 1 and 25")
        
        # Validate AWS region format (basic check)
        aws_region = config['aws_region']
        if not isinstance(aws_region, str) or len(aws_region) < 3:
            raise ValueError("Invalid AWS region format")
    
    def update_config(self, updates: Dict[str, Any]) -> None:
        """
        Update configuration with new values.
        
        Args:
            updates: Dictionary of configuration updates
        """
        config = self.get_config()
        config.update(updates)
        self.save_config(config)
    
    def get_log_file_path(self) -> Path:
        """Get path to the migration log file."""
        return self.config_dir / 'migration.log'
    
    def get_state_file_path(self) -> Path:
        """Get path to the migration state file."""
        return self.config_dir / 'migration_state.json'


class ConfigValidator:
    """Validates configuration and environment setup."""
    
    @staticmethod
    def validate_aws_credentials() -> bool:
        """
        Validate AWS credentials are available.
        
        Returns:
            True if credentials are available, False otherwise
        """
        try:
            import boto3
            
            # Try to create a session and get credentials
            session = boto3.Session()
            credentials = session.get_credentials()
            
            if credentials is None:
                return False
            
            # Try to access credentials to ensure they're valid
            _ = credentials.access_key
            _ = credentials.secret_key
            
            return True
            
        except Exception as e:
            logger.warning(f"AWS credentials validation failed: {e}")
            return False
    
    @staticmethod
    def validate_aws_region(region: str) -> bool:
        """
        Validate AWS region is accessible.
        
        Args:
            region: AWS region to validate
            
        Returns:
            True if region is accessible, False otherwise
        """
        try:
            import boto3
            
            # Try to create a DynamoDB client for the region
            client = boto3.client('dynamodb', region_name=region)
            
            # Try to list tables (this will fail if region is invalid or inaccessible)
            client.list_tables(Limit=1)
            
            return True
            
        except Exception as e:
            logger.warning(f"AWS region validation failed for {region}: {e}")
            return False
    
    @staticmethod
    def validate_sqlite_database(db_path: str) -> Dict[str, Any]:
        """
        Validate SQLite database and return basic information.
        
        Args:
            db_path: Path to SQLite database
            
        Returns:
            Dictionary with database information
            
        Raises:
            ValueError: If database is invalid or inaccessible
        """
        import sqlite3
        
        if not os.path.exists(db_path):
            raise ValueError(f"Database file not found: {db_path}")
        
        try:
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            # Get table list
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [row[0] for row in cursor.fetchall()]
            
            # Get total record count
            total_records = 0
            table_info = {}
            
            for table in tables:
                cursor.execute(f"SELECT COUNT(*) FROM [{table}]")
                count = cursor.fetchone()[0]
                total_records += count
                table_info[table] = count
            
            conn.close()
            
            return {
                'tables': tables,
                'table_counts': table_info,
                'total_records': total_records,
                'database_size': os.path.getsize(db_path)
            }
            
        except sqlite3.Error as e:
            raise ValueError(f"Invalid SQLite database: {e}")
        except Exception as e:
            raise ValueError(f"Database validation failed: {e}")


