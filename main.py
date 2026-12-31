"""
main.py
-------
Entry-point for the File Automation System.

Usage
-----
    python main.py                    # normal run
    python main.py --dry-run          # simulate only  (no moves / sends)
    python main.py --verbose          # extra console output
    python main.py --device my-phone  # override Tailscale target device
    python main.py --watch-dir /path  # override watch folder
    python main.py --retries 5        # override retry count
"""

import argparse
import logging
import sys

import config
import utils
from watcher import start_watcher

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="file-automator",
        description=(
            "Local file automation: watch a folder, organise files by type, "
            "and send them to a mobile device via Tailscale Taildrop."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python main.py\n"
            "  python main.py --dry-run --verbose\n"
            "  python main.py --device my-laptop --retries 5\n"
        ),
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate all actions without moving files or calling Taildrop.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print DEBUG-level messages to the console (file log always has them).",
    )
    parser.add_argument(
        "--device",
        metavar="DEVICE_NAME",
        default=None,
        help=(
            f"Tailscale peer device name or IP to send files to "
            f"(default: '{config.DEVICE_NAME}' from config.py)."
        ),
    )
    parser.add_argument(
        "--watch-dir",
        metavar="PATH",
        default=None,
        help=(
            f"Directory to monitor for new files "
            f"(default: '{config.WATCH_FOLDER}' from config.py)."
        ),
    )
    parser.add_argument(
        "--retries",
        metavar="N",
        type=int,
        default=None,
        help=(
            f"Number of Taildrop send retries on failure "
            f"(default: {config.RETRY_COUNT} from config.py)."
        ),
    )

    return parser


# ─────────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    # ── Apply CLI overrides to config (before any module reads them) ──────────
    if args.device:
        config.DEVICE_NAME = args.device

    if args.watch_dir:
        from pathlib import Path
        config.WATCH_FOLDER = Path(args.watch_dir).resolve()

    if args.retries is not None:
        config.RETRY_COUNT = args.retries

    # ── Initialise logging ────────────────────────────────────────────────────
    utils.setup_logging(verbose=args.verbose)

    logger.info("=" * 60)
    logger.info("  File Automation System  —  starting up")
    logger.info("=" * 60)
    logger.info("  Watch folder : %s", config.WATCH_FOLDER)
    logger.info("  Organised to : %s", config.ORGANIZED_FOLDER)
    logger.info("  Taildrop to  : %s:", config.DEVICE_NAME)
    logger.info("  Retry count  : %d", config.RETRY_COUNT)
    logger.info("  Dry-run      : %s", args.dry_run)
    logger.info("=" * 60)

    # ── Ensure all project directories exist ─────────────────────────────────
    try:
        utils.ensure_directories()
    except OSError as exc:
        logger.critical("Failed to create required directories: %s", exc)
        sys.exit(1)

    # ── Start the blocking watcher loop ──────────────────────────────────────
    try:
        start_watcher(dry_run=args.dry_run)
    except Exception as exc:  # noqa: BLE001
        logger.critical("Fatal error in watcher: %s", exc, exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
