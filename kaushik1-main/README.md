# SQLite to DynamoDB Migration Tool

A comprehensive command-line tool for migrating data from SQLite databases to AWS DynamoDB with support for incremental migration, state management, and resume functionality.

## Features

- **Complete Migration Pipeline**: Automated migration from SQLite to DynamoDB
- **Intelligent Schema Design**: Optimized NoSQL schemas based on access patterns
- **Incremental Migration**: Resume interrupted migrations from exact stopping point
- **State Management**: Persistent tracking of migration progress and status
- **Data Validation**: Comprehensive validation of migrated data integrity
- **Batch Processing**: Efficient batch operations with configurable sizes
- **Error Handling**: Robust error handling with automatic retry logic
- **Progress Monitoring**: Real-time progress tracking and detailed reporting

## Architecture

The tool transforms normalized relational data from SQLite into denormalized NoSQL format optimized for DynamoDB access patterns:

- **Artists Table**: Simple entity lookup with name-based search
- **Albums Table**: Entity with artist denormalization and search indexes
- **Tracks Table**: Rich metadata with full denormalization across related entities
- **Customers Table**: User profiles with support representative information
- **Customer Orders**: Aggregated invoice and line item data for purchase history
- **Playlist Tracks**: Many-to-many relationships optimized for playlist operations
- **Music Catalog**: Unified search table across all music entities

## Installation

### Prerequisites

- Python 3.7 or higher
- AWS CLI configured with appropriate credentials
- SQLite database file

### Install Dependencies

```bash
# Clone the repository
git clone <repository-url>
cd sqlite-to-dynamodb-migrator

# Install dependencies
pip install -r requirements.txt

# Install the package
pip install -e .
```

### AWS Configuration

Ensure AWS credentials are configured using one of these methods:

1. **AWS CLI**: `aws configure`
2. **Environment Variables**: `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`
3. **IAM Roles**: For EC2 instances
4. **AWS Credentials File**: `~/.aws/credentials`

Required IAM permissions:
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
                "dynamodb:Query"
            ],
            "Resource": "*"
        }
    ]
}
```

## Quick Start

### 1. Initialize Configuration

```bash
migrate-db init --source-db /path/to/chinook.sqlite --aws-region us-east-1
```

### 2. Run Migration

```bash
# Full migration
migrate-db migrate --full

# Resume interrupted migration
migrate-db migrate --resume

# Migrate specific tables only
migrate-db migrate --tables artists,albums
```

### 3. Monitor Progress

```bash
# Check status
migrate-db status

# Detailed progress
migrate-db status --detailed
```

### 4. Validate Results

```bash
# Full validation
migrate-db validate

# Quick count validation
migrate-db validate --quick

# Validate specific tables
migrate-db validate --tables tracks,customers
```

## Command Reference

### Initialize Configuration

```bash
migrate-db init [OPTIONS]
```

**Options:**
- `--source-db PATH`: Path to SQLite database (required)
- `--aws-region TEXT`: AWS region (default: us-east-1)
- `--batch-size INTEGER`: Batch size for DynamoDB operations (default: 25)
- `--config-dir PATH`: Configuration directory (default: .migration)
- `--force`: Overwrite existing configuration

**Example:**
```bash
migrate-db init --source-db data/chinook.sqlite --aws-region us-west-2 --batch-size 20
```

### Execute Migration

```bash
migrate-db migrate [OPTIONS]
```

**Options:**
- `--full`: Perform full migration (recreate tables)
- `--resume`: Resume interrupted migration
- `--tables TEXT`: Comma-separated list of tables to migrate
- `--force`: Force migration with table recreation
- `--dry-run`: Show migration plan without executing
- `--config-dir PATH`: Configuration directory (default: .migration)

**Examples:**
```bash
# Full migration
migrate-db migrate --full

# Resume from interruption
migrate-db migrate --resume

# Migrate specific tables
migrate-db migrate --tables artists,albums,tracks

# Dry run to see what would be migrated
migrate-db migrate --full --dry-run
```

### Check Status

```bash
migrate-db status [OPTIONS]
```

**Options:**
- `--detailed`: Show detailed progress for each table
- `--json`: Output in JSON format
- `--config-dir PATH`: Configuration directory

**Examples:**
```bash
# Basic status
migrate-db status

# Detailed progress
migrate-db status --detailed

# JSON output for scripting
migrate-db status --json
```

### Validate Migration

```bash
migrate-db validate [OPTIONS]
```

**Options:**
- `--tables TEXT`: Comma-separated list of tables to validate
- `--quick`: Perform only count validation
- `--sample-size INTEGER`: Sample size for detailed validation (default: 100)
- `--json`: Output in JSON format
- `--config-dir PATH`: Configuration directory

**Examples:**
```bash
# Full validation
migrate-db validate

# Quick count-only validation
migrate-db validate --quick

# Validate specific tables with larger sample
migrate-db validate --tables tracks --sample-size 500
```

### Reset State

```bash
migrate-db reset [OPTIONS]
```

**Options:**
- `--state-only`: Reset only migration state, keep configuration
- `--force`: Skip confirmation prompts
- `--clean-dynamodb`: Also delete DynamoDB tables (DESTRUCTIVE)
- `--config-dir PATH`: Configuration directory

**Examples:**
```bash
# Reset migration state only
migrate-db reset --state-only

# Complete reset including configuration
migrate-db reset --force

# Reset and clean up DynamoDB tables
migrate-db reset --clean-dynamodb --force
```

## Configuration

### Configuration File

The tool creates a `config.json` file in the configuration directory:

```json
{
  "source_database": "/path/to/chinook.sqlite",
  "aws_region": "us-east-1",
  "batch_size": 25,
  "config_directory": "/path/to/.migration",
  "created_at": "2024-01-01T12:00:00"
}
```

### State Management

Migration state is tracked in `migration_state.json`:

```json
{
  "status": "in_progress",
  "started_at": "2024-01-01T12:00:00",
  "tables": {
    "chinook_artists": {
      "status": "completed",
      "total_rows": 275,
      "migrated_rows": 275,
      "last_processed_id": 275
    }
  },
  "metrics": {
    "total_records_migrated": 1000,
    "avg_records_per_second": 50.5
  }
}
```

## DynamoDB Schema Design

### Table Schemas

#### Artists Table (`chinook_artists`)
- **Partition Key**: `artist_id` (Number)
- **GSI**: `name-index` on `name`
- **Access Patterns**: Get by ID, search by name

#### Albums Table (`chinook_albums`)
- **Partition Key**: `album_id` (Number)
- **GSI**: `artist-index` on `artist_id`, `title-index` on `title`
- **Access Patterns**: Get by ID, get by artist, search by title

#### Tracks Table (`chinook_tracks`)
- **Partition Key**: `track_id` (Number)
- **GSI**: Multiple indexes for album, artist, genre, and name
- **Access Patterns**: Get by ID, browse by various criteria

#### Customer Orders (`chinook_customer_orders`)
- **Partition Key**: `customer_id` (Number)
- **Sort Key**: `invoice_date` (String)
- **GSI**: `invoice-id-index`, `date-index`, `country-date-index`
- **Access Patterns**: Customer history, order lookup, analytics

#### Playlist Tracks (`chinook_playlist_tracks`)
- **Partition Key**: `playlist_id` (Number)
- **Sort Key**: `track_id` (Number)
- **GSI**: `track-playlists-index` for reverse lookup
- **Access Patterns**: Playlist management, track relationships

#### Music Catalog (`chinook_music_catalog`)
- **Partition Key**: `entity_type` (String: artist/album/track)
- **Sort Key**: `search_key` (String: normalized name)
- **GSI**: `entity-id-index`, `display-name-index`
- **Access Patterns**: Unified search, browse by type

## Error Handling and Recovery

### Automatic Recovery

- **Transient Errors**: Automatic retry with exponential backoff
- **Throttling**: Built-in rate limiting and retry logic
- **Network Issues**: Connection retry and timeout handling
- **State Corruption**: Automatic state validation and repair

### Manual Recovery

```bash
# Check for errors in logs
tail -f .migration/migration.log

# Reset failed table state
migrate-db reset --state-only

# Resume from specific point
migrate-db migrate --resume --tables problematic_table
```

### Common Issues

1. **AWS Credentials**: Ensure proper AWS configuration
2. **Permissions**: Verify DynamoDB permissions
3. **Rate Limits**: Adjust batch size if hitting throttling
4. **Disk Space**: Ensure sufficient space for state files
5. **Network**: Stable internet connection for AWS API calls

## Performance Tuning

### Batch Size Optimization

```bash
# For high-throughput scenarios
migrate-db init --batch-size 25

# For rate-limited scenarios
migrate-db init --batch-size 10
```

### Monitoring Performance

```bash
# Real-time monitoring
watch -n 5 'migrate-db status --detailed'

# Performance metrics in logs
tail -f .migration/migration.log | grep "Rate:"
```

## Troubleshooting

### Debug Mode

Enable debug logging by setting environment variable:
```bash
export LOG_LEVEL=DEBUG
migrate-db migrate --full
```

### Common Solutions

1. **Migration Stuck**: Check AWS service status and network connectivity
2. **High Error Rate**: Reduce batch size and check AWS limits
3. **Memory Issues**: Process tables individually using `--tables` option
4. **Validation Failures**: Check data transformation logic and source data quality

## Development

### Project Structure

```
migrator/
├── cli/                 # Command-line interface
│   ├── commands/        # Individual CLI commands
│   └── main.py         # CLI entry point
├── core/               # Core migration logic
│   ├── config.py       # Configuration management
│   ├── state_manager.py # State persistence
│   ├── sqlite_analyzer.py # Source database analysis
│   ├── schema_designer.py # DynamoDB schema design
│   ├── data_transformer.py # Data transformation
│   ├── migration_engine.py # Migration orchestration
│   └── validator.py    # Data validation
├── aws/                # AWS integration
│   └── dynamodb_client.py # DynamoDB operations
└── utils/              # Utilities
    └── logger.py       # Logging utilities
```

### Running Tests

```bash
# Install test dependencies
pip install pytest pytest-cov

# Run tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=migrator --cov-report=html
```

### Contributing

1. Fork the repository
2. Create a feature branch
3. Make changes with tests
4. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For issues and questions:
- Create an issue in the repository
- Check the troubleshooting section
- Review the logs in `.migration/migration.log`

## Acknowledgments

- Built for the Chinook sample database
- Designed for AWS DynamoDB best practices
- Follows NoSQL data modeling principles
