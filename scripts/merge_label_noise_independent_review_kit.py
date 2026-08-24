#!/usr/bin/env python3
"""Validate and merge the two-pass independent review kit when complete."""

from __future__ import annotations

import json
import argparse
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
REVIEW_COLUMNS = {
    "independent_projection_plausible",
    "independent_object_support_strength",
    "independent_mechanism_label",
    "independent_reviewer_confidence",
    "independent_notes",
}
VISUAL_IMMUTABLE_COLUMNS = [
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
]
MECHANISM_IMMUTABLE_COLUMNS = [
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
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packet", type=Path, default=PACKET, help="Original confirmation packet CSV.")
    parser.add_argument("--visual-pass", type=Path, default=VISUAL_PASS, help="Visual first-pass review CSV.")
    parser.add_argument("--mechanism-pass", type=Path, default=MECHANISM_PASS, help="Mechanism second-pass review CSV.")
    parser.add_argument("--out-packet", type=Path, default=OUT_PACKET, help="Reviewed packet output CSV.")
    parser.add_argument("--out-json", type=Path, default=OUT_JSON, help="Merge audit JSON output.")
    parser.add_argument("--out-md", type=Path, default=OUT_MD, help="Merge audit Markdown output.")
    return parser.parse_args()


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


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


def case_ids(n: int) -> list[str]:
    return [f"lnm-{idx:04d}" for idx in range(1, n + 1)]


def expected_review_templates(packet: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    packet = packet.sort_values(["backend_relation", "sample_token"]).reset_index(drop=True)
    if "case_id" not in packet.columns:
        packet = packet.copy()
        packet.insert(0, "case_id", case_ids(len(packet)))

    visual = packet[packet["panel"].notna()].copy().reset_index(drop=True)
    mechanism = packet.copy()
    for df in (visual, mechanism):
        for col in REVIEW_COLUMNS:
            if col not in df.columns:
                df[col] = ""

    for col in VISUAL_IMMUTABLE_COLUMNS:
        if col not in visual.columns:
            visual[col] = ""
    for col in MECHANISM_IMMUTABLE_COLUMNS:
        if col not in mechanism.columns:
            mechanism[col] = ""
    return visual, mechanism


def immutable_drift(expected: pd.DataFrame, actual: pd.DataFrame, columns: list[str]) -> dict[str, Any]:
    missing_columns = [col for col in columns if col not in actual.columns]
    if "sample_token" not in actual.columns:
        return {
            "missing_columns": missing_columns or ["sample_token"],
            "drift_rows": int(len(expected)),
            "drift_columns": [],
            "examples": [],
        }

    expected_by_token = expected.set_index("sample_token", drop=False)
    actual_by_token = actual.set_index("sample_token", drop=False)
    common_tokens = [token for token in expected_by_token.index if token in actual_by_token.index]

    drift_rows = 0
    drift_columns: set[str] = set()
    examples: list[dict[str, Any]] = []
    for token in common_tokens:
        row_has_drift = False
        for col in columns:
            if col not in actual_by_token.columns or col not in expected_by_token.columns:
                continue
            expected_value = "" if pd.isna(expected_by_token.at[token, col]) else str(expected_by_token.at[token, col]).strip()
            actual_value = "" if pd.isna(actual_by_token.at[token, col]) else str(actual_by_token.at[token, col]).strip()
            if expected_value != actual_value:
                row_has_drift = True
                drift_columns.add(col)
                if len(examples) < 5:
                    examples.append(
                        {
                            "sample_token": str(token),
                            "column": col,
                            "expected": expected_value,
                            "actual": actual_value,
                        }
                    )
        if row_has_drift:
            drift_rows += 1

    return {
        "missing_columns": missing_columns,
        "drift_rows": drift_rows,
        "drift_columns": sorted(drift_columns),
        "examples": examples,
    }


def main() -> None:
    args = parse_args()
    packet_path = args.packet
    visual_path = args.visual_pass
    mechanism_path = args.mechanism_pass
    out_packet = args.out_packet
    out_json = args.out_json
    out_md = args.out_md
    out_packet.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_md.parent.mkdir(parents=True, exist_ok=True)

    packet = pd.read_csv(packet_path)
    visual = pd.read_csv(visual_path)
    mechanism = pd.read_csv(mechanism_path)

    packet_tokens = set(packet["sample_token"].astype(str))
    visual_tokens = set(visual["sample_token"].astype(str))
    mechanism_tokens = set(mechanism["sample_token"].astype(str))
    expected_visual, expected_mechanism = expected_review_templates(packet)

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
    visual_drift = immutable_drift(expected_visual, visual, VISUAL_IMMUTABLE_COLUMNS)
    mechanism_drift = immutable_drift(expected_mechanism, mechanism, MECHANISM_IMMUTABLE_COLUMNS)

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
        "visual_immutable_drift": visual_drift,
        "mechanism_immutable_drift": mechanism_drift,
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
        and not visual_drift["missing_columns"]
        and not mechanism_drift["missing_columns"]
        and visual_drift["drift_rows"] == 0
        and mechanism_drift["drift_rows"] == 0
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
        merged.to_csv(out_packet, index=False)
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
            "packet": rel(packet_path),
            "visual_first_pass": rel(visual_path),
            "mechanism_second_pass": rel(mechanism_path),
        },
        "outputs": {
            "reviewed_packet": rel(out_packet) if merge_ready else None,
            "audit": rel(out_json),
        },
        "merge_ready": merge_ready,
        "integrity": integrity,
        "decision": {
            "can_rerun_confirmation_on_reviewed_packet": merge_ready,
            "can_start_gate": False,
            "can_claim_label_distribution_fixed": False,
            "confirmation_command_after_merge": (
                "python scripts/audit_label_noise_mechanism_confirmation.py "
                f"--packet {rel(out_packet)} "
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
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# Independent review kit merge readiness audit",
        "",
        f"- status: {status}",
        f"- merge ready: {merge_ready}",
        f"- visual complete rows: {integrity['visual_complete_rows']} / {integrity['visual_rows']}",
        f"- mechanism complete rows: {integrity['mechanism_complete_rows']} / {integrity['mechanism_rows']}",
        f"- invalid value groups: {invalid_count}",
        f"- visual immutable drift rows: {visual_drift['drift_rows']}",
        f"- mechanism immutable drift rows: {mechanism_drift['drift_rows']}",
        "",
        "Boundary: this merge gate is offline-only. It cannot change the main label table, train Gate, select thresholds, create online features, or release the Evid-A blocker.",
        "",
    ]
    out_md.write_text("\n".join(lines), encoding="utf-8")

    print(json.dumps({"status": status, "merge_ready": merge_ready, "reviewed_packet": report["outputs"]["reviewed_packet"]}, indent=2))


if __name__ == "__main__":
    main()
