# 📂 FileFlow — Automated File Organizer & Transfer Hub

![Python](https://img.shields.io/badge/Python-3.11%2B-black?style=flat-square&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.0%2B-black?style=flat-square&logo=flask&logoColor=white)
![Tailscale](https://img.shields.io/badge/Tailscale-Taildrop-black?style=flat-square&logo=tailscale&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-black?style=flat-square)

A lightweight, privacy-first, **fully open-source** local file automation pipeline that:

1. 👀 **Watches** `incoming_files/` for new files in real time
2. 📁 **Organises** them into categorised sub-directories (`images`, `documents`, `videos`, `audio`, `others`)
3. 📱 **Sends** them to your phone or tablet via [Taildrop](https://tailscale.com/taildrop) (Tailscale)
4. 🌐 **Serves** your organised library through a **Web Dashboard** and **WebDAV Server** for instant mobile access

No cloud storage. No telemetry. No accounts beyond your own Tailnet.

---

## 📸 Screenshots

### Web Dashboard (Full Overview)
![FileFlow Web Dashboard](docs/screenshots/dashboard.png)

### Mobile WebDAV Setup Guide
![Mobile WebDAV Setup Modal](docs/screenshots/webdav-guide.png)

### Live Pipeline Logs View
![Live Pipeline Logs](docs/screenshots/pipeline-logs.png)

### Responsive Mobile View
<p align="center">
  <img src="docs/screenshots/mobile-view.png" alt="FileFlow Responsive Mobile View" width="380" />
</p>

> *Screenshots show sample demo data and placeholder network addresses.*

---

## ✨ Key Features

- **Unified Single-Command Launcher (`run.py` / `start.bat`)** — Starts the file watcher, Flask web dashboard (port `5000`), and WebDAV server (port `8081`) together.
- **Drag-and-Drop Web Dashboard** — Upload files from any browser, filter by category or search query, preview media inline (images, video, audio, PDFs, text/markdown), download, delete, or trigger manual Taildrop sends.
- **Live Updates via SSE** — Real-time dashboard refresh using Server-Sent Events (`/api/stream`), with both structured transfer history and raw log views.
- **Direct Mobile WebDAV Access** — Browse and stream files directly from **CX File Explorer**, **Solid Explorer**, **iOS Files**, or **VLC** over your Tailscale network or local Wi-Fi.
- **Taildrop Integration with Retries** — Automatic `tailscale.exe` path discovery on Windows, dynamic peer switching, persistent target device selection (`logs/settings.json`), and configurable retry/backoff logic.
- **Safe File Handling** — Debounced event detection, file-stability checks before moving, duplicate-safe naming (`report_1.pdf`, `report_2.pdf`), and ignored temp/partial download suffixes (`.tmp`, `.part`, `.crdownload`, `.download`).
- **Dry-Run Mode** — Test the entire pipeline safely with `--dry-run` before moving or sending real files.

---

## 🧠 How It Works

```mermaid
flowchart LR
    A["Drop File or Web Upload"] --> B["incoming_files/"]
    B --> C["watchdog Watcher"]
    C --> D["Debounce & Size Stability Check"]
    D --> E["Organizer (Categorize & Move)"]
    E --> F["organized/&lt;category&gt;/"]
    F --> G["Taildrop Sender (tailscale file cp)"]
    F --> H["WebDAV Server (:8081)"]
    F --> I["Web Dashboard & API (:5000)"]
    G --> J["Phone / Tablet"]
    H --> J
    I --> J
```

| Step | What happens |
|------|--------------|
| 1 | A file is dropped into `incoming_files/` (or uploaded via the Web UI) |
| 2 | `watchdog` detects the new file and waits for the debounce delay |
| 3 | The app polls the file size until writes finish (stability check) |
| 4 | The organizer categorises the file by extension and moves it to `organized/<category>/` |
| 5 | The sender pushes it to your active Tailscale device via `tailscale file cp` (with retries) |
| 6 | Every event is logged to `logs/app.log` and recorded in `logs/transfers.json` |

---

## 📁 Project Structure

```text
FileFlow/
├── run.py                  # Unified launcher (Watcher + WebDAV + Web Dashboard)
├── main.py                 # Standalone Watcher CLI
├── server.py               # Flask Web Dashboard & REST API (port 5000)
├── webdav_server.py        # WsgiDAV + Cheroot server for mobile access (port 8081)
├── config.py               # Central configuration & extension mappings
├── organizer.py            # File categorisation and safe move logic
├── watcher.py              # watchdog folder monitor & background pipeline
├── sender.py               # Taildrop CLI wrapper with retries & dry-run support
├── utils.py                # Shared helpers (Tailscale discovery, network info, logs, history)
├── start.bat               # Windows 1-click launcher (auto-detects .venv / Python)
├── stop.bat                # Windows 1-click stop script (ports 5000 & 8081)
├── run_webdav.bat          # Windows standalone WebDAV launcher
├── requirements.txt        # Python dependencies
├── ui/
│   └── index.html          # Monochrome Web Dashboard & Mobile Hub
├── docs/
│   └── screenshots/        # README screenshots
├── incoming_files/         # Watched drop folder (contents gitignored)
├── organized/              # Categorised output folders (contents gitignored)
│   ├── images/
│   ├── documents/
│   ├── videos/
│   ├── audio/
│   └── others/
└── logs/                   # Runtime logs, transfer history & settings.json (gitignored)
```

---

## ✅ Prerequisites

| Requirement | Version / Notes |
|-------------|-----------------|
| **Python** | 3.11 or later |
| **pip** | Bundled with Python |
| **Tailscale** | Free personal account (optional if using LAN WebDAV / Web UI only) |
| **OS** | Windows / macOS / Linux |

### Python Dependencies

All packages are listed in `requirements.txt`:

- [`watchdog`](https://github.com/gorakhargosh/watchdog) `4.0.1` — Native OS filesystem event monitoring
- [`flask`](https://flask.palletsprojects.com/) `>=3.0.0` — Web dashboard, REST API, and SSE stream
- [`wsgidav`](https://github.com/mar10/wsgidav) — Standards-compliant WebDAV server
- [`cheroot`](https://github.com/cherrypy/cheroot) — Multi-threaded WSGI HTTP server for WebDAV

---

## ⚙️ Setup Instructions

### 1. Clone the repository

```bash
git clone https://github.com/ASB2099/FileFlow.git
cd FileFlow
```

### 2. Create a virtual environment

```bash
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# Windows (CMD)
.venv\Scripts\activate.bat

# macOS / Linux
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure your target device

Check your Tailscale peer names:

```bash
tailscale status
```

Set your default device in one of three ways:
- **Via Web UI** — Pick your peer from the **Taildrop Target** dropdown (automatically persisted to `logs/settings.json`).
- **Via environment variable** — `TAILDROP_DEVICE=my-phone`
- **Via CLI flag** — `python run.py --device my-phone`

---

## 📲 Tailscale & Taildrop Setup

Tailscale is free for personal use (up to 100 devices).

| Platform | Instructions |
|----------|--------------|
| **Windows** | Download from [tailscale.com/download](https://tailscale.com/download) (FileFlow also auto-detects `C:\Program Files\Tailscale\tailscale.exe`) |
| **macOS** | `brew install tailscale` or install from the Mac App Store |
| **Linux** | `curl -fsSL https://tailscale.com/install.sh \| sh` |
| **Android** | Install *Tailscale* from the Google Play Store |
| **iOS** | Install *Tailscale* from the App Store |

Sign in on all devices using the **same Tailscale account**:

```bash
tailscale up
```

### Enable Taildrop Receiving on Mobile

- **Android**: Open Tailscale → **⋮ → Settings** → Enable **Receive files (Taildrop)**. Files arrive in **Downloads**.
- **iOS**: Open Tailscale → **Settings → Taildrop** → Set to **Everyone** (within your Tailnet). Files open via the iOS Share Sheet.

Verify Taildrop from your PC:

```bash
echo "hello" > test.txt
tailscale file cp test.txt my-phone:
```

---

## 🚀 How to Run

### Recommended: Unified Runner (Watcher + WebDAV + Web Dashboard)

```bash
python run.py
```

On Windows, you can simply double-click **`start.bat`** (it automatically uses `.venv` if present). To stop all running services on Windows, run **`stop.bat`**.

### Useful CLI Flags

```bash
python run.py --dry-run            # Simulate moves and sends without modifying files
python run.py --no-browser         # Start servers without opening the browser
python run.py --verbose            # Show DEBUG-level logs in the console
python run.py --device my-tablet   # Override the Taildrop target device
```

### Standalone Services

```bash
# Watcher CLI only
python main.py --verbose --watch-dir /path/to/watch --retries 5

# Web Dashboard only (port 5000)
python server.py

# WebDAV Server only (port 8081)
python webdav_server.py
# or on Windows: run_webdav.bat
```

---

## 📱 Mobile WebDAV Access

Connect any WebDAV-compatible mobile app directly to your `organized/` directory:

| App | Platform | Protocol | Host / Server | Port | Path | Auth |
|-----|----------|----------|---------------|------|------|------|
| **CX File Explorer** | Android | WebDAV (HTTP) | `<tailscale-ip>` or `<lan-ip>` | `8081` | `/` | Anonymous |
| **iOS Files App** | iPhone / iPad | WebDAV (HTTP) | `http://<tailscale-ip>:8081/` | `8081` | `/` | Connect as Guest |
| **Solid Explorer** | Android | WebDAV (HTTP) | `<tailscale-ip>` or `<lan-ip>` | `8081` | `/` | None / Anonymous |
| **VLC Media Player** | Android / iOS | Network Stream | `http://<tailscale-ip>:8081/videos/` | `8081` | `/` | None |

> [!TIP]
> The exact Tailscale and LAN URLs are printed in your terminal at startup and displayed live at the top of the Web Dashboard (with one-click **Copy** buttons and a **QR Code** modal).

> [!NOTE]
> Make sure Windows Firewall (or your OS firewall) allows incoming TCP connections on ports **`5000`** and **`8081`** on private networks if connecting over local Wi-Fi.

---

## 🔌 REST API Reference

The Flask dashboard (`server.py`) exposes the following endpoints:

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | Serves the Web Dashboard (`ui/index.html`) |
| `POST` | `/upload` | Uploads one or more files (`files` form field) into `incoming_files/` |
| `GET` | `/api/files` | Returns categorised JSON listing of `organized/` files |
| `GET` | `/api/status` | Returns system status, network URLs, Tailscale peers, and recent transfers |
| `POST` | `/api/target-device` | Updates and persists the active Taildrop target device (`{"device": "..."}`) |
| `GET` | `/api/preview/<category>/<filename>` | Streams/serves a file inline for browser preview |
| `GET` | `/api/download/<category>/<filename>` | Downloads a file as an attachment |
| `DELETE` | `/api/file/<category>/<filename>` | Deletes a file from `organized/` |
| `POST` | `/api/send` | Manually sends/resends a file via Taildrop in the background |
| `GET` | `/api/logs` | Returns the latest log lines from `logs/app.log` |
| `GET` | `/api/stream` | Server-Sent Events stream updating files, status, and logs every 2 seconds |

---

## ⚙️ Configuration Reference

All defaults live in `config.py`:

| Setting | Default | Description |
|---------|---------|-------------|
| `WATCH_FOLDER` | `./incoming_files` | Folder monitored for incoming files |
| `ORGANIZED_FOLDER` | `./organized` | Output root for categorised sub-folders |
| `LOG_FILE` | `./logs/app.log` | Application log file path |
| `TRANSFER_HISTORY_FILE` | `./logs/transfers.json` | JSON transfer history (keeps last 100 entries) |
| `SETTINGS_FILE` | `./logs/settings.json` | Persisted active target device |
| `WEB_HOST` / `WEB_PORT` | `0.0.0.0` / `5000` | Web Dashboard bind host and port |
| `WEBDAV_HOST` / `WEBDAV_PORT` | `0.0.0.0` / `8081` | WebDAV server bind host and port |
| `DEVICE_NAME` | `my-phone` | Fallback Tailscale peer (overridden by `TAILDROP_DEVICE` env var or `settings.json`) |
| `RETRY_COUNT` | `3` | Retry attempts for failed Taildrop sends |
| `RETRY_DELAY` | `5.0` | Delay in seconds between retries |
| `MAX_FILE_WAIT_TIME` | `5.0` | Max seconds to wait for file-size stability |
| `FILE_POLL_INTERVAL` | `0.5` | Polling interval during stability check |
| `DEBOUNCE_DELAY` | `1.0` | Seconds to wait after file-creation event |
| `DEFAULT_CATEGORY` | `others` | Fallback category for unmapped extensions |

---

## 📂 File Type Mappings

| Category | Extensions |
|----------|------------|
| `images` | `.jpg`, `.jpeg`, `.png`, `.gif`, `.bmp`, `.webp`, `.svg`, `.tiff` |
| `documents` | `.pdf`, `.docx`, `.doc`, `.txt`, `.odt`, `.xlsx`, `.xls`, `.pptx`, `.ppt`, `.csv`, `.md` |
| `videos` | `.mp4`, `.mkv`, `.avi`, `.mov`, `.wmv`, `.flv`, `.webm` |
| `audio` | `.mp3`, `.wav`, `.flac`, `.aac`, `.ogg`, `.m4a` |
| `others` | `.zip`, `.tar`, `.gz`, `.rar`, `.7z`, and any other extension |

Extend or modify `FILE_TYPE_MAPPINGS` in `config.py` to add custom categories or extensions.

---

## 🔧 Troubleshooting

### `Tailscale daemon does not appear to be running`
Start Tailscale via the system tray (Windows/macOS) or run `sudo systemctl start tailscaled && sudo tailscale up` (Linux).

### Phone cannot connect over Wi-Fi or Tailscale
1. Confirm both PC and phone are connected to the same Wi-Fi network (for LAN URL) or signed into the same Tailnet (for Tailscale URL).
2. Allow inbound TCP ports `5000` and `8081` through your firewall.
3. Verify the exact peer name with `tailscale status` and confirm **Receive files (Taildrop)** is enabled on the phone.

### Files are not being processed
1. Drop files directly inside `incoming_files/` (not nested sub-folders).
2. Hidden/temp files starting with `.`, `~`, `_` or ending in `.tmp`, `.part`, `.crdownload`, `.download` are skipped intentionally.
3. Run `python run.py --verbose` or inspect `logs/app.log` for details.

### Duplicate filenames (`report_1.pdf`)
Intentional safe behaviour — FileFlow never overwrites an existing file in `organized/`.

---

## 🔐 Privacy & Security

- **Local-first**: File watching, organisation, dashboard serving, and WebDAV run strictly on your machine.
- **Encrypted remote access**: Peer-to-peer transfers and remote WebDAV access stay inside your private Tailscale Tailnet.
- **Zero telemetry**: No analytics, tracking, or cloud uploads.
- **Note on WebDAV auth**: WebDAV is configured with anonymous access for convenience inside a private LAN/Tailnet — **do not expose port `8081` directly to the public internet**.
- **Note on QR Code modal**: Clicking **QR Code** in the dashboard requests a QR image from `api.qrserver.com` containing the dashboard URL; all other UI features operate locally.

---

## 📄 License

Released under the **MIT License** — see [`LICENSE`](LICENSE) for details.

## 🤝 Contributing

Issues and pull requests are welcome. Please keep dependencies open-source and lightweight.
