# usb-mirror-sync

Automatic folder sync to USB drives on plug-in — Windows only.

When you plug in a USB drive, a popup appears immediately and lets you choose to sync in **Mirror** or **Compressed** mode. No silent background sync — you're always in control.

---

## Features

| Feature | Detail |
|---|---|
| **UUID-based device detection** | Each USB drive is identified by its hardware serial, not its drive letter |
| **Mirror mode** | Exact copy — timestamp-based incremental, deletes orphans, atomic writes |
| **Compressed mode** | Ultra-compressed `.zip` (ZIP_DEFLATED level 9), atomically replaces the old archive |
| **GUI popup** | Dark-themed Tkinter dialog appears on every plug-in; mode is editable |
| **Live log strip** | All sync output streams to the in-app console and the on-drive log file |
| **Windows toast notifications** | Start / finish / error notifications |
| **Safe edge-case handling** | Unplug mid-sync, locked files, no space, partial writes |
| **Autostart** | Optional Task Scheduler registration (one command) |

---

## Requirements

- Windows 10 / 11
- Python 3.10+

---

## Installation

```bash
pip install usb-mirror-sync
# Optional: faster device detection via WMI
pip install usb-mirror-sync[wmi]
```

Or install from source:

```bash
git clone <repo-url>
cd usb-mirror-sync
pip install -e .
```

---

## Configuration

Copy `config.yaml` to the project root (or set `USB_MIRROR_CONFIG` environment variable to its path).

```yaml
sync_paths:
  - "N:\\PHOTOS"
  - "N:\\TEST"

devices:
  "YOUR-DEVICE-UUID":
    mode: mirror
  "ANOTHER-UUID":
    mode: compressed

mirror:
  exclude_files:
    - "Thumbs.db"
    - "*.tmp"
  exclude_folders:
    - ".git"
    - "__pycache__"

compressed:
  compression_level: 9          # 0–9
  archive_name: "backup_{uuid}.zip"

log:
  path: "_logs/sync.log"
  max_size_mb: 10
```

### Finding your device UUID

Open PowerShell and run:

```powershell
wmic diskdrive get Name, SerialNumber
```

Or plug in the drive and check the log — the UUID is printed on detection.

---

## Usage

### Run manually

```bash
python -m usb_mirror_sync
# or, if installed:
usb-mirror-sync
```

### Register as autostart (runs at Windows logon)

```bash
python -m usb_mirror_sync.autostart install
python -m usb_mirror_sync.autostart status
python -m usb_mirror_sync.autostart remove
```

---

## How it works

```
[Windows USB plug-in event]
         │
         ▼
[DeviceWatcher — WMI or polling]
         │  drive_letter, UUID, label
         ▼
[SyncDialog popup]
   • Shows device info
   • Shows configured mode (editable)
   • User clicks START SYNC or CANCEL
         │
         ▼
[SyncSession (background thread)]
   ├── Mirror:     MirrorSyncer
   │       incremental copy → delete orphans → atomic writes
   └── Compressed: CompressedSyncer
           build .zip to .~tmp → replace old archive
         │
         ▼
[Notifications + on-drive log]
```

---

## Edge cases handled

| Situation | Behaviour |
|---|---|
| Drive unplugged mid-sync | `stop_event` set → both engines check it and abort cleanly |
| File locked | Skip + log warning, continue |
| No space (mirror) | Abort before copying, toast notification |
| No space (compressed) | Abort before deleting old archive, toast notification |
| Partial file write | Atomic writes: `.~tmp` → rename; old file never touched until new is ready |
| Source folder missing | Warning log, folder skipped, sync continues for others |

---

## Project structure

```
usb-mirror-sync/
├── config.yaml                  ← your configuration
├── pyproject.toml
└── usb_mirror_sync/
    ├── __init__.py
    ├── __main__.py              ← python -m usb_mirror_sync
    ├── autostart.py             ← Task Scheduler registration
    ├── config_loader.py         ← YAML → typed dataclasses
    ├── compressed_sync.py       ← ZIP engine
    ├── device_watcher.py        ← WMI / polling USB detection
    ├── gui.py                   ← Tkinter dark-theme popup
    ├── mirror_sync.py           ← incremental mirror engine
    ├── notifier.py              ← Windows toast notifications
    ├── sync_logger.py           ← rotating log on USB drive
    └── sync_runner.py           ← orchestrates a sync session
```

---

## License

MIT
