








"""
AWS DynamoDB client for table operations and data management.

This module provides a high-level interface for interacting with AWS DynamoDB,
including table creation, data operations, and batch processing with proper
error handling and retry logic.
"""

import boto3
import time
from typing import Dict, List, Any, Optional, Iterator
from botocore.exceptions import ClientError, BotoCoreError
from decimal import Decimal
import json

from migrator.utils.logger import get_logger

logger = get_logger(__name__)


class DynamoDBClient:
    """High-level DynamoDB client with retry logic and error handling."""
    
    def __init__(self, region_name: str = 'us-east-1'):
        """
        Initialize the DynamoDB client.
        
        Args:
            region_name: AWS region for DynamoDB operations
        """
        self.region_name = region_name
        self._dynamodb = None
        self._client = None
        
        # Retry configuration
        self.max_retries = 3
        self.base_delay = 1.0
        self.max_delay = 60.0
    
    @property
    def dynamodb(self):
        """Get DynamoDB resource, creating it if necessary."""
        if self._dynamodb is None:
            try:
                self._dynamodb = boto3.resource('dynamodb', region_name=self.region_name)
                logger.debug(f"DynamoDB resource created for region {self.region_name}")
            except Exception as e:
                logger.error(f"Failed to create DynamoDB resource: {e}")
                raise
        return self._dynamodb
    
    @property
    def client(self):
        """Get DynamoDB client, creating it if necessary."""
        if self._client is None:
            try:
                self._client = boto3.client('dynamodb', region_name=self.region_name)
                logger.debug(f"DynamoDB client created for region {self.region_name}")
            except Exception as e:
                logger.error(f"Failed to create DynamoDB client: {e}")
                raise
        return self._client
    
    def table_exists(self, table_name: str) -> bool:
        """
        Check if a DynamoDB table exists.
        
        Args:
            table_name: Name of the table to check
            
        Returns:
            True if table exists, False otherwise
        """
        try:
            table = self.dynamodb.Table(table_name)
            table.load()
            return True
        except ClientError as e:
            if e.response['Error']['Code'] == 'ResourceNotFoundException':
                return False
            else:
                logger.error(f"Error checking table existence: {e}")
                raise
    
    def create_table(self, table_definition: Dict[str, Any]) -> bool:
        """
        Create a DynamoDB table.
        
        Args:
            table_definition: Complete table definition for DynamoDB API
            
        Returns:
            True if table was created successfully
            
        Raises:
            Exception: If table creation fails
        """
        table_name = table_definition['TableName']
        
        try:
            logger.info(f"Creating DynamoDB table: {table_name}")
            
            # Create the table
            response = self.client.create_table(**table_definition)
            
            # Wait for table to become active
            waiter = self.client.get_waiter('table_exists')
            waiter.wait(
                TableName=table_name,
                WaiterConfig={
                    'Delay': 5,
                    'MaxAttempts': 60  # Wait up to 5 minutes
                }
            )
            
            logger.info(f"Table {table_name} created successfully")
            return True
            
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == 'ResourceInUseException':
                logger.warning(f"Table {table_name} already exists")
                return True
            else:
                logger.error(f"Failed to create table {table_name}: {e}")
                raise
        except Exception as e:
            logger.error(f"Unexpected error creating table {table_name}: {e}")
            raise
    
    def delete_table(self, table_name: str) -> bool:
        """
        Delete a DynamoDB table.
        
        Args:
            table_name: Name of the table to delete
            
        Returns:
            True if table was deleted successfully
        """
        try:
            logger.info(f"Deleting DynamoDB table: {table_name}")
            
            self.client.delete_table(TableName=table_name)
            
            # Wait for table to be deleted
            waiter = self.client.get_waiter('table_not_exists')
            waiter.wait(
                TableName=table_name,
                WaiterConfig={
                    'Delay': 5,
                    'MaxAttempts': 60
                }
            )
            
            logger.info(f"Table {table_name} deleted successfully")
            return True
            
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == 'ResourceNotFoundException':
                logger.warning(f"Table {table_name} does not exist")
                return True
            else:
                logger.error(f"Failed to delete table {table_name}: {e}")
                raise
        except Exception as e:
            logger.error(f"Unexpected error deleting table {table_name}: {e}")
            raise
    
    def put_item(self, table_name: str, item: Dict[str, Any]) -> bool:
        """
        Put a single item into DynamoDB table.
        
        Args:
            table_name: Name of the target table
            item: Item data to insert
            
        Returns:
            True if item was inserted successfully
        """
        return self._retry_operation(
            lambda: self._put_item_impl(table_name, item),
            f"put item to {table_name}"
        )
    
    def _put_item_impl(self, table_name: str, item: Dict[str, Any]) -> bool:
        """Implementation of put_item with proper error handling."""
        try:
            # Convert item to DynamoDB format
            dynamodb_item = self._convert_to_dynamodb_item(item)
            
            table = self.dynamodb.Table(table_name)
            table.put_item(Item=dynamodb_item)
            
            return True
            
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code in ['ProvisionedThroughputExceededException', 'ThrottlingException']:
                # These are retryable errors
                raise
            else:
                logger.error(f"Failed to put item to {table_name}: {e}")
                raise
    
    def batch_write_items(self, table_name: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Write multiple items to DynamoDB using batch operations.
        
        Args:
            table_name: Name of the target table
            items: List of items to write (max 25 per batch)
            
        Returns:
            Dictionary with operation results
        """
        if len(items) > 25:
            raise ValueError("Batch write supports maximum 25 items per batch")
        
        return self._retry_operation(
            lambda: self._batch_write_items_impl(table_name, items),
            f"batch write {len(items)} items to {table_name}"
        )
    
    def _batch_write_items_impl(self, table_name: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Implementation of batch_write_items with proper error handling."""
        try:
            # Use DynamoDB resource table interface for batch writing
            table = self.dynamodb.Table(table_name)
            
            with table.batch_writer() as batch:
                for item in items:
                    dynamodb_item = self._convert_to_dynamodb_item(item)
                    batch.put_item(Item=dynamodb_item)
            
            # Simulate response format for compatibility
            response = {
                'UnprocessedItems': {}
            }
            
            # Handle unprocessed items
            unprocessed_items = response.get('UnprocessedItems', {})
            if unprocessed_items:
                logger.warning(f"Batch write had {len(unprocessed_items.get(table_name, []))} unprocessed items")
            
            return {
                'processed_count': len(items) - len(unprocessed_items.get(table_name, [])),
                'unprocessed_items': unprocessed_items,
                'success': len(unprocessed_items) == 0
            }
            
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code in ['ProvisionedThroughputExceededException', 'ThrottlingException']:
                # These are retryable errors
                raise
            else:
                logger.error(f"Failed to batch write items to {table_name}: {e}")
                raise
    
    def scan_table(self, table_name: str, limit: Optional[int] = None) -> Iterator[Dict[str, Any]]:
        """
        Scan all items from a DynamoDB table.
        
        Args:
            table_name: Name of the table to scan
            limit: Maximum number of items to return
            
        Yields:
            Individual items from the table
        """
        try:
            table = self.dynamodb.Table(table_name)
            
            scan_kwargs = {}
            if limit:
                scan_kwargs['Limit'] = limit
            
            response = table.scan(**scan_kwargs)
            
            for item in response['Items']:
                yield self._convert_from_dynamodb_item(item)
            
            # Handle pagination
            while 'LastEvaluatedKey' in response and (not limit or len(response['Items']) < limit):
                scan_kwargs['ExclusiveStartKey'] = response['LastEvaluatedKey']
                
                if limit:
                    remaining = limit - len(response['Items'])
                    scan_kwargs['Limit'] = remaining
                
                response = table.scan(**scan_kwargs)
                
                for item in response['Items']:
                    yield self._convert_from_dynamodb_item(item)
                    
        except Exception as e:
            logger.error(f"Failed to scan table {table_name}: {e}")
            raise
    
    def get_table_item_count(self, table_name: str) -> int:
        """
        Get the approximate number of items in a table.
        
        Args:
            table_name: Name of the table
            
        Returns:
            Approximate item count
        """
        try:
            table = self.dynamodb.Table(table_name)
            table.reload()
            return table.item_count
        except Exception as e:
            logger.error(f"Failed to get item count for table {table_name}: {e}")
            raise
    
    def _convert_to_dynamodb_item(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert a regular dictionary to DynamoDB item format.
        
        Args:
            item: Regular dictionary
            
        Returns:
            DynamoDB-formatted item
        """
        dynamodb_item = {}
        
        for key, value in item.items():
            if value is None:
                continue  # Skip None values
            
            # Convert Python types to DynamoDB types
            if isinstance(value, (int, float)):
                dynamodb_item[key] = Decimal(str(value))
            elif isinstance(value, bool):
                dynamodb_item[key] = value
            elif isinstance(value, (dict, list)):
                # Convert complex types to JSON strings
                dynamodb_item[key] = json.dumps(value, default=str)
            else:
                dynamodb_item[key] = str(value)
        
        return dynamodb_item
    
    def _convert_from_dynamodb_item(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert DynamoDB item format to regular dictionary.
        
        Args:
            item: DynamoDB-formatted item
            
        Returns:
            Regular dictionary
        """
        regular_item = {}
        
        for key, value in item.items():
            if isinstance(value, Decimal):
                # Convert Decimal back to appropriate numeric type
                if value % 1 == 0:
                    regular_item[key] = int(value)
                else:
                    regular_item[key] = float(value)
            else:
                regular_item[key] = value
        
        return regular_item
    
    def _retry_operation(self, operation, operation_name: str):
        """
        Retry an operation with exponential backoff.
        
        Args:
            operation: Function to execute
            operation_name: Description of the operation for logging
            
        Returns:
            Result of the operation
        """
        last_exception = None
        
        for attempt in range(self.max_retries + 1):
            try:
                return operation()
                
            except ClientError as e:
                error_code = e.response['Error']['Code']
                
                # Check if this is a retryable error
                if error_code in ['ProvisionedThroughputExceededException', 'ThrottlingException']:
                    last_exception = e
                    
                    if attempt < self.max_retries:
                        # Calculate delay with exponential backoff
                        delay = min(self.base_delay * (2 ** attempt), self.max_delay)
                        logger.warning(f"Throttled during {operation_name}, retrying in {delay}s (attempt {attempt + 1}/{self.max_retries + 1})")
                        time.sleep(delay)
                        continue
                    else:
                        logger.error(f"Max retries exceeded for {operation_name}")
                        raise
                else:
                    # Non-retryable error
                    raise
                    
            except Exception as e:
                # Unexpected error
                logger.error(f"Unexpected error during {operation_name}: {e}")
                raise
        
        # If we get here, we've exhausted retries
        raise last_exception
    
    def get_table_status(self, table_name: str) -> str:
        """
        Get the current status of a DynamoDB table.
        
        Args:
            table_name: Name of the table
            
        Returns:
            Table status (CREATING, ACTIVE, DELETING, etc.)
        """
        try:
            response = self.client.describe_table(TableName=table_name)
            return response['Table']['TableStatus']
        except ClientError as e:
            if e.response['Error']['Code'] == 'ResourceNotFoundException':
                return 'NOT_EXISTS'
            else:
                raise
    
    def wait_for_table_active(self, table_name: str, timeout: int = 300) -> bool:
        """
        Wait for a table to become active.
        
        Args:
            table_name: Name of the table
            timeout: Maximum time to wait in seconds
            
        Returns:
            True if table became active, False if timeout
        """
        try:
            waiter = self.client.get_waiter('table_exists')
            waiter.wait(
                TableName=table_name,
                WaiterConfig={
                    'Delay': 5,
                    'MaxAttempts': timeout // 5
                }
            )
            return True
        except Exception as e:
            logger.error(f"Timeout waiting for table {table_name} to become active: {e}")
            return False









