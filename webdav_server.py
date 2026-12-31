"""
webdav_server.py
----------------
WebDAV server providing direct mobile file access to the organized/ tree.
Compatible with:
  • Android: CX File Explorer, Solid Explorer, Total Commander, VLC
  • iOS: Files app ("Connect to Server"), Documents by Readdle, VLC
  • Desktop: Windows Map Network Drive, macOS Finder ("Connect to Server")
"""

import logging
import threading
from pathlib import Path
from cheroot import wsgi
from wsgidav.wsgidav_app import WsgiDAVApp

import config
import utils

logger = logging.getLogger(__name__)


def get_webdav_config() -> dict:
    """Build the configuration dictionary for WsgiDAV."""
    config.ORGANIZED_FOLDER.mkdir(parents=True, exist_ok=True)

    return {
        "host": config.WEBDAV_HOST,
        "port": config.WEBDAV_PORT,
        "provider_mapping": {
            "/": str(config.ORGANIZED_FOLDER),
        },
        "simple_dc": {
            "user_mapping": {
                "*": True,  # Anonymous access (secured by Tailscale / local private network)
            },
        },
        "verbose": 1,
        "dir_browser": {
            "enable": True,
            "response_trailer": "FileFlow WebDAV Server",
        },
    }


def create_webdav_server() -> wsgi.Server:
    """Instantiate and configure the cheroot WSGI server for WebDAV."""
    dav_config = get_webdav_config()
    app = WsgiDAVApp(dav_config)
    server = wsgi.Server((config.WEBDAV_HOST, config.WEBDAV_PORT), app)
    return server


def print_connection_guide() -> None:
    """Print friendly mobile connection details to the terminal."""
    ts_ip = utils.get_tailscale_ip()
    lan_ip = utils.get_lan_ip()
    port = config.WEBDAV_PORT

    print("\n" + "=" * 65)
    print("  [*] FileFlow WebDAV Server - Active & Ready for Mobile")
    print("=" * 65)
    print(f"  * Serving Folder    : {config.ORGANIZED_FOLDER}")
    print(f"  * Local Loopback    : http://127.0.0.1:{port}/")
    if ts_ip:
        print(f"  * Tailscale (Anywhere): http://{ts_ip}:{port}/")
    print(f"  * Home Wi-Fi (LAN)  : http://{lan_ip}:{port}/")
    print("-" * 65)
    print("  HOW TO CONNECT ON MOBILE:")
    print("  1. CX File Explorer (Android):")
    print("     Network -> [+] -> WebDAV")
    print(f"     Host: {ts_ip or lan_ip}  |  Port: {port}  |  Path: /")
    print("     Check 'Anonymous' (no password needed)")
    print()
    print("  2. iOS Files App (iPhone/iPad):")
    print("     Files -> [...] menu -> 'Connect to Server'")
    print(f"     URL: http://{ts_ip or lan_ip}:{port}/")
    print("     Connect as: Guest")
    print()
    print("  3. VLC Media Player (Android/iOS):")
    print(f"     Streams / Network -> Enter: http://{ts_ip or lan_ip}:{port}/")
    print("     Instantly stream all videos and music without copying!")
    print("=" * 65 + "\n")


def start_webdav_in_thread() -> tuple[threading.Thread, wsgi.Server]:
    """
    Start WebDAV in a daemon background thread.
    Returns (thread, server_instance) so it can be gracefully stopped.
    """
    server = create_webdav_server()
    t = threading.Thread(
        target=server.start,
        daemon=True,
        name="FileFlow-WebDAV",
    )
    t.start()
    logger.info("WebDAV server running on port %d", config.WEBDAV_PORT)
    return t, server


def start_server():
    """Run WebDAV server standalone in the main thread (blocking)."""
    utils.setup_logging()
    server = create_webdav_server()
    print_connection_guide()

    try:
        server.start()
    except KeyboardInterrupt:
        logger.info("Stopping WebDAV server …")
        server.stop()
        logger.info("WebDAV server stopped.")


if __name__ == "__main__":
    start_server()
