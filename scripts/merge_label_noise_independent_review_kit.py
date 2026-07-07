#!/usr/bin/env python3
"""Validate and merge the two-pass independent review kit when complete."""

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
OUT_PACKET = LABEL_DIR / "label_noise_mechanism_confirmation_packet_reviewed.csv"
OUT_JSON = KIT_DIR / "merge_readiness_audit.json"
OUT_MD = KIT_DIR / "merge_readiness_audit.md"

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


def nonblank(df: pd.DataFrame, col: str) -> pd.Series:
    if col not in df.columns:
        return pd.Series(False, index=df.index)
    return clean(df[col]) != ""


def invalid_values(df: pd.DataFrame, col: str, valid: set[str]) -> dict[str, int]:
    if col not in df.columns:
        return {"__missing_column__": 1}
    values = clean(df[col])
    values = values[values != ""]
    bad = values[~values.isin(valid)]
    return {str(k): int(v) for k, v in bad.value_counts().to_dict().items()}


def complete_rows(df: pd.DataFrame, cols: list[str]) -> pd.Series:
    mask = pd.Series(True, index=df.index)
    for col in cols:
        mask = mask & nonblank(df, col)
    return mask


def duplicate_count(df: pd.DataFrame, col: str) -> int:
    if col not in df.columns:
        return len(df)
    return int(df[col].duplicated().sum())


def main() -> None:
    KIT_DIR.mkdir(parents=True, exist_ok=True)
    packet = pd.read_csv(PACKET)
    visual = pd.read_csv(VISUAL_PASS)
    mechanism = pd.read_csv(MECHANISM_PASS)

    packet_tokens = set(packet["sample_token"].astype(str))
    visual_tokens = set(visual["sample_token"].astype(str))
    mechanism_tokens = set(mechanism["sample_token"].astype(str))

    visual_required = [
        "independent_projection_plausible",
        "independent_object_support_strength",
        "independent_reviewer_confidence",
    ]
    mechanism_required = [
        "independent_projection_plausible",
        "independent_object_support_strength",
        "independent_mechanism_label",
        "independent_reviewer_confidence",
    ]
    visual_complete_mask = complete_rows(visual, visual_required)
    mechanism_complete_mask = complete_rows(mechanism, mechanism_required)
    invalid = {
        "visual.independent_projection_plausible": invalid_values(visual, "independent_projection_plausible", VALID_PROJECTION),
        "visual.independent_object_support_strength": invalid_values(visual, "independent_object_support_strength", VALID_SUPPORT),
        "visual.independent_reviewer_confidence": invalid_values(visual, "independent_reviewer_confidence", VALID_CONFIDENCE),
        "mechanism.independent_projection_plausible": invalid_values(mechanism, "independent_projection_plausible", VALID_PROJECTION),
        "mechanism.independent_object_support_strength": invalid_values(mechanism, "independent_object_support_strength", VALID_SUPPORT),
        "mechanism.independent_mechanism_label": invalid_values(mechanism, "independent_mechanism_label", VALID_MECHANISM),
        "mechanism.independent_reviewer_confidence": invalid_values(mechanism, "independent_reviewer_confidence", VALID_CONFIDENCE),
    }
    invalid_count = sum(len(v) for v in invalid.values())
    visual_panel_tokens = set(packet.loc[packet["panel"].notna(), "sample_token"].astype(str))

    integrity = {
        "packet_rows": int(len(packet)),
        "visual_rows": int(len(visual)),
        "mechanism_rows": int(len(mechanism)),
        "packet_duplicate_tokens": duplicate_count(packet, "sample_token"),
        "visual_duplicate_tokens": duplicate_count(visual, "sample_token"),
        "mechanism_duplicate_tokens": duplicate_count(mechanism, "sample_token"),
        "visual_missing_panel_tokens": int(len(visual_panel_tokens - visual_tokens)),
        "visual_extra_tokens": int(len(visual_tokens - visual_panel_tokens)),
        "mechanism_missing_packet_tokens": int(len(packet_tokens - mechanism_tokens)),
        "mechanism_extra_tokens": int(len(mechanism_tokens - packet_tokens)),
        "visual_complete_rows": int(visual_complete_mask.sum()),
        "mechanism_complete_rows": int(mechanism_complete_mask.sum()),
        "invalid_value_groups": invalid,
    }

    merge_ready = bool(
        integrity["packet_duplicate_tokens"] == 0
        and integrity["visual_duplicate_tokens"] == 0
        and integrity["mechanism_duplicate_tokens"] == 0
        and integrity["visual_missing_panel_tokens"] == 0
        and integrity["visual_extra_tokens"] == 0
        and integrity["mechanism_missing_packet_tokens"] == 0
        and integrity["mechanism_extra_tokens"] == 0
        and integrity["visual_complete_rows"] == len(visual)
        and integrity["mechanism_complete_rows"] == len(mechanism)
        and invalid_count == 0
    )

    if merge_ready:
        merged = packet.drop(
            columns=[
                "independent_projection_plausible",
                "independent_object_support_strength",
                "independent_mechanism_label",
                "independent_reviewer_confidence",
                "independent_notes",
            ],
            errors="ignore",
        ).merge(
            mechanism[
                [
                    "sample_token",
                    "independent_projection_plausible",
                    "independent_object_support_strength",
                    "independent_mechanism_label",
                    "independent_reviewer_confidence",
                    "independent_notes",
                ]
            ],
            on="sample_token",
            how="left",
            validate="one_to_one",
        )
        merged.to_csv(OUT_PACKET, index=False)
        status = "merge_ready_reviewed_packet_written"
    else:
        status = "merge_blocked_incomplete_or_invalid_review"

    report: dict[str, Any] = {
        "schema_version": "calibneed.label_noise_independent_review_merge.v1",
        "protocol_version": "v1.8",
        "status": status,
        "online_boundary": {
            "offline_review_merge_only": True,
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
        "outputs": {
            "reviewed_packet": str(OUT_PACKET.relative_to(ROOT)) if merge_ready else None,
            "audit": str(OUT_JSON.relative_to(ROOT)),
        },
        "merge_ready": merge_ready,
        "integrity": integrity,
        "decision": {
            "can_rerun_confirmation_on_reviewed_packet": merge_ready,
            "can_start_gate": False,
            "can_claim_label_distribution_fixed": False,
            "confirmation_command_after_merge": (
                "python scripts/audit_label_noise_mechanism_confirmation.py "
                "--packet out/labelgen/label_noise_mechanism_confirmation_packet_reviewed.csv "
                "--out-json out/labelgen/label_noise_mechanism_confirmation_reviewed_audit.json "
                "--out-md out/labelgen/label_noise_mechanism_confirmation_reviewed_audit.md"
            ),
            "next_step": (
                "Run the reviewed-packet confirmation audit command and keep it diagnostic-only."
                if merge_ready
                else "Complete all visual and mechanism review fields with valid enum values before merging."
            ),
        },
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# Independent review kit merge readiness audit",
        "",
        f"- status: {status}",
        f"- merge ready: {merge_ready}",
        f"- visual complete rows: {integrity['visual_complete_rows']} / {integrity['visual_rows']}",
        f"- mechanism complete rows: {integrity['mechanism_complete_rows']} / {integrity['mechanism_rows']}",
        f"- invalid value groups: {invalid_count}",
        "",
        "Boundary: this merge gate is offline-only. It cannot change the main label table, train Gate, select thresholds, create online features, or release the Evid-A blocker.",
        "",
    ]
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")

    print(json.dumps({"status": status, "merge_ready": merge_ready, "reviewed_packet": report["outputs"]["reviewed_packet"]}, indent=2))


if __name__ == "__main__":
    main()
