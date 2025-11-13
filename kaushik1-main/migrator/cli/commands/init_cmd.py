
"""
Initialization command for setting up migration configuration.
"""

import os
import json
import click
from pathlib import Path
from colorama import Fore, Style

from migrator.core.config import ConfigManager
from migrator.utils.logger import get_logger

logger = get_logger(__name__)


@click.command()
@click.option(
    '--source-db',
    required=True,
    type=click.Path(exists=True, readable=True),
    help='Path to the source SQLite database file'
)
@click.option(
    '--aws-region',
    default='us-east-1',
    help='AWS region for DynamoDB (default: us-east-1)'
)
@click.option(
    '--batch-size',
    default=25,
    type=int,
    help='Batch size for DynamoDB operations (default: 25, max: 25)'
)
@click.option(
    '--config-dir',
    default='.migration',
    help='Directory to store configuration and state files (default: .migration)'
)
@click.option(
    '--force',
    is_flag=True,
    help='Overwrite existing configuration'
)
def init(source_db, aws_region, batch_size, config_dir, force):
    """
    Initialize migration configuration.
    
    This command sets up the configuration for migrating data from a SQLite
    database to AWS DynamoDB. It creates configuration files and validates
    the source database.
    """
    try:
        click.echo(f"{Fore.CYAN}Initializing migration configuration...{Style.RESET_ALL}")
        
        # Validate batch size
        if batch_size > 25:
            raise click.BadParameter("Batch size cannot exceed 25 (DynamoDB limit)")
        
        # Create configuration directory
        config_path = Path(config_dir)
        config_path.mkdir(exist_ok=True)
        
        # Check if configuration already exists
        config_file = config_path / 'config.json'
        if config_file.exists() and not force:
            if not click.confirm(f"Configuration already exists in {config_dir}. Overwrite?"):
                click.echo(f"{Fore.YELLOW}Initialization cancelled.{Style.RESET_ALL}")
                return
        
        # Initialize configuration manager
        config_manager = ConfigManager(config_dir)
        
        # Create configuration
        from datetime import datetime
        
        config = {
            'source_database': os.path.abspath(source_db),
            'aws_region': aws_region,
            'batch_size': batch_size,
            'config_directory': os.path.abspath(config_dir),
            'created_at': datetime.now().isoformat()
        }
        
        # Save configuration
        config_manager.save_config(config)
        
        # Validate source database
        from migrator.core.sqlite_analyzer import SQLiteAnalyzer
        analyzer = SQLiteAnalyzer(source_db)
        
        click.echo(f"{Fore.GREEN}✓ Source database validated{Style.RESET_ALL}")
        click.echo(f"  Database: {source_db}")
        
        # Display database info
        tables = analyzer.get_tables()
        click.echo(f"  Tables found: {len(tables)}")
        for table in tables:
            row_count = analyzer.get_table_row_count(table)
            click.echo(f"    - {table}: {row_count} rows")
        
        click.echo(f"{Fore.GREEN}✓ Configuration saved to {config_dir}/config.json{Style.RESET_ALL}")
        click.echo(f"  AWS Region: {aws_region}")
        click.echo(f"  Batch Size: {batch_size}")
        
        click.echo(f"\n{Fore.CYAN}Next steps:{Style.RESET_ALL}")
        click.echo("1. Ensure AWS credentials are configured")
        click.echo("2. Run 'migrate-db migrate --full' to start migration")
        click.echo("3. Use 'migrate-db status' to monitor progress")
        
    except Exception as e:
        logger.error(f"Initialization failed: {str(e)}")
        click.echo(f"{Fore.RED}✗ Initialization failed: {str(e)}{Style.RESET_ALL}", err=True)
        raise click.Abort()


