import ctypes
import fnmatch
import logging
import os
import shutil
import threading
from pathlib import Path
from typing import List

from .config_loader import AppConfig, MirrorConfig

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


def _is_excluded_file(name: str, patterns: List[str]):
    return any(fnmatch.fnmatch(name, p) for p in patterns)


def _is_excluded_folder(name: str, patterns: List[str]):
    return any(fnmatch.fnmatch(name, p) for p in patterns)


def _copy_atomic(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(dst.suffix + ".~tmp")
    try:
        shutil.copy2(src, tmp)
        if dst.exists():
            dst.unlink()
        tmp.rename(dst)
    except Exception:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
        raise


class MirrorSyncer:
    def __init__(
        self,
        usb_root: str,
        config: AppConfig,
        stop_event: threading.Event,
    ):
        self.usb_root = Path(usb_root)
        self.config = config
        self.stop_event = stop_event
        self._mirror: MirrorConfig = config.mirror

    def run(self):
        for src_str in self.config.sync_paths:
            if self.stop_event.is_set():
                logger.warning("Sync aborted before starting %s", src_str)
                return

            src = Path(src_str)
            if not src.exists():
                logger.warning("Source path does not exist, skipping: %s", src)
                print(f"⚠️  Skipping missing source: {src}")
                continue

            dst = self.usb_root / src.name

            print(f"\n📂 Syncing  {src}  →  {dst}")
            logger.info("Mirror sync: %s → %s", src, dst)

            # Space check
            needed = _source_size(str(src))
            available = _free_bytes(str(self.usb_root))
            if needed > available:
                msg = (
                    f"Not enough space on {self.usb_root}. "
                    f"Need {needed // 1024 // 1024} MB, "
                    f"have {available // 1024 // 1024} MB."
                )
                logger.error(msg)
                raise RuntimeError(msg)

            self._sync_dir(src, dst)
            self._delete_orphans(src, dst)

        print("\n✔ Mirror sync finished.")
        logger.info("Mirror sync complete.")

    def _sync_dir(self, src: Path, dst: Path):
        dst.mkdir(parents=True, exist_ok=True)

        for entry in os.scandir(src):
            if self.stop_event.is_set():
                logger.warning("Sync interrupted mid-scan.")
                return

            name = entry.name

            if entry.is_dir(follow_symlinks=False):
                if _is_excluded_folder(name, self._mirror.exclude_folders):
                    logger.debug("Excluded folder: %s", entry.path)
                    continue
                self._sync_dir(Path(entry.path), dst / name)

            elif entry.is_file(follow_symlinks=False):
                # desktop.ini is managed by _copy_folder_icon, never copy the raw source one
                if name.lower() == "desktop.ini":
                    continue
                if _is_excluded_file(name, self._mirror.exclude_files):
                    logger.debug("Excluded file: %s", entry.path)
                    continue
                self._sync_file(Path(entry.path), dst / name)

    def _sync_file(self, src: Path, dst: Path):
        try:
            src_mtime = src.stat().st_mtime
            if dst.exists():
                dst_mtime = dst.stat().st_mtime
                if src_mtime <= dst_mtime + 1:
                    return

            print(f"  → Copy: {src.name}")
            logger.debug("Copy: %s → %s", src, dst)
            _copy_atomic(src, dst)
        except PermissionError:
            logger.warning("File locked, skipping: %s", src)
            print(f"  ⚠️  Locked (skipped): {src.name}")
        except OSError as exc:
            logger.error("Error copying %s: %s", src, exc)
            print(f"  ❌  Error copying {src.name}: {exc}")

    def _delete_orphans(self, src: Path, dst: Path):
        if not dst.exists():
            return

        for entry in os.scandir(dst):
            if self.stop_event.is_set():
                return

            counterpart = src / entry.name

            if entry.is_dir(follow_symlinks=False):
                if not counterpart.exists():
                    logger.info("Delete orphan dir: %s", entry.path)
                    print(f"  🗑  Delete orphan dir: {entry.name}")
                    try:
                        shutil.rmtree(entry.path)
                    except OSError as exc:
                        logger.error("Could not delete dir %s: %s", entry.path, exc)
                else:
                    self._delete_orphans(counterpart, Path(entry.path))

            elif entry.is_file(follow_symlinks=False):
                if not counterpart.exists():
                    logger.info("Delete orphan file: %s", entry.path)
                    print(f"  🗑  Delete orphan: {entry.name}")
                    try:
                        os.unlink(entry.path)
                    except OSError as exc:
                        logger.error("Could not delete file %s: %s", entry.path, exc)
