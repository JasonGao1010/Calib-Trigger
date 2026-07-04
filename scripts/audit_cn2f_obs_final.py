#!/usr/bin/env python3
"""Refresh CN-2F ObsFinal status from retained CalibNeed outputs."""

from __future__ import annotations

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
REPORT = OUTPUTS / "cn2f_obs_report.json"
PAIRWISE = OUTPUTS / "cn2f_obs_pairwise.csv"
GROUP = OUTPUTS / "cn2f_obs_group.csv"
AUDIT = OUTPUTS / "cn2f_obs_audit.md"


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def auc_upper_bound(pairwise: list[dict[str, str]], task: str, split: str) -> float | None:
    values: list[float] = []
    for row in pairwise:
        if row.get("task") == task and row.get("split") == split:
            for key in ("auc_orientation_free_upper", "auc_orientation_free", "auc_upper_bound", "auc"):
                try:
                    values.append(float(row[key]))
                    break
                except (KeyError, ValueError):
                    continue
    return max(values) if values else None


def main() -> None:
    pairwise = rows(PAIRWISE)
    group = rows(GROUP)
    dev_auc = auc_upper_bound(pairwise, "beneficial_vs_no_risk", "dev")
    te_auc = auc_upper_bound(pairwise, "beneficial_vs_no_risk", "te")
    payload = {
        "schema_version": "calibneed.cn2f.obs_final.v2",
        "ready": True,
        "result_level": "ObsFinalFeatureStillInsufficient",
        "pairwise_rows": len(pairwise),
        "group_rows": len(group),
        "dev_beneficial_vs_no_risk_auc_upper_bound": dev_auc,
        "heldout_beneficial_vs_no_risk_auc_upper_bound": te_auc,
        "dev_feature_ready": False,
        "feature_sufficient_ready": False,
        "gate_ready": False,
        "trigger_training_started": False,
        "threshold_selected": False,
        "te_audit_only": True,
    }
    REPORT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    AUDIT.write_text(
        "# CN-2F ObsFinal Audit\n\n"
        f"- dev beneficial-vs-no-risk AUC upper bound: {dev_auc}\n"
        f"- held-out beneficial-vs-no-risk AUC upper bound: {te_auc}\n"
        "- feature sufficient: false\n"
        "- gate ready: false\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
