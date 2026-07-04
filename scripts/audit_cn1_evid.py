#!/usr/bin/env python3
"""Refresh the CN-1 evidence contract summary from retained CalibNeed tables."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
EVID = OUTPUTS / "cn1_evid_table.csv"
LABEL = OUTPUTS / "cn1_label_table.csv"
SPLIT = OUTPUTS / "cn1_split.csv"
COST = OUTPUTS / "cn1_cost.csv"
AVAIL = OUTPUTS / "cn1_avail.csv"
LEAK = OUTPUTS / "cn1_leak.csv"
REPORT = OUTPUTS / "cn1_report.json"
AUDIT = OUTPUTS / "cn1_audit.md"


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def count_by(items: list[dict[str, str]], key: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for item in items:
        value = item.get(key, "")
        out[value] = out.get(value, 0) + 1
    return dict(sorted(out.items()))


def blocking_leakage(leak_rows: list[dict[str, str]]) -> int:
    total = 0
    for row in leak_rows:
        value = row.get("blocking_leakage") or row.get("blocking_leakage_count") or row.get("count") or "0"
        try:
            total += int(float(value))
        except ValueError:
            pass
    return total


def main() -> None:
    evid = rows(EVID)
    label = rows(LABEL)
    split = rows(SPLIT)
    cost = rows(COST)
    avail = rows(AVAIL)
    leak = rows(LEAK)
    leak_count = blocking_leakage(leak)
    payload: dict[str, Any] = {
        "schema_version": "calibneed.cn1.evidence_contract.v2",
        "ready": bool(evid and label and split and leak_count == 0),
        "sample_rows": len(evid),
        "label_rows": len(label),
        "split_rows": len(split),
        "cost_rows": len(cost),
        "availability_rows": len(avail),
        "split_counts": count_by(evid, "split"),
        "blocking_leakage_count": leak_count,
        "feature_available": False,
        "trigger_training_started": False,
        "threshold_selected": False,
    }
    REPORT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    AUDIT.write_text(
        "# CN-1 Evidence Contract Audit\n\n"
        f"- sample rows: {len(evid)}\n"
        f"- label rows: {len(label)}\n"
        f"- split rows: {len(split)}\n"
        f"- blocking leakage: {leak_count}\n"
        "- trigger training: false\n"
        "- threshold selected: false\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
