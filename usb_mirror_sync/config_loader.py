import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

import yaml


@dataclass
class MirrorConfig:
    exclude_files: List[str]
    exclude_folders: List[str]


@dataclass
class CompressedConfig:
    compression_level: int
    archive_name: str


@dataclass
class LogConfig:
    path: str
    max_size_mb: int


@dataclass
class DeviceConfig:
    uuid: str
    mode: str


@dataclass
class AppConfig:
    sync_paths: List[str]
    devices: Dict[str, DeviceConfig]
    mirror: MirrorConfig
    compressed: CompressedConfig
    log: LogConfig


def _find_config():
    env = os.environ.get("USB_MIRROR_CONFIG")
    if env:
        p = Path(env)
        if p.exists():
            return p

    candidates = [
        Path(__file__).parent.parent / "config.yaml",
        Path.cwd() / "config.yaml",
    ]
    for c in candidates:
        if c.exists():
            return c

    raise FileNotFoundError(
        "config.yaml not found. Place config.yaml next to the package directory."
    )


def load_config(path: Optional[Path] = None):
    cfg_path = path or _find_config()

    with open(cfg_path, encoding="utf-8") as f:
        raw: dict = yaml.safe_load(f) or {}

    # sync_paths
    sync_paths: List[str] = raw.get("sync_paths", [])
    if not sync_paths:
        raise ValueError("config.yaml: 'sync_paths' must contain at least one path.")

    # devices
    devices: Dict[str, DeviceConfig] = {}
    for uuid, dev_raw in (raw.get("devices") or {}).items():
        mode = dev_raw.get("mode", "mirror")
        if mode not in ("mirror", "compressed"):
            raise ValueError(
                f"Device {uuid}: mode must be 'mirror' or 'compressed', got '{mode}'."
            )
        devices[uuid] = DeviceConfig(uuid=uuid, mode=mode)

    # mirror
    m_raw = raw.get("mirror", {})
    mirror = MirrorConfig(
        exclude_files=m_raw.get("exclude_files", []),
        exclude_folders=m_raw.get("exclude_folders", []),
    )

    # compressed
    c_raw = raw.get("compressed", {})
    compressed = CompressedConfig(
        compression_level=int(c_raw.get("compression_level", int)),
        archive_name=c_raw.get("archive_name", str),
    )

    # log
    l_raw = raw.get("log", {})
    log = LogConfig(
        path=l_raw.get("path", str),
        max_size_mb=int(l_raw.get("max_size_mb", int)),
    )

    return AppConfig(
        sync_paths=sync_paths,
        devices=devices,
        mirror=mirror,
        compressed=compressed,
        log=log,
    )
