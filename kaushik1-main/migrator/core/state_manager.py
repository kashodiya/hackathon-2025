


"""
State management for tracking migration progress and enabling resume functionality.

This module handles persistent state storage for migration operations,
allowing for interruption and resumption of long-running migrations.
"""

import json
import os
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime
import threading

from migrator.utils.logger import get_logger

logger = get_logger(__name__)


class StateManager:
    """Manages persistent state for migration operations."""
    
    def __init__(self, config_dir: str):
        """
        Initialize the state manager.
        
        Args:
            config_dir: Directory to store state files
        """
        self.config_dir = Path(config_dir)
        self.state_file = self.config_dir / 'migration_state.json'
        self._state = None
        self._lock = threading.Lock()
    
    def has_migration_state(self) -> bool:
        """Check if migration state file exists."""
        return self.state_file.exists()
    
    def get_migration_state(self) -> Dict[str, Any]:
        """
        Load migration state from file.
        
        Returns:
            Migration state dictionary
        """
        with self._lock:
            if self._state is None:
                self._load_state()
            return self._state.copy() if self._state else {}
    
    def initialize_migration_state(self, tables: List[str], force: bool = False) -> None:
        """
        Initialize migration state for a new migration.
        
        Args:
            tables: List of table names to migrate
            force: Whether to overwrite existing state
        """
        with self._lock:
            if self.has_migration_state() and not force:
                raise ValueError("Migration state already exists. Use force=True to overwrite.")
            
            self._state = {
                'status': 'initialized',
                'started_at': datetime.now().isoformat(),
                'updated_at': datetime.now().isoformat(),
                'tables': {table: self._create_table_state() for table in tables},
                'metrics': {
                    'total_records_migrated': 0,
                    'total_tables': len(tables),
                    'completed_tables': 0,
                    'start_time': datetime.now().isoformat()
                },
                'errors': []
            }
            
            self._save_state()
            logger.info(f"Migration state initialized for {len(tables)} tables")
    
    def update_migration_status(self, status: str) -> None:
        """
        Update overall migration status.
        
        Args:
            status: New migration status (initialized, in_progress, completed, failed)
        """
        with self._lock:
            if self._state is None:
                self._load_state()
            
            if self._state:
                self._state['status'] = status
                self._state['updated_at'] = datetime.now().isoformat()
                
                if status == 'completed':
                    self._state['completed_at'] = datetime.now().isoformat()
                    self._calculate_final_metrics()
                
                self._save_state()
                logger.info(f"Migration status updated to: {status}")
    
    def update_table_state(self, table_name: str, **updates) -> None:
        """
        Update state for a specific table.
        
        Args:
            table_name: Name of the table
            **updates: State updates to apply
        """
        with self._lock:
            if self._state is None:
                self._load_state()
            
            if self._state and table_name in self._state['tables']:
                table_state = self._state['tables'][table_name]
                table_state.update(updates)
                table_state['updated_at'] = datetime.now().isoformat()
                
                # Update overall metrics
                self._update_metrics()
                
                self._save_state()
                logger.debug(f"Table state updated for {table_name}: {updates}")
    
    def set_table_total_rows(self, table_name: str, total_rows: int) -> None:
        """
        Set total row count for a table.
        
        Args:
            table_name: Name of the table
            total_rows: Total number of rows in the table
        """
        self.update_table_state(table_name, total_rows=total_rows)
    
    def update_table_progress(self, table_name: str, migrated_rows: int, 
                            last_processed_id: Optional[Any] = None) -> None:
        """
        Update migration progress for a table.
        
        Args:
            table_name: Name of the table
            migrated_rows: Number of rows migrated so far
            last_processed_id: ID of the last processed record
        """
        updates = {'migrated_rows': migrated_rows}
        if last_processed_id is not None:
            updates['last_processed_id'] = last_processed_id
        
        self.update_table_state(table_name, **updates)
    
    def mark_table_completed(self, table_name: str) -> None:
        """
        Mark a table as completed.
        
        Args:
            table_name: Name of the completed table
        """
        self.update_table_state(
            table_name,
            status='completed',
            completed_at=datetime.now().isoformat()
        )
    
    def mark_table_failed(self, table_name: str, error_message: str) -> None:
        """
        Mark a table as failed.
        
        Args:
            table_name: Name of the failed table
            error_message: Error message describing the failure
        """
        self.update_table_state(
            table_name,
            status='error',
            error_message=error_message,
            failed_at=datetime.now().isoformat()
        )
        
        # Add to global errors list
        self.add_error(f"Table {table_name}: {error_message}")
    
    def add_error(self, error_message: str, table_name: Optional[str] = None) -> None:
        """
        Add an error to the migration state.
        
        Args:
            error_message: Error message
            table_name: Optional table name associated with the error
        """
        with self._lock:
            if self._state is None:
                self._load_state()
            
            if self._state:
                error_entry = {
                    'timestamp': datetime.now().isoformat(),
                    'message': error_message
                }
                
                if table_name:
                    error_entry['table'] = table_name
                
                self._state['errors'].append(error_entry)
                
                # Keep only last 100 errors to prevent file bloat
                if len(self._state['errors']) > 100:
                    self._state['errors'] = self._state['errors'][-100:]
                
                self._save_state()
                logger.error(f"Error recorded: {error_message}")
    
    def get_table_state(self, table_name: str) -> Dict[str, Any]:
        """
        Get state for a specific table.
        
        Args:
            table_name: Name of the table
            
        Returns:
            Table state dictionary
        """
        state = self.get_migration_state()
        return state.get('tables', {}).get(table_name, {})
    
    def get_resume_point(self, table_name: str) -> Optional[Any]:
        """
        Get the resume point for a table.
        
        Args:
            table_name: Name of the table
            
        Returns:
            Last processed ID or None if starting from beginning
        """
        table_state = self.get_table_state(table_name)
        return table_state.get('last_processed_id')
    
    def is_table_completed(self, table_name: str) -> bool:
        """
        Check if a table migration is completed.
        
        Args:
            table_name: Name of the table
            
        Returns:
            True if table is completed, False otherwise
        """
        table_state = self.get_table_state(table_name)
        return table_state.get('status') == 'completed'
    
    def get_incomplete_tables(self) -> List[str]:
        """
        Get list of tables that are not yet completed.
        
        Returns:
            List of incomplete table names
        """
        state = self.get_migration_state()
        incomplete_tables = []
        
        for table_name, table_state in state.get('tables', {}).items():
            if table_state.get('status') != 'completed':
                incomplete_tables.append(table_name)
        
        return incomplete_tables
    
    def reset_state(self) -> None:
        """Remove migration state file."""
        with self._lock:
            if self.state_file.exists():
                self.state_file.unlink()
                self._state = None
                logger.info("Migration state reset")
    
    def _create_table_state(self) -> Dict[str, Any]:
        """Create initial state for a table."""
        return {
            'status': 'pending',
            'total_rows': 0,
            'migrated_rows': 0,
            'last_processed_id': None,
            'started_at': None,
            'completed_at': None,
            'updated_at': datetime.now().isoformat()
        }
    
    def _load_state(self) -> None:
        """Load state from file."""
        if not self.has_migration_state():
            self._state = None
            return
        
        try:
            with open(self.state_file, 'r') as f:
                self._state = json.load(f)
            logger.debug("Migration state loaded from file")
        except Exception as e:
            logger.error(f"Failed to load migration state: {e}")
            self._state = None
    
    def _save_state(self) -> None:
        """Save state to file."""
        if self._state is None:
            return
        
        try:
            # Ensure config directory exists
            self.config_dir.mkdir(exist_ok=True)
            
            # Update timestamp
            self._state['updated_at'] = datetime.now().isoformat()
            
            # Write to temporary file first, then rename for atomicity
            temp_file = self.state_file.with_suffix('.tmp')
            with open(temp_file, 'w') as f:
                json.dump(self._state, f, indent=2)
            
            temp_file.rename(self.state_file)
            logger.debug("Migration state saved to file")
            
        except Exception as e:
            logger.error(f"Failed to save migration state: {e}")
            raise
    
    def _update_metrics(self) -> None:
        """Update overall migration metrics."""
        if not self._state:
            return
        
        metrics = self._state['metrics']
        tables = self._state['tables']
        
        # Calculate totals
        total_migrated = sum(table.get('migrated_rows', 0) for table in tables.values())
        completed_tables = sum(1 for table in tables.values() 
                             if table.get('status') == 'completed')
        
        metrics['total_records_migrated'] = total_migrated
        metrics['completed_tables'] = completed_tables
        
        # Calculate rate if we have timing information
        start_time_str = metrics.get('start_time')
        if start_time_str and total_migrated > 0:
            try:
                start_time = datetime.fromisoformat(start_time_str)
                elapsed = (datetime.now() - start_time).total_seconds()
                if elapsed > 0:
                    metrics['avg_records_per_second'] = total_migrated / elapsed
            except Exception:
                pass  # Ignore timing calculation errors
    
    def _calculate_final_metrics(self) -> None:
        """Calculate final metrics when migration completes."""
        if not self._state:
            return
        
        metrics = self._state['metrics']
        
        # Calculate total duration
        start_time_str = metrics.get('start_time')
        if start_time_str:
            try:
                start_time = datetime.fromisoformat(start_time_str)
                end_time = datetime.now()
                duration = end_time - start_time
                
                metrics['end_time'] = end_time.isoformat()
                metrics['duration'] = str(duration)
                metrics['duration_seconds'] = duration.total_seconds()
                
            except Exception as e:
                logger.warning(f"Failed to calculate final metrics: {e}")




