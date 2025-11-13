






"""
DynamoDB schema designer for optimal NoSQL data modeling.

This module analyzes SQLite schema and designs optimized DynamoDB tables
based on access patterns, relationships, and data characteristics.
"""

from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

from migrator.core.sqlite_analyzer import SQLiteAnalyzer, TableInfo
from migrator.utils.logger import get_logger

logger = get_logger(__name__)


class KeyType(Enum):
    """DynamoDB key types."""
    PARTITION = "HASH"
    SORT = "RANGE"


@dataclass
class DynamoDBAttribute:
    """DynamoDB attribute definition."""
    name: str
    type: str  # S, N, B
    key_type: Optional[KeyType] = None


@dataclass
class GlobalSecondaryIndex:
    """DynamoDB Global Secondary Index definition."""
    name: str
    partition_key: str
    sort_key: Optional[str] = None
    projection: str = "ALL"  # ALL, KEYS_ONLY, INCLUDE


@dataclass
class DynamoDBTableSchema:
    """Complete DynamoDB table schema definition."""
    table_name: str
    partition_key: str
    sort_key: Optional[str] = None
    attributes: List[DynamoDBAttribute] = None
    global_secondary_indexes: List[GlobalSecondaryIndex] = None
    source_tables: List[str] = None
    access_patterns: List[str] = None
    estimated_size: int = 0


class SchemaDesigner:
    """Designs optimal DynamoDB schemas from SQLite database analysis."""
    
    def __init__(self, sqlite_analyzer: SQLiteAnalyzer):
        """
        Initialize the schema designer.
        
        Args:
            sqlite_analyzer: Configured SQLiteAnalyzer instance
        """
        self.analyzer = sqlite_analyzer
        self.table_prefix = "chinook_"
    
    def design_schemas(self) -> List[DynamoDBTableSchema]:
        """
        Design complete DynamoDB schemas for the SQLite database.
        
        Returns:
            List of DynamoDB table schemas
        """
        logger.info("Starting DynamoDB schema design")
        
        # Analyze the source database
        db_summary = self.analyzer.get_database_summary()
        relationships = db_summary['relationships']
        access_patterns = db_summary['access_patterns']
        
        schemas = []
        
        # Design schemas based on different strategies
        schemas.extend(self._design_entity_tables())
        schemas.extend(self._design_aggregation_tables())
        schemas.extend(self._design_search_tables())
        
        logger.info(f"Designed {len(schemas)} DynamoDB table schemas")
        return schemas
    
    def _design_entity_tables(self) -> List[DynamoDBTableSchema]:
        """Design entity-based tables for core business objects."""
        schemas = []
        
        # Artists table - Simple entity with albums
        schemas.append(DynamoDBTableSchema(
            table_name=f"{self.table_prefix}artists",
            partition_key="artist_id",
            attributes=[
                DynamoDBAttribute("artist_id", "N", KeyType.PARTITION),
                DynamoDBAttribute("name", "S"),
            ],
            global_secondary_indexes=[
                GlobalSecondaryIndex("name-index", "name")
            ],
            source_tables=["Artist"],
            access_patterns=[
                "Get artist by ID",
                "Search artists by name",
                "List all artists"
            ],
            estimated_size=self.analyzer.get_table_row_count("Artist")
        ))
        
        # Albums table - Entity with artist relationship
        schemas.append(DynamoDBTableSchema(
            table_name=f"{self.table_prefix}albums",
            partition_key="album_id",
            attributes=[
                DynamoDBAttribute("album_id", "N", KeyType.PARTITION),
                DynamoDBAttribute("title", "S"),
                DynamoDBAttribute("artist_id", "N"),
                DynamoDBAttribute("artist_name", "S"),  # Denormalized
            ],
            global_secondary_indexes=[
                GlobalSecondaryIndex("artist-index", "artist_id", "title"),
                GlobalSecondaryIndex("title-index", "title")
            ],
            source_tables=["Album", "Artist"],
            access_patterns=[
                "Get album by ID",
                "Get albums by artist",
                "Search albums by title",
                "List all albums"
            ],
            estimated_size=self.analyzer.get_table_row_count("Album")
        ))
        
        # Tracks table - Core entity with rich metadata
        schemas.append(DynamoDBTableSchema(
            table_name=f"{self.table_prefix}tracks",
            partition_key="track_id",
            attributes=[
                DynamoDBAttribute("track_id", "N", KeyType.PARTITION),
                DynamoDBAttribute("name", "S"),
                DynamoDBAttribute("album_id", "N"),
                DynamoDBAttribute("album_title", "S"),  # Denormalized
                DynamoDBAttribute("artist_id", "N"),
                DynamoDBAttribute("artist_name", "S"),  # Denormalized
                DynamoDBAttribute("media_type", "S"),
                DynamoDBAttribute("genre", "S"),
                DynamoDBAttribute("composer", "S"),
                DynamoDBAttribute("milliseconds", "N"),
                DynamoDBAttribute("bytes", "N"),
                DynamoDBAttribute("unit_price", "N"),
            ],
            global_secondary_indexes=[
                GlobalSecondaryIndex("album-index", "album_id", "track_id"),
                GlobalSecondaryIndex("artist-index", "artist_id", "track_id"),
                GlobalSecondaryIndex("genre-index", "genre", "track_id"),
                GlobalSecondaryIndex("name-index", "name")
            ],
            source_tables=["Track", "Album", "Artist", "MediaType", "Genre"],
            access_patterns=[
                "Get track by ID",
                "Get tracks by album",
                "Get tracks by artist",
                "Get tracks by genre",
                "Search tracks by name",
                "Browse tracks by various criteria"
            ],
            estimated_size=self.analyzer.get_table_row_count("Track")
        ))
        
        # Customers table - User entity with profile data
        schemas.append(DynamoDBTableSchema(
            table_name=f"{self.table_prefix}customers",
            partition_key="customer_id",
            attributes=[
                DynamoDBAttribute("customer_id", "N", KeyType.PARTITION),
                DynamoDBAttribute("first_name", "S"),
                DynamoDBAttribute("last_name", "S"),
                DynamoDBAttribute("email", "S"),
                DynamoDBAttribute("company", "S"),
                DynamoDBAttribute("address", "S"),
                DynamoDBAttribute("city", "S"),
                DynamoDBAttribute("state", "S"),
                DynamoDBAttribute("country", "S"),
                DynamoDBAttribute("postal_code", "S"),
                DynamoDBAttribute("phone", "S"),
                DynamoDBAttribute("fax", "S"),
                DynamoDBAttribute("support_rep_id", "N"),
                DynamoDBAttribute("support_rep_name", "S"),  # Denormalized
            ],
            global_secondary_indexes=[
                GlobalSecondaryIndex("email-index", "email"),
                GlobalSecondaryIndex("country-index", "country", "customer_id"),
                GlobalSecondaryIndex("support-rep-index", "support_rep_id", "customer_id")
            ],
            source_tables=["Customer", "Employee"],
            access_patterns=[
                "Get customer by ID",
                "Get customer by email",
                "Get customers by country",
                "Get customers by support rep",
                "Search customers"
            ],
            estimated_size=self.analyzer.get_table_row_count("Customer")
        ))
        
        return schemas
    
    def _design_aggregation_tables(self) -> List[DynamoDBTableSchema]:
        """Design aggregation tables for complex queries and reporting."""
        schemas = []
        
        # Customer Orders - Aggregated invoice and line item data
        schemas.append(DynamoDBTableSchema(
            table_name=f"{self.table_prefix}customer_orders",
            partition_key="customer_id",
            sort_key="invoice_date",
            attributes=[
                DynamoDBAttribute("customer_id", "N", KeyType.PARTITION),
                DynamoDBAttribute("invoice_date", "S", KeyType.SORT),
                DynamoDBAttribute("invoice_id", "N"),
                DynamoDBAttribute("billing_address", "S"),
                DynamoDBAttribute("billing_city", "S"),
                DynamoDBAttribute("billing_state", "S"),
                DynamoDBAttribute("billing_country", "S"),
                DynamoDBAttribute("billing_postal_code", "S"),
                DynamoDBAttribute("total", "N"),
                DynamoDBAttribute("line_items", "S"),  # JSON string of line items
                DynamoDBAttribute("track_count", "N"),
            ],
            global_secondary_indexes=[
                GlobalSecondaryIndex("invoice-id-index", "invoice_id"),
                GlobalSecondaryIndex("date-index", "invoice_date", "customer_id"),
                GlobalSecondaryIndex("country-date-index", "billing_country", "invoice_date")
            ],
            source_tables=["Invoice", "InvoiceLine", "Track", "Customer"],
            access_patterns=[
                "Get customer order history",
                "Get order by invoice ID",
                "Get orders by date range",
                "Get orders by country and date",
                "Customer purchase analytics"
            ],
            estimated_size=self.analyzer.get_table_row_count("Invoice")
        ))
        
        # Playlist Tracks - Many-to-many relationship optimized for access
        schemas.append(DynamoDBTableSchema(
            table_name=f"{self.table_prefix}playlist_tracks",
            partition_key="playlist_id",
            sort_key="track_id",
            attributes=[
                DynamoDBAttribute("playlist_id", "N", KeyType.PARTITION),
                DynamoDBAttribute("track_id", "N", KeyType.SORT),
                DynamoDBAttribute("playlist_name", "S"),  # Denormalized
                DynamoDBAttribute("track_name", "S"),  # Denormalized
                DynamoDBAttribute("artist_name", "S"),  # Denormalized
                DynamoDBAttribute("album_title", "S"),  # Denormalized
                DynamoDBAttribute("track_duration", "N"),  # Denormalized
            ],
            global_secondary_indexes=[
                GlobalSecondaryIndex("track-playlists-index", "track_id", "playlist_id")
            ],
            source_tables=["Playlist", "PlaylistTrack", "Track", "Album", "Artist"],
            access_patterns=[
                "Get tracks in playlist",
                "Get playlists containing track",
                "Playlist management operations"
            ],
            estimated_size=self.analyzer.get_table_row_count("PlaylistTrack")
        ))
        
        return schemas
    
    def _design_search_tables(self) -> List[DynamoDBTableSchema]:
        """Design tables optimized for search and discovery."""
        schemas = []
        
        # Music Catalog - Unified search across all music entities
        schemas.append(DynamoDBTableSchema(
            table_name=f"{self.table_prefix}music_catalog",
            partition_key="entity_type",
            sort_key="search_key",
            attributes=[
                DynamoDBAttribute("entity_type", "S", KeyType.PARTITION),  # artist, album, track
                DynamoDBAttribute("search_key", "S", KeyType.SORT),  # normalized name for sorting
                DynamoDBAttribute("entity_id", "N"),
                DynamoDBAttribute("display_name", "S"),
                DynamoDBAttribute("metadata", "S"),  # JSON with additional info
            ],
            global_secondary_indexes=[
                GlobalSecondaryIndex("entity-id-index", "entity_id"),
                GlobalSecondaryIndex("display-name-index", "display_name")
            ],
            source_tables=["Artist", "Album", "Track"],
            access_patterns=[
                "Search across all music entities",
                "Browse by entity type",
                "Autocomplete functionality",
                "Unified music discovery"
            ],
            estimated_size=(
                self.analyzer.get_table_row_count("Artist") +
                self.analyzer.get_table_row_count("Album") +
                self.analyzer.get_table_row_count("Track")
            )
        ))
        
        return schemas
    
    def _get_dynamodb_type(self, sqlite_type: str) -> str:
        """
        Convert SQLite data type to DynamoDB attribute type.
        
        Args:
            sqlite_type: SQLite column type
            
        Returns:
            DynamoDB attribute type (S, N, B)
        """
        sqlite_type = sqlite_type.upper()
        
        if sqlite_type in ['INTEGER', 'REAL', 'NUMERIC']:
            return 'N'
        elif sqlite_type in ['BLOB']:
            return 'B'
        else:
            return 'S'  # Default to string for TEXT, VARCHAR, etc.
    
    def generate_table_definitions(self, schemas: List[DynamoDBTableSchema]) -> Dict[str, Dict[str, Any]]:
        """
        Generate AWS DynamoDB table definitions from schemas.
        
        Args:
            schemas: List of DynamoDB table schemas
            
        Returns:
            Dictionary of table definitions ready for AWS API
        """
        table_definitions = {}
        
        for schema in schemas:
            # Build attribute definitions
            attribute_definitions = []
            key_schema = []
            
            # Add partition key
            attribute_definitions.append({
                'AttributeName': schema.partition_key,
                'AttributeType': next(
                    attr.type for attr in schema.attributes 
                    if attr.name == schema.partition_key
                )
            })
            key_schema.append({
                'AttributeName': schema.partition_key,
                'KeyType': 'HASH'
            })
            
            # Add sort key if present
            if schema.sort_key:
                attribute_definitions.append({
                    'AttributeName': schema.sort_key,
                    'AttributeType': next(
                        attr.type for attr in schema.attributes 
                        if attr.name == schema.sort_key
                    )
                })
                key_schema.append({
                    'AttributeName': schema.sort_key,
                    'KeyType': 'RANGE'
                })
            
            # Build GSI definitions
            global_secondary_indexes = []
            if schema.global_secondary_indexes:
                for gsi in schema.global_secondary_indexes:
                    gsi_def = {
                        'IndexName': gsi.name,
                        'KeySchema': [
                            {
                                'AttributeName': gsi.partition_key,
                                'KeyType': 'HASH'
                            }
                        ],
                        'Projection': {'ProjectionType': gsi.projection},
                        'ProvisionedThroughput': {
                            'ReadCapacityUnits': 5,
                            'WriteCapacityUnits': 5
                        }
                    }
                    
                    # Add GSI partition key to attribute definitions if not already present
                    if not any(attr['AttributeName'] == gsi.partition_key for attr in attribute_definitions):
                        # Find the attribute type from schema
                        attr_type = next(
                            (attr.type for attr in schema.attributes if attr.name == gsi.partition_key),
                            'S'  # Default to string
                        )
                        attribute_definitions.append({
                            'AttributeName': gsi.partition_key,
                            'AttributeType': attr_type
                        })
                    
                    # Add sort key if present
                    if gsi.sort_key:
                        gsi_def['KeySchema'].append({
                            'AttributeName': gsi.sort_key,
                            'KeyType': 'RANGE'
                        })
                        
                        # Add GSI sort key to attribute definitions if not already present
                        if not any(attr['AttributeName'] == gsi.sort_key for attr in attribute_definitions):
                            attr_type = next(
                                (attr.type for attr in schema.attributes if attr.name == gsi.sort_key),
                                'S'  # Default to string
                            )
                            attribute_definitions.append({
                                'AttributeName': gsi.sort_key,
                                'AttributeType': attr_type
                            })
                    
                    global_secondary_indexes.append(gsi_def)
            
            # Build complete table definition
            table_def = {
                'TableName': schema.table_name,
                'KeySchema': key_schema,
                'AttributeDefinitions': attribute_definitions,
                'BillingMode': 'PROVISIONED',
                'ProvisionedThroughput': {
                    'ReadCapacityUnits': 5,
                    'WriteCapacityUnits': 5
                }
            }
            
            if global_secondary_indexes:
                table_def['GlobalSecondaryIndexes'] = global_secondary_indexes
            
            table_definitions[schema.table_name] = table_def
        
        logger.info(f"Generated {len(table_definitions)} DynamoDB table definitions")
        return table_definitions
    
    def export_schema_design(self, schemas: List[DynamoDBTableSchema], output_file: str) -> None:
        """
        Export schema design to a JSON file.
        
        Args:
            schemas: List of DynamoDB table schemas
            output_file: Path to output JSON file
        """
        import json
        from datetime import datetime
        
        export_data = {
            'metadata': {
                'generated_at': datetime.now().isoformat(),
                'source_database': self.analyzer.database_path,
                'total_schemas': len(schemas)
            },
            'schemas': []
        }
        
        for schema in schemas:
            schema_data = {
                'table_name': schema.table_name,
                'partition_key': schema.partition_key,
                'sort_key': schema.sort_key,
                'attributes': [
                    {
                        'name': attr.name,
                        'type': attr.type,
                        'key_type': attr.key_type.value if attr.key_type else None
                    }
                    for attr in schema.attributes
                ],
                'global_secondary_indexes': [
                    {
                        'name': gsi.name,
                        'partition_key': gsi.partition_key,
                        'sort_key': gsi.sort_key,
                        'projection': gsi.projection
                    }
                    for gsi in (schema.global_secondary_indexes or [])
                ],
                'source_tables': schema.source_tables,
                'access_patterns': schema.access_patterns,
                'estimated_size': schema.estimated_size
            }
            
            export_data['schemas'].append(schema_data)
        
        with open(output_file, 'w') as f:
            json.dump(export_data, f, indent=2)
        
        logger.info(f"Schema design exported to {output_file}")







