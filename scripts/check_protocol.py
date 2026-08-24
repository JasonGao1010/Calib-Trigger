#!/usr/bin/env python3
"""Summarize which method stages have current, regenerated artifacts."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out"

STAGES = {
    "perturbation": ["perturb/manifest.csv", "perturb/report.json"],
    "detection": ["detection/predictions.parquet", "detection/report.json"],
    "sensitivity": ["detection/sensitivity_report.json"],
    "calibration": ["calibration/predictions.jsonl", "calibration/report.json"],
    "labels": ["labels/labels.csv", "labels/report.json", "labels/distribution.json"],
    "evidence": ["evidence/features.csv", "evidence/registry.csv", "evidence/splits.csv", "evidence/report.json"],
    "observability": ["analysis/report.json"],
}


def main() -> None:
    stages = {}
    for name, relative_paths in STAGES.items():
        missing = [path for path in relative_paths if not (OUT / path).exists()]
        stages[name] = {
            "status": "available" if not missing else "missing",
            "artifacts": [f"out/{path}" for path in relative_paths],
            "missing": [f"out/{path}" for path in missing],
        }
    first_missing = next((name for name, state in stages.items() if state["status"] == "missing"), None)
    report = {
        "schema_version": "calibneed.protocol.v1",
        "status": "complete" if first_missing is None else "incomplete",
        "first_missing_stage": first_missing,
        "stages": stages,
        "scientific_boundary": "Artifact availability does not establish validity or method success.",
    }
    destination = OUT / "protocol.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "first_missing_stage": first_missing}, indent=2))


if __name__ == "__main__":
    main()
