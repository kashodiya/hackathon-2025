






"""
Data validation module for verifying migration integrity and completeness.

This module provides comprehensive validation of migrated data against the
source SQLite database to ensure data integrity and migration accuracy.
"""

import random
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
import json

from migrator.core.config import ConfigManager
from migrator.core.sqlite_analyzer import SQLiteAnalyzer
from migrator.core.schema_designer import SchemaDesigner
from migrator.aws.dynamodb_client import DynamoDBClient
from migrator.utils.logger import get_logger, MigrationLogger

logger = get_logger(__name__)


class DataValidator:
    """Validates migrated data against source database."""
    
    def __init__(self, config_manager: ConfigManager):
        """
        Initialize the data validator.
        
        Args:
            config_manager: Configured ConfigManager instance
        """
        self.config_manager = config_manager
        self.config = config_manager.get_config()
        
        # Initialize components
        self.sqlite_analyzer = SQLiteAnalyzer(self.config['source_database'])
        self.dynamodb_client = DynamoDBClient(self.config['aws_region'])
        
        # Set up logging
        log_file = str(config_manager.get_log_file_path())
        self.validation_logger = MigrationLogger('data_validator', log_file)
        
        # Initialize schemas
        self.schemas = None
    
    def validate_migration(self, tables: Optional[List[str]] = None,
                         quick_mode: bool = False,
                         sample_size: int = 100) -> Dict[str, Any]:
        """
        Validate the complete migration.
        
        Args:
            tables: Optional list of specific tables to validate
            quick_mode: Whether to perform only count validation
            sample_size: Number of records to sample for detailed validation
            
        Returns:
            Comprehensive validation results
        """
        try:
            self.validation_logger.start_operation("migration validation")
            
            # Initialize components
            self._initialize_components()
            
            # Filter schemas if specific tables requested
            if tables:
                filtered_schemas = [s for s in self.schemas if any(t in s.table_name for t in tables)]
                self.schemas = filtered_schemas
            
            validation_results = {
                'overall_status': 'unknown',
                'validation_timestamp': datetime.now().isoformat(),
                'tables': {},
                'summary': {},
                'issues': []
            }
            
            total_tables = len(self.schemas)
            tables_passed = 0
            tables_failed = 0
            total_records_validated = 0
            
            # Validate each table
            for schema in self.schemas:
                table_name = schema.table_name
                
                try:
                    logger.info(f"Validating table: {table_name}")
                    
                    table_result = self._validate_table(
                        schema, quick_mode, sample_size
                    )
                    
                    validation_results['tables'][table_name] = table_result
                    
                    if table_result['validation_status'] == 'passed':
                        tables_passed += 1
                    else:
                        tables_failed += 1
                    
                    total_records_validated += table_result.get('records_validated', 0)
                    
                except Exception as e:
                    error_msg = f"Validation failed for {table_name}: {str(e)}"
                    self.validation_logger.log_error(error_msg, e)
                    
                    validation_results['tables'][table_name] = {
                        'validation_status': 'failed',
                        'error': str(e)
                    }
                    tables_failed += 1
            
            # Calculate overall status
            if tables_failed == 0:
                validation_results['overall_status'] = 'passed'
            elif tables_passed == 0:
                validation_results['overall_status'] = 'failed'
            else:
                validation_results['overall_status'] = 'partial'
            
            # Generate summary
            validation_results['summary'] = {
                'total_tables': total_tables,
                'tables_passed': tables_passed,
                'tables_failed': tables_failed,
                'total_records_validated': total_records_validated,
                'validation_time': datetime.now().isoformat()
            }
            
            # Collect issues
            validation_results['issues'] = self._collect_validation_issues(
                validation_results['tables']
            )
            
            self.validation_logger.end_operation(
                "migration validation", total_records_validated
            )
            
            return validation_results
            
        except Exception as e:
            self.validation_logger.log_error("Migration validation failed", e)
            raise
        finally:
            self._cleanup()
    
    def _initialize_components(self) -> None:
        """Initialize validation components."""
        logger.info("Initializing validation components")
        
        # Connect to SQLite database
        self.sqlite_analyzer.connect()
        
        # Design DynamoDB schemas (to understand the mapping)
        schema_designer = SchemaDesigner(self.sqlite_analyzer)
        self.schemas = schema_designer.design_schemas()
        
        logger.info(f"Initialized validation for {len(self.schemas)} tables")
    
    def _validate_table(self, schema, quick_mode: bool, sample_size: int) -> Dict[str, Any]:
        """Validate a specific table."""
        table_name = schema.table_name
        
        result = {
            'validation_status': 'unknown',
            'source_count': 0,
            'target_count': 0,
            'count_match': False,
            'records_validated': 0
        }
        
        try:
            # Get source and target counts
            source_count = self._get_source_count(schema)
            target_count = self._get_target_count(table_name)
            
            result['source_count'] = source_count
            result['target_count'] = target_count
            result['count_match'] = source_count == target_count
            
            logger.info(f"{table_name}: Source={source_count:,}, Target={target_count:,}")
            
            # If counts don't match, validation fails
            if not result['count_match']:
                result['validation_status'] = 'failed'
                result['count_mismatch'] = abs(source_count - target_count)
                return result
            
            # If quick mode, we're done
            if quick_mode:
                result['validation_status'] = 'passed'
                return result
            
            # Perform detailed validation with sampling
            if target_count > 0:
                sample_result = self._validate_table_sample(
                    schema, min(sample_size, target_count)
                )
                result['sample_validation'] = sample_result
                result['records_validated'] = sample_result['sampled_records']
                
                # Determine validation status based on sample results
                match_rate = (sample_result['matched_records'] / 
                            sample_result['sampled_records'] 
                            if sample_result['sampled_records'] > 0 else 0)
                
                if match_rate >= 0.95:  # 95% match rate threshold
                    result['validation_status'] = 'passed'
                elif match_rate >= 0.80:  # 80% match rate threshold
                    result['validation_status'] = 'partial'
                else:
                    result['validation_status'] = 'failed'
            else:
                result['validation_status'] = 'passed'  # Empty tables are valid
            
        except Exception as e:
            logger.error(f"Table validation failed for {table_name}: {e}")
            result['validation_status'] = 'failed'
            result['error'] = str(e)
        
        return result
    
    def _get_source_count(self, schema) -> int:
        """Get count from source SQLite database."""
        if not schema.source_tables:
            return 0
        
        # For most schemas, use the primary source table
        primary_table = schema.source_tables[0]
        
        # Special handling for aggregated tables
        if schema.table_name.endswith('_customer_orders'):
            return self.sqlite_analyzer.get_table_row_count('Invoice')
        elif schema.table_name.endswith('_playlist_tracks'):
            return self.sqlite_analyzer.get_table_row_count('PlaylistTrack')
        elif schema.table_name.endswith('_music_catalog'):
            # Sum of artists, albums, and tracks
            return (self.sqlite_analyzer.get_table_row_count('Artist') +
                   self.sqlite_analyzer.get_table_row_count('Album') +
                   self.sqlite_analyzer.get_table_row_count('Track'))
        else:
            return self.sqlite_analyzer.get_table_row_count(primary_table)
    
    def _get_target_count(self, table_name: str) -> int:
        """Get count from target DynamoDB table."""
        try:
            if not self.dynamodb_client.table_exists(table_name):
                return 0
            
            return self.dynamodb_client.get_table_item_count(table_name)
        except Exception as e:
            logger.warning(f"Could not get count for {table_name}: {e}")
            return 0
    
    def _validate_table_sample(self, schema, sample_size: int) -> Dict[str, Any]:
        """Validate a sample of records from a table."""
        table_name = schema.table_name
        
        sample_result = {
            'sampled_records': 0,
            'matched_records': 0,
            'mismatches': []
        }
        
        try:
            # Get sample from DynamoDB
            dynamodb_items = list(self.dynamodb_client.scan_table(
                table_name, limit=sample_size * 2  # Get more to ensure we have enough
            ))
            
            if not dynamodb_items:
                return sample_result
            
            # Randomly sample items
            if len(dynamodb_items) > sample_size:
                dynamodb_items = random.sample(dynamodb_items, sample_size)
            
            sample_result['sampled_records'] = len(dynamodb_items)
            
            # Validate each sampled item
            for item in dynamodb_items:
                if self._validate_item(schema, item):
                    sample_result['matched_records'] += 1
                else:
                    # Record mismatch details
                    mismatch = {
                        'id': item.get(schema.partition_key, 'unknown'),
                        'field': 'data_mismatch'
                    }
                    sample_result['mismatches'].append(mismatch)
        
        except Exception as e:
            logger.error(f"Sample validation failed for {table_name}: {e}")
        
        return sample_result
    
    def _validate_item(self, schema, dynamodb_item: Dict[str, Any]) -> bool:
        """
        Validate a single item against source data.
        
        This is a simplified validation that checks if the item exists
        in the source database. More sophisticated validation could
        compare field values.
        """
        try:
            # Get the primary key value
            pk_value = dynamodb_item.get(schema.partition_key)
            if pk_value is None:
                return False
            
            # For most tables, just verify the record exists in source
            if not schema.source_tables:
                return True
            
            primary_table = schema.source_tables[0]
            
            # Simple existence check based on table type
            conn = self.sqlite_analyzer.get_connection()
            cursor = conn.cursor()
            
            if schema.table_name.endswith('_artists'):
                cursor.execute("SELECT COUNT(*) FROM Artist WHERE ArtistId = ?", (pk_value,))
            elif schema.table_name.endswith('_albums'):
                cursor.execute("SELECT COUNT(*) FROM Album WHERE AlbumId = ?", (pk_value,))
            elif schema.table_name.endswith('_tracks'):
                cursor.execute("SELECT COUNT(*) FROM Track WHERE TrackId = ?", (pk_value,))
            elif schema.table_name.endswith('_customers'):
                cursor.execute("SELECT COUNT(*) FROM Customer WHERE CustomerId = ?", (pk_value,))
            elif schema.table_name.endswith('_customer_orders'):
                cursor.execute("SELECT COUNT(*) FROM Invoice WHERE CustomerId = ?", (pk_value,))
            else:
                # For other tables, assume valid
                return True
            
            count = cursor.fetchone()[0]
            return count > 0
            
        except Exception as e:
            logger.debug(f"Item validation failed: {e}")
            return False
    
    def _collect_validation_issues(self, table_results: Dict[str, Any]) -> List[str]:
        """Collect validation issues from table results."""
        issues = []
        
        for table_name, result in table_results.items():
            if result.get('validation_status') == 'failed':
                if 'count_mismatch' in result:
                    issues.append(
                        f"{table_name}: Count mismatch - "
                        f"missing {result['count_mismatch']} records"
                    )
                elif 'error' in result:
                    issues.append(f"{table_name}: Validation error - {result['error']}")
                else:
                    issues.append(f"{table_name}: Validation failed")
            
            elif result.get('validation_status') == 'partial':
                sample_validation = result.get('sample_validation', {})
                if sample_validation:
                    matched = sample_validation.get('matched_records', 0)
                    total = sample_validation.get('sampled_records', 0)
                    if total > 0:
                        match_rate = (matched / total) * 100
                        issues.append(
                            f"{table_name}: Partial validation - "
                            f"only {match_rate:.1f}% of samples matched"
                        )
        
        return issues
    
    def validate_table_counts_only(self, tables: Optional[List[str]] = None) -> Dict[str, Dict[str, int]]:
        """
        Quick validation of record counts only.
        
        Args:
            tables: Optional list of specific tables to validate
            
        Returns:
            Dictionary with count comparisons
        """
        try:
            self._initialize_components()
            
            if tables:
                filtered_schemas = [s for s in self.schemas if any(t in s.table_name for t in tables)]
                self.schemas = filtered_schemas
            
            count_results = {}
            
            for schema in self.schemas:
                table_name = schema.table_name
                
                try:
                    source_count = self._get_source_count(schema)
                    target_count = self._get_target_count(table_name)
                    
                    count_results[table_name] = {
                        'source_count': source_count,
                        'target_count': target_count,
                        'match': source_count == target_count,
                        'difference': target_count - source_count
                    }
                    
                except Exception as e:
                    count_results[table_name] = {
                        'error': str(e)
                    }
            
            return count_results
            
        finally:
            self._cleanup()
    
    def _cleanup(self) -> None:
        """Clean up resources."""
        if self.sqlite_analyzer:
            self.sqlite_analyzer.disconnect()
        
        logger.debug("Data validator cleanup completed")







