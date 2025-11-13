#!/usr/bin/env python3
"""
Main CLI entry point for the SQLite to DynamoDB migration tool.
"""

import sys
import os
import click
from colorama import init, Fore, Style

# Initialize colorama for cross-platform colored output
init()

from migrator.cli.commands import (
    init_cmd,
    migrate_cmd,
    status_cmd,
    validate_cmd,
    reset_cmd
)


@click.group()
@click.version_option(version="1.0.0")
@click.pass_context
def cli(ctx):
    """
    SQLite to DynamoDB Migration Tool
    
    A comprehensive command-line tool for migrating data from SQLite databases
    to AWS DynamoDB with support for incremental migration, state management,
    and resume functionality.
    """
    ctx.ensure_object(dict)


# Register commands
cli.add_command(init_cmd.init)
cli.add_command(migrate_cmd.migrate)
cli.add_command(status_cmd.status)
cli.add_command(validate_cmd.validate)
cli.add_command(reset_cmd.reset)


def main():
    """Main entry point for the CLI application."""
    try:
        cli()
    except KeyboardInterrupt:
        click.echo(f"\n{Fore.YELLOW}Operation cancelled by user.{Style.RESET_ALL}")
        sys.exit(1)
    except Exception as e:
        click.echo(f"{Fore.RED}Error: {str(e)}{Style.RESET_ALL}", err=True)
        sys.exit(1)


if __name__ == "__main__":
    main()

