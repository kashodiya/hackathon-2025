


"""
Status command for monitoring migration progress and state.
"""

import click
from tabulate import tabulate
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
    '--detailed',
    is_flag=True,
    help='Show detailed progress for each table'
)
@click.option(
    '--json',
    'output_format',
    flag_value='json',
    help='Output status in JSON format'
)
def status(config_dir, detailed, output_format):
    """
    Check current migration status and progress.
    
    This command displays the current state of the migration process,
    including overall progress, table-specific progress, and any errors
    that may have occurred.
    """
    try:
        # Load configuration
        config_manager = ConfigManager(config_dir)
        if not config_manager.config_exists():
            click.echo(f"{Fore.RED}✗ No configuration found. Run 'migrate-db init' first.{Style.RESET_ALL}", err=True)
            raise click.Abort()
        
        config = config_manager.load_config()
        state_manager = config_manager.get_state_manager()
        
        # Check if migration has been started
        if not state_manager.has_migration_state():
            click.echo(f"{Fore.YELLOW}No migration in progress.{Style.RESET_ALL}")
            click.echo("Run 'migrate-db migrate --full' to start migration.")
            return
        
        # Get migration state
        migration_state = state_manager.get_migration_state()
        
        if output_format == 'json':
            import json
            click.echo(json.dumps(migration_state, indent=2))
            return
        
        # Display overall status
        click.echo(f"{Fore.CYAN}Migration Status{Style.RESET_ALL}")
        click.echo("=" * 50)
        
        status_color = Fore.GREEN if migration_state['status'] == 'completed' else Fore.YELLOW
        click.echo(f"Status: {status_color}{migration_state['status']}{Style.RESET_ALL}")
        click.echo(f"Started: {migration_state.get('started_at', 'Unknown')}")
        
        if migration_state['status'] == 'completed':
            click.echo(f"Completed: {migration_state.get('completed_at', 'Unknown')}")
        
        # Calculate overall progress
        total_tables = len(migration_state.get('tables', {}))
        completed_tables = sum(1 for table_state in migration_state.get('tables', {}).values() 
                              if table_state.get('status') == 'completed')
        
        if total_tables > 0:
            progress_percent = (completed_tables / total_tables) * 100
            click.echo(f"Progress: {completed_tables}/{total_tables} tables ({progress_percent:.1f}%)")
        
        # Display table status
        if detailed and migration_state.get('tables'):
            click.echo(f"\n{Fore.CYAN}Table Progress{Style.RESET_ALL}")
            
            table_data = []
            for table_name, table_state in migration_state['tables'].items():
                status = table_state.get('status', 'pending')
                total_rows = table_state.get('total_rows', 0)
                migrated_rows = table_state.get('migrated_rows', 0)
                
                if total_rows > 0:
                    progress = f"{migrated_rows}/{total_rows} ({(migrated_rows/total_rows)*100:.1f}%)"
                else:
                    progress = "0/0 (0%)"
                
                # Color code status
                if status == 'completed':
                    status_display = f"{Fore.GREEN}{status}{Style.RESET_ALL}"
                elif status == 'in_progress':
                    status_display = f"{Fore.YELLOW}{status}{Style.RESET_ALL}"
                elif status == 'error':
                    status_display = f"{Fore.RED}{status}{Style.RESET_ALL}"
                else:
                    status_display = status
                
                table_data.append([
                    table_name,
                    status_display,
                    progress,
                    table_state.get('last_processed_id', 'N/A')
                ])
            
            headers = ['Table', 'Status', 'Progress', 'Last ID']
            click.echo(tabulate(table_data, headers=headers, tablefmt='grid'))
        
        # Display errors if any
        errors = migration_state.get('errors', [])
        if errors:
            click.echo(f"\n{Fore.RED}Recent Errors{Style.RESET_ALL}")
            for error in errors[-5:]:  # Show last 5 errors
                click.echo(f"  {error.get('timestamp', 'Unknown')}: {error.get('message', 'Unknown error')}")
        
        # Display performance metrics
        metrics = migration_state.get('metrics', {})
        if metrics:
            click.echo(f"\n{Fore.CYAN}Performance Metrics{Style.RESET_ALL}")
            click.echo(f"Total records migrated: {metrics.get('total_records_migrated', 0):,}")
            click.echo(f"Average records per second: {metrics.get('avg_records_per_second', 0):.2f}")
            
            if 'duration' in metrics:
                duration = metrics['duration']
                click.echo(f"Total migration time: {duration}")
        
    except Exception as e:
        logger.error(f"Status check failed: {str(e)}")
        click.echo(f"{Fore.RED}✗ Status check failed: {str(e)}{Style.RESET_ALL}", err=True)
        raise click.Abort()




