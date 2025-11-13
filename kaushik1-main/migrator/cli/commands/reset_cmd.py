







"""
Reset command for cleaning up migration state and configuration.
"""

import click
import shutil
from pathlib import Path
from colorama import Fore, Style

from migrator.core.config import ConfigManager
from migrator.utils.logger import get_logger

logger = get_logger(__name__)


@click.command()
@click.option(
    '--config-dir',
    default='.migration',
    help='Directory containing configuration files (default: .migration)'
)
@click.option(
    '--state-only',
    is_flag=True,
    help='Reset only migration state, keep configuration'
)
@click.option(
    '--force',
    is_flag=True,
    help='Skip confirmation prompts'
)
@click.option(
    '--clean-dynamodb',
    is_flag=True,
    help='Also delete DynamoDB tables (DESTRUCTIVE)'
)
def reset(config_dir, state_only, force, clean_dynamodb):
    """
    Reset migration state and optionally clean up configuration.
    
    This command removes migration state files and optionally the entire
    configuration directory. Use with caution as this operation cannot
    be undone.
    """
    try:
        config_path = Path(config_dir)
        
        if not config_path.exists():
            click.echo(f"{Fore.YELLOW}No configuration directory found at {config_dir}{Style.RESET_ALL}")
            return
        
        # Load configuration if it exists
        config_manager = None
        if config_path.exists() and (config_path / 'config.json').exists():
            config_manager = ConfigManager(config_dir)
        
        # Confirm destructive operations
        if not force:
            if state_only:
                if not click.confirm(f"Reset migration state in {config_dir}?"):
                    click.echo(f"{Fore.YELLOW}Reset cancelled.{Style.RESET_ALL}")
                    return
            else:
                click.echo(f"{Fore.RED}WARNING: This will delete the entire configuration directory!{Style.RESET_ALL}")
                if not click.confirm(f"Delete {config_dir} and all its contents?"):
                    click.echo(f"{Fore.YELLOW}Reset cancelled.{Style.RESET_ALL}")
                    return
        
        # Clean DynamoDB tables if requested
        if clean_dynamodb:
            if not force:
                click.echo(f"{Fore.RED}WARNING: This will delete all DynamoDB tables created by this migration!{Style.RESET_ALL}")
                if not click.confirm("Delete DynamoDB tables? This cannot be undone!"):
                    clean_dynamodb = False
            
            if clean_dynamodb and config_manager:
                click.echo(f"{Fore.YELLOW}Cleaning up DynamoDB tables...{Style.RESET_ALL}")
                try:
                    from migrator.aws.dynamodb_client import DynamoDBClient
                    
                    config = config_manager.load_config()
                    dynamodb_client = DynamoDBClient(config['aws_region'])
                    
                    # Get list of tables created by this migration
                    state_manager = config_manager.get_state_manager()
                    if state_manager.has_migration_state():
                        migration_state = state_manager.get_migration_state()
                        tables = migration_state.get('tables', {})
                        
                        for table_name in tables.keys():
                            # Convert table name to DynamoDB table name
                            dynamodb_table_name = f"chinook_{table_name.lower()}"
                            try:
                                if dynamodb_client.table_exists(dynamodb_table_name):
                                    click.echo(f"  Deleting table: {dynamodb_table_name}")
                                    dynamodb_client.delete_table(dynamodb_table_name)
                            except Exception as e:
                                click.echo(f"  {Fore.YELLOW}Warning: Could not delete {dynamodb_table_name}: {str(e)}{Style.RESET_ALL}")
                    
                    click.echo(f"{Fore.GREEN}✓ DynamoDB cleanup completed{Style.RESET_ALL}")
                    
                except Exception as e:
                    click.echo(f"{Fore.YELLOW}Warning: DynamoDB cleanup failed: {str(e)}{Style.RESET_ALL}")
        
        # Reset state or entire configuration
        if state_only:
            # Remove only state files
            state_files = [
                'migration_state.json',
                'migration.log'
            ]
            
            removed_files = []
            for state_file in state_files:
                file_path = config_path / state_file
                if file_path.exists():
                    file_path.unlink()
                    removed_files.append(state_file)
            
            if removed_files:
                click.echo(f"{Fore.GREEN}✓ Migration state reset{Style.RESET_ALL}")
                click.echo(f"  Removed files: {', '.join(removed_files)}")
            else:
                click.echo(f"{Fore.YELLOW}No migration state files found to remove{Style.RESET_ALL}")
        
        else:
            # Remove entire configuration directory
            shutil.rmtree(config_path)
            click.echo(f"{Fore.GREEN}✓ Configuration directory removed: {config_dir}{Style.RESET_ALL}")
        
        # Provide next steps
        if not state_only:
            click.echo(f"\n{Fore.CYAN}Next steps:{Style.RESET_ALL}")
            click.echo("1. Run 'migrate-db init' to create new configuration")
            click.echo("2. Configure your source database and AWS settings")
        else:
            click.echo(f"\n{Fore.CYAN}Migration state has been reset.{Style.RESET_ALL}")
            click.echo("You can now start a fresh migration with 'migrate-db migrate --full'")
        
    except Exception as e:
        logger.error(f"Reset failed: {str(e)}")
        click.echo(f"{Fore.RED}✗ Reset failed: {str(e)}{Style.RESET_ALL}", err=True)
        raise click.Abort()








