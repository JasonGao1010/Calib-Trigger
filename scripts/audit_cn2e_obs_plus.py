#!/usr/bin/env python3
"""Refresh CN-2E Obs+ status from retained CalibNeed outputs."""

from __future__ import annotations

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
REPORT = OUTPUTS / "cn2e_obs_plus_report.json"
PAIRWISE = OUTPUTS / "cn2e_obs_plus_pairwise_separability.csv"
PROFILE = OUTPUTS / "cn2e_obs_plus_feature_profile.csv"
GROUP = OUTPUTS / "cn2e_obs_plus_group_gap.csv"
AUDIT = OUTPUTS / "cn2e_obs_plus_audit.md"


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
    profile = rows(PROFILE)
    group = rows(GROUP)
    auc = auc_upper_bound(pairwise, "beneficial_vs_no_risk", "te")
    payload = {
        "schema_version": "calibneed.cn2e.obs_plus.v2",
        "ready": True,
        "result_level": "ObsPlusPartialFeatureSignalStillBlocked",
        "pairwise_rows": len(pairwise),
        "feature_profile_rows": len(profile),
        "group_gap_rows": len(group),
        "heldout_beneficial_vs_no_risk_auc_upper_bound": auc,
        "feature_sufficient_ready": False,
        "gate_ready": False,
        "no_training_done": True,
        "no_threshold_selected": True,
    }
    REPORT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    AUDIT.write_text(
        "# CN-2E Obs+ Audit\n\n"
        f"- held-out beneficial-vs-no-risk AUC upper bound: {auc}\n"
        "- partial observability: true\n"
        "- gate ready: false\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
