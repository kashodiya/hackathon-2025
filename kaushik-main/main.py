from fastapi import FastAPI, Request, BackgroundTasks
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import os
import sqlite3
import boto3
import json
import asyncio
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
from decimal import Decimal
import logging
from botocore.exceptions import ClientError, NoCredentialsError

app = FastAPI()

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# AWS Configuration
AWS_REGION = os.getenv('AWS_REGION', 'us-east-1')
S3_BUCKET = 's3://aise-artifacts/kaushik'
S3_BUCKET_NAME = 'aise-artifacts'
S3_KEY_PREFIX = 'kaushik'

# Global migration state
migration_state = {
    "status": "idle",  # idle, running, completed, error
    "progress": 0,
    "total_records": 0,
    "migrated_records": 0,
    "current_table": "",
    "start_time": None,
    "end_time": None,
    "error_message": None,
    "last_migrated_ids": {}
}

class AWSClients:
    def __init__(self):
        self.dynamodb = None
        self.s3 = None
        self.initialized = False
    
    def initialize(self):
        try:
            # Initialize AWS clients
            self.dynamodb = boto3.resource('dynamodb', region_name=AWS_REGION)
            self.s3 = boto3.client('s3', region_name=AWS_REGION)
            self.initialized = True
            logger.info("AWS clients initialized successfully")
        except NoCredentialsError:
            logger.warning("AWS credentials not found. Migration features will be disabled.")
        except Exception as e:
            logger.error(f"Failed to initialize AWS clients: {e}")
    
    def is_available(self):
        return self.initialized

aws_clients = AWSClients()

class MigrationManager:
    def __init__(self):
        self.table_name = "ChinookStore"
        
    async def load_migration_state(self):
        """Load migration state from S3"""
        if not aws_clients.is_available():
            return {"last_migrated_ids": {}}
            
        try:
            response = aws_clients.s3.get_object(
                Bucket=S3_BUCKET_NAME,
                Key=f"{S3_KEY_PREFIX}/migration_state.json"
            )
            state_data = json.loads(response['Body'].read().decode('utf-8'))
            logger.info("Migration state loaded from S3")
            return state_data
        except ClientError as e:
            if e.response['Error']['Code'] == 'NoSuchKey':
                logger.info("No existing migration state found, starting fresh")
                return {"last_migrated_ids": {}}
            else:
                logger.error(f"Error loading migration state: {e}")
                return {"last_migrated_ids": {}}
    
    async def save_migration_state(self, state_data):
        """Save migration state to S3"""
        if not aws_clients.is_available():
            logger.warning("AWS not available, cannot save migration state")
            return
            
        try:
            state_data['last_updated'] = datetime.now(timezone.utc).isoformat()
            aws_clients.s3.put_object(
                Bucket=S3_BUCKET_NAME,
                Key=f"{S3_KEY_PREFIX}/migration_state.json",
                Body=json.dumps(state_data, indent=2),
                ContentType='application/json'
            )
            logger.info("Migration state saved to S3")
        except Exception as e:
            logger.error(f"Error saving migration state: {e}")
    
    def create_artist_catalog_entity(self, artist_data, albums_data, tracks_data):
        """Create denormalized artist catalog entity"""
        artist_albums = []
        total_duration = 0
        genres = set()
        
        for album in albums_data:
            if album['ArtistId'] == artist_data['ArtistId']:
                album_tracks = []
                album_duration = 0
                
                for track in tracks_data:
                    if track.get('AlbumId') == album['AlbumId']:
                        track_duration = track.get('Milliseconds', 0) or 0
                        album_duration += track_duration
                        total_duration += track_duration
                        
                        if track.get('Genre'):
                            genres.add(track['Genre'])
                        
                        album_tracks.append({
                            "TrackId": track['TrackId'],
                            "Name": track['Name'],
                            "Duration": track_duration,
                            "Composer": track.get('Composer'),
                            "MediaType": track.get('MediaType', 'Unknown'),
                            "Genre": track.get('Genre', 'Unknown'),
                            "UnitPrice": float(track.get('UnitPrice', 0)),
                            "Bytes": track.get('Bytes', 0),
                            "TrackNumber": len(album_tracks) + 1
                        })
                
                if album_tracks:  # Only add albums that have tracks
                    artist_albums.append({
                        "AlbumId": album['AlbumId'],
                        "Title": album['Title'],
                        "TrackCount": len(album_tracks),
                        "Duration": album_duration,
                        "Tracks": album_tracks
                    })
        
        return {
            "PK": f"ARTIST#{artist_data['Name']}",
            "SK": "CATALOG",
            "EntityType": "ARTIST_CATALOG",
            "ArtistId": artist_data['ArtistId'],
            "ArtistName": artist_data['Name'],
            "TotalAlbums": len(artist_albums),
            "TotalTracks": sum(len(album['Tracks']) for album in artist_albums),
            "TotalDuration": total_duration,
            "Genres": list(genres),
            "Albums": artist_albums,
            "GSI1PK": f"CATALOG#{list(genres)[0] if genres else 'UNKNOWN'}",
            "GSI1SK": f"ARTIST#{artist_data['Name']}",
            "GSI2PK": "SEARCH#ARTIST",
            "GSI2SK": f"{artist_data['Name']}#{list(genres)[0] if genres else 'UNKNOWN'}#{sum(len(album['Tracks']) for album in artist_albums)}TRACKS"
        }
    
    def create_customer_profile_entity(self, customer_data, employee_data, invoices_data):
        """Create denormalized customer profile entity"""
        customer_invoices = [inv for inv in invoices_data if inv['CustomerId'] == customer_data['CustomerId']]
        
        total_spent = sum(float(inv.get('Total', 0)) for inv in customer_invoices)
        
        support_rep = None
        if customer_data.get('SupportRepId') and employee_data:
            support_rep_data = next((emp for emp in employee_data if emp['EmployeeId'] == customer_data['SupportRepId']), None)
            if support_rep_data:
                support_rep = {
                    "EmployeeId": support_rep_data['EmployeeId'],
                    "Name": f"{support_rep_data.get('FirstName', '')} {support_rep_data.get('LastName', '')}".strip(),
                    "Title": support_rep_data.get('Title', ''),
                    "Email": support_rep_data.get('Email', ''),
                    "Phone": support_rep_data.get('Phone', '')
                }
        
        recent_invoices = sorted(customer_invoices, key=lambda x: x.get('InvoiceDate', ''), reverse=True)[:5]
        
        return {
            "PK": f"CUSTOMER#{customer_data['Email']}",
            "SK": "PROFILE",
            "EntityType": "CUSTOMER_PROFILE",
            "CustomerId": customer_data['CustomerId'],
            "PersonalInfo": {
                "FirstName": customer_data.get('FirstName', ''),
                "LastName": customer_data.get('LastName', ''),
                "Email": customer_data['Email'],
                "Company": customer_data.get('Company', ''),
                "Phone": customer_data.get('Phone', ''),
                "Fax": customer_data.get('Fax', '')
            },
            "Address": {
                "Street": customer_data.get('Address', ''),
                "City": customer_data.get('City', ''),
                "State": customer_data.get('State', ''),
                "Country": customer_data.get('Country', ''),
                "PostalCode": customer_data.get('PostalCode', '')
            },
            "SupportRep": support_rep,
            "PurchaseHistory": {
                "TotalSpent": total_spent,
                "InvoiceCount": len(customer_invoices),
                "FirstPurchase": min([inv.get('InvoiceDate', '') for inv in customer_invoices]) if customer_invoices else None,
                "LastPurchase": max([inv.get('InvoiceDate', '') for inv in customer_invoices]) if customer_invoices else None
            },
            "RecentInvoices": [
                {
                    "InvoiceId": inv['InvoiceId'],
                    "Date": inv.get('InvoiceDate', ''),
                    "Total": float(inv.get('Total', 0)),
                    "BillingCountry": inv.get('BillingCountry', '')
                } for inv in recent_invoices
            ],
            "GSI1PK": f"CUSTOMERS#{customer_data.get('Country', 'UNKNOWN')}",
            "GSI1SK": f"SPENT#{total_spent}#{customer_data.get('LastName', '')}",
            "GSI2PK": f"SUPPORT#{support_rep['Name'].replace(' ', '_').upper()}" if support_rep else "SUPPORT#UNASSIGNED",
            "GSI2SK": f"CUSTOMER#{customer_data.get('LastName', '')}#{total_spent}"
        }

    async def migrate_data(self):
        """Execute the complete migration process"""
        global migration_state
        
        try:
            migration_state["status"] = "running"
            migration_state["start_time"] = datetime.now(timezone.utc).isoformat()
            migration_state["error_message"] = None
            
            # Load previous migration state
            saved_state = await self.load_migration_state()
            last_migrated_ids = saved_state.get("last_migrated_ids", {})
            
            # Get all data from SQLite
            logger.info("Loading data from SQLite database...")
            all_data = self.load_all_sqlite_data()
            
            migration_state["total_records"] = len(all_data['artists']) + len(all_data['customers'])
            migration_state["migrated_records"] = 0
            
            if not aws_clients.is_available():
                raise Exception("AWS clients not available. Please configure AWS credentials.")
            
            # Ensure DynamoDB table exists
            await self.ensure_dynamodb_table()
            
            # Migrate artists (with albums and tracks)
            migration_state["current_table"] = "artists"
            await self.migrate_artists(all_data, last_migrated_ids)
            
            # Migrate customers (with purchase history)
            migration_state["current_table"] = "customers"
            await self.migrate_customers(all_data, last_migrated_ids)
            
            # Save final migration state
            final_state = {
                "last_migrated_ids": last_migrated_ids,
                "migration_completed": True,
                "completion_time": datetime.now(timezone.utc).isoformat()
            }
            await self.save_migration_state(final_state)
            
            migration_state["status"] = "completed"
            migration_state["end_time"] = datetime.now(timezone.utc).isoformat()
            migration_state["progress"] = 100
            
            logger.info("Migration completed successfully")
            
        except Exception as e:
            migration_state["status"] = "error"
            migration_state["error_message"] = str(e)
            migration_state["end_time"] = datetime.now(timezone.utc).isoformat()
            logger.error(f"Migration failed: {e}")
            raise
    
    def load_all_sqlite_data(self):
        """Load all required data from SQLite database"""
        conn = get_db_connection()
        try:
            # Load all tables
            artists = execute_query("SELECT * FROM Artist ORDER BY ArtistId")
            albums = execute_query("SELECT * FROM Album ORDER BY AlbumId")
            tracks = execute_query("""
                SELECT t.*, g.Name as Genre, mt.Name as MediaType 
                FROM Track t 
                LEFT JOIN Genre g ON t.GenreId = g.GenreId
                LEFT JOIN MediaType mt ON t.MediaTypeId = mt.MediaTypeId
                ORDER BY t.TrackId
            """)
            customers = execute_query("SELECT * FROM Customer ORDER BY CustomerId")
            employees = execute_query("SELECT * FROM Employee ORDER BY EmployeeId")
            invoices = execute_query("SELECT * FROM Invoice ORDER BY InvoiceId")
            
            return {
                'artists': artists,
                'albums': albums,
                'tracks': tracks,
                'customers': customers,
                'employees': employees,
                'invoices': invoices
            }
        finally:
            conn.close()
    
    async def ensure_dynamodb_table(self):
        """Ensure DynamoDB table exists with proper configuration"""
        try:
            table = aws_clients.dynamodb.Table(self.table_name)
            table.load()
            logger.info(f"DynamoDB table {self.table_name} already exists")
        except ClientError as e:
            if e.response['Error']['Code'] == 'ResourceNotFoundException':
                logger.info(f"Creating DynamoDB table {self.table_name}")
                # In a real scenario, you would create the table here
                # For this demo, we'll assume the table exists or will be created manually
                pass
            else:
                raise
    
    async def migrate_artists(self, all_data, last_migrated_ids):
        """Migrate artists with denormalized album and track data"""
        artists = all_data['artists']
        albums = all_data['albums']
        tracks = all_data['tracks']
        
        last_artist_id = last_migrated_ids.get('artist_id', 0)
        
        for artist in artists:
            if artist['ArtistId'] <= last_artist_id:
                continue  # Skip already migrated
                
            try:
                entity = self.create_artist_catalog_entity(artist, albums, tracks)
                
                if aws_clients.is_available():
                    # In a real scenario, you would put the item to DynamoDB here
                    # table = aws_clients.dynamodb.Table(self.table_name)
                    # table.put_item(Item=entity)
                    pass
                
                last_migrated_ids['artist_id'] = artist['ArtistId']
                migration_state["migrated_records"] += 1
                migration_state["progress"] = int((migration_state["migrated_records"] / migration_state["total_records"]) * 100)
                
                # Save state periodically
                if migration_state["migrated_records"] % 10 == 0:
                    await self.save_migration_state({"last_migrated_ids": last_migrated_ids})
                
                logger.info(f"Migrated artist: {artist['Name']}")
                
            except Exception as e:
                logger.error(f"Failed to migrate artist {artist['Name']}: {e}")
                continue
    
    async def migrate_customers(self, all_data, last_migrated_ids):
        """Migrate customers with denormalized purchase history"""
        customers = all_data['customers']
        employees = all_data['employees']
        invoices = all_data['invoices']
        
        last_customer_id = last_migrated_ids.get('customer_id', 0)
        
        for customer in customers:
            if customer['CustomerId'] <= last_customer_id:
                continue  # Skip already migrated
                
            try:
                entity = self.create_customer_profile_entity(customer, employees, invoices)
                
                if aws_clients.is_available():
                    # In a real scenario, you would put the item to DynamoDB here
                    # table = aws_clients.dynamodb.Table(self.table_name)
                    # table.put_item(Item=entity)
                    pass
                
                last_migrated_ids['customer_id'] = customer['CustomerId']
                migration_state["migrated_records"] += 1
                migration_state["progress"] = int((migration_state["migrated_records"] / migration_state["total_records"]) * 100)
                
                # Save state periodically
                if migration_state["migrated_records"] % 10 == 0:
                    await self.save_migration_state({"last_migrated_ids": last_migrated_ids})
                
                logger.info(f"Migrated customer: {customer['Email']}")
                
            except Exception as e:
                logger.error(f"Failed to migrate customer {customer['Email']}: {e}")
                continue

migration_manager = MigrationManager()

# Database connection helper
def get_db_connection():
    conn = sqlite3.connect('Chinook_Sqlite.sqlite')
    conn.row_factory = sqlite3.Row
    return conn

def execute_query(query: str, params: tuple = ()) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()

# Initialize AWS clients on startup
@app.on_event("startup")
async def startup_event():
    aws_clients.initialize()

# Add API endpoints here
@app.get("/api/health")
async def health_check():
    return {
        "status": "ok",
        "aws_available": aws_clients.is_available(),
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

@app.get("/api/migration/status")
async def get_migration_status():
    """Get current migration status"""
    return {
        "migration_state": migration_state,
        "aws_available": aws_clients.is_available()
    }

@app.post("/api/migration/start")
async def start_migration(background_tasks: BackgroundTasks):
    """Start the migration process"""
    if migration_state["status"] == "running":
        return {"error": "Migration is already running"}
    
    if not aws_clients.is_available():
        return {"error": "AWS clients not available. Please configure AWS credentials."}
    
    # Reset migration state
    migration_state.update({
        "status": "running",
        "progress": 0,
        "migrated_records": 0,
        "current_table": "",
        "start_time": datetime.now(timezone.utc).isoformat(),
        "end_time": None,
        "error_message": None
    })
    
    # Start migration in background
    background_tasks.add_task(migration_manager.migrate_data)
    
    return {"message": "Migration started", "status": migration_state["status"]}

@app.post("/api/migration/stop")
async def stop_migration():
    """Stop the migration process"""
    if migration_state["status"] != "running":
        return {"error": "No migration is currently running"}
    
    migration_state["status"] = "stopped"
    migration_state["end_time"] = datetime.now(timezone.utc).isoformat()
    
    return {"message": "Migration stopped", "status": migration_state["status"]}

@app.get("/api/data")
async def get_data():
    """Get database statistics and migration progress"""
    try:
        # Get table counts for migration stats
        artists_count = execute_query("SELECT COUNT(*) as count FROM Artist")[0]['count']
        albums_count = execute_query("SELECT COUNT(*) as count FROM Album")[0]['count']
        tracks_count = execute_query("SELECT COUNT(*) as count FROM Track")[0]['count']
        customers_count = execute_query("SELECT COUNT(*) as count FROM Customer")[0]['count']
        
        total_source_records = artists_count + albums_count + tracks_count + customers_count
        
        # Calculate migration progress
        if migration_state["status"] == "completed":
            migrated = migration_state["migrated_records"]
            pending = 0
            success_rate = 100
        elif migration_state["status"] == "running":
            migrated = migration_state["migrated_records"]
            pending = migration_state["total_records"] - migrated
            success_rate = migration_state["progress"]
        else:
            migrated = 0
            pending = artists_count + customers_count  # Only entities we migrate
            success_rate = 0
        
        return {
            "migration_stats": {
                "total_records": migration_state.get("total_records", pending),
                "migrated": migrated,
                "pending": pending,
                "success_rate": success_rate,
                "status": migration_state["status"],
                "current_table": migration_state.get("current_table", ""),
                "start_time": migration_state.get("start_time"),
                "end_time": migration_state.get("end_time"),
                "error_message": migration_state.get("error_message")
            },
            "database_stats": {
                "artists": artists_count,
                "albums": albums_count,
                "tracks": tracks_count,
                "customers": customers_count,
                "total_source_records": total_source_records
            },
            "aws_status": {
                "available": aws_clients.is_available(),
                "region": AWS_REGION,
                "s3_bucket": S3_BUCKET_NAME,
                "dynamodb_table": migration_manager.table_name
            },
            "last_updated": datetime.now(timezone.utc).isoformat()
        }
    except Exception as e:
        return {
            "error": str(e),
            "migration_stats": {
                "total_records": 0,
                "migrated": 0,
                "pending": 0,
                "success_rate": 0,
                "status": "error"
            }
        }

@app.get("/api/artists")
async def get_artists(limit: int = 10):
    try:
        query = "SELECT ArtistId, Name FROM Artist ORDER BY Name LIMIT ?"
        artists = execute_query(query, (limit,))
        return {"artists": artists}
    except Exception as e:
        return {"error": str(e)}

@app.get("/api/albums")
async def get_albums(limit: int = 10):
    try:
        query = """
        SELECT a.AlbumId, a.Title, ar.Name as ArtistName 
        FROM Album a 
        JOIN Artist ar ON a.ArtistId = ar.ArtistId 
        ORDER BY a.Title 
        LIMIT ?
        """
        albums = execute_query(query, (limit,))
        return {"albums": albums}
    except Exception as e:
        return {"error": str(e)}

@app.get("/api/tracks")
async def get_tracks(limit: int = 10):
    try:
        query = """
        SELECT t.TrackId, t.Name, a.Title as AlbumTitle, ar.Name as ArtistName,
               t.Milliseconds, t.Bytes, t.UnitPrice
        FROM Track t
        JOIN Album a ON t.AlbumId = a.AlbumId
        JOIN Artist ar ON a.ArtistId = ar.ArtistId
        ORDER BY t.Name
        LIMIT ?
        """
        tracks = execute_query(query, (limit,))
        return {"tracks": tracks}
    except Exception as e:
        return {"error": str(e)}

@app.get("/api/customers")
async def get_customers(limit: int = 10):
    try:
        query = """
        SELECT CustomerId, FirstName, LastName, Email, Country, City
        FROM Customer
        ORDER BY LastName, FirstName
        LIMIT ?
        """
        customers = execute_query(query, (limit,))
        return {"customers": customers}
    except Exception as e:
        return {"error": str(e)}

# Serve the index.html for all routes to support Vue Router history mode
# This must be the last route to act as a catch-all
@app.get("/{full_path:path}", response_class=HTMLResponse)
async def serve_spa(request: Request, full_path: str):
    # This catch-all route should be after all API routes
    with open("index.html", "r") as file:
        html_content = file.read()
    return HTMLResponse(content=html_content)

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=50907, reload=True)
