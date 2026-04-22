import logging
import threading
import time
from typing import Callable, Optional

from .compressed_sync import CompressedSyncer
from .config_loader import AppConfig
from .mirror_sync import MirrorSyncer
from .notifier import notify_aborted, notify_error, notify_start, notify_success
from .sync_logger import get_logger, reset_logger, setup_logger

logger = logging.getLogger("usb_sync")


class SyncSession:
    def __init__(
        self,
        usb_root: str,
        uuid: str,
        mode: str,
        config: AppConfig,
        on_done: Optional[Callable[[bool], None]] = None,
    ):
        self.usb_root = usb_root
        self.uuid = uuid
        self.mode = mode
        self.config = config
        self.on_done = on_done

        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._running = False

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(
            target=self._run, daemon=True, name=f"SyncSession-{self.uuid[:8]}"
        )
        self._thread.start()

    def abort(self):
        logger.info("Abort requested for session %s.", self.uuid)
        self._stop_event.set()

    def is_running(self) -> bool:
        return self._running

    def _run(self):
        start_time = time.time()

        reset_logger()
        setup_logger(
            usb_root=self.usb_root,
            log_rel_path=self.config.log.path,
            max_mb=self.config.log.max_size_mb,
        )
        log = get_logger()
        log.info("\n=== Sync session started  uuid=%s  mode=%s ===", self.uuid, self.mode)

        notify_start(self.usb_root, self.mode)

        success = False
        try:
            if self.mode == "mirror":
                engine = MirrorSyncer(
                    usb_root=self.usb_root,
                    config=self.config,
                    stop_event=self._stop_event,
                )
            else:
                engine = CompressedSyncer(
                    usb_root=self.usb_root,
                    uuid=self.uuid,
                    config=self.config,
                    stop_event=self._stop_event,
                )

            engine.run()

            if self._stop_event.is_set():
                notify_aborted(self.usb_root, "Sync was cancelled.")
                log.info("Session aborted.")
            else:
                elapsed = time.time() - start_time
                notify_success(self.usb_root, self.mode, elapsed)
                log.info("\n=== Sync session complete  elapsed=%.1fs ===", elapsed)
                success = True

        except RuntimeError as exc:
            notify_error(self.usb_root, str(exc))
            log.error("Sync failed: %s", exc)

        except Exception as exc:
            notify_error(self.usb_root, f"Unexpected error: {exc}")
            log.exception("Unexpected error during sync: %s", exc)

        finally:
            reset_logger()
            self._running = False
            if self.on_done:
                self.on_done(success)
