"""Tests for state checking and target path generation."""

from pathlib import Path
from unittest.mock import patch

from bs_downloader.state import (
    get_target_filepath,
    is_already_downloaded,
    list_downloaded_files,
    open_file_in_viewer,
)


def test_get_target_filepath(tmp_path: Path):
    target = get_target_filepath(tmp_path, "BS_Mumbai_{date}.pdf", "24-08-2026")
    assert target == tmp_path / "BS_Mumbai_24-08-2026.pdf"


def test_is_already_downloaded(tmp_path: Path):
    target = tmp_path / "BS_Mumbai_24-08-2026.pdf"
    assert not is_already_downloaded(target)

    # Empty file
    target.touch()
    assert not is_already_downloaded(target)

    # Non-empty file
    target.write_bytes(b"%PDF-1.4 test content")
    assert is_already_downloaded(target)


def test_list_downloaded_files(tmp_path: Path):
    file1 = tmp_path / "BS_Mumbai_22-08-2026.pdf"
    file2 = tmp_path / "BS_Mumbai_23-08-2026.pdf"
    non_pdf = tmp_path / "readme.txt"

    file1.write_bytes(b"pdf 1")
    file2.write_bytes(b"pdf 2")
    non_pdf.write_bytes(b"text")

    downloaded = list_downloaded_files(tmp_path)
    assert len(downloaded) == 2
    assert file1 in downloaded
    assert file2 in downloaded
    assert non_pdf not in downloaded


def test_open_file_in_viewer_nonexistent(tmp_path: Path):
    assert not open_file_in_viewer(tmp_path / "nonexistent.pdf")


def test_open_file_in_viewer_success(tmp_path: Path):
    file = tmp_path / "test.pdf"
    file.write_bytes(b"dummy")
    with patch("os.startfile", create=True) as mock_startfile:
        assert open_file_in_viewer(file) is True
        mock_startfile.assert_called_once()
