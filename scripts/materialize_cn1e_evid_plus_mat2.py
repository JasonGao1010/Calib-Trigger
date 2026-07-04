#!/usr/bin/env python3
"""Refresh CN-1E-Mat2 final evidence status from retained CalibNeed tables."""

from __future__ import annotations

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
TABLE = OUTPUTS / "cn1e_mat2_table.csv"
REGISTRY = OUTPUTS / "cn1e_mat2_registry.csv"
SOURCE_SCAN = OUTPUTS / "cn1e_mat2_source_scan.csv"
SOURCE_SCHEMA = OUTPUTS / "cn1e_mat2_source_schema.csv"
COST = OUTPUTS / "cn1e_mat2_cost.csv"
LEAK = OUTPUTS / "cn1e_mat2_leak.csv"
REPORT = OUTPUTS / "cn1e_mat2_report.json"
AUDIT = OUTPUTS / "cn1e_mat2_audit.md"
OFFLINE_ONLY_COLUMNS = {"has_bev_label", "has_i2p_label"}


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


def table_columns(path: Path) -> list[str]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or [])


def truthy(value: str | None) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes"}


def main() -> None:
    table = rows(TABLE)
    registry = rows(REGISTRY)
    scan = rows(SOURCE_SCAN)
    schema = rows(SOURCE_SCHEMA)
    cost = rows(COST)
    leak = rows(LEAK)
    columns = table_columns(TABLE)
    offline_columns = sorted(set(columns) & OFFLINE_ONLY_COLUMNS)
    executable_features = [
        row for row in registry if truthy(row.get("executable_feature")) and truthy(row.get("use_in_cn2f_obs"))
    ]
    blocking = leak_count(leak)
    groups = sorted({row.get("group", "") for row in registry if row.get("group")})
    payload = {
        "schema_version": "calibneed.cn1e.mat2_final_evidence.v2",
        "ready": bool(table and registry and blocking == 0 and not offline_columns),
        "result_level": "Mat2FinalSourceExhaustionFeatureStillBlocked",
        "sample_rows": len(table),
        "feature_rows": len(registry),
        "registered_feature_rows": len(registry),
        "executable_feature_rows": len(executable_features),
        "table_columns": len(columns),
        "offline_only_columns_in_feature_table": offline_columns,
        "source_scan_rows": len(scan),
        "source_schema_rows": len(schema),
        "cost_rows": len(cost),
        "groups": groups,
        "blocking_leakage_count": blocking,
        "det_blocker": "no_clean_current_detector_output",
        "tmp_blocker": "no_pure_precalib_temporal_source",
        "mat_final": True,
        "trigger_training_started": False,
        "threshold_selected": False,
    }
    REPORT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    AUDIT.write_text(
        "# CN-1E-Mat2 Final Evidence Audit\n\n"
        f"- sample rows: {len(table)}\n"
        f"- registered feature rows: {len(registry)}\n"
        f"- executable feature rows: {len(executable_features)}\n"
        f"- table columns: {len(columns)}\n"
        f"- offline-only columns in feature table: {', '.join(offline_columns) if offline_columns else 'none'}\n"
        f"- source scan rows: {len(scan)}\n"
        f"- source schema rows: {len(schema)}\n"
        f"- blocking leakage: {blocking}\n"
        "- detector blocker: no_clean_current_detector_output\n"
        "- temporal blocker: no_pure_precalib_temporal_source\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
