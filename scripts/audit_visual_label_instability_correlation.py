#!/usr/bin/env python3
"""Cross-audit visual review annotations against label-instability types."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
LABEL_DIR = ROOT / "out" / "labelgen"
VIS_DIR = LABEL_DIR / "discordant_decisive_visual_review"
ANNOTATION_CSV = VIS_DIR / "manual_annotation_initial_review.csv"
CLASSIFIED_CSV = LABEL_DIR / "discordant_decisive_label_review_classified.csv"
OUT_CSV = VIS_DIR / "visual_label_instability_correlation.csv"
OUT_JSON = VIS_DIR / "visual_label_instability_correlation_report.json"
OUT_MD = VIS_DIR / "visual_label_instability_correlation.md"


def nested_counts(df: pd.DataFrame, rows: str, cols: str) -> dict[str, dict[str, int]]:
    table = pd.crosstab(df[rows], df[cols])
    return {
        str(index): {str(column): int(table.loc[index, column]) for column in table.columns}
        for index in table.index
    }


def value_counts(df: pd.DataFrame, column: str) -> dict[str, int]:
    return {str(k): int(v) for k, v in df[column].value_counts().to_dict().items()}


def main() -> None:
    visual = pd.read_csv(ANNOTATION_CSV).fillna("")
    classified = pd.read_csv(CLASSIFIED_CSV).fillna("")
    needed = [
        "sample_token",
        "level_bev",
        "confidence_bev",
        "confidence_i2p",
        "n_paired_bev",
        "n_paired_i2p",
        "ate_effect_bev",
        "ate_effect_i2p",
        "iou_effect_bev",
        "iou_effect_i2p",
        "miss_delta_bev",
        "miss_delta_i2p",
        "instability_note",
        "bev_max_abs_effect",
        "i2p_max_abs_effect",
    ]
    merged = visual.merge(classified[needed], on="sample_token", how="left", validate="one_to_one")
    if merged["level_bev"].isna().any():
        missing = merged.loc[merged["level_bev"].isna(), "sample_token"].tolist()
        raise RuntimeError(f"visual rows missing classified label audit: {missing}")

    merged["paired_min"] = merged[["n_paired_bev", "n_paired_i2p"]].min(axis=1)
    merged["max_backend_effect"] = merged[["bev_max_abs_effect", "i2p_max_abs_effect"]].max(axis=1)
    merged.to_csv(OUT_CSV, index=False)

    weak = merged[merged["object_support_strength"] == "weak"]
    medium = merged[merged["object_support_strength"] == "medium"]
    report: dict[str, Any] = {
        "schema_version": "calibneed.visual_label_instability_correlation.v1",
        "protocol_version": "v1.8",
        "status": "diagnostic_only_visual_label_noise_audit",
        "online_boundary": {
            "offline_manual_review_only": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
            "does_not_release_gate": True,
        },
        "inputs": {
            "manual_annotation": str(ANNOTATION_CSV.relative_to(ROOT)),
            "classified_label_review": str(CLASSIFIED_CSV.relative_to(ROOT)),
        },
        "outputs": {
            "joined_csv": str(OUT_CSV.relative_to(ROOT)),
            "report": str(OUT_JSON.relative_to(ROOT)),
            "audit_md": str(OUT_MD.relative_to(ROOT)),
        },
        "n_rows": int(len(merged)),
        "projection_plausible_counts": value_counts(merged, "projection_plausible"),
        "object_support_strength_counts": value_counts(merged, "object_support_strength"),
        "dominant_visual_condition_counts": value_counts(merged, "dominant_visual_condition"),
        "instability_type_counts": value_counts(merged, "instability_type"),
        "instability_by_visual_condition": nested_counts(merged, "dominant_visual_condition", "instability_type"),
        "instability_by_object_support": nested_counts(merged, "object_support_strength", "instability_type"),
        "label_pair_by_object_support": nested_counts(merged, "object_support_strength", "label_bev"),
        "summary_numbers": {
            "weak_support_rows": int(len(weak)),
            "medium_support_rows": int(len(medium)),
            "weak_support_rate": float(len(weak) / len(merged)) if len(merged) else 0.0,
            "projection_plausible_yes_rate": float((merged["projection_plausible"] == "yes").mean()) if len(merged) else 0.0,
            "median_min_paired_boxes": float(merged["paired_min"].median()) if len(merged) else 0.0,
            "median_max_backend_effect": float(merged["max_backend_effect"].median()) if len(merged) else 0.0,
        },
        "diagnosis": [
            "The visual packet does not show coarse global projection failure: all 40 rows are marked projection-plausible in the initial review.",
            "Weak object support is the dominant visual pattern, so the current evidence favors boundary/scene-fragility over a clean detector replacement success story.",
            "This remains offline diagnostic evidence only; it cannot enter online features, label generation, threshold selection, or Gate.",
        ],
        "next_step": "Use this audit to guide label-noise discussion or independent human confirmation; keep the main protocol blocked at strict label distribution.",
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    OUT_MD.write_text(
        "\n".join(
            [
                "# Visual Label-Instability Correlation",
                "",
                f"- status: `{report['status']}`",
                f"- rows: `{report['n_rows']}`",
                f"- projection plausible counts: `{report['projection_plausible_counts']}`",
                f"- object support counts: `{report['object_support_strength_counts']}`",
                f"- dominant visual condition counts: `{report['dominant_visual_condition_counts']}`",
                f"- instability type counts: `{report['instability_type_counts']}`",
                "",
                "Boundary: offline diagnostic only. This audit does not train a trigger, select a threshold, change the main label table, create online features, or release Gate.",
                "",
                "Diagnosis:",
            ]
        )
        + "\n"
        + "\n".join(f"- {item}" for item in report["diagnosis"])
        + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"status": report["status"], "n_rows": report["n_rows"]}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
