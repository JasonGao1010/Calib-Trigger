#!/usr/bin/env python3
"""Precheck returned independent-review files before running the merge gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
KIT_DIR = ROOT / "out" / "labelgen" / "independent_review_kit"
DEFAULT_RETURNED_DIR = KIT_DIR / "returned_external_review"

SOURCE_VISUAL = KIT_DIR / "visual_first_pass_blinded.csv"
SOURCE_MECHANISM = KIT_DIR / "mechanism_second_pass_adjudication.csv"
HANDOFF_AUDIT = KIT_DIR / "review_kit_handoff_audit.json"
ARCHIVE_MANIFEST = KIT_DIR / "external_reviewer_bundle_archive_manifest.json"
OUT_JSON = KIT_DIR / "returned_review_intake_precheck.json"
OUT_MD = KIT_DIR / "returned_review_intake_precheck.md"

REVIEW_COLUMNS = {
    "independent_projection_plausible",
    "independent_object_support_strength",
    "independent_mechanism_label",
    "independent_reviewer_confidence",
    "independent_notes",
}
VISUAL_REQUIRED = [
    "independent_projection_plausible",
    "independent_object_support_strength",
    "independent_reviewer_confidence",
]
MECHANISM_REQUIRED = [
    "independent_projection_plausible",
    "independent_object_support_strength",
    "independent_mechanism_label",
    "independent_reviewer_confidence",
]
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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--returned-dir", type=Path, default=DEFAULT_RETURNED_DIR)
    parser.add_argument("--source-visual", type=Path, default=SOURCE_VISUAL)
    parser.add_argument("--source-mechanism", type=Path, default=SOURCE_MECHANISM)
    parser.add_argument("--visual", type=Path, default=None)
    parser.add_argument("--mechanism", type=Path, default=None)
    parser.add_argument("--out-json", type=Path, default=OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=OUT_MD)
    return parser.parse_args()


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def clean_value(value: object) -> str:
    if pd.isna(value):
        return ""
    return str(value).strip()


def clean_series(df: pd.DataFrame, col: str) -> pd.Series:
    if col not in df.columns:
        return pd.Series([""] * len(df), index=df.index)
    return df[col].map(clean_value)


def count_complete(df: pd.DataFrame, cols: list[str]) -> int:
    if any(col not in df.columns for col in cols):
        return 0
    mask = pd.Series(True, index=df.index)
    for col in cols:
        mask = mask & clean_series(df, col).ne("")
    return int(mask.sum())


def invalid_values(df: pd.DataFrame, col: str, valid: set[str]) -> dict[str, int]:
    if col not in df.columns:
        return {"__missing_column__": 1}
    values = clean_series(df, col)
    values = values[values.ne("")]
    bad = values[~values.isin(valid)]
    return {str(k): int(v) for k, v in bad.value_counts().to_dict().items()}


def compare_order_and_tokens(source: pd.DataFrame, returned: pd.DataFrame) -> dict[str, Any]:
    if "sample_token" not in source.columns or "sample_token" not in returned.columns:
        return {
            "same_row_count": len(source) == len(returned),
            "same_token_order": False,
            "source_rows": int(len(source)),
            "returned_rows": int(len(returned)),
            "missing_tokens": [],
            "extra_tokens": [],
            "duplicate_returned_tokens": int(len(returned)),
        }
    source_tokens = [str(v) for v in source["sample_token"].tolist()]
    returned_tokens = [str(v) for v in returned["sample_token"].tolist()]
    return {
        "same_row_count": len(source_tokens) == len(returned_tokens),
        "same_token_order": source_tokens == returned_tokens,
        "source_rows": int(len(source_tokens)),
        "returned_rows": int(len(returned_tokens)),
        "missing_tokens": sorted(set(source_tokens) - set(returned_tokens)),
        "extra_tokens": sorted(set(returned_tokens) - set(source_tokens)),
        "duplicate_returned_tokens": int(pd.Series(returned_tokens).duplicated().sum()),
    }


def immutable_drift(source: pd.DataFrame, returned: pd.DataFrame) -> dict[str, Any]:
    immutable_cols = [
        col
        for col in source.columns
        if col not in REVIEW_COLUMNS
    ]
    missing_columns = [col for col in source.columns if col not in returned.columns]
    extra_columns = [col for col in returned.columns if col not in source.columns]
    examples: list[dict[str, Any]] = []
    drift_rows = 0
    drift_cols: set[str] = set()
    if len(source) != len(returned):
        return {
            "missing_columns": missing_columns,
            "extra_columns": extra_columns,
            "drift_rows": int(len(source)),
            "drift_columns": immutable_cols,
            "examples": [{"reason": "row_count_mismatch"}],
        }

    for idx in range(len(source)):
        row_has_drift = False
        for col in immutable_cols:
            if col not in returned.columns:
                continue
            expected = clean_value(source.iloc[idx][col])
            actual = clean_value(returned.iloc[idx][col])
            if expected != actual:
                row_has_drift = True
                drift_cols.add(col)
                if len(examples) < 8:
                    examples.append(
                        {
                            "row_index": int(idx),
                            "sample_token": clean_value(source.iloc[idx].get("sample_token", "")),
                            "column": col,
                            "expected": expected,
                            "actual": actual,
                        }
                    )
        if row_has_drift:
            drift_rows += 1
    return {
        "missing_columns": missing_columns,
        "extra_columns": extra_columns,
        "drift_rows": drift_rows,
        "drift_columns": sorted(drift_cols),
        "examples": examples,
    }


def read_csv_if_exists(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    return pd.read_csv(path)


def main() -> None:
    args = parse_args()
    returned_visual = args.visual or args.returned_dir / "visual_first_pass_blinded.csv"
    returned_mechanism = args.mechanism or args.returned_dir / "mechanism_second_pass_adjudication.csv"

    handoff = read_json(HANDOFF_AUDIT)
    archive = read_json(ARCHIVE_MANIFEST)
    source_visual = pd.read_csv(args.source_visual)
    source_mechanism = pd.read_csv(args.source_mechanism)
    visual = read_csv_if_exists(returned_visual)
    mechanism = read_csv_if_exists(returned_mechanism)

    missing_returned_files = [
        rel(path)
        for path, df in [(returned_visual, visual), (returned_mechanism, mechanism)]
        if df is None
    ]
    blocking_reasons: list[str] = []
    if handoff.get("status") != "handoff_ready_awaiting_external_review":
        blocking_reasons.append("source handoff audit is not ready")
    if archive.get("status") != "archive_ready_for_external_review":
        blocking_reasons.append("source handoff archive is not ready")
    if missing_returned_files:
        blocking_reasons.append("returned review CSV files are missing")

    checks: dict[str, Any] = {
        "source_handoff_status": handoff.get("status"),
        "source_archive_status": archive.get("status"),
        "source_archive_sha256": archive.get("summary", {}).get("archive_sha256"),
        "returned_dir": rel(args.returned_dir),
        "returned_visual": rel(returned_visual),
        "returned_mechanism": rel(returned_mechanism),
        "missing_returned_files": missing_returned_files,
    }

    if visual is not None and mechanism is not None:
        visual_order = compare_order_and_tokens(source_visual, visual)
        mechanism_order = compare_order_and_tokens(source_mechanism, mechanism)
        visual_drift = immutable_drift(source_visual, visual)
        mechanism_drift = immutable_drift(source_mechanism, mechanism)
        invalid = {
            "visual.independent_projection_plausible": invalid_values(visual, "independent_projection_plausible", VALID_PROJECTION),
            "visual.independent_object_support_strength": invalid_values(visual, "independent_object_support_strength", VALID_SUPPORT),
            "visual.independent_reviewer_confidence": invalid_values(visual, "independent_reviewer_confidence", VALID_CONFIDENCE),
            "mechanism.independent_projection_plausible": invalid_values(mechanism, "independent_projection_plausible", VALID_PROJECTION),
            "mechanism.independent_object_support_strength": invalid_values(mechanism, "independent_object_support_strength", VALID_SUPPORT),
            "mechanism.independent_mechanism_label": invalid_values(mechanism, "independent_mechanism_label", VALID_MECHANISM),
            "mechanism.independent_reviewer_confidence": invalid_values(mechanism, "independent_reviewer_confidence", VALID_CONFIDENCE),
        }
        visual_complete = count_complete(visual, VISUAL_REQUIRED)
        mechanism_complete = count_complete(mechanism, MECHANISM_REQUIRED)
        checks.update(
            {
                "visual_order": visual_order,
                "mechanism_order": mechanism_order,
                "visual_immutable_drift": visual_drift,
                "mechanism_immutable_drift": mechanism_drift,
                "visual_complete_rows": visual_complete,
                "mechanism_complete_rows": mechanism_complete,
                "invalid_values": invalid,
            }
        )
        if not visual_order["same_token_order"] or visual_order["duplicate_returned_tokens"]:
            blocking_reasons.append("returned visual CSV token order or uniqueness is invalid")
        if not mechanism_order["same_token_order"] or mechanism_order["duplicate_returned_tokens"]:
            blocking_reasons.append("returned mechanism CSV token order or uniqueness is invalid")
        if visual_drift["missing_columns"] or visual_drift["extra_columns"] or visual_drift["drift_rows"]:
            blocking_reasons.append("returned visual CSV changed non-review columns")
        if mechanism_drift["missing_columns"] or mechanism_drift["extra_columns"] or mechanism_drift["drift_rows"]:
            blocking_reasons.append("returned mechanism CSV changed non-review columns")
        if any(values for values in invalid.values()):
            blocking_reasons.append("returned review CSVs contain invalid enum values")
        if visual_complete != len(visual):
            blocking_reasons.append("returned visual CSV is incomplete")
        if mechanism_complete != len(mechanism):
            blocking_reasons.append("returned mechanism CSV is incomplete")

    if missing_returned_files:
        status = "awaiting_returned_independent_review"
    elif blocking_reasons:
        status = "returned_review_blocked"
    else:
        status = "returned_review_ready_for_merge_gate"

    report = {
        "schema_version": "calibneed.label_noise_returned_review_intake.v1",
        "protocol_version": "v1.8",
        "status": status,
        "online_boundary": {
            "returned_review_precheck_only": True,
            "does_not_merge_review": True,
            "does_not_write_reviewed_packet": True,
            "does_not_complete_independent_review_by_itself": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
            "does_not_release_gate": True,
        },
        "inputs": {
            "source_visual": rel(args.source_visual),
            "source_mechanism": rel(args.source_mechanism),
            "handoff_audit": rel(HANDOFF_AUDIT),
            "archive_manifest": rel(ARCHIVE_MANIFEST),
        },
        "checks": checks,
        "blocking_reasons": blocking_reasons,
        "decision": {
            "ready_for_merge_gate": status == "returned_review_ready_for_merge_gate",
            "can_start_gate": False,
            "can_claim_mechanism_confirmed": False,
            "next_step": (
                "Run merge_label_noise_independent_review_kit.py with the returned visual and mechanism CSVs."
                if status == "returned_review_ready_for_merge_gate"
                else "Wait for completed returned CSVs or fix returned-file integrity problems before merge."
            ),
        },
    }
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    args.out_md.write_text(
        "\n".join(
            [
                "# Returned Independent Review Intake Precheck",
                "",
                f"- status: `{status}`",
                f"- returned visual: `{rel(returned_visual)}`",
                f"- returned mechanism: `{rel(returned_mechanism)}`",
                f"- missing returned files: `{missing_returned_files}`",
                f"- blocking reasons: `{blocking_reasons}`",
                "",
                "Boundary: this precheck only validates returned reviewer files before merge. It does not generate a reviewed packet, confirm a mechanism, change labels, train Gate, select thresholds, or release the Evid-A blocker.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(json.dumps({"status": status, "blocking_reasons": blocking_reasons}, indent=2))


if __name__ == "__main__":
    main()
