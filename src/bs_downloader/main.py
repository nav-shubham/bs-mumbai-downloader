"""CLI Entry point for BS Mumbai Telegram Downloader."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path
from typing import Optional

from rich.console import Console
from rich.logging import RichHandler
from rich.panel import Panel
from rich.table import Table
from telethon.errors import (
    FloodWaitError,
    PhoneNumberInvalidError,
    RPCError,
    SessionPasswordNeededError,
)

from bs_downloader import __version__
from bs_downloader.config import (
    AppConfig,
    ConfigError,
    load_config,
    validate_credentials,
)
from bs_downloader.state import (
    get_target_filepath,
    is_already_downloaded,
    list_downloaded_files,
    open_file_in_viewer,
)
from bs_downloader.telegram_client import (
    create_and_start_client,
    download_edition,
    extract_date,
    find_edition,
)

console = Console()


def setup_logging(verbose: bool) -> None:
    """Configure application logging level and formatting."""
    log_level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format="%(message)s",
        datefmt="[%X]",
        handlers=[
            RichHandler(
                console=console,
                show_time=False,
                show_path=verbose,
                markup=True,
                rich_tracebacks=verbose,
            )
        ],
    )


def normalize_input_date(date_str: str) -> Optional[str]:
    """Normalize user-supplied date string into DD-MM-YYYY format."""
    return extract_date(date_str, "")


def print_banner() -> None:
    """Display CLI application banner."""
    console.print(
        Panel.fit(
            f"[bold cyan]BS Mumbai Telegram Downloader[/bold cyan] [dim]v{__version__}[/dim]\n"
            f"[white]Fetches Business Standard Mumbai edition PDF from Telegram[/white]",
            border_style="cyan",
        )
    )


def show_downloaded_files(target_folder: Path) -> None:
    """Print a table of all existing downloaded files."""
    files = list_downloaded_files(target_folder)
    if not files:
        console.print(f"[yellow]No downloaded editions found in:[/] {target_folder}")
        return

    table = Table(title=f"Downloaded Editions ({target_folder})", border_style="cyan")
    table.add_column("Filename", style="green")
    table.add_column("Size (MB)", justify="right", style="cyan")
    table.add_column("Last Modified", justify="right", style="dim")

    for f in files:
        size_mb = f.stat().st_size / (1024 * 1024)
        mtime = f.stat().st_mtime
        from datetime import datetime

        mtime_str = datetime.fromtimestamp(mtime).strftime("%d-%m-%Y %H:%M:%S")
        table.add_row(f.name, f"{size_mb:.2f} MB", mtime_str)

    console.print(table)


async def run_downloader(args: argparse.Namespace, config: AppConfig) -> int:
    """Core download orchestration logic.

    Returns:
        Exit code (0 for success/already-downloaded, 1 for errors).
    """
    should_open = bool(args.open or config.download.auto_open)

    # Validate API credentials before attempting to connect
    try:
        validate_credentials(config)
    except ConfigError as e:
        console.print(Panel(f"[bold red]Configuration Error[/bold red]\n\n{e}", border_style="red"))
        return 1

    target_date = None
    if args.date:
        target_date = normalize_input_date(args.date)
        if not target_date:
            console.print(
                f"[bold red]Error:[/] Invalid date format '{args.date}'. "
                f"Please use DD-MM-YYYY (e.g. 24-08-2026)."
            )
            return 1
        console.print(f"[dim]Searching specifically for date:[/] [bold cyan]{target_date}[/bold cyan]")

    scan_limit = args.limit if args.limit is not None else config.download.scan_message_limit

    # Connect to Telegram
    with console.status("[bold green]Connecting to Telegram session...[/bold green]", spinner="dots"):
        try:
            client = await create_and_start_client(config)
        except SessionPasswordNeededError:
            console.print(
                "[bold red]2FA Password Required:[/] Your Telegram account has Two-Step Verification enabled.\n"
                "Please run interactively in a console to enter your 2FA password."
            )
            return 1
        except PhoneNumberInvalidError:
            console.print("[bold red]Authentication Error:[/] Invalid phone number provided.")
            return 1
        except (RPCError, ConnectionError, OSError) as e:
            console.print(f"[bold red]Connection Error:[/] Could not connect to Telegram: {e}")
            return 1

    try:
        # Search for edition
        channel_name = config.telegram.channel
        status_msg = f"[bold green]Scanning @{channel_name} (limit: {scan_limit}) for Mumbai edition...[/bold green]"
        with console.status(status_msg, spinner="dots"):
            match = await find_edition(
                client=client,
                channel_name=channel_name,
                edition_keyword=config.download.edition_keyword,
                publisher_keyword=config.download.publisher_keyword,
                limit=scan_limit,
                target_date=target_date,
            )

        if not match:
            if target_date:
                console.print(
                    f"[bold red]Not Found:[/] No Mumbai edition found for date [bold cyan]{target_date}[/bold cyan] "
                    f"within the last {scan_limit} messages.\n"
                    f"[dim]Tip: You can increase the search depth using '--limit <number>' (e.g. --limit 200).[/dim]"
                )
            else:
                console.print(
                    f"[bold yellow]Not Found:[/] No recent Mumbai edition found within the last {scan_limit} messages.\n"
                    f"[dim]Today's edition may not have been posted to @{channel_name} yet.[/dim]\n"
                    f"[dim]Tip: Try again later or increase search depth with '--limit <number>'.[/dim]"
                )
            return 1

        # Check target filepath & state
        target_path = get_target_filepath(
            target_folder=config.download.target_folder,
            filename_pattern=config.download.filename_pattern,
            date_str=match.normalized_date,
        )

        if is_already_downloaded(target_path) and not args.force:
            file_size_mb = target_path.stat().st_size / (1024 * 1024)
            console.print(
                f"[bold green]✓ Already downloaded:[/] Edition for [bold cyan]{match.normalized_date}[/bold cyan] "
                f"already exists at:\n  [bold]{target_path}[/bold] ({file_size_mb:.2f} MB)\n"
                f"[dim](Use --force to re-download if needed)[/dim]"
            )
            if should_open:
                console.print(f"[dim]Opening [cyan]{target_path.name}[/cyan] in default viewer...[/dim]")
                open_file_in_viewer(target_path)
            return 0

        # Download media
        console.print(
            f"[bold cyan]Found Edition:[/] [bold]{match.normalized_date}[/bold] "
            f"([dim]{match.filename or 'Document'}[/dim])"
        )

        saved_file = await download_edition(
            client=client,
            msg=match.message,
            save_path=target_path,
            total_size=match.file_size,
            console=console,
        )

        final_size_mb = saved_file.stat().st_size / (1024 * 1024)
        console.print(
            Panel.fit(
                f"[bold green]✓ Download Complete![/bold green]\n\n"
                f"[bold]Edition Date:[/] {match.normalized_date}\n"
                f"[bold]File Size:[/]    {final_size_mb:.2f} MB\n"
                f"[bold]Saved Path:[/]   [cyan]{saved_file.resolve()}[/cyan]",
                border_style="green",
            )
        )

        if should_open:
            console.print(f"[dim]Opening [cyan]{saved_file.name}[/cyan] in default viewer...[/dim]")
            open_file_in_viewer(saved_file)

        return 0

    finally:
        await client.disconnect()


def build_parser() -> argparse.ArgumentParser:
    """Construct CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="bs-downloader",
        description="Download the latest Business Standard Mumbai edition PDF from Telegram.",
    )
    parser.add_argument(
        "--date",
        type=str,
        help="Target edition date in DD-MM-YYYY format (e.g. 24-08-2026) for backfilling.",
    )
    parser.add_argument(
        "-o",
        "--open",
        action="store_true",
        help="Open the PDF in the default PDF viewer after downloading or if already downloaded.",
    )
    parser.add_argument(
        "--open-latest",
        action="store_true",
        help="Open the most recently downloaded PDF edition locally without connecting to Telegram.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-download the edition even if the file already exists locally.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        help="Override the number of recent messages to scan (default from config.toml).",
    )
    parser.add_argument(
        "--config",
        type=str,
        help="Path to custom config.toml configuration file.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List all existing downloaded PDF editions and exit.",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable debug-level logging and detailed error tracebacks.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def main() -> None:
    """Synchronous CLI entry point."""
    parser = build_parser()
    args = parser.parse_args()

    setup_logging(args.verbose)
    print_banner()

    try:
        config = load_config(args.config)
    except ConfigError as e:
        console.print(Panel(f"[bold red]Configuration Error[/bold red]\n\n{e}", border_style="red"))
        sys.exit(1)
    except Exception as e:
        if args.verbose:
            console.print_exception()
        else:
            console.print(f"[bold red]Unexpected Error loading configuration:[/] {e}")
        sys.exit(1)

    if args.list:
        show_downloaded_files(config.download.target_folder)
        sys.exit(0)

    if args.open_latest:
        files = list_downloaded_files(config.download.target_folder)
        if not files:
            console.print(f"[yellow]No downloaded editions found in:[/] {config.download.target_folder}")
            sys.exit(1)
        latest_file = files[0]
        console.print(f"[bold green]Opening latest downloaded edition:[/] [cyan]{latest_file.name}[/cyan]")
        open_file_in_viewer(latest_file)
        sys.exit(0)

    try:
        exit_code = asyncio.run(run_downloader(args, config))
        sys.exit(exit_code)
    except KeyboardInterrupt:
        console.print("\n[yellow]Operation aborted by user.[/yellow]")
        sys.exit(130)
    except Exception as e:
        if args.verbose:
            console.print_exception()
        else:
            console.print(f"[bold red]Fatal Error:[/] {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
