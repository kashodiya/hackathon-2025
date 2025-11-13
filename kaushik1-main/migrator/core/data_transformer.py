











"""
Data transformation engine for converting SQLite data to DynamoDB format.

This module handles the transformation of normalized relational data from SQLite
into denormalized NoSQL format optimized for DynamoDB access patterns.
"""

import sqlite3
import json
from typing import Dict, List, Any, Optional, Iterator, Tuple
from datetime import datetime
from decimal import Decimal

from migrator.core.sqlite_analyzer import SQLiteAnalyzer
from migrator.core.schema_designer import DynamoDBTableSchema
from migrator.utils.logger import get_logger

logger = get_logger(__name__)


class DataTransformer:
    """Transforms SQLite data into DynamoDB-optimized format."""
    
    def __init__(self, sqlite_analyzer: SQLiteAnalyzer, schemas: List[DynamoDBTableSchema]):
        """
        Initialize the data transformer.
        
        Args:
            sqlite_analyzer: Configured SQLiteAnalyzer instance
            schemas: List of DynamoDB table schemas to transform data for
        """
        self.analyzer = sqlite_analyzer
        self.schemas = {schema.table_name: schema for schema in schemas}
        self._lookup_cache = {}
    
    def transform_all_data(self) -> Iterator[Tuple[str, List[Dict[str, Any]]]]:
        """
        Transform all data for all schemas.
        
        Yields:
            Tuples of (table_name, batch_of_items)
        """
        for schema in self.schemas.values():
            logger.info(f"Starting transformation for {schema.table_name}")
            
            for batch in self.transform_table_data(schema):
                yield schema.table_name, batch
    
    def transform_table_data(self, schema: DynamoDBTableSchema, 
                           batch_size: int = 25, 
                           resume_from: Optional[Any] = None) -> Iterator[List[Dict[str, Any]]]:
        """
        Transform data for a specific DynamoDB table schema.
        
        Args:
            schema: DynamoDB table schema
            batch_size: Number of items per batch
            resume_from: Resume from this primary key value
            
        Yields:
            Batches of transformed items
        """
        transformer_method = getattr(self, f'_transform_{schema.table_name.replace("chinook_", "")}', None)
        
        if transformer_method:
            yield from transformer_method(schema, batch_size, resume_from)
        else:
            logger.warning(f"No transformer method found for {schema.table_name}")
    
    def _transform_artists(self, schema: DynamoDBTableSchema, 
                          batch_size: int, resume_from: Optional[Any]) -> Iterator[List[Dict[str, Any]]]:
        """Transform Artist table data."""
        conn = self.analyzer.get_connection()
        cursor = conn.cursor()
        
        # Build query with resume capability
        query = "SELECT ArtistId, Name FROM Artist"
        params = []
        
        if resume_from:
            query += " WHERE ArtistId > ?"
            params.append(resume_from)
        
        query += " ORDER BY ArtistId"
        
        cursor.execute(query, params)
        
        batch = []
        for row in cursor.fetchall():
            item = {
                'artist_id': row[0],
                'name': row[1] or 'Unknown Artist'
            }
            
            batch.append(item)
            
            if len(batch) >= batch_size:
                yield batch
                batch = []
        
        if batch:
            yield batch
    
    def _transform_albums(self, schema: DynamoDBTableSchema, 
                         batch_size: int, resume_from: Optional[Any]) -> Iterator[List[Dict[str, Any]]]:
        """Transform Album table data with artist denormalization."""
        conn = self.analyzer.get_connection()
        cursor = conn.cursor()
        
        # Join with Artist table for denormalization
        query = """
            SELECT a.AlbumId, a.Title, a.ArtistId, ar.Name as ArtistName
            FROM Album a
            LEFT JOIN Artist ar ON a.ArtistId = ar.ArtistId
        """
        params = []
        
        if resume_from:
            query += " WHERE a.AlbumId > ?"
            params.append(resume_from)
        
        query += " ORDER BY a.AlbumId"
        
        cursor.execute(query, params)
        
        batch = []
        for row in cursor.fetchall():
            item = {
                'album_id': row[0],
                'title': row[1] or 'Unknown Album',
                'artist_id': row[2],
                'artist_name': row[3] or 'Unknown Artist'
            }
            
            batch.append(item)
            
            if len(batch) >= batch_size:
                yield batch
                batch = []
        
        if batch:
            yield batch
    
    def _transform_tracks(self, schema: DynamoDBTableSchema, 
                         batch_size: int, resume_from: Optional[Any]) -> Iterator[List[Dict[str, Any]]]:
        """Transform Track table data with full denormalization."""
        conn = self.analyzer.get_connection()
        cursor = conn.cursor()
        
        # Complex join for full denormalization
        query = """
            SELECT 
                t.TrackId, t.Name, t.AlbumId, t.MediaTypeId, t.GenreId,
                t.Composer, t.Milliseconds, t.Bytes, t.UnitPrice,
                a.Title as AlbumTitle, ar.ArtistId, ar.Name as ArtistName,
                mt.Name as MediaType, g.Name as Genre
            FROM Track t
            LEFT JOIN Album a ON t.AlbumId = a.AlbumId
            LEFT JOIN Artist ar ON a.ArtistId = ar.ArtistId
            LEFT JOIN MediaType mt ON t.MediaTypeId = mt.MediaTypeId
            LEFT JOIN Genre g ON t.GenreId = g.GenreId
        """
        params = []
        
        if resume_from:
            query += " WHERE t.TrackId > ?"
            params.append(resume_from)
        
        query += " ORDER BY t.TrackId"
        
        cursor.execute(query, params)
        
        batch = []
        for row in cursor.fetchall():
            item = {
                'track_id': row[0],
                'name': row[1] or 'Unknown Track',
                'album_id': row[2],
                'album_title': row[9] or 'Unknown Album',
                'artist_id': row[10],
                'artist_name': row[11] or 'Unknown Artist',
                'media_type': row[12] or 'Unknown',
                'genre': row[13] or 'Unknown',
                'composer': row[5],
                'milliseconds': row[6] or 0,
                'bytes': row[7] or 0,
                'unit_price': float(row[8]) if row[8] else 0.0
            }
            
            batch.append(item)
            
            if len(batch) >= batch_size:
                yield batch
                batch = []
        
        if batch:
            yield batch
    
    def _transform_customers(self, schema: DynamoDBTableSchema, 
                           batch_size: int, resume_from: Optional[Any]) -> Iterator[List[Dict[str, Any]]]:
        """Transform Customer table data with employee denormalization."""
        conn = self.analyzer.get_connection()
        cursor = conn.cursor()
        
        # Join with Employee table for support rep info
        query = """
            SELECT 
                c.CustomerId, c.FirstName, c.LastName, c.Company, c.Address,
                c.City, c.State, c.Country, c.PostalCode, c.Phone, c.Fax,
                c.Email, c.SupportRepId,
                e.FirstName as RepFirstName, e.LastName as RepLastName
            FROM Customer c
            LEFT JOIN Employee e ON c.SupportRepId = e.EmployeeId
        """
        params = []
        
        if resume_from:
            query += " WHERE c.CustomerId > ?"
            params.append(resume_from)
        
        query += " ORDER BY c.CustomerId"
        
        cursor.execute(query, params)
        
        batch = []
        for row in cursor.fetchall():
            support_rep_name = None
            if row[13] and row[14]:
                support_rep_name = f"{row[13]} {row[14]}"
            
            item = {
                'customer_id': row[0],
                'first_name': row[1] or '',
                'last_name': row[2] or '',
                'email': row[11] or '',
                'company': row[3],
                'address': row[4],
                'city': row[5],
                'state': row[6],
                'country': row[7] or '',
                'postal_code': row[8],
                'phone': row[9],
                'fax': row[10],
                'support_rep_id': row[12],
                'support_rep_name': support_rep_name
            }
            
            batch.append(item)
            
            if len(batch) >= batch_size:
                yield batch
                batch = []
        
        if batch:
            yield batch
    
    def _transform_customer_orders(self, schema: DynamoDBTableSchema, 
                                 batch_size: int, resume_from: Optional[Any]) -> Iterator[List[Dict[str, Any]]]:
        """Transform Invoice and InvoiceLine data into customer orders."""
        conn = self.analyzer.get_connection()
        cursor = conn.cursor()
        
        # Get invoices with aggregated line items
        query = """
            SELECT 
                i.InvoiceId, i.CustomerId, i.InvoiceDate, i.BillingAddress,
                i.BillingCity, i.BillingState, i.BillingCountry, 
                i.BillingPostalCode, i.Total
            FROM Invoice i
        """
        params = []
        
        if resume_from:
            # For customer_orders, resume_from should be a tuple of (customer_id, invoice_date)
            if isinstance(resume_from, (list, tuple)) and len(resume_from) == 2:
                query += " WHERE (i.CustomerId > ? OR (i.CustomerId = ? AND i.InvoiceDate > ?))"
                params.extend([resume_from[0], resume_from[0], resume_from[1]])
            else:
                query += " WHERE i.InvoiceId > ?"
                params.append(resume_from)
        
        query += " ORDER BY i.CustomerId, i.InvoiceDate"
        
        cursor.execute(query, params)
        
        batch = []
        for invoice_row in cursor.fetchall():
            invoice_id = invoice_row[0]
            
            # Get line items for this invoice
            line_items_query = """
                SELECT il.TrackId, il.UnitPrice, il.Quantity, t.Name as TrackName
                FROM InvoiceLine il
                LEFT JOIN Track t ON il.TrackId = t.TrackId
                WHERE il.InvoiceId = ?
                ORDER BY il.InvoiceLineId
            """
            
            cursor.execute(line_items_query, (invoice_id,))
            line_items = []
            track_count = 0
            
            for line_row in cursor.fetchall():
                line_item = {
                    'track_id': line_row[0],
                    'track_name': line_row[3] or 'Unknown Track',
                    'unit_price': float(line_row[1]) if line_row[1] else 0.0,
                    'quantity': line_row[2] or 1
                }
                line_items.append(line_item)
                track_count += line_row[2] or 1
            
            item = {
                'customer_id': invoice_row[1],
                'invoice_date': invoice_row[2] or datetime.now().isoformat(),
                'invoice_id': invoice_id,
                'billing_address': invoice_row[3],
                'billing_city': invoice_row[4],
                'billing_state': invoice_row[5],
                'billing_country': invoice_row[6] or '',
                'billing_postal_code': invoice_row[7],
                'total': float(invoice_row[8]) if invoice_row[8] else 0.0,
                'line_items': json.dumps(line_items),
                'track_count': track_count
            }
            
            batch.append(item)
            
            if len(batch) >= batch_size:
                yield batch
                batch = []
        
        if batch:
            yield batch
    
    def _transform_playlist_tracks(self, schema: DynamoDBTableSchema, 
                                 batch_size: int, resume_from: Optional[Any]) -> Iterator[List[Dict[str, Any]]]:
        """Transform PlaylistTrack many-to-many relationship."""
        conn = self.analyzer.get_connection()
        cursor = conn.cursor()
        
        # Join all related tables for full denormalization
        query = """
            SELECT 
                pt.PlaylistId, pt.TrackId, p.Name as PlaylistName,
                t.Name as TrackName, t.Milliseconds,
                a.Title as AlbumTitle, ar.Name as ArtistName
            FROM PlaylistTrack pt
            LEFT JOIN Playlist p ON pt.PlaylistId = p.PlaylistId
            LEFT JOIN Track t ON pt.TrackId = t.TrackId
            LEFT JOIN Album a ON t.AlbumId = a.AlbumId
            LEFT JOIN Artist ar ON a.ArtistId = ar.ArtistId
        """
        params = []
        
        if resume_from:
            # For playlist_tracks, resume_from should be a tuple of (playlist_id, track_id)
            if isinstance(resume_from, (list, tuple)) and len(resume_from) == 2:
                query += " WHERE (pt.PlaylistId > ? OR (pt.PlaylistId = ? AND pt.TrackId > ?))"
                params.extend([resume_from[0], resume_from[0], resume_from[1]])
        
        query += " ORDER BY pt.PlaylistId, pt.TrackId"
        
        cursor.execute(query, params)
        
        batch = []
        for row in cursor.fetchall():
            item = {
                'playlist_id': row[0],
                'track_id': row[1],
                'playlist_name': row[2] or 'Unknown Playlist',
                'track_name': row[3] or 'Unknown Track',
                'track_duration': row[4] or 0,
                'album_title': row[5] or 'Unknown Album',
                'artist_name': row[6] or 'Unknown Artist'
            }
            
            batch.append(item)
            
            if len(batch) >= batch_size:
                yield batch
                batch = []
        
        if batch:
            yield batch
    
    def _transform_music_catalog(self, schema: DynamoDBTableSchema, 
                               batch_size: int, resume_from: Optional[Any]) -> Iterator[List[Dict[str, Any]]]:
        """Transform data into unified music catalog for search."""
        conn = self.analyzer.get_connection()
        cursor = conn.cursor()
        
        batch = []
        
        # Add artists to catalog
        cursor.execute("SELECT ArtistId, Name FROM Artist ORDER BY ArtistId")
        for row in cursor.fetchall():
            if resume_from and ('artist', self._normalize_search_key(row[1])) <= resume_from:
                continue
                
            item = {
                'entity_type': 'artist',
                'search_key': self._normalize_search_key(row[1] or 'unknown'),
                'entity_id': row[0],
                'display_name': row[1] or 'Unknown Artist',
                'metadata': json.dumps({
                    'type': 'artist',
                    'id': row[0]
                })
            }
            
            batch.append(item)
            
            if len(batch) >= batch_size:
                yield batch
                batch = []
        
        # Add albums to catalog
        cursor.execute("""
            SELECT a.AlbumId, a.Title, ar.Name as ArtistName
            FROM Album a
            LEFT JOIN Artist ar ON a.ArtistId = ar.ArtistId
            ORDER BY a.AlbumId
        """)
        
        for row in cursor.fetchall():
            if resume_from and ('album', self._normalize_search_key(row[1])) <= resume_from:
                continue
                
            item = {
                'entity_type': 'album',
                'search_key': self._normalize_search_key(row[1] or 'unknown'),
                'entity_id': row[0],
                'display_name': row[1] or 'Unknown Album',
                'metadata': json.dumps({
                    'type': 'album',
                    'id': row[0],
                    'artist_name': row[2] or 'Unknown Artist'
                })
            }
            
            batch.append(item)
            
            if len(batch) >= batch_size:
                yield batch
                batch = []
        
        # Add tracks to catalog
        cursor.execute("""
            SELECT t.TrackId, t.Name, ar.Name as ArtistName, a.Title as AlbumTitle
            FROM Track t
            LEFT JOIN Album a ON t.AlbumId = a.AlbumId
            LEFT JOIN Artist ar ON a.ArtistId = ar.ArtistId
            ORDER BY t.TrackId
        """)
        
        for row in cursor.fetchall():
            if resume_from and ('track', self._normalize_search_key(row[1])) <= resume_from:
                continue
                
            item = {
                'entity_type': 'track',
                'search_key': self._normalize_search_key(row[1] or 'unknown'),
                'entity_id': row[0],
                'display_name': row[1] or 'Unknown Track',
                'metadata': json.dumps({
                    'type': 'track',
                    'id': row[0],
                    'artist_name': row[2] or 'Unknown Artist',
                    'album_title': row[3] or 'Unknown Album'
                })
            }
            
            batch.append(item)
            
            if len(batch) >= batch_size:
                yield batch
                batch = []
        
        if batch:
            yield batch
    
    def _normalize_search_key(self, text: str) -> str:
        """
        Normalize text for search key.
        
        Args:
            text: Text to normalize
            
        Returns:
            Normalized search key
        """
        if not text:
            return 'unknown'
        
        # Convert to lowercase and remove special characters
        import re
        normalized = re.sub(r'[^a-zA-Z0-9\s]', '', text.lower())
        normalized = re.sub(r'\s+', ' ', normalized).strip()
        
        return normalized or 'unknown'
    
    def get_resume_key(self, table_name: str, item: Dict[str, Any]) -> Any:
        """
        Get the resume key for an item based on the table schema.
        
        Args:
            table_name: Name of the DynamoDB table
            item: Item data
            
        Returns:
            Resume key value(s)
        """
        schema = self.schemas.get(table_name)
        if not schema:
            return None
        
        # For single key tables
        if not schema.sort_key:
            return item.get(schema.partition_key)
        
        # For composite key tables
        partition_value = item.get(schema.partition_key)
        sort_value = item.get(schema.sort_key)
        
        return (partition_value, sort_value)
    
    def estimate_transformation_size(self, schema: DynamoDBTableSchema) -> int:
        """
        Estimate the number of items that will be generated for a schema.
        
        Args:
            schema: DynamoDB table schema
            
        Returns:
            Estimated number of items
        """
        if not schema.source_tables:
            return 0
        
        # For most tables, it's based on the primary source table
        primary_table = schema.source_tables[0]
        
        try:
            return self.analyzer.get_table_row_count(primary_table)
        except Exception as e:
            logger.warning(f"Could not estimate size for {schema.table_name}: {e}")
            return 0












