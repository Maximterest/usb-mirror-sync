# usb-mirror-sync

Automatic folder sync to USB drives on plug-in — Windows only.

When you plug in a USB drive, a popup appears immediately and lets you choose to sync in **Mirror** or **Compressed** mode.

---

## Features

| Feature | Detail |
|---|---|
| **UUID-based device detection** | Each USB drive is identified by its hardware serial, not its drive letter |
| **Mirror mode** | Exact copy timestamp-based incremental, deletes orphans, atomic writes |
| **Compressed mode** | Ultra-compressed, replaces the old archive |
| **GUI popup** | Dark-themed Tkinter dialog appears on every plug-in |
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
git clone <https://github.com/Maximterest/usb-mirror-sync>
cd usb-mirror-sync
pip install -e .
```

---

## Configuration

Copy `config.yaml` to the project root.

```yaml
sync_paths:
  - "N:\\PHOTOS"

devices:
  "WX42D11D1L6L":
    mode: mirror
  "071600411514":
    mode: compressed

mirror:
  exclude_files:
    - "Thumbs.db"
    - "*.tmp"
    - "*.log"
  exclude_folders:
    - ".git"
    - "__pycache__"
    - "$RECYCLE.BIN"
    - "_ Lightroom _"
    - "120515 - Classe Verte"
    - "120623 - Viesly"
    - "120716 - Maroc"
    - "120718 - Viesly"
    - "251123 - Birthday"
    - "251229 - Annecy"

compressed:
  compression_level: 9
  archive_name: "backup_{uuid}.7z"

log:
  path: "_logs/sync.log"
  max_size_mb: 10
```

### Finding your device UUID

Open PowerShell and run:

```powershell
wmic diskdrive get Name, SerialNumber
```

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
python -m usb_mirror_sync.autostart run
```

---

## How it works

```
[Windows USB plug-in event]
         │
         ▼
[DeviceWatcher WMI or polling]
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
           build .7z to .~tmp → replace old archive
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

## License

MIT
