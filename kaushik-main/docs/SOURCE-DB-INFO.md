# Chinook Database Schema Documentation

## Overview

The Chinook database is a sample database that represents a digital media store, including tables for artists, albums, media tracks, invoices, and customers. This database is commonly used for learning and demonstrating SQL concepts.

**Database File:** `Chinook_Sqlite.sqlite`  
**Database Type:** SQLite  
**Total Tables:** 11

## Database Statistics

| Table | Record Count | Description |
|-------|--------------|-------------|
| Album | 347 | Music albums |
| Artist | 275 | Music artists |
| Customer | 59 | Store customers |
| Employee | 8 | Company employees |
| Genre | 25 | Music genres |
| Invoice | 412 | Customer invoices |
| InvoiceLine | 2,240 | Individual invoice line items |
| MediaType | 5 | Types of media formats |
| Playlist | 18 | Music playlists |
| PlaylistTrack | 8,715 | Tracks in playlists |
| Track | 3,503 | Individual music tracks |

## Table Schemas

### 1. Artist
**Purpose:** Stores information about music artists/bands.

| Column | Data Type | Constraints | Description |
|--------|-----------|-------------|-------------|
| ArtistId | INTEGER | PRIMARY KEY, NOT NULL | Unique identifier for artist |
| Name | NVARCHAR(120) | | Artist or band name |

**Sample Data:**
- AC/DC
- Accept
- Aerosmith

---

### 2. Album
**Purpose:** Stores information about music albums.

| Column | Data Type | Constraints | Description |
|--------|-----------|-------------|-------------|
| AlbumId | INTEGER | PRIMARY KEY, NOT NULL | Unique identifier for album |
| Title | NVARCHAR(160) | NOT NULL | Album title |
| ArtistId | INTEGER | NOT NULL, FOREIGN KEY | Reference to Artist table |

**Foreign Keys:**
- `ArtistId` → `Artist.ArtistId`

**Indexes:**
- `IFK_AlbumArtistId` (non-unique)

**Sample Data:**
- "For Those About To Rock We Salute You" by AC/DC
- "Balls to the Wall" by Accept
- "Restless and Wild" by Accept

---

### 3. Track
**Purpose:** Stores individual music tracks with detailed metadata.

| Column | Data Type | Constraints | Description |
|--------|-----------|-------------|-------------|
| TrackId | INTEGER | PRIMARY KEY, NOT NULL | Unique identifier for track |
| Name | NVARCHAR(200) | NOT NULL | Track name |
| AlbumId | INTEGER | FOREIGN KEY | Reference to Album table |
| MediaTypeId | INTEGER | NOT NULL, FOREIGN KEY | Reference to MediaType table |
| GenreId | INTEGER | FOREIGN KEY | Reference to Genre table |
| Composer | NVARCHAR(220) | | Track composer(s) |
| Milliseconds | INTEGER | NOT NULL | Track duration in milliseconds |
| Bytes | INTEGER | | File size in bytes |
| UnitPrice | NUMERIC(10,2) | NOT NULL | Price per track |

**Foreign Keys:**
- `AlbumId` → `Album.AlbumId`
- `MediaTypeId` → `MediaType.MediaTypeId`
- `GenreId` → `Genre.GenreId`

**Indexes:**
- `IFK_TrackAlbumId` (non-unique)
- `IFK_TrackMediaTypeId` (non-unique)
- `IFK_TrackGenreId` (non-unique)

---

### 4. Genre
**Purpose:** Categorizes music by genre.

| Column | Data Type | Constraints | Description |
|--------|-----------|-------------|-------------|
| GenreId | INTEGER | PRIMARY KEY, NOT NULL | Unique identifier for genre |
| Name | NVARCHAR(120) | | Genre name |

**Sample Data:**
- Rock
- Jazz
- Metal

---

### 5. MediaType
**Purpose:** Defines different media file formats.

| Column | Data Type | Constraints | Description |
|--------|-----------|-------------|-------------|
| MediaTypeId | INTEGER | PRIMARY KEY, NOT NULL | Unique identifier for media type |
| Name | NVARCHAR(120) | | Media type description |

**Sample Data:**
- MPEG audio file
- Protected AAC audio file
- Protected MPEG-4 video file

---

### 6. Customer
**Purpose:** Stores customer information and contact details.

| Column | Data Type | Constraints | Description |
|--------|-----------|-------------|-------------|
| CustomerId | INTEGER | PRIMARY KEY, NOT NULL | Unique identifier for customer |
| FirstName | NVARCHAR(40) | NOT NULL | Customer first name |
| LastName | NVARCHAR(20) | NOT NULL | Customer last name |
| Company | NVARCHAR(80) | | Customer's company |
| Address | NVARCHAR(70) | | Street address |
| City | NVARCHAR(40) | | City |
| State | NVARCHAR(40) | | State/Province |
| Country | NVARCHAR(40) | | Country |
| PostalCode | NVARCHAR(10) | | Postal/ZIP code |
| Phone | NVARCHAR(24) | | Phone number |
| Fax | NVARCHAR(24) | | Fax number |
| Email | NVARCHAR(60) | NOT NULL | Email address |
| SupportRepId | INTEGER | FOREIGN KEY | Reference to Employee table |

**Foreign Keys:**
- `SupportRepId` → `Employee.EmployeeId`

**Indexes:**
- `IFK_CustomerSupportRepId` (non-unique)

---

### 7. Employee
**Purpose:** Stores employee information and organizational hierarchy.

| Column | Data Type | Constraints | Description |
|--------|-----------|-------------|-------------|
| EmployeeId | INTEGER | PRIMARY KEY, NOT NULL | Unique identifier for employee |
| LastName | NVARCHAR(20) | NOT NULL | Employee last name |
| FirstName | NVARCHAR(20) | NOT NULL | Employee first name |
| Title | NVARCHAR(30) | | Job title |
| ReportsTo | INTEGER | FOREIGN KEY | Reference to Employee table (manager) |
| BirthDate | DATETIME | | Date of birth |
| HireDate | DATETIME | | Date of hire |
| Address | NVARCHAR(70) | | Street address |
| City | NVARCHAR(40) | | City |
| State | NVARCHAR(40) | | State/Province |
| Country | NVARCHAR(40) | | Country |
| PostalCode | NVARCHAR(10) | | Postal/ZIP code |
| Phone | NVARCHAR(24) | | Phone number |
| Fax | NVARCHAR(24) | | Fax number |
| Email | NVARCHAR(60) | | Email address |

**Foreign Keys:**
- `ReportsTo` → `Employee.EmployeeId` (self-referencing for organizational hierarchy)

**Indexes:**
- `IFK_EmployeeReportsTo` (non-unique)

**Sample Roles:**
- General Manager
- Sales Manager
- Sales Support Agent

---

### 8. Invoice
**Purpose:** Stores customer invoice headers.

| Column | Data Type | Constraints | Description |
|--------|-----------|-------------|-------------|
| InvoiceId | INTEGER | PRIMARY KEY, NOT NULL | Unique identifier for invoice |
| CustomerId | INTEGER | NOT NULL, FOREIGN KEY | Reference to Customer table |
| InvoiceDate | DATETIME | NOT NULL | Invoice date |
| BillingAddress | NVARCHAR(70) | | Billing street address |
| BillingCity | NVARCHAR(40) | | Billing city |
| BillingState | NVARCHAR(40) | | Billing state/province |
| BillingCountry | NVARCHAR(40) | | Billing country |
| BillingPostalCode | NVARCHAR(10) | | Billing postal/ZIP code |
| Total | NUMERIC(10,2) | NOT NULL | Invoice total amount |

**Foreign Keys:**
- `CustomerId` → `Customer.CustomerId`

**Indexes:**
- `IFK_InvoiceCustomerId` (non-unique)

---

### 9. InvoiceLine
**Purpose:** Stores individual line items for each invoice.

| Column | Data Type | Constraints | Description |
|--------|-----------|-------------|-------------|
| InvoiceLineId | INTEGER | PRIMARY KEY, NOT NULL | Unique identifier for invoice line |
| InvoiceId | INTEGER | NOT NULL, FOREIGN KEY | Reference to Invoice table |
| TrackId | INTEGER | NOT NULL, FOREIGN KEY | Reference to Track table |
| UnitPrice | NUMERIC(10,2) | NOT NULL | Price per unit |
| Quantity | INTEGER | NOT NULL | Quantity purchased |

**Foreign Keys:**
- `InvoiceId` → `Invoice.InvoiceId`
- `TrackId` → `Track.TrackId`

**Indexes:**
- `IFK_InvoiceLineInvoiceId` (non-unique)
- `IFK_InvoiceLineTrackId` (non-unique)

---

### 10. Playlist
**Purpose:** Stores playlist information.

| Column | Data Type | Constraints | Description |
|--------|-----------|-------------|-------------|
| PlaylistId | INTEGER | PRIMARY KEY, NOT NULL | Unique identifier for playlist |
| Name | NVARCHAR(120) | | Playlist name |

**Sample Data:**
- Music
- Movies
- TV Shows

---

### 11. PlaylistTrack
**Purpose:** Junction table linking playlists to tracks (many-to-many relationship).

| Column | Data Type | Constraints | Description |
|--------|-----------|-------------|-------------|
| PlaylistId | INTEGER | PRIMARY KEY, NOT NULL, FOREIGN KEY | Reference to Playlist table |
| TrackId | INTEGER | PRIMARY KEY, NOT NULL, FOREIGN KEY | Reference to Track table |

**Foreign Keys:**
- `PlaylistId` → `Playlist.PlaylistId`
- `TrackId` → `Track.TrackId`

**Indexes:**
- `IFK_PlaylistTrackPlaylistId` (non-unique)
- `IFK_PlaylistTrackTrackId` (non-unique)
- `sqlite_autoindex_PlaylistTrack_1` (unique - composite primary key)

**Note:** This table uses a composite primary key (PlaylistId, TrackId).

## Entity Relationships

### Core Business Entities
1. **Artist** → **Album** → **Track** (One-to-Many relationships)
2. **Genre** → **Track** (One-to-Many)
3. **MediaType** → **Track** (One-to-Many)

### Customer & Sales
1. **Customer** → **Invoice** → **InvoiceLine** → **Track**
2. **Employee** → **Customer** (Support relationship)
3. **Employee** → **Employee** (Management hierarchy)

### Playlist System
1. **Playlist** ↔ **Track** (Many-to-Many via PlaylistTrack)

## Key Business Rules

1. **Albums must have an artist** - AlbumId references ArtistId (NOT NULL)
2. **Tracks must have a media type** - MediaTypeId is required
3. **Customers must have email** - Email field is NOT NULL
4. **Invoices must have a customer** - CustomerId is required
5. **Invoice lines must reference valid tracks and invoices**
6. **Employees can report to other employees** - Self-referencing hierarchy
7. **Playlist-Track relationships are unique** - Composite primary key prevents duplicates

## Data Integrity Features

- **Primary Keys:** All tables have integer primary keys for unique identification
- **Foreign Key Constraints:** Maintain referential integrity between related tables
- **NOT NULL Constraints:** Ensure critical fields are always populated
- **Indexes:** Improve query performance on foreign key columns
- **Composite Keys:** PlaylistTrack uses composite primary key for many-to-many relationship

## Usage Notes

- **Currency:** All prices are stored as NUMERIC(10,2) for precise decimal handling
- **Dates:** Stored as DATETIME strings in ISO format
- **Text Encoding:** Uses NVARCHAR for Unicode support
- **File Sizes:** Track bytes stored as INTEGER
- **Duration:** Track length in milliseconds for precise timing

This schema represents a complete digital music store with customer management, inventory tracking, sales processing, and playlist functionality.
