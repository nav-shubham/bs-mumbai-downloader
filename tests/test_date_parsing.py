"""Tests for date parsing and normalization logic."""

import datetime
import pytest

from bs_downloader.telegram_client import (
    extract_date,
    normalize_dmy,
    normalize_ymd,
)


@pytest.mark.parametrize(
    "day,month,year,expected",
    [
        ("24", "08", "2026", "24-08-2026"),
        ("24", "8", "2026", "24-08-2026"),
        ("4", "8", "2026", "04-08-2026"),
        ("24", "08", "26", "24-08-2026"),
        ("1", "1", "26", "01-01-2026"),
        ("29", "02", "2024", "29-02-2024"),  # Leap year valid
        ("29", "02", "2023", None),          # Non-leap year invalid
        ("32", "01", "2026", None),          # Invalid day
        ("15", "13", "2026", None),          # Invalid month
    ],
)
def test_normalize_dmy(day, month, year, expected):
    assert normalize_dmy(day, month, year) == expected


@pytest.mark.parametrize(
    "year,month,day,expected",
    [
        ("2026", "08", "24", "24-08-2026"),
        ("2026", "8", "4", "04-08-2026"),
        ("2026", "13", "01", None),
    ],
)
def test_normalize_ymd(year, month, day, expected):
    assert normalize_ymd(year, month, day) == expected


@pytest.mark.parametrize(
    "filename,caption,expected",
    [
        # Dot separated
        ("BS Mumbai 24.08.2026.pdf", "", "24-08-2026"),
        ("BS Mumbai 24.08.26.pdf", "", "24-08-2026"),
        # Dash separated
        ("BS_Mumbai_24-08-2026_ext.pdf", "", "24-08-2026"),
        ("BS-Mumbai-24-08-2026.pdf", "", "24-08-2026"),
        # Underscore separated
        ("BS_Mumbai_24_08_2026.pdf", "", "24-08-2026"),
        # Date in caption instead of filename
        ("document.pdf", "Business Standard Mumbai Edition 24.08.2026", "24-08-2026"),
        ("document.pdf", "BS Mumbai 24-08-2026 daily paper", "24-08-2026"),
        # Single digit day/month
        ("BS_Mumbai_4.8.2026.pdf", "", "04-08-2026"),
        # ISO format YYYY-MM-DD
        ("BS_Mumbai_2026-08-24.pdf", "", "24-08-2026"),
    ],
)
def test_extract_date(filename, caption, expected):
    assert extract_date(filename, caption) == expected


def test_extract_date_fallback():
    fallback = datetime.datetime(2026, 8, 24, 6, 30, 0)
    assert extract_date("", "", fallback_datetime=fallback) == "24-08-2026"
    assert extract_date("generic_name.pdf", "no date here", fallback_datetime=fallback) == "24-08-2026"
