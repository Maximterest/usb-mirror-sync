import logging

logger = logging.getLogger("usb_sync")

_TOAST_AVAILABLE = False
try:
    from winotify import Notification, audio

    _TOAST_AVAILABLE = True
except ImportError:
    pass


_APP_ID = "USB Mirror Sync"


def _send(title: str, message: str, icon: str = "", sound: bool = True):
    if not _TOAST_AVAILABLE:
        logger.debug("Toast skipped (winotify not installed): %s – %s", title, message)
        return
    try:
        toast = Notification(
            app_id=_APP_ID,
            title=title,
            msg=message,
            icon=icon,
        )
        if sound:
            toast.set_audio(audio.Default, loop=False)
        toast.show()
    except Exception as exc:
        logger.warning("Toast notification failed: %s", exc)


def notify_start(drive: str, mode: str):
    print(f"\n🔌 Drive connected: {drive}  [{mode.upper()} MODE]")
    _send(
        title="USB Mirror Sync | STARTING",
        message=f"Syncing to {drive}  ({mode} mode)…",
    )


def notify_success(drive: str, mode: str, elapsed: float):
    mins, secs = divmod(int(elapsed), 60)
    duration = f"{mins}m {secs}s" if mins else f"{secs}s"
    print(f"\n✅ Sync complete ({duration})  →  {drive}\n")
    _send(
        title="USB Mirror Sync | DONE ✅",
        message=f"Sync to {drive} finished in {duration}.",
    )


def notify_error(drive: str, reason: str):
    print(f"\n❌ Sync FAILED on {drive}: {reason}\n")
    _send(
        title="USB Mirror Sync | ERROR ❌",
        message=f"{drive}: {reason}",
    )


def notify_aborted(drive: str, reason: str):
    print(f"\n⚠️  Sync ABORTED on {drive}: {reason}\n")
    _send(
        title="USB Mirror Sync | ABORTED ⚠️",
        message=f"{drive}: {reason}",
    )
