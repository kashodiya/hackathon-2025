

"""
Logging utilities for the migration tool.

This module provides centralized logging configuration and utilities
for consistent logging throughout the migration process.
"""

import logging
import sys
from pathlib import Path
from typing import Optional
from datetime import datetime


def setup_logging(log_file: Optional[str] = None, log_level: str = 'INFO') -> None:
    """
    Set up logging configuration for the migration tool.
    
    Args:
        log_file: Optional path to log file
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR)
    """
    # Convert string level to logging constant
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    
    # Create formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)
    
    # Remove existing handlers
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
    
    # File handler if specified
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(numeric_level)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    
    # Suppress boto3 debug logs
    logging.getLogger('boto3').setLevel(logging.WARNING)
    logging.getLogger('botocore').setLevel(logging.WARNING)
    logging.getLogger('urllib3').setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance for a module.
    
    Args:
        name: Logger name (typically __name__)
        
    Returns:
        Logger instance
    """
    return logging.getLogger(name)


class MigrationLogger:
    """Enhanced logger for migration operations with progress tracking."""
    
    def __init__(self, name: str, log_file: Optional[str] = None):
        """
        Initialize migration logger.
        
        Args:
            name: Logger name
            log_file: Optional log file path
        """
        self.logger = get_logger(name)
        self.log_file = log_file
        self._start_time = None
        self._last_progress_time = None
    
    def start_operation(self, operation_name: str) -> None:
        """Start tracking an operation."""
        self._start_time = datetime.now()
        self._last_progress_time = self._start_time
        self.logger.info(f"Starting {operation_name}")
    
    def log_progress(self, current: int, total: int, item_type: str = "items") -> None:
        """
        Log progress with rate calculation.
        
        Args:
            current: Current progress count
            total: Total items to process
            item_type: Type of items being processed
        """
        now = datetime.now()
        
        if self._start_time:
            elapsed = (now - self._start_time).total_seconds()
            rate = current / elapsed if elapsed > 0 else 0
            
            percentage = (current / total * 100) if total > 0 else 0
            
            # Log every 10% or every 30 seconds
            time_since_last = (now - self._last_progress_time).total_seconds()
            
            if percentage % 10 < 1 or time_since_last >= 30:
                self.logger.info(
                    f"Progress: {current:,}/{total:,} {item_type} ({percentage:.1f}%) "
                    f"- Rate: {rate:.1f} {item_type}/sec"
                )
                self._last_progress_time = now
    
    def end_operation(self, operation_name: str, total_processed: int) -> None:
        """End operation tracking and log summary."""
        if self._start_time:
            elapsed = (datetime.now() - self._start_time).total_seconds()
            rate = total_processed / elapsed if elapsed > 0 else 0
            
            self.logger.info(
                f"Completed {operation_name}: {total_processed:,} items "
                f"in {elapsed:.1f}s (avg {rate:.1f} items/sec)"
            )
    
    def log_error(self, message: str, exception: Optional[Exception] = None) -> None:
        """Log an error with optional exception details."""
        if exception:
            self.logger.error(f"{message}: {str(exception)}", exc_info=True)
        else:
            self.logger.error(message)
    
    def log_warning(self, message: str) -> None:
        """Log a warning message."""
        self.logger.warning(message)
    
    def log_info(self, message: str) -> None:
        """Log an info message."""
        self.logger.info(message)
    
    def log_debug(self, message: str) -> None:
        """Log a debug message."""
        self.logger.debug(message)


