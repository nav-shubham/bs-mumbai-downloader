"""Tests for CLI arguments and banner/helpers."""

from bs_downloader.main import build_parser, normalize_input_date


def test_build_parser_defaults():
    parser = build_parser()
    args = parser.parse_args([])
    assert args.date is None
    assert args.force is False
    assert args.limit is None
    assert args.config is None
    assert args.list is False
    assert args.open is False
    assert args.open_latest is False
    assert args.verbose is False


def test_build_parser_options():
    parser = build_parser()
    args = parser.parse_args([
        "--date", "24-08-2026",
        "-o",
        "--force",
        "--limit", "150",
        "--config", "custom_config.toml",
        "--verbose",
    ])
    assert args.date == "24-08-2026"
    assert args.open is True
    assert args.force is True
    assert args.limit == 150
    assert args.config == "custom_config.toml"
    assert args.verbose is True


def test_build_parser_open_latest():
    parser = build_parser()
    args = parser.parse_args(["--open-latest"])
    assert args.open_latest is True


def test_normalize_input_date():
    assert normalize_input_date("24-08-2026") == "24-08-2026"
    assert normalize_input_date("24.08.2026") == "24-08-2026"
    assert normalize_input_date("24/08/2026") == "24-08-2026"
    assert normalize_input_date("4.8.2026") == "04-08-2026"
    assert normalize_input_date("invalid-date") is None
