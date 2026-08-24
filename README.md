# BS Mumbai Telegram Downloader

A high-performance standalone Python CLI tool that fetches the latest **Business Standard — Mumbai edition** PDF from the public Telegram channel [`@business_standard_newspapers_pdf`](https://t.me/business_standard_newspapers_pdf) and saves it locally with a consistent naming format.

---

## Features

- **High-Speed Parallel Chunk Downloads**: Uses `FastTelethon` multi-connection chunked downloading and native C-accelerated `cryptg` decryption for maximum download throughput (5–20+ MB/s).
- **Auto-Open PDF in Default Viewer**: Pass `-o` / `--open` to immediately launch the PDF in your default PDF reader (Adobe Acrobat, Chrome, Edge, SumatraPDF, etc.) upon download completion (or if already downloaded).
- **Instant Open Latest**: Use `--open-latest` to instantly open your most recently downloaded local newspaper without connecting to Telegram.
- **Automated Edition Detection**: Scans recent Telegram messages, filtering by edition keyword (`mumbai`), publisher keyword (`bs`), and extracting/normalizing publication dates (e.g. `24.08.2026`, `24-08-2026`, `24_08_2026` -> `24-08-2026`).
- **Duplicate Prevention (State Tracking)**: Checks if the target edition file already exists in `downloads/` and skips re-downloading unless `--force` is specified.
- **Specific Date Lookup**: Supports `--date DD-MM-YYYY` to backfill or download specific past editions.
- **Session Persistence**: Performs one-time interactive login using Telethon, storing the `.session` file under `session/` for silent future runs.
- **Secure & GitHub-Ready**: Strictly excludes `.env`, `config.toml`, `.session`, and downloaded files from Git tracking.
- **Global `pytool` Shims**: Registered with `pytool` as `bs-mumbai-downloader` and `bsmumbai` for direct execution from any terminal.

---

## Project Structure

```
D:\PythonTools\bs-mumbai-downloader\
├── pyproject.toml               # Project metadata & pinned dependencies
├── config.toml                  # Local configuration with API credentials (gitignored)
├── config.example.toml          # Template configuration
├── .env                         # Local environment file for credentials (gitignored)
├── .env.example                 # Template environment file
├── .gitignore                   # Ignores credentials, session, and downloads
├── src/
│   └── bs_downloader/
│       ├── __init__.py          # Package init & version
│       ├── main.py              # CLI entry point & user interface
│       ├── telegram_client.py   # Telethon connection, search, & download orchestration
│       ├── fast_download.py     # FastTelethon multi-connection parallel downloader
│       ├── state.py             # Download state checking, file resolution, & viewer launcher
│       └── config.py            # TOML/.env config loader & validator
├── tests/                       # Unit tests (pytest)
├── downloads/                   # Downloaded PDF files (gitignored)
└── session/                     # Telethon .session authentication file (gitignored)
```

---

## One-Time Setup

### 1. Telegram API Credentials
1. Log in to [https://my.telegram.org/apps](https://my.telegram.org/apps) with your Telegram account.
2. Click **API development tools** and create an app (App title: `BS Downloader`, Short name: `bsdownloader`, Platform: `Desktop`).
3. Copy your `api_id` and `api_hash`.

### 2. Configure Credentials

#### Option A (Recommended): Create `.env`
Create a `.env` file (copied from `.env.example`):

```env
TELEGRAM_API_ID=YOUR_API_ID
TELEGRAM_API_HASH="YOUR_API_HASH"
```

#### Option B: Configure `config.toml`
Or set in `config.toml`:

```toml
[telegram]
api_id = 0                                 # Replace with your api_id
api_hash = ""                              # Replace with your api_hash
channel = "business_standard_newspapers_pdf"
session_path = "session/bs_downloader"

[download]
target_folder = "downloads"
edition_keyword = "mumbai"
publisher_keyword = "bs"
scan_message_limit = 100
filename_pattern = "BS_Mumbai_{date}.pdf"
auto_open = false                          # set to true to always auto-open the PDF
```

---

## Usage

### Via `pytool` Shims (From Anywhere in Terminal)

```bash
# Download and immediately OPEN the PDF in your default viewer
bsmumbai -o
# or
bsmumbai --open

# Download today's Mumbai edition without opening
bsmumbai

# Instantly open the most recently downloaded local PDF without connecting to Telegram
bsmumbai --open-latest

# Fetch and open a specific date (e.g. 24-08-2026)
bsmumbai --date 24-08-2026 -o

# Force re-download even if already downloaded
bsmumbai --force

# Scan deeper into channel history
bsmumbai --limit 200

# List existing downloaded editions
bsmumbai --list

# Enable debug logging
bsmumbai --verbose
```

---

## Running Tests

```bash
cd D:\PythonTools\bs-mumbai-downloader
uv run pytest -v
```
