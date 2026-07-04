#!/usr/bin/env python3
"""Refresh CN-Raw2 detector-support blocker status."""

from __future__ import annotations

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
REPORT = OUTPUTS / "raw2_det_report.json"
AUDIT = OUTPUTS / "raw2_det_audit.md"
TABLES = {
    "source_scan_rows": OUTPUTS / "raw2_det_source_scan.csv",
    "source_schema_rows": OUTPUTS / "raw2_det_source_schema.csv",
    "pred_manifest_rows": OUTPUTS / "raw2_det_pred_manifest.csv",
    "det_sample_rows": OUTPUTS / "raw2_det_sample.csv",
    "det_support_rows": OUTPUTS / "raw2_det_support.csv",
    "registry_rows": OUTPUTS / "raw2_det_registry.csv",
    "leak_rows": OUTPUTS / "raw2_det_leak.csv",
    "cost_rows": OUTPUTS / "raw2_det_cost.csv",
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
    covered_samples = len({row.get("sample_id") or row.get("sample_token") for row in data["det_sample_rows"] if row})
    payload = {
        "schema_version": "calibneed.cnraw2.detector_support.v2",
        "ready": False,
        "result_level": "DetSourceBlocked",
        "det_blocker": "no_current_detector_prediction_cache",
        **{name: len(items) for name, items in data.items()},
        "covered_samples": covered_samples,
        "covers_34149_samples": covered_samples == 34149,
        "blocking_leakage_count": blocking,
        "current_t0_detector_prediction_cache_found": False,
        "trigger_training_started": False,
        "threshold_selected": False,
        "cn3_base_run": False,
        "cn4_gate_run": False,
    }
    REPORT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    AUDIT.write_text(
        "# CN-Raw2 Detector-Support Audit\n\n"
        "- result: DetSourceBlocked\n"
        "- blocker: no_current_detector_prediction_cache\n"
        f"- source scan rows: {len(data['source_scan_rows'])}\n"
        f"- covered samples: {covered_samples}\n"
        f"- blocking leakage: {blocking}\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
