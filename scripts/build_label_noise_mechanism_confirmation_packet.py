#!/usr/bin/env python3
"""Build an offline confirmation packet for label-noise mechanism review."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LABEL_DIR = ROOT / "out" / "labelgen"
VIS_DIR = LABEL_DIR / "discordant_decisive_visual_review"

SEMANTICS_ROWS = LABEL_DIR / "harmful_scarcity_backend_semantics_rows.csv"
CLASSIFIED = LABEL_DIR / "discordant_decisive_label_review_classified.csv"
VISUAL = VIS_DIR / "visual_label_instability_correlation.csv"
NEXT_AXIS = LABEL_DIR / "next_axis_after_v5_audit.json"

OUT_CSV = LABEL_DIR / "label_noise_mechanism_confirmation_packet.csv"
OUT_JSON = LABEL_DIR / "label_noise_mechanism_confirmation_packet_audit.json"
OUT_MD = LABEL_DIR / "label_noise_mechanism_confirmation_packet_audit.md"


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def count_map(series: pd.Series) -> dict[str, int]:
    return {str(k): int(v) for k, v in series.value_counts(dropna=False).to_dict().items()}


def reason_list(row: pd.Series) -> str:
    reasons = []
    if bool(row.get("harmful_union", False)):
        reasons.append("harmful_union")
    if bool(row.get("harmful_stable", False)):
        reasons.append("stable_harmful")
    if bool(row.get("beneficial_stable", False)):
        reasons.append("stable_beneficial")
    if row.get("backend_relation") == "opposite_decisive":
        reasons.append("opposite_decisive")
    if pd.notna(row.get("panel")):
        reasons.append("visual_reviewed")
    if str(row.get("instability_type", "")) in {
        "two_of_three_fragility",
        "statistical_threshold_fragility",
        "backend_effect_suppression",
        "low_power_boundary",
        "mixed_or_weak_boundary",
    }:
        reasons.append(str(row.get("instability_type")))
    return ";".join(dict.fromkeys(reasons))


def priority(row: pd.Series) -> int:
    score = 0
    if row.get("backend_relation") == "opposite_decisive":
        score += 100
    if bool(row.get("harmful_stable", False)):
        score += 80
    if bool(row.get("harmful_union", False)):
        score += 60
    if pd.notna(row.get("panel")):
        score += 30
    if row.get("instability_type") in {"backend_effect_suppression", "statistical_threshold_fragility"}:
        score += 20
    if bool(row.get("beneficial_stable", False)):
        score += 10
    return -score


def mechanism_hint(row: pd.Series) -> str:
    relation = str(row.get("backend_relation", ""))
    instability = str(row.get("instability_type", ""))
    support = str(row.get("object_support_strength", ""))
    if relation == "opposite_decisive":
        return "possible_true_backend_conflict"
    if bool(row.get("harmful_stable", False)):
        return "stable_harmful_anchor"
    if support == "weak":
        return "weak_object_support_boundary"
    if instability in {"two_of_three_fragility", "statistical_threshold_fragility", "low_power_boundary"}:
        return "strict_statistical_boundary"
    if instability == "backend_effect_suppression":
        return "backend_effect_suppression"
    if bool(row.get("harmful_union", False)):
        return "backend_specific_harmful_call"
    return "context_control_or_beneficial_anchor"


def main() -> None:
    semantics = pd.read_csv(SEMANTICS_ROWS)
    classified = pd.read_csv(CLASSIFIED)
    visual = pd.read_csv(VISUAL)
    next_axis = read_json(NEXT_AXIS)

    classified_small = classified[
        [
            "sample_token",
            "instability_type",
            "instability_note",
            "bev_max_abs_effect",
            "i2p_max_abs_effect",
        ]
    ].drop_duplicates("sample_token")
    visual_small = visual[
        [
            "sample_token",
            "panel",
            "visible_projected_lidar_points",
            "projection_plausible",
            "dominant_visual_condition",
            "object_support_strength",
            "manual_label_instability_explanation",
            "reviewer_confidence",
            "review_notes",
        ]
    ].drop_duplicates("sample_token")

    df = semantics.merge(classified_small, on="sample_token", how="left", suffixes=("", "_classified"))
    df = df.merge(visual_small, on="sample_token", how="left", suffixes=("", "_visual"))

    selected = (
        df["harmful_union"].astype(bool)
        | df["harmful_stable"].astype(bool)
        | df["beneficial_stable"].astype(bool)
        | (df["backend_relation"] == "opposite_decisive")
        | df["panel"].notna()
    )
    packet = df[selected].copy()
    packet["selection_reason"] = packet.apply(reason_list, axis=1)
    packet["mechanism_hint"] = packet.apply(mechanism_hint, axis=1)
    packet["_priority"] = packet.apply(priority, axis=1)
    packet = packet.sort_values(["_priority", "backend_relation", "sample_token"]).drop(columns=["_priority"])

    review_columns = [
        "sample_token",
        "scene_id",
        "split",
        "level",
        "selection_reason",
        "mechanism_hint",
        "backend_relation",
        "label_bev",
        "label_i2p",
        "reason_bev",
        "reason_i2p",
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
        "instability_type",
        "instability_note",
        "projection_plausible",
        "dominant_visual_condition",
        "object_support_strength",
        "panel",
        "manual_label_instability_explanation",
        "reviewer_confidence",
        "review_notes",
        "det_n_boxes",
        "det_score_mean",
        "geo_in_image_ratio",
        "geo_oob_ratio",
        "cross_lidar_det_density",
        "ctx_is_intersection",
        "ctx_is_parking",
        "independent_projection_plausible",
        "independent_object_support_strength",
        "independent_mechanism_label",
        "independent_reviewer_confidence",
        "independent_notes",
    ]
    for col in review_columns:
        if col not in packet.columns:
            packet[col] = ""

    packet[review_columns].to_csv(OUT_CSV, index=False)

    report = {
        "schema_version": "calibneed.label_noise_mechanism_confirmation_packet.v1",
        "protocol_version": "v1.8",
        "status": "packet_ready_offline_confirmation_only",
        "online_boundary": {
            "offline_review_packet_only": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
            "does_not_release_gate": True,
            "uses_offline_labels_for_audit_selection_only": True,
        },
        "inputs": {
            "next_axis_audit": str(NEXT_AXIS.relative_to(ROOT)),
            "harmful_semantics_rows": str(SEMANTICS_ROWS.relative_to(ROOT)),
            "classified_discordant_rows": str(CLASSIFIED.relative_to(ROOT)),
            "visual_correlation_rows": str(VISUAL.relative_to(ROOT)),
        },
        "output_packet": str(OUT_CSV.relative_to(ROOT)),
        "selection": {
            "n_rows": int(len(packet)),
            "selection_reason_counts": count_map(packet["selection_reason"]),
            "backend_relation_counts": count_map(packet["backend_relation"]),
            "mechanism_hint_counts": count_map(packet["mechanism_hint"]),
            "visual_rows_in_packet": int(packet["panel"].notna().sum()),
            "harmful_union_rows_in_packet": int(packet["harmful_union"].astype(bool).sum()),
            "stable_harmful_rows_in_packet": int(packet["harmful_stable"].astype(bool).sum()),
            "stable_beneficial_rows_in_packet": int(packet["beneficial_stable"].astype(bool).sum()),
            "opposite_decisive_rows_in_packet": int((packet["backend_relation"] == "opposite_decisive").sum()),
        },
        "decision": {
            "matches_next_axis": next_axis.get("decision", {}).get("recommended_next_axis")
            == "label_noise_mechanism_and_independent_confirmation",
            "next_step": "Use the packet for independent review or build a mechanism audit after independent fields are filled.",
            "can_start_gate": False,
            "can_claim_label_distribution_fixed": False,
        },
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# Label-noise mechanism confirmation packet audit",
        "",
        "- status: packet_ready_offline_confirmation_only",
        f"- rows: {len(packet)}",
        f"- harmful union rows: {report['selection']['harmful_union_rows_in_packet']}",
        f"- stable harmful rows: {report['selection']['stable_harmful_rows_in_packet']}",
        f"- visual reviewed rows: {report['selection']['visual_rows_in_packet']}",
        f"- packet: `{report['output_packet']}`",
        "",
        "Boundary: this packet is for offline independent confirmation only. It does not change labels, train a trigger, select thresholds, create online features, or release Gate.",
        "",
    ]
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")

    print(json.dumps({"status": report["status"], "rows": len(packet), "packet": report["output_packet"]}, indent=2))


if __name__ == "__main__":
    main()
