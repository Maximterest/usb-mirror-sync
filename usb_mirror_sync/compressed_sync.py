import ctypes
import logging
import os
import shutil
import subprocess
import threading
import zipfile
from pathlib import Path

from .config_loader import AppConfig

logger = logging.getLogger("usb_sync")


def _free_bytes(path: str):
    if os.name == "nt":
        free = ctypes.c_ulonglong(0)
        ctypes.windll.kernel32.GetDiskFreeSpaceExW(
            ctypes.c_wchar_p(path), None, None, ctypes.pointer(free)
        )
        return free.value
    else:
        st = os.statvfs(path)
        return st.f_bavail * st.f_frsize


def _source_size(path: str):
    total = 0
    for root, _, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def _find_7zip():
    found = shutil.which("7z") or shutil.which("7za")
    if found:
        return found
    candidates = [
        r"C:\Program Files\7-Zip\7z.exe",
        r"C:\Program Files (x86)\7-Zip\7z.exe",
    ]
    for c in candidates:
        if Path(c).exists():
            return c
    return None


class CompressedSyncer:
    def __init__(
        self, usb_root: str, uuid: str, config: AppConfig, stop_event: threading.Event
    ):
        self.usb_root = Path(usb_root)
        self.uuid = uuid
        self.config = config
        self.stop_event = stop_event
        self.level = config.compressed.compression_level

        base_name = config.compressed.archive_name.replace("{uuid}", uuid)
        stem = Path(base_name).stem
        self._7z_path = self.usb_root / f"{stem}.7z"
        self._zip_path = self.usb_root / f"{stem}.zip"

    def run(self):
        total_bytes = sum(
            _source_size(p) for p in self.config.sync_paths if Path(p).exists()
        )
        total_gb = total_bytes / 1024**3
        print(
            f"\n  Source size: {total_gb:.2f} GB across {len(self.config.sync_paths)} folder(s)"
        )

        available = _free_bytes(str(self.usb_root))
        existing = self._existing_archive_size()
        required = int(total_bytes * 0.30)
        if required > available + existing:
            msg = (
                f"Not enough space on {self.usb_root}. "
                f"Estimated need: {required // 1024**2} MB, "
                f"Available: {available // 1024**2} MB."
            )
            logger.error(msg)
            raise RuntimeError(msg)

        seven_zip = _find_7zip()
        if seven_zip:
            print(f"  Using 7-Zip: {seven_zip}")
            logger.info("Compression engine: 7-Zip  (%s)", seven_zip)
            self._run_7zip(seven_zip)
        else:
            print(
                "  7-Zip not found — using Python LZMA (install 7-Zip for best ratios)"
            )
            logger.info("Compression engine: Python zipfile LZMA")
            self._run_python_lzma()

    def _run_7zip(self, exe: str):
        archive = self._7z_path
        tmp = archive.with_suffix(".~tmp.7z")
        if tmp.exists():
            tmp.unlink()

        print(f"\n  📦  Building 7z archive: {archive.name}")
        logger.info("7z target: %s", archive)

        cmd = [
            exe,
            "a",
            "-t7z",
            "-mx=9",
            "-mmt=on",
            "-ms=on",
            "-mhe=off",
            "-bsp1",
            "-bso0",
            str(tmp),
        ]

        for src_str in self.config.sync_paths:
            src = Path(src_str)
            if src.exists():
                cmd.append(str(src / "*"))
            else:
                print(f"  Warning: Skipping missing source: {src}")
                logger.warning("Source missing: %s", src)

        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            for line in proc.stdout:
                if self.stop_event.is_set():
                    proc.terminate()
                    tmp.unlink(missing_ok=True)
                    raise RuntimeError("Sync aborted by user.")
                line = line.rstrip()
                if line:
                    print(f"  {line}")
                    logger.debug("7z: %s", line)
            proc.wait()
            if proc.returncode not in (0, 1):
                raise RuntimeError(f"7-Zip exited with code {proc.returncode}")
        except RuntimeError:
            tmp.unlink(missing_ok=True)
            raise
        except Exception as exc:
            tmp.unlink(missing_ok=True)
            raise RuntimeError(f"7-Zip failed: {exc}") from exc

        if self.stop_event.is_set():
            tmp.unlink(missing_ok=True)
            return

        self._atomic_replace(tmp, archive)
        if self._zip_path.exists():
            self._zip_path.unlink(missing_ok=True)
        self._print_result(archive)

    def _run_python_lzma(self):
        archive = self._zip_path
        tmp = archive.with_suffix(".~tmp.zip")
        print(f"\n  📦  Building LZMA archive: {archive.name}")
        logger.info("LZMA target: %s", archive)
        try:
            with zipfile.ZipFile(
                tmp, mode="w", compression=zipfile.ZIP_LZMA, allowZip64=True
            ) as zf:
                for src_str in self.config.sync_paths:
                    src = Path(src_str)
                    if not src.exists():
                        print(f"  Warning: Skipping missing source: {src}")
                        logger.warning("Source missing: %s", src)
                        continue
                    self._add_dir_lzma(zf, src, src.parent)
        except Exception as exc:
            tmp.unlink(missing_ok=True)
            raise RuntimeError(f"LZMA compression failed: {exc}") from exc

        if self.stop_event.is_set():
            tmp.unlink(missing_ok=True)
            return

        self._atomic_replace(tmp, archive)
        self._print_result(archive)

    def _add_dir_lzma(self, zf: zipfile.ZipFile, folder: Path, base: Path):
        for entry in os.scandir(folder):
            if self.stop_event.is_set():
                raise RuntimeError("Sync aborted by stop signal.")
            arc_name = Path(entry.path).relative_to(base).as_posix()
            if entry.is_dir(follow_symlinks=False):
                self._add_dir_lzma(zf, Path(entry.path), base)
            elif entry.is_file(follow_symlinks=False):
                try:
                    print(f"  + {arc_name}")
                    logger.debug("Compress: %s", arc_name)
                    zf.write(entry.path, arc_name)
                except PermissionError:
                    logger.warning("Locked, skipping: %s", entry.path)
                    print(f"  Warning: Locked (skipped): {arc_name}")
                except OSError as exc:
                    logger.error("Error: %s: %s", entry.path, exc)
                    print(f"  Error: {arc_name}: {exc}")

    def _atomic_replace(self, tmp: Path, target: Path):
        if target.exists():
            target.unlink()
        tmp.rename(target)

    def _existing_archive_size(self) -> int:
        total = 0
        for p in (self._7z_path, self._zip_path):
            if p.exists():
                total += p.stat().st_size
        return total

    def _print_result(self, archive: Path):
        size_mb = archive.stat().st_size / 1024 / 1024
        size_gb = size_mb / 1024
        label = f"{size_gb:.2f} GB" if size_gb >= 1 else f"{size_mb:.0f} MB"
        print(f"\nArchive ready: {archive.name}  ({label})")
        logger.info("Compressed sync finished -> %s  (%.1f MB)", archive, size_mb)
