




"""
SQLite database analyzer for schema inspection and data analysis.

This module provides functionality to analyze SQLite databases, extract
schema information, understand relationships, and gather statistics
needed for optimal DynamoDB schema design.
"""

import sqlite3
import re
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from collections import defaultdict

from migrator.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class ColumnInfo:
    """Information about a database column."""
    name: str
    data_type: str
    nullable: bool
    primary_key: bool
    foreign_key: Optional[str] = None
    default_value: Optional[str] = None


@dataclass
class ForeignKeyInfo:
    """Information about a foreign key relationship."""
    table: str
    column: str
    referenced_table: str
    referenced_column: str


@dataclass
class TableInfo:
    """Comprehensive information about a database table."""
    name: str
    columns: List[ColumnInfo]
    primary_keys: List[str]
    foreign_keys: List[ForeignKeyInfo]
    row_count: int
    indexes: List[str]


class SQLiteAnalyzer:
    """Analyzes SQLite databases to extract schema and data information."""
    
    def __init__(self, database_path: str):
        """
        Initialize the SQLite analyzer.
        
        Args:
            database_path: Path to the SQLite database file
        """
        self.database_path = database_path
        self._connection = None
        self._table_info_cache = {}
    
    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.disconnect()
    
    def connect(self) -> None:
        """Establish connection to the SQLite database."""
        try:
            self._connection = sqlite3.connect(self.database_path)
            self._connection.row_factory = sqlite3.Row
            logger.debug(f"Connected to SQLite database: {self.database_path}")
        except sqlite3.Error as e:
            logger.error(f"Failed to connect to database: {e}")
            raise
    
    def disconnect(self) -> None:
        """Close the database connection."""
        if self._connection:
            self._connection.close()
            self._connection = None
            logger.debug("Disconnected from SQLite database")
    
    def get_connection(self) -> sqlite3.Connection:
        """Get the database connection, creating it if necessary."""
        if self._connection is None:
            self.connect()
        return self._connection
    
    def get_tables(self) -> List[str]:
        """
        Get list of all tables in the database.
        
        Returns:
            List of table names
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """)
        
        tables = [row[0] for row in cursor.fetchall()]
        logger.info(f"Found {len(tables)} tables in database")
        return tables
    
    def get_table_info(self, table_name: str) -> TableInfo:
        """
        Get comprehensive information about a table.
        
        Args:
            table_name: Name of the table to analyze
            
        Returns:
            TableInfo object with complete table information
        """
        if table_name in self._table_info_cache:
            return self._table_info_cache[table_name]
        
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Get column information
        cursor.execute(f"PRAGMA table_info([{table_name}])")
        pragma_info = cursor.fetchall()
        
        columns = []
        primary_keys = []
        
        for row in pragma_info:
            col_info = ColumnInfo(
                name=row[1],
                data_type=row[2],
                nullable=not bool(row[3]),
                primary_key=bool(row[5]),
                default_value=row[4]
            )
            
            columns.append(col_info)
            
            if col_info.primary_key:
                primary_keys.append(col_info.name)
        
        # Get foreign key information
        cursor.execute(f"PRAGMA foreign_key_list([{table_name}])")
        fk_info = cursor.fetchall()
        
        foreign_keys = []
        for row in fk_info:
            fk = ForeignKeyInfo(
                table=table_name,
                column=row[3],
                referenced_table=row[2],
                referenced_column=row[4]
            )
            foreign_keys.append(fk)
            
            # Update column info with foreign key reference
            for col in columns:
                if col.name == fk.column:
                    col.foreign_key = f"{fk.referenced_table}.{fk.referenced_column}"
        
        # Get row count
        cursor.execute(f"SELECT COUNT(*) FROM [{table_name}]")
        row_count = cursor.fetchone()[0]
        
        # Get indexes
        cursor.execute(f"PRAGMA index_list([{table_name}])")
        index_info = cursor.fetchall()
        indexes = [row[1] for row in index_info if not row[2]]  # Exclude unique indexes
        
        table_info = TableInfo(
            name=table_name,
            columns=columns,
            primary_keys=primary_keys,
            foreign_keys=foreign_keys,
            row_count=row_count,
            indexes=indexes
        )
        
        self._table_info_cache[table_name] = table_info
        logger.debug(f"Analyzed table {table_name}: {row_count} rows, {len(columns)} columns")
        
        return table_info
    
    def get_table_row_count(self, table_name: str) -> int:
        """
        Get row count for a specific table.
        
        Args:
            table_name: Name of the table
            
        Returns:
            Number of rows in the table
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute(f"SELECT COUNT(*) FROM [{table_name}]")
        return cursor.fetchone()[0]
    
    def get_table_sample(self, table_name: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get a sample of rows from a table.
        
        Args:
            table_name: Name of the table
            limit: Maximum number of rows to return
            
        Returns:
            List of row dictionaries
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute(f"SELECT * FROM [{table_name}] LIMIT ?", (limit,))
        rows = cursor.fetchall()
        
        return [dict(row) for row in rows]
    
    def analyze_relationships(self) -> Dict[str, List[str]]:
        """
        Analyze relationships between tables.
        
        Returns:
            Dictionary mapping tables to their related tables
        """
        relationships = defaultdict(list)
        tables = self.get_tables()
        
        for table in tables:
            table_info = self.get_table_info(table)
            
            for fk in table_info.foreign_keys:
                relationships[table].append(fk.referenced_table)
                relationships[fk.referenced_table].append(table)
        
        # Remove duplicates
        for table in relationships:
            relationships[table] = list(set(relationships[table]))
        
        logger.info(f"Analyzed relationships for {len(relationships)} tables")
        return dict(relationships)
    
    def get_column_statistics(self, table_name: str, column_name: str) -> Dict[str, Any]:
        """
        Get statistics for a specific column.
        
        Args:
            table_name: Name of the table
            column_name: Name of the column
            
        Returns:
            Dictionary with column statistics
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        
        stats = {}
        
        # Basic counts
        cursor.execute(f"""
            SELECT 
                COUNT(*) as total_count,
                COUNT([{column_name}]) as non_null_count,
                COUNT(DISTINCT [{column_name}]) as distinct_count
            FROM [{table_name}]
        """)
        
        row = cursor.fetchone()
        stats.update({
            'total_count': row[0],
            'non_null_count': row[1],
            'distinct_count': row[2],
            'null_count': row[0] - row[1],
            'uniqueness_ratio': row[2] / row[1] if row[1] > 0 else 0
        })
        
        # For numeric columns, get min/max/avg
        table_info = self.get_table_info(table_name)
        column_info = next((col for col in table_info.columns if col.name == column_name), None)
        
        if column_info and column_info.data_type.upper() in ['INTEGER', 'REAL', 'NUMERIC']:
            cursor.execute(f"""
                SELECT 
                    MIN([{column_name}]) as min_value,
                    MAX([{column_name}]) as max_value,
                    AVG([{column_name}]) as avg_value
                FROM [{table_name}]
                WHERE [{column_name}] IS NOT NULL
            """)
            
            row = cursor.fetchone()
            if row[0] is not None:
                stats.update({
                    'min_value': row[0],
                    'max_value': row[1],
                    'avg_value': row[2]
                })
        
        # For text columns, get length statistics
        elif column_info and column_info.data_type.upper() in ['TEXT', 'VARCHAR', 'NVARCHAR']:
            cursor.execute(f"""
                SELECT 
                    MIN(LENGTH([{column_name}])) as min_length,
                    MAX(LENGTH([{column_name}])) as max_length,
                    AVG(LENGTH([{column_name}])) as avg_length
                FROM [{table_name}]
                WHERE [{column_name}] IS NOT NULL
            """)
            
            row = cursor.fetchone()
            if row[0] is not None:
                stats.update({
                    'min_length': row[0],
                    'max_length': row[1],
                    'avg_length': row[2]
                })
        
        return stats
    
    def identify_access_patterns(self) -> Dict[str, List[str]]:
        """
        Identify potential access patterns based on schema analysis.
        
        Returns:
            Dictionary mapping access pattern types to relevant tables/columns
        """
        patterns = {
            'lookup_by_id': [],
            'search_by_name': [],
            'hierarchical': [],
            'many_to_many': [],
            'time_series': []
        }
        
        tables = self.get_tables()
        
        for table in tables:
            table_info = self.get_table_info(table)
            
            # ID-based lookups (primary keys)
            if table_info.primary_keys:
                patterns['lookup_by_id'].append(f"{table}.{','.join(table_info.primary_keys)}")
            
            # Name-based searches
            name_columns = [col.name for col in table_info.columns 
                          if 'name' in col.name.lower() or 'title' in col.name.lower()]
            for col in name_columns:
                patterns['search_by_name'].append(f"{table}.{col}")
            
            # Hierarchical relationships (self-referencing foreign keys)
            for fk in table_info.foreign_keys:
                if fk.referenced_table == table:
                    patterns['hierarchical'].append(f"{table}.{fk.column}")
            
            # Time series (date/time columns)
            time_columns = [col.name for col in table_info.columns 
                          if any(keyword in col.name.lower() 
                               for keyword in ['date', 'time', 'created', 'updated'])]
            for col in time_columns:
                patterns['time_series'].append(f"{table}.{col}")
        
        # Identify many-to-many relationships (junction tables)
        for table in tables:
            table_info = self.get_table_info(table)
            
            # Junction tables typically have 2+ foreign keys and few other columns
            if (len(table_info.foreign_keys) >= 2 and 
                len(table_info.columns) <= len(table_info.foreign_keys) + 2):
                
                referenced_tables = [fk.referenced_table for fk in table_info.foreign_keys]
                patterns['many_to_many'].append(f"{table} ({' <-> '.join(referenced_tables)})")
        
        logger.info("Identified access patterns for DynamoDB schema design")
        return patterns
    
    def get_database_summary(self) -> Dict[str, Any]:
        """
        Get a comprehensive summary of the database.
        
        Returns:
            Dictionary with database summary information
        """
        tables = self.get_tables()
        total_rows = 0
        table_summaries = []
        
        for table in tables:
            table_info = self.get_table_info(table)
            total_rows += table_info.row_count
            
            table_summaries.append({
                'name': table,
                'row_count': table_info.row_count,
                'column_count': len(table_info.columns),
                'has_foreign_keys': len(table_info.foreign_keys) > 0,
                'primary_key': table_info.primary_keys
            })
        
        relationships = self.analyze_relationships()
        access_patterns = self.identify_access_patterns()
        
        return {
            'database_path': self.database_path,
            'total_tables': len(tables),
            'total_rows': total_rows,
            'tables': table_summaries,
            'relationships': relationships,
            'access_patterns': access_patterns,
            'analysis_timestamp': __import__('datetime').datetime.now().isoformat()
        }
    
    def export_schema_analysis(self, output_file: str) -> None:
        """
        Export comprehensive schema analysis to a JSON file.
        
        Args:
            output_file: Path to output JSON file
        """
        import json
        
        analysis = self.get_database_summary()
        
        # Add detailed table information
        detailed_tables = {}
        for table in self.get_tables():
            table_info = self.get_table_info(table)
            detailed_tables[table] = {
                'columns': [
                    {
                        'name': col.name,
                        'type': col.data_type,
                        'nullable': col.nullable,
                        'primary_key': col.primary_key,
                        'foreign_key': col.foreign_key,
                        'default_value': col.default_value
                    }
                    for col in table_info.columns
                ],
                'foreign_keys': [
                    {
                        'column': fk.column,
                        'references': f"{fk.referenced_table}.{fk.referenced_column}"
                    }
                    for fk in table_info.foreign_keys
                ],
                'indexes': table_info.indexes,
                'row_count': table_info.row_count
            }
        
        analysis['detailed_tables'] = detailed_tables
        
        with open(output_file, 'w') as f:
            json.dump(analysis, f, indent=2)
        
        logger.info(f"Schema analysis exported to {output_file}")





