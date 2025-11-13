

"""
Migration command for executing data migration operations.
"""

import click
from colorama import Fore, Style

from migrator.core.config import ConfigManager
from migrator.core.migration_engine import MigrationEngine
from migrator.utils.logger import get_logger

logger = get_logger(__name__)


@click.command()
@click.option(
    '--config-dir',
    default='.migration',
    help='Directory containing configuration files (default: .migration)'
)
@click.option(
    '--full',
    'migration_type',
    flag_value='full',
    help='Perform full migration (recreate all tables)'
)
@click.option(
    '--resume',
    'migration_type',
    flag_value='resume',
    help='Resume interrupted migration from last checkpoint'
)
@click.option(
    '--tables',
    help='Comma-separated list of specific tables to migrate'
)
@click.option(
    '--force',
    is_flag=True,
    help='Force migration with table recreation'
)
@click.option(
    '--dry-run',
    is_flag=True,
    help='Show what would be migrated without actually performing migration'
)
def migrate(config_dir, migration_type, tables, force, dry_run):
    """
    Execute data migration from SQLite to DynamoDB.
    
    This command performs the actual migration of data from the source SQLite
    database to AWS DynamoDB. It supports full migration, resume functionality,
    and selective table migration.
    """
    try:
        # Load configuration
        config_manager = ConfigManager(config_dir)
        if not config_manager.config_exists():
            click.echo(f"{Fore.RED}✗ No configuration found. Run 'migrate-db init' first.{Style.RESET_ALL}", err=True)
            raise click.Abort()
        
        config = config_manager.load_config()
        
        # Determine migration type
        if not migration_type:
            # Check if there's existing state to resume
            state_manager = config_manager.get_state_manager()
            if state_manager.has_migration_state():
                if click.confirm("Found existing migration state. Resume migration?"):
                    migration_type = 'resume'
                else:
                    migration_type = 'full'
            else:
                migration_type = 'full'
        
        click.echo(f"{Fore.CYAN}Starting {migration_type} migration...{Style.RESET_ALL}")
        
        if dry_run:
            click.echo(f"{Fore.YELLOW}DRY RUN MODE - No actual migration will be performed{Style.RESET_ALL}")
        
        # Parse tables if specified
        table_list = None
        if tables:
            table_list = [t.strip() for t in tables.split(',')]
            click.echo(f"Migrating specific tables: {', '.join(table_list)}")
        
        # Initialize migration engine
        engine = MigrationEngine(config_manager)
        
        # Execute migration
        if migration_type == 'full':
            result = engine.migrate_full(
                tables=table_list,
                force=force,
                dry_run=dry_run
            )
        elif migration_type == 'resume':
            result = engine.migrate_resume(
                tables=table_list,
                dry_run=dry_run
            )
        else:
            raise click.BadParameter(f"Unknown migration type: {migration_type}")
        
        # Display results
        if dry_run:
            click.echo(f"\n{Fore.CYAN}Dry run completed. Migration plan:{Style.RESET_ALL}")
            for table, info in result.items():
                click.echo(f"  {table}: {info['total_rows']} rows to migrate")
        else:
            click.echo(f"\n{Fore.GREEN}✓ Migration completed successfully!{Style.RESET_ALL}")
            click.echo(f"  Total tables migrated: {result['tables_migrated']}")
            click.echo(f"  Total records migrated: {result['total_records']}")
            click.echo(f"  Migration time: {result['duration']}")
        
    except KeyboardInterrupt:
        click.echo(f"\n{Fore.YELLOW}Migration interrupted by user.{Style.RESET_ALL}")
        click.echo("Use 'migrate-db migrate --resume' to continue from where you left off.")
        raise click.Abort()
    except Exception as e:
        logger.error(f"Migration failed: {str(e)}")
        click.echo(f"{Fore.RED}✗ Migration failed: {str(e)}{Style.RESET_ALL}", err=True)
        raise click.Abort()



