#!/usr/bin/env python3
"""Refresh CN-Raw1 projection / edge status from retained CalibNeed tables."""

from __future__ import annotations

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
REPORT = OUTPUTS / "raw_proj_report.json"
AUDIT = OUTPUTS / "raw_proj_audit.md"
TABLES = {
    "projection_camera_rows": OUTPUTS / "raw_proj_cam.csv",
    "projection_sample_rows": OUTPUTS / "raw_proj_sample.csv",
    "edge_camera_rows": OUTPUTS / "raw_edge_cam.csv",
    "edge_sample_rows": OUTPUTS / "raw_edge_sample.csv",
    "time_offset_rows": OUTPUTS / "raw_proj_time_offset_audit.csv",
    "registry_rows": OUTPUTS / "raw_proj_registry.csv",
    "leak_rows": OUTPUTS / "raw_proj_leak.csv",
}


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def leak_count(items: list[dict[str, str]]) -> int:
    total = 0
    for row in items:
        for key in ("blocking_leakage", "blocking_leakage_count", "count"):
            if key in row:
                try:
                    total += int(float(row[key]))
                except ValueError:
                    pass
                break
    return total


def main() -> None:
    data = {name: rows(path) for name, path in TABLES.items()}
    blocking = leak_count(data["leak_rows"])
    offsets = []
    for row in data["time_offset_rows"]:
        for key in ("abs_camera_lidar_offset_ms", "camera_lidar_offset_ms", "abs_offset_ms"):
            try:
                offsets.append(abs(float(row[key])))
                break
            except (KeyError, ValueError):
                continue
    max_offset = max(offsets) if offsets else None
    payload = {
        "schema_version": "calibneed.cnraw1.projection_edge.v2",
        "ready": len(data["projection_sample_rows"]) == 34149 and blocking == 0,
        "result_level": "RawProjectionEdgeEvidenceMaterializedNoTrainingNoGate",
        **{name: len(items) for name, items in data.items()},
        "blocking_leakage_count": blocking,
        "max_abs_camera_lidar_offset_ms": max_offset,
        "trigger_training_started": False,
        "threshold_selected": False,
        "cn3_base_run": False,
        "cn4_gate_run": False,
    }
    REPORT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    AUDIT.write_text(
        "# CN-Raw1 Projection / Edge Audit\n\n"
        f"- projection sample rows: {len(data['projection_sample_rows'])}\n"
        f"- projection camera rows: {len(data['projection_camera_rows'])}\n"
        f"- edge camera rows: {len(data['edge_camera_rows'])}\n"
        f"- blocking leakage: {blocking}\n"
        f"- max camera-lidar offset ms: {max_offset}\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
