"""
utils.py
--------
Shared utility helpers used across the project.
"""

import json
import logging
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import config

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Environment & PATH normalization
# ─────────────────────────────────────────────────────────────────────────────

def _ensure_tailscale_path() -> None:
    """Ensure Tailscale CLI directory is on PATH if installed."""
    if shutil.which("tailscale"):
        return
    candidates = [
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Tailscale",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Tailscale",
        Path(os.environ.get("LocalAppData", "")) / "Tailscale",
    ]
    for c in candidates:
        if (c / "tailscale.exe").is_file():
            os.environ["PATH"] = str(c) + os.pathsep + os.environ.get("PATH", "")
            break

_ensure_tailscale_path()


# ─────────────────────────────────────────────────────────────────────────────
# Logging setup
# ─────────────────────────────────────────────────────────────────────────────

def setup_logging(verbose: bool = False) -> None:
    """
    Configure the root logger to write to both the log file
    (always at DEBUG level) and stdout (INFO or DEBUG depending on --verbose).
    """
    config.LOG_FOLDER.mkdir(parents=True, exist_ok=True)

    root = logging.getLogger()
    root.setLevel(logging.DEBUG)

    fmt = logging.Formatter(
        fmt="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # ── File handler (always DEBUG) ───────────────────────────────────────
    fh = logging.FileHandler(config.LOG_FILE, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)
    root.addHandler(fh)

    # ── Console handler ───────────────────────────────────────────────────
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.DEBUG if verbose else logging.INFO)
    ch.setFormatter(fmt)
    root.addHandler(ch)


# ─────────────────────────────────────────────────────────────────────────────
# File helpers
# ─────────────────────────────────────────────────────────────────────────────

def is_ignored(path: Path) -> bool:
    """
    Return True if *path* should be silently skipped.

    Ignored when:
      • The filename starts with a forbidden prefix (hidden / temp files)
      • The filename ends with a forbidden suffix (partial downloads)
      • The path is a directory, not a file
    """
    name = path.name

    if any(name.startswith(p) for p in config.IGNORED_PREFIXES):
        return True

    if any(name.lower().endswith(s) for s in config.IGNORED_SUFFIXES):
        return True

    if path.is_dir():
        return True

    return False


def wait_until_stable(path: Path) -> bool:
    """
    Poll *path* until its file-size stops changing, meaning the file has
    been fully written to disk.

    Returns True  → file is stable and ready to process.
    Returns False → file disappeared or timed-out.
    """
    deadline = time.monotonic() + config.MAX_FILE_WAIT_TIME
    last_size = -1

    while time.monotonic() < deadline:
        try:
            current_size = path.stat().st_size
        except FileNotFoundError:
            logger.warning("File disappeared while waiting for stability: %s", path)
            return False

        if current_size == last_size and current_size >= 0:
            logger.debug("File is stable (%d bytes): %s", current_size, path.name)
            return True

        last_size = current_size
        time.sleep(config.FILE_POLL_INTERVAL)

    logger.warning(
        "File did not stabilise within %.1f s — processing anyway: %s",
        config.MAX_FILE_WAIT_TIME,
        path.name,
    )
    return True   # attempt to process rather than silently drop


def unique_destination(destination_dir: Path, filename: str) -> Path:
    """
    Return a destination *Path* that does not yet exist.

    If *filename* already exists in *destination_dir*, a numeric counter
    is appended before the extension  →  e.g. ``report_1.pdf``.
    """
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    candidate = destination_dir / filename
    counter = 1

    while candidate.exists():
        candidate = destination_dir / f"{stem}_{counter}{suffix}"
        counter += 1

    return candidate


def ensure_directories() -> None:
    """Create all required project directories if they do not already exist."""
    dirs = [
        config.WATCH_FOLDER,
        config.LOG_FOLDER,
    ]
    for category in set(config.FILE_TYPE_MAPPINGS.values()) | {config.DEFAULT_CATEGORY}:
        dirs.append(config.ORGANIZED_FOLDER / category)

    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)
        logger.debug("Ensured directory: %s", d)


# ─────────────────────────────────────────────────────────────────────────────
# Network & Tailscale helpers
# ─────────────────────────────────────────────────────────────────────────────

def get_tailscale_ip() -> str | None:
    """Return the IPv4 Tailscale address of this machine, or None."""
    if not shutil.which("tailscale"):
        return None
    try:
        res = subprocess.run(
            ["tailscale", "ip", "-4"],
            capture_output=True,
            text=True,
            timeout=3,
        )
        if res.returncode == 0:
            ip = res.stdout.strip().splitlines()[0].strip()
            if ip:
                return ip
    except Exception as exc:
        logger.debug("Could not determine Tailscale IP: %s", exc)
    return None


def get_lan_ip() -> str:
    """Return the local network IP of this machine on the active LAN."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def get_tailscale_devices() -> list[dict]:
    """
    Query Tailscale to get the status of self and peer devices.
    Returns a list of dicts with name, hostname, ip, os, online, is_active.
    """
    devices = []
    if not shutil.which("tailscale"):
        return devices

    try:
        res = subprocess.run(
            ["tailscale", "status", "--json"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if res.returncode != 0:
            return devices

        data = json.loads(res.stdout)
        peers = data.get("Peer", {})

        for peer_id, peer in peers.items():
            hostname = peer.get("HostName", "")
            dns_name = peer.get("DNSName", "").rstrip(".")
            # Base target name without full domain
            target_name = dns_name.split(".")[0] if dns_name else hostname
            ips = peer.get("TailscaleIPs", [])
            ipv4 = ips[0] if ips else ""
            os_name = peer.get("OS", "unknown")
            online = peer.get("Online", False)

            is_active = (
                target_name.lower() == config.DEVICE_NAME.lower()
                or hostname.lower() == config.DEVICE_NAME.lower()
                or ipv4 == config.DEVICE_NAME
            )

            devices.append({
                "target_name": target_name,
                "hostname": hostname,
                "ip": ipv4,
                "os": os_name,
                "online": online,
                "is_active": is_active,
            })

    except Exception as exc:
        logger.debug("Failed to query Tailscale devices: %s", exc)

    return devices


def get_network_info() -> dict:
    """Return all network addresses and WebDAV URLs for mobile connectivity."""
    ts_ip = get_tailscale_ip()
    lan_ip = get_lan_ip()

    return {
        "tailscale_ip": ts_ip,
        "lan_ip": lan_ip,
        "web_port": config.WEB_PORT,
        "webdav_port": config.WEBDAV_PORT,
        "web_urls": {
            "local": f"http://localhost:{config.WEB_PORT}",
            "tailscale": f"http://{ts_ip}:{config.WEB_PORT}" if ts_ip else None,
            "lan": f"http://{lan_ip}:{config.WEB_PORT}",
        },
        "webdav_urls": {
            "tailscale": f"http://{ts_ip}:{config.WEBDAV_PORT}/" if ts_ip else None,
            "lan": f"http://{lan_ip}:{config.WEBDAV_PORT}/",
        },
    }


# ─────────────────────────────────────────────────────────────────────────────
# Transfer history tracking
# ─────────────────────────────────────────────────────────────────────────────

_history_lock = threading.Lock()

def record_transfer(
    filename: str,
    category: str,
    device: str,
    status: str,
    error: str = "",
) -> None:
    """
    Append an entry to the JSON transfer history file (thread-safe).
    Status can be: 'success', 'failed', 'dry_run'.
    """
    entry = {
        "timestamp": int(time.time()),
        "time_str": time.strftime("%Y-%m-%d %H:%M:%S"),
        "filename": filename,
        "category": category,
        "device": device,
        "status": status,
        "error": error,
    }

    with _history_lock:
        try:
            config.LOG_FOLDER.mkdir(parents=True, exist_ok=True)
            history = []
            if config.TRANSFER_HISTORY_FILE.exists():
                try:
                    with open(config.TRANSFER_HISTORY_FILE, "r", encoding="utf-8") as f:
                        history = json.load(f)
                except Exception:
                    history = []

            history.insert(0, entry)
            # Keep last 100 entries
            history = history[:100]

            with open(config.TRANSFER_HISTORY_FILE, "w", encoding="utf-8") as f:
                json.dump(history, f, indent=2)
        except Exception as exc:
            logger.debug("Could not record transfer history: %s", exc)


def get_recent_transfers(limit: int = 25) -> list[dict]:
    """Load recent transfer events from the transfer history file (thread-safe)."""
    with _history_lock:
        if not config.TRANSFER_HISTORY_FILE.exists():
            return []
        try:
            with open(config.TRANSFER_HISTORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data[:limit] if isinstance(data, list) else []
        except Exception:
            return []


def read_recent_logs(max_lines: int = 60) -> list[str]:
    """Read the last `max_lines` from the log file for UI display."""
    if not config.LOG_FILE.exists():
        return []
    try:
        with open(config.LOG_FILE, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
            return [line.strip() for line in lines[-max_lines:]]
    except Exception:
        return []

