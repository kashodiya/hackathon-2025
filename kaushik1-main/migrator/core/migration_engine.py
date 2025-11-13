




"""
Core migration engine for orchestrating the SQLite to DynamoDB migration.

This module provides the main migration logic, including full migration,
resume functionality, and progress tracking with state management.
"""

import time
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta

from migrator.core.config import ConfigManager
from migrator.core.sqlite_analyzer import SQLiteAnalyzer
from migrator.core.schema_designer import SchemaDesigner
from migrator.core.data_transformer import DataTransformer
from migrator.aws.dynamodb_client import DynamoDBClient
from migrator.utils.logger import get_logger, MigrationLogger

logger = get_logger(__name__)


class MigrationEngine:
    """Main engine for orchestrating SQLite to DynamoDB migration."""
    
    def __init__(self, config_manager: ConfigManager):
        """
        Initialize the migration engine.
        
        Args:
            config_manager: Configured ConfigManager instance
        """
        self.config_manager = config_manager
        self.config = config_manager.get_config()
        self.state_manager = config_manager.get_state_manager()
        
        # Initialize components
        self.sqlite_analyzer = SQLiteAnalyzer(self.config['source_database'])
        self.dynamodb_client = DynamoDBClient(self.config['aws_region'])
        
        # Set up logging
        log_file = str(config_manager.get_log_file_path())
        self.migration_logger = MigrationLogger('migration_engine', log_file)
        
        # Migration settings
        self.batch_size = self.config.get('batch_size', 25)
        
        # Initialize schemas and transformer (will be set during migration)
        self.schemas = None
        self.transformer = None
    
    def migrate_full(self, tables: Optional[List[str]] = None, 
                    force: bool = False, dry_run: bool = False) -> Dict[str, Any]:
        """
        Perform a full migration from SQLite to DynamoDB.
        
        Args:
            tables: Optional list of specific tables to migrate
            force: Whether to recreate existing tables
            dry_run: Whether to perform a dry run without actual migration
            
        Returns:
            Migration results dictionary
        """
        try:
            self.migration_logger.start_operation("full migration")
            
            # Initialize schemas and transformer
            self._initialize_components()
            
            # Filter schemas if specific tables requested
            if tables:
                filtered_schemas = [s for s in self.schemas if any(t in s.table_name for t in tables)]
                self.schemas = filtered_schemas
            
            if dry_run:
                return self._perform_dry_run()
            
            # Initialize migration state
            table_names = [schema.table_name for schema in self.schemas]
            self.state_manager.initialize_migration_state(table_names, force=force)
            self.state_manager.update_migration_status('in_progress')
            
            # Create DynamoDB tables
            self._create_dynamodb_tables(force)
            
            # Perform migration
            results = self._execute_migration()
            
            # Mark migration as completed
            self.state_manager.update_migration_status('completed')
            
            self.migration_logger.end_operation("full migration", results['total_records'])
            return results
            
        except Exception as e:
            self.migration_logger.log_error("Full migration failed", e)
            self.state_manager.update_migration_status('failed')
            self.state_manager.add_error(f"Full migration failed: {str(e)}")
            raise
    
    def migrate_resume(self, tables: Optional[List[str]] = None, 
                      dry_run: bool = False) -> Dict[str, Any]:
        """
        Resume an interrupted migration.
        
        Args:
            tables: Optional list of specific tables to migrate
            dry_run: Whether to perform a dry run
            
        Returns:
            Migration results dictionary
        """
        try:
            if not self.state_manager.has_migration_state():
                raise ValueError("No migration state found to resume from")
            
            self.migration_logger.start_operation("resume migration")
            
            # Initialize components
            self._initialize_components()
            
            # Filter schemas if specific tables requested
            if tables:
                filtered_schemas = [s for s in self.schemas if any(t in s.table_name for t in tables)]
                self.schemas = filtered_schemas
            
            if dry_run:
                return self._perform_dry_run()
            
            # Update migration status
            self.state_manager.update_migration_status('in_progress')
            
            # Resume migration from where we left off
            results = self._execute_migration(resume=True)
            
            # Mark migration as completed if all tables are done
            incomplete_tables = self.state_manager.get_incomplete_tables()
            if not incomplete_tables:
                self.state_manager.update_migration_status('completed')
            
            self.migration_logger.end_operation("resume migration", results['total_records'])
            return results
            
        except Exception as e:
            self.migration_logger.log_error("Resume migration failed", e)
            self.state_manager.update_migration_status('failed')
            self.state_manager.add_error(f"Resume migration failed: {str(e)}")
            raise
    
    def _initialize_components(self) -> None:
        """Initialize migration components."""
        logger.info("Initializing migration components")
        
        # Connect to SQLite database
        self.sqlite_analyzer.connect()
        
        # Design DynamoDB schemas
        schema_designer = SchemaDesigner(self.sqlite_analyzer)
        self.schemas = schema_designer.design_schemas()
        
        # Initialize data transformer
        self.transformer = DataTransformer(self.sqlite_analyzer, self.schemas)
        
        logger.info(f"Initialized {len(self.schemas)} DynamoDB table schemas")
    
    def _create_dynamodb_tables(self, force: bool = False) -> None:
        """Create DynamoDB tables based on schemas."""
        logger.info("Creating DynamoDB tables")
        
        schema_designer = SchemaDesigner(self.sqlite_analyzer)
        table_definitions = schema_designer.generate_table_definitions(self.schemas)
        
        for table_name, table_def in table_definitions.items():
            try:
                # Check if table exists
                if self.dynamodb_client.table_exists(table_name):
                    if force:
                        logger.info(f"Deleting existing table: {table_name}")
                        self.dynamodb_client.delete_table(table_name)
                        time.sleep(5)  # Wait for deletion to complete
                    else:
                        logger.info(f"Table {table_name} already exists, skipping creation")
                        continue
                
                # Create table
                self.dynamodb_client.create_table(table_def)
                logger.info(f"Created DynamoDB table: {table_name}")
                
            except Exception as e:
                error_msg = f"Failed to create table {table_name}: {str(e)}"
                self.migration_logger.log_error(error_msg)
                raise
    
    def _execute_migration(self, resume: bool = False) -> Dict[str, Any]:
        """Execute the actual data migration."""
        logger.info(f"Starting data migration ({'resume' if resume else 'full'})")
        
        total_records = 0
        tables_migrated = 0
        start_time = datetime.now()
        
        for schema in self.schemas:
            table_name = schema.table_name
            
            try:
                # Check if table is already completed (for resume)
                if resume and self.state_manager.is_table_completed(table_name):
                    logger.info(f"Table {table_name} already completed, skipping")
                    tables_migrated += 1
                    continue
                
                # Update table state
                self.state_manager.update_table_state(
                    table_name,
                    status='in_progress',
                    started_at=datetime.now().isoformat()
                )
                
                # Get resume point if resuming
                resume_from = None
                if resume:
                    resume_from = self.state_manager.get_resume_point(table_name)
                
                # Estimate total rows for progress tracking
                estimated_rows = self.transformer.estimate_transformation_size(schema)
                self.state_manager.set_table_total_rows(table_name, estimated_rows)
                
                # Migrate table data
                table_records = self._migrate_table_data(schema, resume_from)
                
                # Mark table as completed
                self.state_manager.mark_table_completed(table_name)
                
                total_records += table_records
                tables_migrated += 1
                
                logger.info(f"Completed migration for {table_name}: {table_records:,} records")
                
            except Exception as e:
                error_msg = f"Failed to migrate table {table_name}: {str(e)}"
                self.migration_logger.log_error(error_msg, e)
                self.state_manager.mark_table_failed(table_name, str(e))
                
                # Continue with other tables
                continue
        
        # Calculate final metrics
        end_time = datetime.now()
        duration = end_time - start_time
        
        return {
            'tables_migrated': tables_migrated,
            'total_records': total_records,
            'duration': str(duration),
            'start_time': start_time.isoformat(),
            'end_time': end_time.isoformat()
        }
    
    def _migrate_table_data(self, schema, resume_from: Optional[Any] = None) -> int:
        """Migrate data for a specific table."""
        table_name = schema.table_name
        logger.info(f"Migrating data for {table_name}")
        
        total_records = 0
        
        try:
            # Transform and write data in batches
            for batch in self.transformer.transform_table_data(schema, self.batch_size, resume_from):
                if not batch:
                    continue
                
                # Write batch to DynamoDB
                result = self.dynamodb_client.batch_write_items(table_name, batch)
                
                if result['success']:
                    batch_size = len(batch)
                    total_records += batch_size
                    
                    # Update progress
                    last_item = batch[-1]
                    resume_key = self.transformer.get_resume_key(table_name, last_item)
                    
                    self.state_manager.update_table_progress(
                        table_name,
                        total_records,
                        resume_key
                    )
                    
                    # Log progress periodically
                    if total_records % (self.batch_size * 10) == 0:
                        logger.debug(f"{table_name}: {total_records:,} records migrated")
                
                else:
                    # Handle unprocessed items
                    unprocessed = result.get('unprocessed_items', {})
                    if unprocessed:
                        logger.warning(f"Batch write had unprocessed items for {table_name}")
                        # Could implement retry logic here
                
                # Small delay to avoid throttling
                time.sleep(0.1)
        
        except Exception as e:
            logger.error(f"Error migrating {table_name}: {e}")
            raise
        
        return total_records
    
    def _perform_dry_run(self) -> Dict[str, Any]:
        """Perform a dry run to show what would be migrated."""
        logger.info("Performing dry run")
        
        dry_run_results = {}
        
        for schema in self.schemas:
            table_name = schema.table_name
            estimated_rows = self.transformer.estimate_transformation_size(schema)
            
            dry_run_results[table_name] = {
                'total_rows': estimated_rows,
                'source_tables': schema.source_tables,
                'access_patterns': schema.access_patterns
            }
        
        return dry_run_results
    
    def get_migration_status(self) -> Dict[str, Any]:
        """Get current migration status."""
        if not self.state_manager.has_migration_state():
            return {'status': 'not_started'}
        
        return self.state_manager.get_migration_state()
    
    def cleanup(self) -> None:
        """Clean up resources."""
        if self.sqlite_analyzer:
            self.sqlite_analyzer.disconnect()
        
        logger.info("Migration engine cleanup completed")




