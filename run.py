"""
run.py
------
Unified launcher for FileFlow Automation System.
Runs all 3 core services simultaneously in a single coordinated process:
  1. 📂 Watcher Engine     → Monitors incoming_files/ & auto-organises
  2. 📱 WebDAV Server      → Instant mobile file access (CX File Explorer, iOS Files)
  3. 🌐 Web Dashboard      → Real-time file management, uploads, previews & Taildrop controls

Usage:
  python run.py
  python run.py --dry-run
  python run.py --no-browser
  python run.py --verbose
"""

import argparse
import logging
import signal
import sys
import threading
import time
import webbrowser

import config
import server
import utils
import watcher
import webdav_server

logger = logging.getLogger("fileflow")


if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def print_banner(dry_run: bool = False) -> None:
    ts_ip = utils.get_tailscale_ip()
    lan_ip = utils.get_lan_ip()
    web_port = config.WEB_PORT
    dav_port = config.WEBDAV_PORT

    print("\n" + "=" * 70)
    print("  [*] FILEFLOW AUTOMATION SYSTEM - ALL SERVICES ACTIVE")
    print("=" * 70)
    print(f"  Watch Directory   : {config.WATCH_FOLDER}")
    print(f"  Organized Folder  : {config.ORGANIZED_FOLDER}")
    print(f"  Active Device     : {config.DEVICE_NAME}")
    if dry_run:
        print("  MODE              : DRY-RUN (simulating actions, no moves/sends)")
    print("-" * 70)
    print("  WEB DASHBOARD & UPLOAD PORTAL:")
    print(f"   * Localhost      : http://localhost:{web_port}")
    if ts_ip:
        print(f"   * Tailscale (Anywhere): http://{ts_ip}:{web_port}")
    print(f"   * Local Wi-Fi    : http://{lan_ip}:{web_port}")
    print("-" * 70)
    print("  WEBDAV SERVER (DIRECT MOBILE ACCESS):")
    if ts_ip:
        print(f"   * Tailscale URL  : http://{ts_ip}:{dav_port}/")
    print(f"   * Local Wi-Fi URL: http://{lan_ip}:{dav_port}/")
    print()
    print("  Quick Mobile Connect (CX File Explorer / Solid Explorer / iOS Files):")
    print(f"   Protocol: WebDAV  |  Host: {ts_ip or lan_ip}  |  Port: {dav_port}  |  Path: /")
    print("   Authentication: Anonymous / Guest (No password)")
    print("=" * 70)
    print("  Press Ctrl + C anytime to stop all services.\n")


def parse_args():
    parser = argparse.ArgumentParser(
        prog="FileFlow",
        description="Unified launcher for FileFlow File Automation System",
    )
    parser.add_argument("--dry-run", action="store_true", help="Simulate without real moves or sends")
    parser.add_argument("--verbose", action="store_true", help="Verbose debug logging")
    parser.add_argument("--no-browser", action="store_true", help="Do not automatically open web browser")
    parser.add_argument("--device", help="Override Tailscale target device name")
    return parser.parse_args()


def main():
    args = parse_args()

    if args.device:
        config.DEVICE_NAME = args.device

    # Setup directories and logging
    utils.setup_logging(verbose=args.verbose)
    utils.ensure_directories()

    # 1. Start WebDAV server in daemon thread
    try:
        dav_thread, dav_server = webdav_server.start_webdav_in_thread()
    except Exception as exc:
        logger.error("Failed to start WebDAV server: %s", exc)
        dav_server = None

    # 2. Start Watcher observer in daemon thread
    try:
        observer, event_handler = watcher.start_watcher_in_thread(dry_run=args.dry_run)
    except Exception as exc:
        logger.critical("Failed to start Watcher: %s", exc)
        sys.exit(1)

    # 3. Print terminal banner
    print_banner(dry_run=args.dry_run)

    # 4. Open Web UI in browser
    if not args.no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(f"http://localhost:{config.WEB_PORT}")).start()

    # 5. Handle shutdown signals
    def shutdown(signum=None, frame=None):
        print("\n\nShutting down FileFlow services…")
        if observer:
            try:
                observer.stop()
                observer.join(timeout=2)
            except Exception:
                pass
        if dav_server:
            try:
                dav_server.stop()
            except Exception:
                pass
        print("✓ All FileFlow services stopped cleanly.\n")
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    # 6. Run Flask Web UI (main thread)
    try:
        server.app.run(
            host=config.WEB_HOST,
            port=config.WEB_PORT,
            debug=False,
            threaded=True,
            use_reloader=False,
        )
    except (KeyboardInterrupt, SystemExit):
        shutdown()


if __name__ == "__main__":
    main()
