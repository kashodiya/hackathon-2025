
# SQLite to DynamoDB Migration Guide

## Overview

This guide demonstrates how to use the SQLite to DynamoDB migration tool to migrate the Chinook sample database to AWS DynamoDB with optimized NoSQL schemas.

## Prerequisites

1. **Python 3.7+** installed
2. **AWS Account** with DynamoDB access
3. **AWS Credentials** configured
4. **SQLite Database** (Chinook sample database included)

## AWS Credentials Setup

Configure AWS credentials using one of these methods:

### Method 1: AWS CLI
```bash
aws configure
```

### Method 2: Environment Variables
```bash
export AWS_ACCESS_KEY_ID=your_access_key
export AWS_SECRET_ACCESS_KEY=your_secret_key
export AWS_DEFAULT_REGION=us-east-1
```

### Method 3: IAM Roles (for EC2)
Attach an IAM role with DynamoDB permissions to your EC2 instance.

### Method 4: AWS Credentials File
Create `~/.aws/credentials`:
```ini
[default]
aws_access_key_id = your_access_key
aws_secret_access_key = your_secret_key
region = us-east-1
```

## Required IAM Permissions

Your AWS user/role needs these DynamoDB permissions:

```json
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Action": [
                "dynamodb:CreateTable",
                "dynamodb:DeleteTable",
                "dynamodb:DescribeTable",
                "dynamodb:ListTables",
                "dynamodb:PutItem",
                "dynamodb:BatchWriteItem",
                "dynamodb:Scan",
                "dynamodb:Query",
                "dynamodb:GetItem"
            ],
            "Resource": "*"
        }
    ]
}
```

## Step-by-Step Migration Process

### Step 1: Initialize Configuration

```bash
migrate-db init --source-db data/Chinook_Sqlite.sqlite --aws-region us-east-1 --batch-size 10
```

**Expected Output:**
```
Initializing migration configuration...
✓ Source database validated
  Database: data/Chinook_Sqlite.sqlite
  Tables found: 11
    - Album: 347 rows
    - Artist: 275 rows
    - Customer: 59 rows
    - Employee: 8 rows
    - Genre: 25 rows
    - Invoice: 412 rows
    - InvoiceLine: 2240 rows
    - MediaType: 5 rows
    - Playlist: 18 rows
    - PlaylistTrack: 8715 rows
    - Track: 3503 rows
✓ Configuration saved to .migration/config.json
  AWS Region: us-east-1
  Batch Size: 10
```

### Step 2: Preview Migration Plan

```bash
migrate-db migrate --dry-run
```

**Expected Output:**
```
Starting full migration...
DRY RUN MODE - No actual migration will be performed

Dry run completed. Migration plan:
  chinook_artists: 275 rows to migrate
  chinook_albums: 347 rows to migrate
  chinook_tracks: 3503 rows to migrate
  chinook_customers: 59 rows to migrate
  chinook_customer_orders: 412 rows to migrate
  chinook_playlist_tracks: 8715 rows to migrate
  chinook_music_catalog: 4125 rows to migrate
```

### Step 3: Execute Full Migration

```bash
migrate-db migrate --full
```

**Expected Output:**
```
Starting full migration...
Creating DynamoDB tables...
✓ Created table: chinook_artists
✓ Created table: chinook_albums
✓ Created table: chinook_tracks
✓ Created table: chinook_customers
✓ Created table: chinook_customer_orders
✓ Created table: chinook_playlist_tracks
✓ Created table: chinook_music_catalog

Migrating data...
✓ chinook_artists: 275/275 records (100%)
✓ chinook_albums: 347/347 records (100%)
✓ chinook_tracks: 3503/3503 records (100%)
✓ chinook_customers: 59/59 records (100%)
✓ chinook_customer_orders: 412/412 records (100%)
✓ chinook_playlist_tracks: 8715/8715 records (100%)
✓ chinook_music_catalog: 4125/4125 records (100%)

Migration completed successfully!
Total records migrated: 17,436
Duration: 8m 32s
Average rate: 34.1 records/second
```

### Step 4: Monitor Progress (During Migration)

In another terminal:
```bash
migrate-db status --detailed
```

**Expected Output:**
```
Migration Status: in_progress
Started: 2024-01-15 10:30:00
Duration: 5m 23s

Table Progress:
┌─────────────────────────┬──────────┬───────────┬─────────────┬──────────┐
│ Table                   │ Status   │ Progress  │ Records     │ Rate/sec │
├─────────────────────────┼──────────┼───────────┼─────────────┼──────────┤
│ chinook_artists         │ completed│ 100%      │ 275/275     │ 45.2     │
│ chinook_albums          │ completed│ 100%      │ 347/347     │ 42.8     │
│ chinook_tracks          │ in_progress│ 67%     │ 2,347/3,503 │ 38.1     │
│ chinook_customers       │ pending  │ 0%        │ 0/59        │ -        │
│ chinook_customer_orders │ pending  │ 0%        │ 0/412       │ -        │
│ chinook_playlist_tracks │ pending  │ 0%        │ 0/8,715     │ -        │
│ chinook_music_catalog   │ pending  │ 0%        │ 0/4,125     │ -        │
└─────────────────────────┴──────────┴───────────┴─────────────┴──────────┘

Overall Progress: 2,969/17,436 records (17.0%)
```

### Step 5: Handle Interruptions (If Needed)

If migration is interrupted, resume with:
```bash
migrate-db migrate --resume
```

### Step 6: Validate Migration

```bash
migrate-db validate
```

**Expected Output:**
```
Validating migration...
✓ chinook_artists: 275 source, 275 target (100% match)
✓ chinook_albums: 347 source, 347 target (100% match)
✓ chinook_tracks: 3503 source, 3503 target (100% match)
✓ chinook_customers: 59 source, 59 target (100% match)
✓ chinook_customer_orders: 412 source, 412 target (100% match)
✓ chinook_playlist_tracks: 8715 source, 8715 target (100% match)
✓ chinook_music_catalog: 4125 source, 4125 target (100% match)

Validation Results:
- Tables validated: 7/7
- Records validated: 17,436/17,436
- Data integrity: 100%
- Sample validation: 98.5% match rate

✓ Migration validation PASSED
```

## DynamoDB Tables Created

The migration creates 7 optimized DynamoDB tables:

### 1. chinook_artists
- **Purpose**: Artist entity lookup and search
- **Partition Key**: `artist_id` (Number)
- **GSI**: `name-index` for name-based searches
- **Records**: 275

### 2. chinook_albums
- **Purpose**: Album entities with artist denormalization
- **Partition Key**: `album_id` (Number)
- **GSI**: `artist-index`, `title-index`
- **Records**: 347

### 3. chinook_tracks
- **Purpose**: Track entities with full metadata
- **Partition Key**: `track_id` (Number)
- **GSI**: `album-index`, `artist-index`, `genre-index`, `name-index`
- **Records**: 3,503

### 4. chinook_customers
- **Purpose**: Customer profiles and information
- **Partition Key**: `customer_id` (Number)
- **GSI**: `email-index`, `country-index`, `support-rep-index`
- **Records**: 59

### 5. chinook_customer_orders
- **Purpose**: Customer purchase history and analytics
- **Partition Key**: `customer_id` (Number)
- **Sort Key**: `invoice_date` (String)
- **GSI**: `invoice-id-index`, `date-index`, `country-date-index`
- **Records**: 412

### 6. chinook_playlist_tracks
- **Purpose**: Playlist-track relationships
- **Partition Key**: `playlist_id` (Number)
- **Sort Key**: `track_id` (Number)
- **GSI**: `track-playlists-index`
- **Records**: 8,715

### 7. chinook_music_catalog
- **Purpose**: Unified search across all music entities
- **Partition Key**: `entity_type` (String)
- **Sort Key**: `search_key` (String)
- **GSI**: `entity-id-index`, `display-name-index`
- **Records**: 4,125

## Access Patterns Supported

The schema design supports these common access patterns:

1. **Artist Operations**
   - Get artist by ID
   - Search artists by name
   - List all artists

2. **Album Operations**
   - Get album by ID
   - Get albums by artist
   - Search albums by title

3. **Track Operations**
   - Get track by ID
   - Get tracks by album/artist/genre
   - Search tracks by name

4. **Customer Operations**
   - Get customer by ID/email
   - Get customers by country
   - Get customers by support rep

5. **Order Operations**
   - Get customer order history
   - Get order by invoice ID
   - Analytics by date/country

6. **Playlist Operations**
   - Get tracks in playlist
   - Get playlists containing track

7. **Search Operations**
   - Unified search across entities
   - Browse by entity type
   - Autocomplete functionality

## Cost Estimation

**DynamoDB Costs (us-east-1, On-Demand pricing):**

- **Storage**: ~2 MB total ≈ $0.50/month
- **Read Operations**: Depends on usage
- **Write Operations**: Migration is one-time cost ≈ $0.02

**Total Monthly Cost**: ~$0.50-$5.00 (depending on read/write patterns)

## Cleanup

To remove all DynamoDB tables:
```bash
migrate-db reset --clean-dynamodb --force
```

## Troubleshooting

### Common Issues

1. **AWS Credentials Error**
   ```
   Error: Unable to locate credentials
   ```
   **Solution**: Configure AWS credentials using one of the methods above.

2. **Permission Denied**
   ```
   Error: User is not authorized to perform: dynamodb:CreateTable
   ```
   **Solution**: Add required DynamoDB permissions to your IAM user/role.

3. **Migration Stuck**
   ```
   Warning: No progress for 5 minutes
   ```
   **Solution**: Check AWS service status and network connectivity.

4. **Validation Failures**
   ```
   Error: Count mismatch - missing 10 records
   ```
   **Solution**: Resume migration or check for throttling issues.

### Debug Mode

Enable detailed logging:
```bash
export LOG_LEVEL=DEBUG
migrate-db migrate --full
```

### Support

- Check logs: `.migration/migration.log`
- View state: `.migration/migration_state.json`
- Reset state: `migrate-db reset --state-only`

## Performance Tips

1. **Optimize Batch Size**: Start with 10, increase to 25 for better throughput
2. **Monitor Throttling**: Reduce batch size if you see throttling errors
3. **Use Provisioned Mode**: For predictable workloads, switch to provisioned throughput
4. **Regional Placement**: Choose AWS region closest to your application

## Next Steps

After successful migration:

1. **Update Application**: Modify your application to use DynamoDB instead of SQLite
2. **Optimize Queries**: Use the designed access patterns for efficient queries
3. **Monitor Performance**: Use CloudWatch to monitor DynamoDB metrics
4. **Scale as Needed**: Adjust throughput based on actual usage patterns

