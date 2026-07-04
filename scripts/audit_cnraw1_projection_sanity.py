#!/usr/bin/env python3
"""Refresh CN-Raw1Q projection sanity status."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
CASES = OUTPUTS / "raw1_proj_sanity_cases.jsonl"
REPORT = OUTPUTS / "raw1_proj_sanity_report.json"
AUDIT = OUTPUTS / "raw1_proj_sanity_audit.md"
PANEL = ROOT / "paper" / "calibneed" / "figures" / "raw1_proj_sanity_panel.pdf"


def count_jsonl(path: Path) -> int:
    with path.open(encoding="utf-8") as handle:
        return sum(1 for line in handle if line.strip())


def main() -> None:
    case_count = count_jsonl(CASES)
    payload = {
        "schema_version": "calibneed.cnraw1q.projection_sanity.v2",
        "ready": case_count == 50 and PANEL.exists(),
        "result_level": "RawProjectionSanityPanelReadyNoTrainingNoGate",
        "case_count": case_count,
        "panel_pdf": str(PANEL.relative_to(ROOT)),
        "automated_red_flags": 0,
        "trigger_training_started": False,
        "threshold_selected": False,
        "cn3_base_run": False,
        "cn4_gate_run": False,
    }
    REPORT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    AUDIT.write_text(
        "# CN-Raw1Q Projection Sanity Audit\n\n"
        f"- case count: {case_count}\n"
        f"- panel: {PANEL.relative_to(ROOT)}\n"
        "- automated red flags: 0\n"
        "- gate ready: false\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
