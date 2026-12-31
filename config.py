"""
config.py
---------
Central configuration for the File Automation System.
All tunable parameters live here so you never need to
hunt through source files to tweak behaviour.
"""

import os
from pathlib import Path

# ──────────────────────────────────────────────
# Root paths (resolved relative to this file)
# ──────────────────────────────────────────────
BASE_DIR: Path = Path(__file__).parent.resolve()

# Folder that the watcher monitors for new files
WATCH_FOLDER: Path = BASE_DIR / "incoming_files"

# Root of the organised output tree
ORGANIZED_FOLDER: Path = BASE_DIR / "organized"

# Directory for log files
LOG_FOLDER: Path = BASE_DIR / "logs"
LOG_FILE: Path = LOG_FOLDER / "app.log"
TRANSFER_HISTORY_FILE: Path = LOG_FOLDER / "transfers.json"
SETTINGS_FILE: Path = LOG_FOLDER / "settings.json"

# ──────────────────────────────────────────────
# Web & WebDAV server settings
# ──────────────────────────────────────────────
WEB_HOST: str = "0.0.0.0"
WEB_PORT: int = 5000

WEBDAV_HOST: str = "0.0.0.0"
WEBDAV_PORT: int = 8081

# ──────────────────────────────────────────────
# Tailscale / Taildrop settings
# ──────────────────────────────────────────────
def _load_saved_device() -> str:
    """Load target device from env var, saved settings, or fallback default."""
    env_dev = os.environ.get("TAILDROP_DEVICE")
    if env_dev:
        return env_dev
    if SETTINGS_FILE.exists():
        try:
            import json
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                dev = data.get("device")
                if dev:
                    return str(dev).strip()
        except Exception:
            pass
    return "my-phone"

# The Tailscale peer device name (or IP) to send files to.
# Override this with the actual device name shown in `tailscale status`.
DEVICE_NAME: str = _load_saved_device()

# How many times to retry a failed Taildrop send before giving up
RETRY_COUNT: int = 3

# Seconds to wait between retry attempts
RETRY_DELAY: float = 5.0

# ──────────────────────────────────────────────
# File-stability / debounce settings
# ──────────────────────────────────────────────
# How long (seconds) a file's size must remain unchanged
# before we consider it "fully written"
MAX_FILE_WAIT_TIME: float = 5.0

# Polling interval (seconds) while waiting for file stability
FILE_POLL_INTERVAL: float = 0.5

# How long (seconds) to wait after an on_created event fires
# before we start the stability check (debounce window)
DEBOUNCE_DELAY: float = 1.0

# ──────────────────────────────────────────────
# File-type → sub-folder mapping
# ──────────────────────────────────────────────
FILE_TYPE_MAPPINGS: dict[str, str] = {
    # Images
    ".jpg":  "images",
    ".jpeg": "images",
    ".png":  "images",
    ".gif":  "images",
    ".bmp":  "images",
    ".webp": "images",
    ".svg":  "images",
    ".tiff": "images",

    # Documents
    ".pdf":  "documents",
    ".docx": "documents",
    ".doc":  "documents",
    ".txt":  "documents",
    ".odt":  "documents",
    ".xlsx": "documents",
    ".xls":  "documents",
    ".pptx": "documents",
    ".ppt":  "documents",
    ".csv":  "documents",
    ".md":   "documents",

    # Videos
    ".mp4":  "videos",
    ".mkv":  "videos",
    ".avi":  "videos",
    ".mov":  "videos",
    ".wmv":  "videos",
    ".flv":  "videos",
    ".webm": "videos",

    # Audio
    ".mp3":  "audio",
    ".wav":  "audio",
    ".flac": "audio",
    ".aac":  "audio",
    ".ogg":  "audio",
    ".m4a":  "audio",

    # Archives
    ".zip":  "others",
    ".tar":  "others",
    ".gz":   "others",
    ".rar":  "others",
    ".7z":   "others",
}

# Sub-folder used for files whose extension is not in FILE_TYPE_MAPPINGS
DEFAULT_CATEGORY: str = "others"

# ──────────────────────────────────────────────
# Patterns for files that should be ignored
# ──────────────────────────────────────────────
IGNORED_PREFIXES: tuple[str, ...] = (".", "~", "_")   # hidden / temp / system
IGNORED_SUFFIXES: tuple[str, ...] = (".tmp", ".part", ".crdownload", ".download")
