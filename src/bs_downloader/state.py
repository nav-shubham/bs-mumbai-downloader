"""State management, file verification, and viewer launching for downloads."""

from __future__ import annotations

import logging
import os
import platform
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)


def get_target_filepath(target_folder: Path, filename_pattern: str, date_str: str) -> Path:
    """Generate the full path for a downloaded edition based on date and pattern.

    Args:
        target_folder: Target folder Path.
        filename_pattern: Format string, e.g. "BS_Mumbai_{date}.pdf".
        date_str: Formatted date string, e.g. "24-08-2026".

    Returns:
        Path to the target file.
    """
    filename = filename_pattern.format(date=date_str)
    return target_folder / filename


def is_already_downloaded(target_path: Path) -> bool:
    """Check if the target file has already been downloaded and is non-empty.

    Args:
        target_path: Path to the target file.

    Returns:
        True if the file exists and has size > 0, False otherwise.
    """
    return target_path.exists() and target_path.stat().st_size > 0


def list_downloaded_files(target_folder: Path) -> list[Path]:
    """List all downloaded PDF files in the target directory.

    Args:
        target_folder: Target folder Path.

    Returns:
        List of Path objects sorted by modification time (newest first).
    """
    if not target_folder.exists():
        return []
    files = [f for f in target_folder.glob("*.pdf") if f.is_file()]
    return sorted(files, key=lambda f: f.stat().st_mtime, reverse=True)


def open_file_in_viewer(file_path: Path) -> bool:
    """Open a file in the system default application (e.g. default PDF viewer).

    Args:
        file_path: Path to the file to open.

    Returns:
        True if successfully launched, False otherwise.
    """
    if not file_path.exists():
        logger.error("Cannot open non-existent file: %s", file_path)
        return False

    try:
        resolved = str(file_path.resolve())
        if platform.system() == "Windows":
            os.startfile(resolved)
        elif platform.system() == "Darwin":
            subprocess.Popen(["open", resolved])
        else:
            subprocess.Popen(["xdg-open", resolved])
        return True
    except Exception as e:
        logger.error("Failed to open file '%s': %s", file_path, e)
        return False
