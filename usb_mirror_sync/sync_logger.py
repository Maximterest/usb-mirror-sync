import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path


def setup_logger(
    usb_root: str,
    log_rel_path: str,
    max_mb: int,
    verbose: bool = True,
):
    log_path = Path(usb_root) / log_rel_path
    log_path.parent.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("usb_sync")
    logger.setLevel(logging.DEBUG)

    if logger.handlers:
        return logger

    fmt = logging.Formatter(
        "%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    fh = RotatingFileHandler(
        log_path,
        maxBytes=max_mb * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    if verbose:
        sh = logging.StreamHandler(sys.stdout)
        sh.setLevel(logging.INFO)
        sh.setFormatter(fmt)
        logger.addHandler(sh)

    return logger


def get_logger():
    return logging.getLogger("usb_sync")


def reset_logger():
    lg = logging.getLogger("usb_sync")
    for h in lg.handlers[:]:
        h.close()
        lg.removeHandler(h)
