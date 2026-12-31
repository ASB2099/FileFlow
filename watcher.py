"""
watcher.py
----------
Monitors the incoming_files/ directory using the watchdog library and
drives the organise → send pipeline for each new file.
"""

import logging
import threading
import time
from pathlib import Path

from watchdog.events import FileCreatedEvent, FileSystemEventHandler
from watchdog.observers import Observer

import config
import organizer
import sender
import utils

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Event handler
# ─────────────────────────────────────────────────────────────────────────────

class FileHandler(FileSystemEventHandler):
    """
    Handle file-created events from watchdog.

    Design choices:
    • Each new event is processed in its own daemon thread so the watcher
      loop is never blocked by slow I/O or Taildrop network calls.
    • A debounce dict keyed on absolute path prevents double-processing
      when the OS fires multiple events for a single file write
      (e.g. create + rename during atomic save).
    • The full pipeline per file is:
        1. Debounce delay
        2. Wait for file to be fully written (stable size)
        3. Organise (categorise + move)
        4. Send via Taildrop
    """

    def __init__(self, dry_run: bool = False) -> None:
        super().__init__()
        self.dry_run = dry_run
        self._in_flight: set[str] = set()  # paths currently being processed
        self._lock = threading.Lock()

    # ── watchdog callback ────────────────────────────────────────────────────

    def on_created(self, event: FileCreatedEvent) -> None:  # type: ignore[override]
        if event.is_directory:
            return

        path = Path(event.src_path).resolve()

        # ── Ignore hidden / temp / system files ──────────────────────────────
        if utils.is_ignored(path):
            logger.debug("Ignored file: %s", path.name)
            return

        # ── Debounce: skip if we're already handling this path ───────────────
        key = str(path)
        with self._lock:
            if key in self._in_flight:
                logger.debug("Debounced duplicate event for: %s", path.name)
                return
            self._in_flight.add(key)

        logger.info("Detected new file: %s", path.name)

        # ── Hand off to a background thread ──────────────────────────────────
        t = threading.Thread(
            target=self._process,
            args=(path, key),
            daemon=True,
            name=f"process-{path.name}",
        )
        t.start()

    # ── Pipeline ─────────────────────────────────────────────────────────────

    def _process(self, path: Path, dedup_key: str) -> None:
        """Full processing pipeline for a single file (runs in its own thread)."""
        try:
            # 1. Debounce window — let the OS finish flushing writes
            time.sleep(config.DEBOUNCE_DELAY)

            # 2. Wait until the file has stopped growing
            if not utils.wait_until_stable(path):
                logger.warning("Skipping unstable/missing file: %s", path.name)
                return

            # 3. Organise (categorise + move)
            dest = organizer.organize_file(path, dry_run=self.dry_run)
            if dest is None:
                logger.error("Organisation failed for '%s'; skipping send.", path.name)
                return

            # 4. Send via Taildrop
            success = sender.send_file(dest, dry_run=self.dry_run)
            if not success:
                # File is already organised; log the location for manual retry
                logger.warning(
                    "Taildrop send failed — file is saved locally at: %s", dest
                )

        except Exception as exc:  # noqa: BLE001  — must not crash the watcher
            logger.exception(
                "Unexpected error while processing '%s': %s", path.name, exc
            )
        finally:
            with self._lock:
                self._in_flight.discard(dedup_key)


def process_existing_files(handler: FileHandler) -> None:
    """
    Process any files already present in WATCH_FOLDER at startup.
    Watchdog only catches *new* events created after launch.
    """
    watch_dir = config.WATCH_FOLDER
    if not watch_dir.exists():
        return

    for item in sorted(watch_dir.iterdir()):
        if item.is_file() and not utils.is_ignored(item):
            logger.info("Found unprocessed file at startup: %s", item.name)
            key = str(item.resolve())
            with handler._lock:
                if key in handler._in_flight:
                    continue
                handler._in_flight.add(key)
            t = threading.Thread(
                target=handler._process,
                args=(item.resolve(), key),
                daemon=True,
                name=f"startup-{item.name}",
            )
            t.start()


# ─────────────────────────────────────────────────────────────────────────────
# Watcher entry-point
# ─────────────────────────────────────────────────────────────────────────────

def start_watcher_in_thread(dry_run: bool = False) -> tuple[Observer, FileHandler]:
    """
    Start the watchdog observer in the background without blocking.
    Returns (observer, event_handler) for external lifecycle management.
    """
    watch_dir = config.WATCH_FOLDER
    watch_dir.mkdir(parents=True, exist_ok=True)

    event_handler = FileHandler(dry_run=dry_run)
    observer = Observer()
    observer.schedule(event_handler, path=str(watch_dir), recursive=False)
    observer.start()
    logger.info("Watching '%s' for new files in background thread", watch_dir)

    # Process anything already in the folder
    process_existing_files(event_handler)
    return observer, event_handler


def start_watcher(dry_run: bool = False) -> None:
    """
    Start the watchdog observer and block until interrupted (Ctrl-C or SIGTERM).

    Parameters
    ----------
    dry_run : propagated to the file pipeline (no real moves/sends)
    """
    observer, event_handler = start_watcher_in_thread(dry_run=dry_run)

    logger.info("Watching '%s' for new files …  (press Ctrl-C to stop)", config.WATCH_FOLDER)
    if dry_run:
        logger.info("*** DRY-RUN mode — no files will be moved or sent ***")

    try:
        while observer.is_alive():
            observer.join(timeout=1)
    except KeyboardInterrupt:
        logger.info("Shutdown requested — stopping watcher …")
    finally:
        observer.stop()
        observer.join()
        logger.info("Watcher stopped cleanly.")
