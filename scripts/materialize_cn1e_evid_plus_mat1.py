#!/usr/bin/env python3
"""Refresh CN-1E-Mat1 materialization status from retained CalibNeed tables."""

from __future__ import annotations

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
TABLE = OUTPUTS / "cn1e_evid_plus_table.csv"
REGISTRY = OUTPUTS / "cn1e_feature_registry.csv"
GROUP = OUTPUTS / "cn1e_group_coverage.csv"
LEAK = OUTPUTS / "cn1e_leak.csv"
REPORT = OUTPUTS / "cn1e_materialization_report.json"
AUDIT = OUTPUTS / "cn1e_materialization_audit.md"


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
    table = rows(TABLE)
    registry = rows(REGISTRY)
    group = rows(GROUP)
    leak = rows(LEAK)
    groups = sorted({row.get("group", "") for row in registry if row.get("group")})
    blocking = leak_count(leak)
    payload = {
        "schema_version": "calibneed.cn1e.mat1_materialization.v2",
        "ready": bool(table and registry and blocking == 0),
        "result_level": "Mat1ExecutableCurrentEvidencePartial",
        "sample_rows": len(table),
        "feature_rows": len(registry),
        "group_rows": len(group),
        "groups": groups,
        "blocking_leakage_count": blocking,
        "det_ready": False,
        "tmp_ready": False,
        "trigger_training_started": False,
        "threshold_selected": False,
    }
    REPORT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    AUDIT.write_text(
        "# CN-1E-Mat1 Materialization Audit\n\n"
        f"- sample rows: {len(table)}\n"
        f"- feature rows: {len(registry)}\n"
        f"- groups: {', '.join(groups)}\n"
        f"- blocking leakage: {blocking}\n"
        "- detector evidence ready: false\n"
        "- temporal evidence ready: false\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
