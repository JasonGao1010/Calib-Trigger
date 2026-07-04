#!/usr/bin/env python3
"""Refresh CN-Raw0 raw asset status from retained CalibNeed tables."""

from __future__ import annotations

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
REPORT = OUTPUTS / "raw_asset_report.json"
AUDIT = OUTPUTS / "raw_asset_audit.md"
TABLES = {
    "manifest_rows": OUTPUTS / "raw_manifest.csv",
    "sensor_rows": OUTPUTS / "raw_sensor.csv",
    "scene_rows": OUTPUTS / "raw_scene.csv",
    "lidar_rows": OUTPUTS / "raw_lidar.csv",
    "sweep_rows": OUTPUTS / "raw_sweep.csv",
    "calib_rows": OUTPUTS / "raw_calib.csv",
    "pose_rows": OUTPUTS / "raw_pose.csv",
}


def count_rows(path: Path) -> int:
    with path.open(newline="", encoding="utf-8") as handle:
        return sum(1 for _ in csv.DictReader(handle))


def main() -> None:
    counts = {name: count_rows(path) for name, path in TABLES.items()}
    payload = {
        "schema_version": "calibneed.cnraw0.raw_asset.v2",
        "ready": counts["manifest_rows"] == 34149 and counts["sensor_rows"] == 204894,
        "result_level": "RawAssetSubstrateReadyNoFeatureNoGate",
        **counts,
        "trigger_training_started": False,
        "threshold_selected": False,
        "cn3_base_run": False,
        "cn4_gate_run": False,
    }
    REPORT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    AUDIT.write_text(
        "# CN-Raw0 Raw Asset Audit\n\n"
        f"- manifest rows: {counts['manifest_rows']}\n"
        f"- sensor rows: {counts['sensor_rows']}\n"
        f"- scene rows: {counts['scene_rows']}\n"
        "- trigger training: false\n"
        "- gate ready: false\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
