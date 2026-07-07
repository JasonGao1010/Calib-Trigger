#!/usr/bin/env python3
"""Build a structured manual annotation sheet for discordant visual panels."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
VIS = ROOT / "out" / "labelgen" / "discordant_decisive_visual_review"
INDEX = VIS / "index.csv"
OUT_CSV = VIS / "manual_annotation_template.csv"
OUT_JSON = VIS / "manual_annotation_template_report.json"

ANNOTATION_COLUMNS = {
    "projection_plausible": "yes/no/uncertain",
    "dominant_visual_condition": "empty_road/small_or_far_objects/occlusion_or_shadow/parked_or_construction/curve_or_intersection/mixed/uncertain",
    "object_support_strength": "strong/medium/weak/uncertain",
    "manual_label_instability_explanation": "free_text",
    "reviewer_confidence": "high/medium/low",
    "review_notes": "free_text",
}


def main() -> None:
    idx = pd.read_csv(INDEX)
    idx = idx.sort_values(["instability_type", "panel"]).reset_index(drop=True)
    out = idx[
        [
            "sample_token",
            "panel",
            "instability_type",
            "label_bev",
            "label_i2p",
            "reason_bev",
            "reason_i2p",
            "visible_projected_lidar_points",
        ]
    ].copy()
    for column in ANNOTATION_COLUMNS:
        out[column] = ""
    out.to_csv(OUT_CSV, index=False)

    report = {
        "schema_version": "calibneed.discordant_visual_annotation_template.v1",
        "protocol_version": "v1.8",
        "status": "diagnostic_only_manual_annotation_template",
        "online_boundary": {
            "offline_manual_review_only": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
            "does_not_release_gate": True,
        },
        "input_index": str(INDEX.relative_to(ROOT)),
        "output_csv": str(OUT_CSV.relative_to(ROOT)),
        "n_rows": int(len(out)),
        "annotation_schema": ANNOTATION_COLUMNS,
        "next_step": "Fill this sheet by human visual review before making any stronger visual-cause claim.",
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "n_rows": report["n_rows"]}, indent=2))


if __name__ == "__main__":
    main()
