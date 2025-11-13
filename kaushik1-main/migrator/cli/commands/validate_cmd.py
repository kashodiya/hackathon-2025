




"""
Validation command for verifying migrated data integrity.
"""

import click
from tabulate import tabulate
from colorama import Fore, Style

from migrator.core.config import ConfigManager
from migrator.core.validator import DataValidator
from migrator.utils.logger import get_logger

logger = get_logger(__name__)


@click.command()
@click.option(
    '--config-dir',
    default='.migration',
    help='Directory containing configuration files (default: .migration)'
)
@click.option(
    '--tables',
    help='Comma-separated list of specific tables to validate'
)
@click.option(
    '--quick',
    is_flag=True,
    help='Perform quick validation (count-only checks)'
)
@click.option(
    '--sample-size',
    default=100,
    type=int,
    help='Number of records to sample for detailed validation (default: 100)'
)
@click.option(
    '--json',
    'output_format',
    flag_value='json',
    help='Output validation results in JSON format'
)
def validate(config_dir, tables, quick, sample_size, output_format):
    """
    Validate migrated data against source database.
    
    This command compares the migrated data in DynamoDB with the source
    SQLite database to ensure data integrity and completeness. It performs
    record count validation and optional data sampling validation.
    """
    try:
        # Load configuration
        config_manager = ConfigManager(config_dir)
        if not config_manager.config_exists():
            click.echo(f"{Fore.RED}✗ No configuration found. Run 'migrate-db init' first.{Style.RESET_ALL}", err=True)
            raise click.Abort()
        
        config = config_manager.load_config()
        state_manager = config_manager.get_state_manager()
        
        # Check if migration has been completed
        if not state_manager.has_migration_state():
            click.echo(f"{Fore.YELLOW}No migration found to validate.{Style.RESET_ALL}")
            click.echo("Run 'migrate-db migrate' first.")
            return
        
        migration_state = state_manager.get_migration_state()
        if migration_state.get('status') != 'completed':
            if not click.confirm("Migration is not completed. Continue with validation?"):
                return
        
        click.echo(f"{Fore.CYAN}Starting data validation...{Style.RESET_ALL}")
        
        # Parse tables if specified
        table_list = None
        if tables:
            table_list = [t.strip() for t in tables.split(',')]
            click.echo(f"Validating specific tables: {', '.join(table_list)}")
        
        # Initialize validator
        validator = DataValidator(config_manager)
        
        # Perform validation
        validation_results = validator.validate_migration(
            tables=table_list,
            quick_mode=quick,
            sample_size=sample_size
        )
        
        if output_format == 'json':
            import json
            click.echo(json.dumps(validation_results, indent=2))
            return
        
        # Display validation results
        click.echo(f"\n{Fore.CYAN}Validation Results{Style.RESET_ALL}")
        click.echo("=" * 60)
        
        overall_status = validation_results.get('overall_status', 'unknown')
        status_color = Fore.GREEN if overall_status == 'passed' else Fore.RED
        click.echo(f"Overall Status: {status_color}{overall_status.upper()}{Style.RESET_ALL}")
        
        # Display table-by-table results
        table_results = validation_results.get('tables', {})
        if table_results:
            table_data = []
            
            for table_name, result in table_results.items():
                source_count = result.get('source_count', 0)
                target_count = result.get('target_count', 0)
                count_match = result.get('count_match', False)
                
                count_status = f"{Fore.GREEN}✓{Style.RESET_ALL}" if count_match else f"{Fore.RED}✗{Style.RESET_ALL}"
                
                validation_status = result.get('validation_status', 'unknown')
                if validation_status == 'passed':
                    status_display = f"{Fore.GREEN}PASSED{Style.RESET_ALL}"
                elif validation_status == 'failed':
                    status_display = f"{Fore.RED}FAILED{Style.RESET_ALL}"
                else:
                    status_display = f"{Fore.YELLOW}PARTIAL{Style.RESET_ALL}"
                
                table_data.append([
                    table_name,
                    f"{source_count:,}",
                    f"{target_count:,}",
                    count_status,
                    status_display
                ])
            
            headers = ['Table', 'Source Count', 'Target Count', 'Count Match', 'Status']
            click.echo(f"\n{tabulate(table_data, headers=headers, tablefmt='grid')}")
        
        # Display detailed validation results if not quick mode
        if not quick:
            click.echo(f"\n{Fore.CYAN}Detailed Validation{Style.RESET_ALL}")
            
            for table_name, result in table_results.items():
                sample_results = result.get('sample_validation', {})
                if sample_results:
                    sampled_count = sample_results.get('sampled_records', 0)
                    matched_count = sample_results.get('matched_records', 0)
                    
                    if sampled_count > 0:
                        match_rate = (matched_count / sampled_count) * 100
                        click.echo(f"  {table_name}: {matched_count}/{sampled_count} samples matched ({match_rate:.1f}%)")
                        
                        # Show sample mismatches if any
                        mismatches = sample_results.get('mismatches', [])
                        if mismatches:
                            click.echo(f"    {Fore.YELLOW}Sample mismatches found:{Style.RESET_ALL}")
                            for mismatch in mismatches[:3]:  # Show first 3 mismatches
                                click.echo(f"      Record ID {mismatch.get('id', 'unknown')}: {mismatch.get('field', 'unknown field')} mismatch")
        
        # Display summary statistics
        summary = validation_results.get('summary', {})
        if summary:
            click.echo(f"\n{Fore.CYAN}Summary{Style.RESET_ALL}")
            click.echo(f"Total tables validated: {summary.get('total_tables', 0)}")
            click.echo(f"Tables passed: {summary.get('tables_passed', 0)}")
            click.echo(f"Tables failed: {summary.get('tables_failed', 0)}")
            click.echo(f"Total records validated: {summary.get('total_records_validated', 0):,}")
            
            if 'validation_time' in summary:
                click.echo(f"Validation time: {summary['validation_time']}")
        
        # Display recommendations
        issues = validation_results.get('issues', [])
        if issues:
            click.echo(f"\n{Fore.YELLOW}Issues Found{Style.RESET_ALL}")
            for issue in issues:
                click.echo(f"  • {issue}")
        
        # Exit with appropriate code
        if overall_status == 'failed':
            raise click.Abort()
        
    except Exception as e:
        logger.error(f"Validation failed: {str(e)}")
        click.echo(f"{Fore.RED}✗ Validation failed: {str(e)}{Style.RESET_ALL}", err=True)
        raise click.Abort()






