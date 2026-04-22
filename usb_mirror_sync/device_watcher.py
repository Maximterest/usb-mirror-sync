import ctypes
import logging
import string
import threading
from typing import Callable, Optional

import pythoncom
import wmi

logger = logging.getLogger(__name__)


def _get_removable_drives():
    result = {}
    bitmask = ctypes.windll.kernel32.GetLogicalDrives()
    for i, letter in enumerate(string.ascii_uppercase):
        if not (bitmask >> i & 1):
            continue
        drive = f"{letter}:\\"
        drive_type = ctypes.windll.kernel32.GetDriveTypeW(drive)
        if drive_type not in (2, 3):
            continue

        # Get volume label and serial
        vol_name_buf = ctypes.create_unicode_buffer(256)
        serial_num = ctypes.c_ulong()
        ctypes.windll.kernel32.GetVolumeInformationW(
            drive,
            vol_name_buf,
            ctypes.sizeof(vol_name_buf),
            ctypes.byref(serial_num),
            None,
            None,
            None,
            0,
        )
        label = vol_name_buf.value or letter
        serial_hex = f"{serial_num.value:08X}"
        result[drive] = {"label": label, "serial": serial_hex}
    return result


def _get_drive_uuid_wmi(drive_letter: str):
    try:
        c = wmi.WMI()
        for disk in c.Win32_LogicalDiskToPartition():
            ld = disk.Dependent
            if ld.DeviceID.upper() == drive_letter.rstrip("\\").upper():
                partition = disk.Antecedent
                for dp in c.Win32_DiskDriveToDiskPartition():
                    if dp.Dependent.DeviceID == partition.DeviceID:
                        drive_obj = dp.Antecedent
                        serial = drive_obj.SerialNumber
                        if serial:
                            return serial.strip()
    except Exception:
        pass

    vol_name_buf = ctypes.create_unicode_buffer(256)
    serial_num = ctypes.c_ulong()
    ctypes.windll.kernel32.GetVolumeInformationW(
        drive_letter if drive_letter.endswith("\\") else drive_letter + "\\",
        vol_name_buf,
        ctypes.sizeof(vol_name_buf),
        ctypes.byref(serial_num),
        None,
        None,
        None,
        0,
    )
    return f"VOL-{serial_num.value:08X}"


class DeviceWatcher:
    def __init__(
        self,
        callback: Callable[[str, str, str], None],
        poll_interval: float = 2.0,
    ):
        self._callback = callback
        self._poll_interval = poll_interval
        self._stop_event = threading.Event()
        self._known_drives: set[str] = set(_get_removable_drives().keys())
        self._thread: Optional[threading.Thread] = None

    def start(self):
        self._thread = threading.Thread(
            target=self._run, daemon=True, name="DeviceWatcher"
        )
        self._thread.start()
        logger.info("DeviceWatcher started (known drives: %s)", self._known_drives)

    def stop(self):
        self._stop_event.set()

    def _run(self):
        try:
            self._run_wmi()
        except Exception as exc:
            logger.warning("WMI watcher failed (%s), falling back to polling.", exc)
            self._run_polling()

    def _run_wmi(self):
        pythoncom.CoInitialize()  # or CoInitializeEx
        c = wmi.WMI()

        watcher = c.Win32_VolumeChangeEvent.watch_for(EventType=2)
        logger.info("WMI event watcher active.")
        while not self._stop_event.is_set():
            try:
                event = watcher(timeout_ms=2000)
                if event:
                    drive_letter = event.DriveName
                    self._handle_new_drive(drive_letter)
            except wmi.x_wmi_timed_out:
                continue
            except Exception as exc:
                logger.error("WMI watcher error: %s", exc)
                break

        pythoncom.CoUninitialize()

    def _run_polling(self):
        logger.info("Polling watcher active (interval=%.1fs).", self._poll_interval)
        while not self._stop_event.is_set():
            current = set(_get_removable_drives().keys())
            new_drives = current - self._known_drives
            for drive in new_drives:
                self._handle_new_drive(drive)
            self._known_drives = current
            self._stop_event.wait(self._poll_interval)

    def _handle_new_drive(self, drive_letter: str):
        if not drive_letter.endswith("\\"):
            drive_letter += "\\"
        try:
            uuid = _get_drive_uuid_wmi(drive_letter)
            drives = _get_removable_drives()
            label = drives.get(drive_letter, {}).get("label", drive_letter.rstrip("\\"))
            logger.info(
                "New drive detected: %s  label=%s  uuid=%s", drive_letter, label, uuid
            )
            self._callback(drive_letter, uuid, label)
        except Exception as exc:
            logger.error("Error handling drive %s: %s", drive_letter, exc)
