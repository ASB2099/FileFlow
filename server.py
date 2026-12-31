"""
server.py
---------
Flask web server and REST API for FileFlow.
Provides:
  • GET  /                           → Serves web UI
  • POST /upload                     → Upload files to incoming_files/
  • GET  /api/files                  → JSON list of organized files
  • GET  /api/status                 → System, Tailscale, WebDAV status & devices
  • POST /api/target-device          → Switch active Taildrop device
  • GET  /api/preview/<cat>/<file>   → Serve file for inline viewing / streaming
  • GET  /api/download/<cat>/<file>  → Download file directly
  • DELETE /api/file/<cat>/<file>    → Delete file from disk
  • POST /api/send                   → Manually trigger Taildrop send
  • GET  /api/logs                   → Retrieve recent activity logs
  • GET  /api/stream                 → Server-Sent Events for real-time updates
"""

import json
import logging
import mimetypes
import os
import threading
import time
from pathlib import Path

from flask import (
    Flask,
    Response,
    abort,
    jsonify,
    request,
    send_file,
    send_from_directory,
)

import config
import sender
import utils

logger = logging.getLogger(__name__)

# ── Flask init ────────────────────────────────────────────────────────────────
app = Flask(__name__, static_folder=None)
UI_DIR = Path(__file__).parent / "ui"

# Ensure common mime types are registered
mimetypes.add_type("video/mp4", ".mp4")
mimetypes.add_type("video/webm", ".webm")
mimetypes.add_type("video/x-matroska", ".mkv")
mimetypes.add_type("audio/mpeg", ".mp3")
mimetypes.add_type("audio/flac", ".flac")
mimetypes.add_type("audio/ogg", ".ogg")
mimetypes.add_type("application/pdf", ".pdf")


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _scan_organised() -> dict:
    """
    Scan config.ORGANIZED_FOLDER and return a categorized dictionary of files
    with size, formatted timestamp, extension, and mime-type.
    """
    result = {}
    base = config.ORGANIZED_FOLDER
    if not base.exists():
        return result

    for cat_dir in sorted(base.iterdir()):
        if not cat_dir.is_dir():
            continue
        files = []
        for f in sorted(cat_dir.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
            if f.is_file() and not f.name.startswith("."):
                stat = f.stat()
                mime, _ = mimetypes.guess_type(f.name)
                files.append({
                    "name": f.name,
                    "category": cat_dir.name,
                    "size": stat.st_size,
                    "modified": int(stat.st_mtime),
                    "ext": f.suffix.lower(),
                    "mime": mime or "application/octet-stream",
                    "previewable": _is_previewable(f.suffix.lower()),
                })
        result[cat_dir.name] = files
    return result


def _is_previewable(ext: str) -> bool:
    """Check if file extension can be previewed directly in the browser."""
    preview_exts = {
        ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".bmp",
        ".mp4", ".webm", ".mov",
        ".mp3", ".wav", ".flac", ".ogg", ".m4a",
        ".pdf", ".txt", ".md", ".json", ".csv",
    }
    return ext in preview_exts


def _get_status_payload() -> dict:
    """Assemble complete system status dictionary."""
    organised = _scan_organised()
    total = sum(len(v) for v in organised.values())
    devices = utils.get_tailscale_devices()
    net_info = utils.get_network_info()
    recent_transfers = utils.get_recent_transfers(limit=15)

    return {
        "watch_folder": str(config.WATCH_FOLDER),
        "organized_folder": str(config.ORGANIZED_FOLDER),
        "device": config.DEVICE_NAME,
        "devices": devices,
        "tailscale_ip": net_info.get("tailscale_ip"),
        "lan_ip": net_info.get("lan_ip"),
        "network": net_info,
        "total_files": total,
        "categories": {k: len(v) for k, v in organised.items()},
        "recent_transfers": recent_transfers,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    resp = send_from_directory(str(UI_DIR), "index.html")
    resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    resp.headers["Pragma"] = "no-cache"
    resp.headers["Expires"] = "0"
    return resp


@app.route("/upload", methods=["POST"])
def upload():
    """Receive uploaded files and save to incoming_files/ for automatic processing."""
    if "files" not in request.files:
        return jsonify({"error": "No files provided"}), 400

    uploaded = []
    errors = []
    config.WATCH_FOLDER.mkdir(parents=True, exist_ok=True)

    for f in request.files.getlist("files"):
        if not f.filename:
            continue
        dest = config.WATCH_FOLDER / Path(f.filename).name
        # Avoid overwriting
        counter = 1
        stem = dest.stem
        suffix = dest.suffix
        while dest.exists():
            dest = config.WATCH_FOLDER / f"{stem}_{counter}{suffix}"
            counter += 1
        try:
            f.save(str(dest))
            uploaded.append(dest.name)
            logger.info("Uploaded via Web UI: %s", dest.name)
        except OSError as exc:
            errors.append({"file": f.filename, "error": str(exc)})

    return jsonify({"uploaded": uploaded, "errors": errors})


@app.route("/api/files")
def api_files():
    return jsonify(_scan_organised())


@app.route("/api/status")
def api_status():
    return jsonify(_get_status_payload())


@app.route("/api/target-device", methods=["POST"])
def api_set_target_device():
    """Update active target device dynamically."""
    data = request.get_json(silent=True) or {}
    device = data.get("device")
    if not device:
        return jsonify({"error": "No device provided"}), 400

    config.DEVICE_NAME = str(device).strip()
    try:
        config.LOG_FOLDER.mkdir(parents=True, exist_ok=True)
        with open(config.SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump({"device": config.DEVICE_NAME}, f, indent=2)
    except Exception as exc:
        logger.debug("Could not persist target device: %s", exc)

    logger.info("Active Taildrop device changed to: %s", config.DEVICE_NAME)
    return jsonify({"status": "ok", "device": config.DEVICE_NAME})


@app.route("/api/preview/<category>/<path:filename>")
def api_preview(category: str, filename: str):
    """Serve file for inline browser viewing or streaming."""
    target_path = (config.ORGANIZED_FOLDER / category / filename).resolve()
    # Path traversal check
    if not str(target_path).startswith(str(config.ORGANIZED_FOLDER.resolve())):
        abort(403)
    if not target_path.exists():
        abort(404)

    mime, _ = mimetypes.guess_type(target_path.name)
    return send_file(
        str(target_path),
        mimetype=mime or "application/octet-stream",
        as_attachment=False,
    )


@app.route("/api/download/<category>/<path:filename>")
def api_download(category: str, filename: str):
    """Download an organized file directly."""
    target_path = (config.ORGANIZED_FOLDER / category / filename).resolve()
    if not str(target_path).startswith(str(config.ORGANIZED_FOLDER.resolve())):
        abort(403)
    if not target_path.exists():
        abort(404)

    return send_file(str(target_path), as_attachment=True, download_name=target_path.name)


@app.route("/api/file/<category>/<path:filename>", methods=["DELETE"])
def api_delete_file(category: str, filename: str):
    """Delete an organized file."""
    target_path = (config.ORGANIZED_FOLDER / category / filename).resolve()
    if not str(target_path).startswith(str(config.ORGANIZED_FOLDER.resolve())):
        return jsonify({"error": "Forbidden"}), 403
    if not target_path.exists():
        return jsonify({"error": "File not found"}), 404

    try:
        target_path.unlink()
        logger.info("Deleted file via Web UI: organized/%s/%s", category, filename)
        return jsonify({"status": "ok", "deleted": filename})
    except OSError as exc:
        return jsonify({"error": str(exc)}), 500


@app.route("/api/send", methods=["POST"])
def api_send_file():
    """Manually send (or resend) an organized file via Taildrop."""
    data = request.get_json(silent=True) or {}
    category = data.get("category", "")
    filename = data.get("filename", "")
    target_device = data.get("device") or config.DEVICE_NAME

    if not filename or not category:
        return jsonify({"error": "Missing filename or category"}), 400

    target_path = (config.ORGANIZED_FOLDER / category / filename).resolve()
    if not str(target_path).startswith(str(config.ORGANIZED_FOLDER.resolve())):
        return jsonify({"error": "Forbidden"}), 403
    if not target_path.exists():
        return jsonify({"error": "File not found"}), 404

    # Run in background thread so the HTTP request returns quickly
    def _do_send():
        sender.send_file(target_path, device_name=target_device)

    t = threading.Thread(target=_do_send, daemon=True, name=f"send-{filename}")
    t.start()

    return jsonify({
        "status": "queued",
        "message": f"Sending '{filename}' to {target_device}…",
        "file": filename,
        "device": target_device,
    })


@app.route("/api/logs")
def api_logs():
    """Return recent logs for UI display."""
    return jsonify({"logs": utils.read_recent_logs(max_lines=80)})


@app.route("/api/stream")
def api_stream():
    """Server-Sent Events — sends updates every 2 seconds for live dashboard reactivity."""
    def generate():
        while True:
            try:
                payload = {
                    "files": _scan_organised(),
                    "status": _get_status_payload(),
                    "logs": utils.read_recent_logs(max_lines=30),
                }
                yield f"data: {json.dumps(payload)}\n\n"
                time.sleep(2)
            except (GeneratorExit, ConnectionResetError, BrokenPipeError):
                break
            except Exception as exc:
                logger.debug("Error in SSE stream: %s", exc)
                break

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


# ─────────────────────────────────────────────────────────────────────────────
# Entry-point
# ─────────────────────────────────────────────────────────────────────────────

def run_server():
    import webbrowser
    utils.setup_logging()
    port = config.WEB_PORT
    url = f"http://localhost:{port}"
    print(f"\n  ✦  FileFlow Web UI  →  {url}\n")
    threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    app.run(host=config.WEB_HOST, port=port, debug=False, threaded=True)


if __name__ == "__main__":
    run_server()
