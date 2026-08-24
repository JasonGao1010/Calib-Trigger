"""Portable locations shared by the CalibNeed command-line scripts."""

from __future__ import annotations

import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = Path(os.environ.get("CALIBNEED_DATA_ROOT", ROOT / "data")).expanduser()
NUSCENES_ROOT = Path(
    os.environ.get("CALIBNEED_NUSCENES_ROOT", DATA_ROOT / "nuscenes")
).expanduser()
BACKEND_ROOT = Path(
    os.environ.get("CALIBNEED_BACKEND_ROOT", ROOT / "external")
).expanduser()
LEGACY_ROOT = Path(
    os.environ.get("CALIBNEED_LEGACY_ROOT", ROOT / "legacy")
).expanduser()
OPENPCDET_ROOT = Path(
    os.environ.get("CALIBNEED_OPENPCDET_ROOT", BACKEND_ROOT / "OpenPCDet")
).expanduser()
BEVCALIB_ROOT = Path(
    os.environ.get("CALIBNEED_BEVCALIB_ROOT", BACKEND_ROOT / "BEVCalib")
).expanduser()
I2PNET_ROOT = Path(
    os.environ.get("CALIBNEED_I2PNET_ROOT", BACKEND_ROOT / "I2PNet")
).expanduser()
MV2D_ROOT = Path(
    os.environ.get("CALIBNEED_MV2D_ROOT", BACKEND_ROOT / "MV2D")
).expanduser()


def asset_path(variable: str, default: Path) -> Path:
    """Resolve an optional environment override without hiding its provenance."""
    return Path(os.environ.get(variable, default)).expanduser()
