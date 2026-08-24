"""Tests for configuration loading, validation, and environment variables."""

import os
from pathlib import Path
import pytest

from bs_downloader.config import ConfigError, load_config, load_dotenv


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch):
    """Ensure a clean environment for every config test."""
    for key in ["TELEGRAM_API_ID", "TELEGRAM_API_HASH", "TG_API_ID", "TG_API_HASH"]:
        monkeypatch.delenv(key, raising=False)


def test_load_config_missing_file(tmp_path: Path):
    missing_config = tmp_path / "non_existent.toml"
    with pytest.raises(ConfigError, match="Specified configuration file does not exist"):
        load_config(missing_config, load_env=False)


def test_load_config_unconfigured_credentials(tmp_path: Path):
    config_file = tmp_path / "config.toml"
    config_file.write_text(
        """
[telegram]
api_id = 0
api_hash = ""
channel = "business_standard_newspapers_pdf"

[download]
target_folder = "downloads"
        """
    )
    with pytest.raises(ConfigError, match="Telegram API credentials are not configured"):
        load_config(config_file, validate_auth=True, load_env=False)

    cfg = load_config(config_file, validate_auth=False, load_env=False)
    assert cfg.telegram.api_id == 0
    with pytest.raises(ConfigError, match="Telegram API credentials are not configured"):
        from bs_downloader.config import validate_credentials
        validate_credentials(cfg)


def test_load_config_from_env_vars(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("TELEGRAM_API_ID", "99887766")
    monkeypatch.setenv("TELEGRAM_API_HASH", "hash_from_env_var")

    config_file = tmp_path / "config.toml"
    config_file.write_text(
        """
[telegram]
api_id = 0
api_hash = ""

[download]
target_folder = "downloads"
        """
    )

    cfg = load_config(config_file, validate_auth=True, load_env=False)
    assert cfg.telegram.api_id == 99887766
    assert cfg.telegram.api_hash == "hash_from_env_var"


def test_load_config_from_dotenv_file(tmp_path: Path):
    dotenv_file = tmp_path / ".env"
    dotenv_file.write_text("TELEGRAM_API_ID=55443322\nTELEGRAM_API_HASH=\"hash_from_dotenv\"\n")

    config_file = tmp_path / "config.toml"
    config_file.write_text(
        """
[telegram]
api_id = 0
api_hash = ""

[download]
target_folder = "downloads"
        """
    )

    cfg = load_config(config_file, validate_auth=True, dotenv_path=dotenv_file, load_env=True)
    assert cfg.telegram.api_id == 55443322
    assert cfg.telegram.api_hash == "hash_from_dotenv"


def test_load_config_valid(tmp_path: Path):
    session_dir = tmp_path / "session"
    target_dir = tmp_path / "my_downloads"
    config_file = tmp_path / "config.toml"
    config_file.write_text(
        f"""
[telegram]
api_id = 12345678
api_hash = "abcdef0123456789abcdef0123456789"
channel = "test_channel"
session_path = "{session_dir.as_posix()}/custom_session"

[download]
target_folder = "{target_dir.as_posix()}"
edition_keyword = "mumbai"
publisher_keyword = "bs"
scan_message_limit = 50
filename_pattern = "BS_{{date}}.pdf"
        """
    )
    cfg = load_config(config_file, load_env=False)
    assert cfg.telegram.api_id == 12345678
    assert cfg.telegram.api_hash == "abcdef0123456789abcdef0123456789"
    assert cfg.telegram.channel == "test_channel"
    assert cfg.telegram.session_path.name == "custom_session"
    assert cfg.download.target_folder.name == "my_downloads"
    assert cfg.download.edition_keyword == "mumbai"
    assert cfg.download.publisher_keyword == "bs"
    assert cfg.download.scan_message_limit == 50
    assert cfg.download.filename_pattern == "BS_{date}.pdf"
