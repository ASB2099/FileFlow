"""
sender.py
---------
Sends organised files to a Tailscale peer device using the
`tailscale file cp` Taildrop command (CLI-only, no proprietary SDK).
"""

import logging
import shutil
import subprocess
import time
from pathlib import Path

import config
import utils

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Tailscale detection helpers
# ─────────────────────────────────────────────────────────────────────────────

def is_tailscale_installed() -> bool:
    """Return True if the `tailscale` binary is on PATH."""
    found = shutil.which("tailscale") is not None
    if not found:
        logger.error(
            "Tailscale CLI not found on PATH. "
            "Install it from https://tailscale.com/download and ensure it is in PATH."
        )
    return found


def is_tailscale_running() -> bool:
    """
    Return True if Tailscale reports an active backend (daemon is running).

    We run `tailscale status --json` and look for a non-error exit code.
    """
    try:
        result = subprocess.run(
            ["tailscale", "status"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            return True

        logger.error(
            "Tailscale daemon does not appear to be running. "
            "Start it with `tailscale up` or via the system tray. "
            "stderr: %s",
            result.stderr.strip(),
        )
        return False

    except FileNotFoundError:
        # tailscale binary missing — already handled by is_tailscale_installed()
        return False
    except subprocess.TimeoutExpired:
        logger.error("`tailscale status` timed out — daemon may be hung.")
        return False
    except OSError as exc:
        logger.error("Could not run `tailscale status`: %s", exc)
        return False


def check_tailscale() -> bool:
    """
    Convenience wrapper: verify both that Tailscale is installed *and* running.
    Returns False (and logs the reason) if either check fails.
    """
    return is_tailscale_installed() and is_tailscale_running()


# ─────────────────────────────────────────────────────────────────────────────
# Send logic
# ─────────────────────────────────────────────────────────────────────────────

def send_file(
    file_path: Path,
    device_name: str | None = None,
    retry_count: int | None = None,
    dry_run: bool = False,
) -> bool:
    """
    Send *file_path* to *device_name* via Taildrop.

    Parameters
    ----------
    file_path   : full path to the file to send
    device_name : Tailscale peer name / IP (defaults to config.DEVICE_NAME)
    retry_count : number of attempts (defaults to config.RETRY_COUNT)
    dry_run     : if True, log what would happen but don't actually send

    Returns
    -------
    True if the file was sent successfully (or dry-run), False otherwise.
    """
    category = file_path.parent.name if file_path.parent != config.ORGANIZED_FOLDER else "unknown"
    device_name = device_name or config.DEVICE_NAME
    retry_count = retry_count if retry_count is not None else config.RETRY_COUNT

    # ── Dry-run short-circuit ────────────────────────────────────────────────
    if dry_run:
        logger.info(
            "[DRY-RUN] Would send '%s' → %s: via Taildrop",
            file_path.name,
            device_name,
        )
        utils.record_transfer(file_path.name, category, device_name, "dry_run")
        return True

    if not file_path.exists():
        logger.error("Send failed — file not found: %s", file_path)
        utils.record_transfer(file_path.name, category, device_name, "failed", error="File not found")
        return False

    # ── Pre-flight checks ────────────────────────────────────────────────────
    if not check_tailscale():
        logger.error(
            "Skipping Taildrop send for '%s' — Tailscale not available.",
            file_path.name,
        )
        utils.record_transfer(file_path.name, category, device_name, "failed", error="Tailscale not available")
        return False

    # ── Retry loop ───────────────────────────────────────────────────────────
    cmd = ["tailscale", "file", "cp", str(file_path), f"{device_name}:"]
    last_err = ""

    for attempt in range(1, retry_count + 1):
        logger.info(
            "Sending '%s' to %s: (attempt %d/%d) …",
            file_path.name,
            device_name,
            attempt,
            retry_count,
        )
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=60,
            )

            if result.returncode == 0:
                logger.info(
                    "Successfully sent '%s' to %s:",
                    file_path.name,
                    device_name,
                )
                utils.record_transfer(file_path.name, category, device_name, "success")
                return True

            last_err = result.stderr.strip() or f"Exit code {result.returncode}"
            logger.warning(
                "Attempt %d/%d failed (exit %d). stderr: %s",
                attempt,
                retry_count,
                result.returncode,
                last_err,
            )

        except subprocess.TimeoutExpired:
            last_err = "Operation timed out"
            logger.warning(
                "Attempt %d/%d timed out waiting for `tailscale file cp`.",
                attempt,
                retry_count,
            )
        except FileNotFoundError:
            last_err = "tailscale binary missing"
            logger.error(
                "tailscale binary disappeared mid-run — aborting send for '%s'.",
                file_path.name,
            )
            utils.record_transfer(file_path.name, category, device_name, "failed", error=last_err)
            return False
        except OSError as exc:
            last_err = str(exc)
            logger.error("OS error on attempt %d/%d: %s", attempt, retry_count, exc)

        # Back-off before the next attempt (skip after the last one)
        if attempt < retry_count:
            logger.debug("Waiting %.1f s before retry …", config.RETRY_DELAY)
            time.sleep(config.RETRY_DELAY)

    logger.error(
        "All %d send attempts failed for '%s'. File remains at: %s",
        retry_count,
        file_path.name,
        file_path,
    )
    utils.record_transfer(file_path.name, category, device_name, "failed", error=last_err)
    return False
