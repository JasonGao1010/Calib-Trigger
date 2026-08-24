#!/usr/bin/env python3
"""Audit blinding and coverage for the label-noise independent review kit."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LABEL_DIR = ROOT / "out" / "labelgen"
KIT_DIR = LABEL_DIR / "independent_review_kit"

PACKET = LABEL_DIR / "label_noise_mechanism_confirmation_packet.csv"
VISUAL_PASS = KIT_DIR / "visual_first_pass_blinded.csv"
MECHANISM_PASS = KIT_DIR / "mechanism_second_pass_adjudication.csv"
OUT_JSON = KIT_DIR / "review_kit_blinding_audit.json"
OUT_MD = KIT_DIR / "review_kit_blinding_audit.md"

VISUAL_REQUIRED = {
    "case_id",
    "sample_token",
    "panel",
    "level",
    "det_n_boxes",
    "det_score_mean",
    "geo_in_image_ratio",
    "geo_oob_ratio",
    "cross_lidar_det_density",
    "ctx_is_intersection",
    "ctx_is_parking",
    "independent_projection_plausible",
    "independent_object_support_strength",
    "independent_reviewer_confidence",
    "independent_notes",
}
VISUAL_FORBIDDEN = {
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
    "manual_label_instability_explanation",
    "reviewer_confidence",
    "review_notes",
}
MECHANISM_REQUIRED = {
    "case_id",
    "sample_token",
    "scene_id",
    "split",
    "level",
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
    "panel",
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
}
MECHANISM_FORBIDDEN = {
    "selection_reason",
    "mechanism_hint",
    "projection_plausible",
    "dominant_visual_condition",
    "object_support_strength",
    "manual_label_instability_explanation",
    "reviewer_confidence",
    "review_notes",
}
VALID_PROJECTION = {"yes", "no", "uncertain"}
VALID_SUPPORT = {"none", "weak", "medium", "strong", "uncertain"}
VALID_MECHANISM = {
    "weak_object_support_boundary",
    "strict_statistical_boundary",
    "backend_effect_suppression",
    "possible_true_backend_conflict",
    "stable_harmful_anchor",
    "backend_specific_harmful_call",
    "context_control_or_beneficial_anchor",
    "other_uncertain",
}
VALID_CONFIDENCE = {"low", "medium", "high"}


def clean(series: pd.Series) -> pd.Series:
    return series.fillna("").astype(str).str.strip()


def duplicate_count(df: pd.DataFrame, col: str) -> int:
    if col not in df.columns:
        return len(df)
    return int(df[col].duplicated().sum())


def invalid_values(df: pd.DataFrame, col: str, valid: set[str]) -> dict[str, int]:
    if col not in df.columns:
        return {"__missing_column__": 1}
    values = clean(df[col])
    values = values[values != ""]
    bad = values[~values.isin(valid)]
    return {str(k): int(v) for k, v in bad.value_counts().to_dict().items()}


def nonblank_count(df: pd.DataFrame, col: str) -> int:
    if col not in df.columns:
        return 0
    return int((clean(df[col]) != "").sum())


def main() -> None:
    KIT_DIR.mkdir(parents=True, exist_ok=True)
    packet = pd.read_csv(PACKET)
    visual = pd.read_csv(VISUAL_PASS)
    mechanism = pd.read_csv(MECHANISM_PASS)

    packet_tokens = set(packet["sample_token"].astype(str))
    visual_tokens = set(visual["sample_token"].astype(str))
    mechanism_tokens = set(mechanism["sample_token"].astype(str))
    visual_expected_tokens = set(packet.loc[packet["panel"].notna(), "sample_token"].astype(str))

    visual_cols = set(visual.columns)
    mechanism_cols = set(mechanism.columns)
    visual_invalid = {
        "independent_projection_plausible": invalid_values(visual, "independent_projection_plausible", VALID_PROJECTION),
        "independent_object_support_strength": invalid_values(visual, "independent_object_support_strength", VALID_SUPPORT),
        "independent_reviewer_confidence": invalid_values(visual, "independent_reviewer_confidence", VALID_CONFIDENCE),
    }
    mechanism_invalid = {
        "independent_projection_plausible": invalid_values(mechanism, "independent_projection_plausible", VALID_PROJECTION),
        "independent_object_support_strength": invalid_values(mechanism, "independent_object_support_strength", VALID_SUPPORT),
        "independent_mechanism_label": invalid_values(mechanism, "independent_mechanism_label", VALID_MECHANISM),
        "independent_reviewer_confidence": invalid_values(mechanism, "independent_reviewer_confidence", VALID_CONFIDENCE),
    }
    checks: dict[str, Any] = {
        "packet_rows": int(len(packet)),
        "visual_rows": int(len(visual)),
        "mechanism_rows": int(len(mechanism)),
        "packet_duplicate_tokens": duplicate_count(packet, "sample_token"),
        "visual_duplicate_tokens": duplicate_count(visual, "sample_token"),
        "mechanism_duplicate_tokens": duplicate_count(mechanism, "sample_token"),
        "visual_missing_required_columns": sorted(VISUAL_REQUIRED - visual_cols),
        "visual_forbidden_columns_present": sorted(VISUAL_FORBIDDEN & visual_cols),
        "mechanism_missing_required_columns": sorted(MECHANISM_REQUIRED - mechanism_cols),
        "mechanism_forbidden_columns_present": sorted(MECHANISM_FORBIDDEN & mechanism_cols),
        "visual_missing_expected_panel_tokens": int(len(visual_expected_tokens - visual_tokens)),
        "visual_extra_tokens": int(len(visual_tokens - visual_expected_tokens)),
        "mechanism_missing_packet_tokens": int(len(packet_tokens - mechanism_tokens)),
        "mechanism_extra_tokens": int(len(mechanism_tokens - packet_tokens)),
        "visual_review_field_nonblank_counts": {
            "independent_projection_plausible": nonblank_count(visual, "independent_projection_plausible"),
            "independent_object_support_strength": nonblank_count(visual, "independent_object_support_strength"),
            "independent_reviewer_confidence": nonblank_count(visual, "independent_reviewer_confidence"),
        },
        "mechanism_review_field_nonblank_counts": {
            "independent_projection_plausible": nonblank_count(mechanism, "independent_projection_plausible"),
            "independent_object_support_strength": nonblank_count(mechanism, "independent_object_support_strength"),
            "independent_mechanism_label": nonblank_count(mechanism, "independent_mechanism_label"),
            "independent_reviewer_confidence": nonblank_count(mechanism, "independent_reviewer_confidence"),
        },
        "visual_invalid_values": visual_invalid,
        "mechanism_invalid_values": mechanism_invalid,
    }
    violation_count = sum(
        [
            checks["packet_duplicate_tokens"],
            checks["visual_duplicate_tokens"],
            checks["mechanism_duplicate_tokens"],
            len(checks["visual_missing_required_columns"]),
            len(checks["visual_forbidden_columns_present"]),
            len(checks["mechanism_missing_required_columns"]),
            len(checks["mechanism_forbidden_columns_present"]),
            checks["visual_missing_expected_panel_tokens"],
            checks["visual_extra_tokens"],
            checks["mechanism_missing_packet_tokens"],
            checks["mechanism_extra_tokens"],
            sum(len(v) for v in visual_invalid.values()),
            sum(len(v) for v in mechanism_invalid.values()),
        ]
    )
    status = "passed_blinding_and_coverage" if violation_count == 0 else "failed_blinding_or_coverage"

    report = {
        "schema_version": "calibneed.label_noise_review_kit_blinding_audit.v1",
        "protocol_version": "v1.8",
        "status": status,
        "online_boundary": {
            "offline_review_infrastructure_only": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
            "does_not_release_gate": True,
        },
        "inputs": {
            "packet": str(PACKET.relative_to(ROOT)),
            "visual_first_pass": str(VISUAL_PASS.relative_to(ROOT)),
            "mechanism_second_pass": str(MECHANISM_PASS.relative_to(ROOT)),
        },
        "blinding_design": {
            "visual_first_pass_should_hide_backend_labels": True,
            "mechanism_second_pass_may_include_backend_effect_columns": True,
            "mechanism_second_pass_should_exclude_prior_mechanism_hint": True,
            "mechanism_second_pass_should_exclude_prior_manual_explanation": True,
        },
        "checks": checks,
        "decision": {
            "review_kit_blinding_ready": status == "passed_blinding_and_coverage",
            "can_start_gate": False,
            "can_claim_mechanism_confirmed": False,
            "next_step": (
                "Fill the two-pass independent review fields, then run the merge readiness gate."
                if status == "passed_blinding_and_coverage"
                else "Fix review kit column leakage, coverage, duplicate, or enum issues before independent review."
            ),
        },
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    OUT_MD.write_text(
        "\n".join(
            [
                "# Label-noise review kit blinding audit",
                "",
                f"- status: {status}",
                f"- visual rows: {checks['visual_rows']}",
                f"- mechanism rows: {checks['mechanism_rows']}",
                f"- visual forbidden columns present: {checks['visual_forbidden_columns_present']}",
                f"- mechanism forbidden columns present: {checks['mechanism_forbidden_columns_present']}",
                f"- visual missing panel tokens: {checks['visual_missing_expected_panel_tokens']}",
                f"- mechanism missing packet tokens: {checks['mechanism_missing_packet_tokens']}",
                "",
                "Boundary: this audit checks offline review-kit blinding and coverage only. It does not complete independent review, change labels, train Gate, select thresholds, or release the Evid-A blocker.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(json.dumps({"status": status, "violations": violation_count}, indent=2))


if __name__ == "__main__":
    main()
