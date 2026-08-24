"""Telethon client integration, message search, filtering, and media downloader."""

from __future__ import annotations

import datetime
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Callable, Optional

from rich.console import Console
from rich.progress import (
    BarColumn,
    DownloadColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeRemainingColumn,
    TransferSpeedColumn,
)
from telethon import TelegramClient
from telethon.tl.custom.message import Message

if TYPE_CHECKING:
    from bs_downloader.config import AppConfig

logger = logging.getLogger(__name__)

# Regex for matching DD.MM.YYYY, DD-MM-YYYY, DD_MM_YYYY, DD/MM/YYYY and 2-digit years
# Uses lookarounds (?<!\d) and (?!\d) instead of \b so underscores are handled cleanly
DMY_REGEX = re.compile(r"(?<!\d)(\d{1,2})[.\-_\s/](\d{1,2})[.\-_\s/](\d{2,4})(?!\d)")
# Regex for matching YYYY-MM-DD, YYYY.MM.DD
YMD_REGEX = re.compile(r"(?<!\d)(\d{4})[.\-_\s/](\d{1,2})[.\-_\s/](\d{1,2})(?!\d)")


@dataclass
class EditionMatch:
    """Represents a matched newspaper message."""
    message: Message
    normalized_date: str
    filename: str
    caption: str
    has_publisher_keyword: bool
    file_size: int


def normalize_dmy(day_str: str, month_str: str, year_str: str) -> str | None:
    """Normalize day, month, year components into DD-MM-YYYY format."""
    try:
        day = int(day_str)
        month = int(month_str)
        year = int(year_str)
        if year < 100:
            year += 2000
        # Calendar validation
        valid_date = datetime.date(year, month, day)
        return valid_date.strftime("%d-%m-%Y")
    except (ValueError, OverflowError):
        return None


def normalize_ymd(year_str: str, month_str: str, day_str: str) -> str | None:
    """Normalize year, month, day components into DD-MM-YYYY format."""
    try:
        year = int(year_str)
        month = int(month_str)
        day = int(day_str)
        valid_date = datetime.date(year, month, day)
        return valid_date.strftime("%d-%m-%Y")
    except (ValueError, OverflowError):
        return None


def extract_date(
    filename: str,
    caption: str,
    fallback_datetime: Optional[datetime.datetime] = None,
) -> Optional[str]:
    """Extract and normalize publication date from filename or caption.

    Args:
        filename: Name of the file attached to the message.
        caption: Caption or message text.
        fallback_datetime: Message timestamp to use if no date pattern is found.

    Returns:
        Date string in 'DD-MM-YYYY' format, or None if no date can be determined.
    """
    for text in (filename, caption):
        if not text:
            continue

        # Try DD-MM-YYYY first (standard Indian newspaper format)
        for match in DMY_REGEX.finditer(text):
            day_str, month_str, year_str = match.groups()
            norm = normalize_dmy(day_str, month_str, year_str)
            if norm:
                return norm

        # Try YYYY-MM-DD
        for match in YMD_REGEX.finditer(text):
            year_str, month_str, day_str = match.groups()
            norm = normalize_ymd(year_str, month_str, day_str)
            if norm:
                return norm

    if fallback_datetime:
        return fallback_datetime.strftime("%d-%m-%Y")

    return None


def get_filename_from_message(msg: Message) -> str:
    """Extract filename from Telethon message document attributes or file."""
    if msg.file and msg.file.name:
        return msg.file.name

    if msg.document and hasattr(msg.document, "attributes"):
        for attr in msg.document.attributes:
            if hasattr(attr, "file_name") and attr.file_name:
                return attr.file_name

    return ""


async def create_and_start_client(config: AppConfig) -> TelegramClient:
    """Initialize and start the Telethon TelegramClient.

    This triggers an interactive login (phone, OTP, 2FA) on first run,
    and uses the persisted session file on subsequent runs.
    """
    session_file = str(config.telegram.session_path)
    client = TelegramClient(
        session_file,
        config.telegram.api_id,
        config.telegram.api_hash,
    )
    await client.start()
    return client


async def find_edition(
    client: TelegramClient,
    channel_name: str,
    edition_keyword: str,
    publisher_keyword: str = "",
    limit: int = 100,
    target_date: Optional[str] = None,
) -> Optional[EditionMatch]:
    """Scan recent channel messages for matching newspaper edition.

    Args:
        client: Connected Telethon TelegramClient.
        channel_name: Public channel username or entity ID.
        edition_keyword: Case-insensitive keyword to match (e.g. 'mumbai').
        publisher_keyword: Optional secondary keyword to match (e.g. 'bs').
        limit: Number of recent messages to scan.
        target_date: Optional target date in 'DD-MM-YYYY' format.

    Returns:
        EditionMatch instance if found, None otherwise.
    """
    logger.debug(
        "Resolving channel entity '%s' and scanning up to %d messages...",
        channel_name,
        limit,
    )
    channel = await client.get_entity(channel_name)

    edition_regex = re.compile(re.escape(edition_keyword), re.IGNORECASE)
    publisher_regex = (
        re.compile(re.escape(publisher_keyword), re.IGNORECASE)
        if publisher_keyword
        else None
    )

    scanned_count = 0
    document_count = 0

    async for msg in client.iter_messages(channel, limit=limit):
        scanned_count += 1
        if not msg.document:
            continue

        document_count += 1
        filename = get_filename_from_message(msg)
        caption = msg.message or ""
        haystack = f"{filename} {caption}"

        # Match edition keyword
        if not edition_regex.search(haystack):
            logger.debug("Skipping message %d: does not match edition keyword '%s'", msg.id, edition_keyword)
            continue

        # Check publisher keyword
        has_pub = bool(publisher_regex.search(haystack)) if publisher_regex else True
        if publisher_regex and not has_pub:
            logger.warning(
                "Message %d matched edition '%s' but missing publisher keyword '%s' in '%s'.",
                msg.id,
                edition_keyword,
                publisher_keyword,
                haystack.strip(),
            )

        # Extract normalized date
        msg_date = extract_date(filename, caption, msg.date)
        if not msg_date:
            logger.warning("Message %d matched '%s' but could not resolve date.", msg.id, haystack.strip())
            continue

        # Target date filter
        if target_date and msg_date != target_date:
            logger.debug(
                "Message %d matches date '%s', but target is '%s'. Continuing scan...",
                msg.id,
                msg_date,
                target_date,
            )
            continue

        file_size = msg.document.size if msg.document else 0

        logger.info(
            "Found matching edition: Date=%s, File='%s', Size=%.2f MB",
            msg_date,
            filename or "[Unnamed document]",
            file_size / (1024 * 1024),
        )

        return EditionMatch(
            message=msg,
            normalized_date=msg_date,
            filename=filename,
            caption=caption,
            has_publisher_keyword=has_pub,
            file_size=file_size,
        )

    logger.debug(
        "Scan complete: scanned %d messages (%d documents), no matching edition found.",
        scanned_count,
        document_count,
    )
    return None


from bs_downloader.fast_download import download_file


async def download_edition(
    client: TelegramClient,
    msg: Message,
    save_path: Path,
    total_size: int = 0,
    console: Optional[Console] = None,
) -> Path:
    """Download the media from a Telegram message to a local file with progress reporting.

    Uses parallel chunked download (FastTelethon) for high throughput, falling back
    to standard Telethon download_media if necessary.

    Args:
        client: Connected Telethon TelegramClient.
        msg: Message containing document to download.
        save_path: Destination Path.
        total_size: File size in bytes for progress bar calculation.
        console: Optional Rich Console for progress bar display.

    Returns:
        Path to the successfully downloaded file.
    """
    save_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = save_path.with_suffix(".tmp")

    if temp_path.exists():
        temp_path.unlink()

    if console is None:
        console = Console()

    doc_size = total_size or (msg.document.size if msg.document else 0)

    with Progress(
        SpinnerColumn(),
        TextColumn("[bold cyan]{task.description}[/bold cyan]"),
        BarColumn(bar_width=40),
        DownloadColumn(),
        TransferSpeedColumn(),
        TimeRemainingColumn(),
        console=console,
    ) as progress:
        task = progress.add_task(
            f"Downloading {save_path.name}",
            total=doc_size if doc_size > 0 else None,
        )

        def progress_callback(received_bytes: int, total_bytes: int) -> None:
            progress.update(task, completed=received_bytes, total=total_bytes or doc_size)

        if msg.document:
            try:
                with temp_path.open("wb") as out:
                    await download_file(
                        client=client,
                        location=msg.document,
                        out=out,
                        progress_callback=progress_callback,
                    )
            except Exception as e:
                logger.warning(
                    "Parallel download encountered an issue (%s); falling back to standard download...",
                    e,
                )
                if temp_path.exists():
                    temp_path.unlink()
                await client.download_media(
                    msg,
                    file=str(temp_path),
                    progress_callback=progress_callback,
                )
        else:
            await client.download_media(
                msg,
                file=str(temp_path),
                progress_callback=progress_callback,
            )

    # Atomic rename from .tmp to final destination
    if temp_path.exists():
        if save_path.exists():
            save_path.unlink()
        temp_path.replace(save_path)

    return save_path

