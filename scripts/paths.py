"""Portable locations shared by the CalibNeed command-line scripts."""

from __future__ import annotations

import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def resolve_path(value: str | Path, base: Path = ROOT) -> Path:
    """Resolve user paths consistently instead of depending on the launch directory."""
    path = Path(value).expanduser()
    return path if path.is_absolute() else (base / path).resolve()


DATA_ROOT = resolve_path(os.environ.get("CALIBNEED_DATA_ROOT", "data"))
NUSCENES_ROOT = Path(
    os.environ.get("CALIBNEED_NUSCENES_ROOT", DATA_ROOT / "nuscenes")
).expanduser().resolve()
BACKEND_ROOT = Path(
    os.environ.get("CALIBNEED_BACKEND_ROOT", ROOT / "external")
).expanduser().resolve()
OPENPCDET_ROOT = Path(
    os.environ.get("CALIBNEED_OPENPCDET_ROOT", BACKEND_ROOT / "OpenPCDet")
).expanduser().resolve()
BEVCALIB_ROOT = Path(
    os.environ.get("CALIBNEED_BEVCALIB_ROOT", BACKEND_ROOT / "BEVCalib")
).expanduser().resolve()
I2PNET_ROOT = Path(
    os.environ.get("CALIBNEED_I2PNET_ROOT", BACKEND_ROOT / "I2PNet")
).expanduser().resolve()
