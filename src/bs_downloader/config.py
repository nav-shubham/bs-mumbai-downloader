"""Configuration loader and validator for BS Mumbai Downloader."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

if sys.version_info >= (3, 11):
    import tomllib
else:
    try:
        import tomli as tomllib
    except ImportError:
        raise ImportError(
            "tomli is required for Python < 3.11. Install it via 'uv add tomli'."
        )


class ConfigError(Exception):
    """Raised when configuration is missing or invalid."""
    pass


@dataclass(frozen=True)
class TelegramConfig:
    api_id: int
    api_hash: str
    channel: str
    session_path: Path


@dataclass(frozen=True)
class DownloadConfig:
    target_folder: Path
    edition_keyword: str
    publisher_keyword: str
    scan_message_limit: int
    filename_pattern: str
    auto_open: bool = False


@dataclass(frozen=True)
class AppConfig:
    telegram: TelegramConfig
    download: DownloadConfig
    project_root: Path
    config_file_path: Path


def find_project_root() -> Path:
    """Find the root directory of the project."""
    current = Path(__file__).resolve().parent
    for parent in [current, *current.parents]:
        if (parent / "pyproject.toml").exists() or (parent / "config.toml").exists():
            return parent
    return Path.cwd()


def load_dotenv(dotenv_path: Path | None = None) -> None:
    """Load key-value pairs from .env into os.environ if not already present."""
    if dotenv_path is None:
        root = find_project_root()
        for candidate in (Path.cwd() / ".env", root / ".env"):
            if candidate.exists():
                dotenv_path = candidate
                break

    if not dotenv_path or not dotenv_path.exists():
        return

    try:
        with open(dotenv_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    key, value = line.split("=", 1)
                    key = key.strip()
                    value = value.strip().strip("'\"")
                    if key and key not in os.environ:
                        os.environ[key] = value
    except Exception:
        pass


def validate_credentials(config: AppConfig) -> None:
    """Verify that Telegram API credentials are configured with non-placeholder values.

    Raises:
        ConfigError: If api_id or api_hash is missing or placeholder.
    """
    api_id = config.telegram.api_id
    api_hash = config.telegram.api_hash

    if not api_id or not api_hash or api_id == 0 or api_hash == "":
        cfg_path = config.config_file_path
        env_path = config.project_root / ".env"
        raise ConfigError(
            f"Telegram API credentials are not configured.\n\n"
            f"Please configure your credentials using either .env or config.toml:\n\n"
            f"Option 1 (Recommended): Set in '{env_path}'\n"
            f"   TELEGRAM_API_ID=<your_api_id_number>\n"
            f"   TELEGRAM_API_HASH=\"<your_api_hash_string>\"\n\n"
            f"Option 2: Set in '{cfg_path}'\n"
            f"   api_id = <your_api_id_number>\n"
            f"   api_hash = \"<your_api_hash_string>\"\n\n"
            f"Get your credentials from https://my.telegram.org/apps"
        )


def load_config(
    config_path: Path | str | None = None,
    validate_auth: bool = False,
    dotenv_path: Path | None = None,
    load_env: bool = True,
) -> AppConfig:
    """Load configuration from .env and config.toml.

    Args:
        config_path: Optional path to config file. If None, auto-detected.
        validate_auth: If True, validates api_id and api_hash immediately.
        dotenv_path: Optional path to .env file.
        load_env: If True, automatically loads key-value pairs from .env.

    Returns:
        AppConfig instance with resolved paths.

    Raises:
        ConfigError: If config file is missing, malformed, or has invalid credentials.
    """
    root = find_project_root()
    if load_env:
        load_dotenv(dotenv_path)

    if config_path:
        path = Path(config_path).resolve()
    else:
        # Check current working directory first, then project root
        cwd_config = Path.cwd() / "config.toml"
        root_config = root / "config.toml"
        if cwd_config.exists():
            path = cwd_config
        elif root_config.exists():
            path = root_config
        else:
            example_path = root / "config.example.toml"
            raise ConfigError(
                f"Configuration file not found.\n"
                f"Expected config.toml at: {root_config}\n\n"
                f"To fix this:\n"
                f"1. Copy '{example_path.name}' to 'config.toml'\n"
                f"2. Or create a '.env' file with TELEGRAM_API_ID and TELEGRAM_API_HASH"
            )

    if not path.exists():
        raise ConfigError(f"Specified configuration file does not exist: {path}")

    try:
        with open(path, "rb") as f:
            raw_config: dict[str, Any] = tomllib.load(f)
    except Exception as e:
        raise ConfigError(f"Failed to parse configuration file '{path}': {e}") from e

    telegram_raw = raw_config.get("telegram", {})
    download_raw = raw_config.get("download", {})

    # Check environment variables first, then fallback to config.toml
    env_api_id = os.getenv("TELEGRAM_API_ID") or os.getenv("TG_API_ID")
    env_api_hash = os.getenv("TELEGRAM_API_HASH") or os.getenv("TG_API_HASH")

    api_id_raw = env_api_id if env_api_id is not None else telegram_raw.get("api_id")
    api_hash_raw = env_api_hash if env_api_hash is not None else telegram_raw.get("api_hash", "")

    try:
        api_id = int(api_id_raw) if api_id_raw is not None else 0
    except (ValueError, TypeError):
        api_id = 0

    api_hash = str(api_hash_raw).strip()

    channel = telegram_raw.get("channel", "business_standard_newspapers_pdf").strip()
    session_raw = telegram_raw.get("session_path", "session/bs_downloader").strip()
    session_path = Path(session_raw)
    if not session_path.is_absolute():
        session_path = root / session_path

    # Ensure session directory exists
    session_path.parent.mkdir(parents=True, exist_ok=True)

    # Extract download section
    target_raw = download_raw.get("target_folder", "downloads").strip()
    target_folder = Path(target_raw)
    if not target_folder.is_absolute():
        target_folder = root / target_folder

    # Ensure downloads directory exists
    target_folder.mkdir(parents=True, exist_ok=True)

    edition_keyword = str(download_raw.get("edition_keyword", "mumbai")).strip()
    publisher_keyword = str(download_raw.get("publisher_keyword", "bs")).strip()
    scan_limit = int(download_raw.get("scan_message_limit", 100))
    filename_pattern = str(download_raw.get("filename_pattern", "BS_Mumbai_{date}.pdf")).strip()
    auto_open = bool(download_raw.get("auto_open", False))

    telegram_cfg = TelegramConfig(
        api_id=api_id,
        api_hash=api_hash,
        channel=channel,
        session_path=session_path,
    )

    download_cfg = DownloadConfig(
        target_folder=target_folder,
        edition_keyword=edition_keyword,
        publisher_keyword=publisher_keyword,
        scan_message_limit=scan_limit,
        filename_pattern=filename_pattern,
        auto_open=auto_open,
    )

    app_config = AppConfig(
        telegram=telegram_cfg,
        download=download_cfg,
        project_root=root,
        config_file_path=path,
    )

    if validate_auth:
        validate_credentials(app_config)

    return app_config
