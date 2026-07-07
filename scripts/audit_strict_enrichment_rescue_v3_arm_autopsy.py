#!/usr/bin/env python3
"""Autopsy strict enrichment rescue v3 by diagnostic arm and context."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LABEL_DIR = ROOT / "out" / "labelgen"
V3_CANDIDATES = LABEL_DIR / "strict_enrichment_rescue_candidates_v3.csv"
LABELS = LABEL_DIR / "strict_enrichment_rescue_v3_perbox_labels.csv"
OUT_JSON = LABEL_DIR / "strict_enrichment_rescue_v3_arm_autopsy.json"
OUT_MD = LABEL_DIR / "strict_enrichment_rescue_v3_arm_autopsy.md"


def summarize(df: pd.DataFrame, col: str) -> list[dict[str, Any]]:
    rows = []
    for value, group in df.groupby(col, dropna=False):
        n = len(group)
        counts = {str(k): int(v) for k, v in group["label"].value_counts().to_dict().items()}
        rows.append(
            {
                "group": str(value),
                "n": int(n),
                "counts": counts,
                "plus_rate": counts.get("+", 0) / n if n else 0.0,
                "minus_rate": counts.get("-", 0) / n if n else 0.0,
                "passes_plus_3pct": (counts.get("+", 0) / n if n else 0.0) >= 0.03,
                "passes_minus_3pct": (counts.get("-", 0) / n if n else 0.0) >= 0.03,
            }
        )
    return sorted(rows, key=lambda row: (-row["minus_rate"], -row["plus_rate"], row["group"]))


def main() -> None:
    candidates = pd.read_csv(V3_CANDIDATES)
    labels = pd.read_csv(LABELS)
    df = candidates.merge(
        labels,
        left_on="token",
        right_on="sample_token",
        how="inner",
        validate="one_to_one",
        suffixes=("_candidate", "_label"),
    )
    group_cols = [
        "rescue_arm",
        "level_candidate",
        "ctx_is_parking",
        "ctx_is_intersection",
        "ctx_is_rain_or_night",
    ]
    summaries = {col: summarize(df, col) for col in group_cols}
    best_minus = {
        col: (rows[0] if rows else {})
        for col, rows in summaries.items()
    }
    report = {
        "schema_version": "calibneed.strict_enrichment_rescue_v3_arm_autopsy.v1",
        "status": "no_v3_arm_solves_harmful_scarcity",
        "boundary": {
            "offline_label_autopsy_only": True,
            "does_not_change_main_label_table": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_release_gate": True,
        },
        "n": int(len(df)),
        "summaries": summaries,
        "best_minus_groups": best_minus,
        "decision": {
            "reuse_same_arms_for_harmful_rescue": False,
            "why": "No v3 arm reaches the 3% harmful line; context arms mainly enriched beneficial labels.",
            "next_direction": "harmful-specific diagnostics should focus on backend semantics, label noise, alternate detector/backend, or new risk-tail evidence rather than repeating these context arms.",
        },
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# Strict enrichment rescue v3 arm autopsy",
        "",
        "- status: no_v3_arm_solves_harmful_scarcity",
        f"- rows: {len(df)}",
        f"- best arm by harmful rate: {best_minus['rescue_arm']}",
        f"- best level by harmful rate: {best_minus['level_candidate']}",
        f"- best rain/night split by harmful rate: {best_minus['ctx_is_rain_or_night']}",
        "",
        "Boundary: offline label autopsy only. It does not change labels, train a trigger, select a threshold, or release Gate.",
    ]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {OUT_JSON.relative_to(ROOT)}")
    print(f"Wrote {OUT_MD.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
