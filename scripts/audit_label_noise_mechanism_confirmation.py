#!/usr/bin/env python3
"""Audit whether the label-noise mechanism packet has true independent review."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LABEL_DIR = ROOT / "out" / "labelgen"

PACKET = LABEL_DIR / "label_noise_mechanism_confirmation_packet.csv"
PACKET_AUDIT = LABEL_DIR / "label_noise_mechanism_confirmation_packet_audit.json"
OUT_JSON = LABEL_DIR / "label_noise_mechanism_confirmation_audit.json"
OUT_MD = LABEL_DIR / "label_noise_mechanism_confirmation_audit.md"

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


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def clean(series: pd.Series) -> pd.Series:
    return series.fillna("").astype(str).str.strip()


def invalid_values(values: pd.Series, valid: set[str]) -> dict[str, int]:
    nonblank = clean(values)
    nonblank = nonblank[nonblank != ""]
    bad = nonblank[~nonblank.isin(valid)]
    return {str(k): int(v) for k, v in bad.value_counts().to_dict().items()}


def value_counts(values: pd.Series) -> dict[str, int]:
    nonblank = clean(values)
    nonblank = nonblank[nonblank != ""]
    return {str(k): int(v) for k, v in nonblank.value_counts().to_dict().items()}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packet", type=Path, default=PACKET, help="Packet CSV to audit.")
    parser.add_argument("--packet-audit", type=Path, default=PACKET_AUDIT, help="Packet selection audit JSON.")
    parser.add_argument("--out-json", type=Path, default=OUT_JSON, help="Output JSON audit path.")
    parser.add_argument("--out-md", type=Path, default=OUT_MD, help="Output Markdown audit path.")
    return parser.parse_args()


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def main() -> None:
    args = parse_args()
    packet_path = args.packet
    packet_audit_path = args.packet_audit
    out_json = args.out_json
    out_md = args.out_md
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_md.parent.mkdir(parents=True, exist_ok=True)

    packet_audit = read_json(packet_audit_path)
    if not packet_path.exists():
        report = {
            "schema_version": "calibneed.label_noise_mechanism_confirmation_audit.v1",
            "protocol_version": "v1.8",
            "status": "missing_packet_for_independent_confirmation",
            "online_boundary": {
                "offline_independent_review_only": True,
                "does_not_train_trigger": True,
                "does_not_select_threshold": True,
                "does_not_change_main_label_table": True,
                "does_not_create_online_features": True,
                "does_not_release_gate": True,
                "cannot_override_evid_a_distribution_blocker": True,
            },
            "inputs": {
                "packet": rel(packet_path),
                "packet_audit": rel(packet_audit_path),
            },
            "review_requirements": {
                "required_complete_rows": 0,
                "required_columns": [],
                "valid_projection_values": sorted(VALID_PROJECTION),
                "valid_object_support_values": sorted(VALID_SUPPORT),
                "valid_mechanism_values": sorted(VALID_MECHANISM),
                "valid_confidence_values": sorted(VALID_CONFIDENCE),
            },
            "review_progress": {
                "n_rows": 0,
                "filled_any_independent_field_rows": 0,
                "complete_independent_review_rows": 0,
                "missing_columns": [],
                "invalid_values": {},
            },
            "packet_selection": packet_audit.get("selection", {}),
            "mechanism_agreement": {"available": False},
            "decision": {
                "independent_confirmation_ready": False,
                "can_start_gate": False,
                "can_claim_label_distribution_fixed": False,
                "next_step": "Run the merge readiness gate first; no reviewed packet exists yet.",
            },
        }
        out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        out_md.write_text(
            "\n".join(
                [
                    "# Label-noise mechanism confirmation audit",
                    "",
                    "- status: missing_packet_for_independent_confirmation",
                    f"- packet: `{rel(packet_path)}`",
                    "",
                    "Boundary: missing packet; no mechanism confirmation can be claimed.",
                    "",
                ]
            ),
            encoding="utf-8",
        )
        print(json.dumps({"status": report["status"], "rows": 0, "complete_rows": 0}, indent=2))
        return

    packet = pd.read_csv(packet_path)

    required_cols = [
        "independent_projection_plausible",
        "independent_object_support_strength",
        "independent_mechanism_label",
        "independent_reviewer_confidence",
    ]
    missing_cols = [col for col in required_cols if col not in packet.columns]
    if missing_cols:
        filled_rows = 0
        complete_rows = 0
        invalid = {"missing_columns": missing_cols}
    else:
        filled_mask = pd.Series(False, index=packet.index)
        complete_mask = pd.Series(True, index=packet.index)
        for col in required_cols:
            nonblank = clean(packet[col]) != ""
            filled_mask = filled_mask | nonblank
            complete_mask = complete_mask & nonblank
        filled_rows = int(filled_mask.sum())
        complete_rows = int(complete_mask.sum())
        invalid = {
            "independent_projection_plausible": invalid_values(packet["independent_projection_plausible"], VALID_PROJECTION),
            "independent_object_support_strength": invalid_values(packet["independent_object_support_strength"], VALID_SUPPORT),
            "independent_mechanism_label": invalid_values(packet["independent_mechanism_label"], VALID_MECHANISM),
            "independent_reviewer_confidence": invalid_values(packet["independent_reviewer_confidence"], VALID_CONFIDENCE),
        }

    invalid_count = sum(len(v) for v in invalid.values()) if isinstance(invalid, dict) else 0
    n_rows = int(len(packet))
    if missing_cols:
        status = "invalid_packet_missing_independent_fields"
    elif filled_rows == 0:
        status = "awaiting_independent_confirmation"
    elif complete_rows < n_rows or invalid_count:
        status = "partial_or_invalid_independent_confirmation"
    else:
        status = "independent_confirmation_ready_diagnostic_only"

    mechanism_agreement: dict[str, Any] = {"available": False}
    if (
        "mechanism_hint" in packet.columns
        and "independent_mechanism_label" in packet.columns
        and complete_rows
    ):
        reviewed = packet[clean(packet["independent_mechanism_label"]) != ""].copy()
        reviewed["independent_mechanism_label"] = clean(reviewed["independent_mechanism_label"])
        reviewed["mechanism_hint"] = clean(reviewed["mechanism_hint"])
        mechanism_agreement = {
            "available": True,
            "reviewed_rows": int(len(reviewed)),
            "same_as_prior_hint_count": int((reviewed["mechanism_hint"] == reviewed["independent_mechanism_label"]).sum()),
            "same_as_prior_hint_rate": float((reviewed["mechanism_hint"] == reviewed["independent_mechanism_label"]).mean()) if len(reviewed) else 0.0,
            "independent_mechanism_counts": value_counts(reviewed["independent_mechanism_label"]),
        }

    report = {
        "schema_version": "calibneed.label_noise_mechanism_confirmation_audit.v1",
        "protocol_version": "v1.8",
        "status": status,
        "online_boundary": {
            "offline_independent_review_only": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
            "does_not_release_gate": True,
            "cannot_override_evid_a_distribution_blocker": True,
        },
        "inputs": {
            "packet": rel(packet_path),
            "packet_audit": rel(packet_audit_path),
        },
        "review_requirements": {
            "required_complete_rows": n_rows,
            "required_columns": required_cols,
            "valid_projection_values": sorted(VALID_PROJECTION),
            "valid_object_support_values": sorted(VALID_SUPPORT),
            "valid_mechanism_values": sorted(VALID_MECHANISM),
            "valid_confidence_values": sorted(VALID_CONFIDENCE),
        },
        "review_progress": {
            "n_rows": n_rows,
            "filled_any_independent_field_rows": filled_rows,
            "complete_independent_review_rows": complete_rows,
            "missing_columns": missing_cols,
            "invalid_values": invalid,
        },
        "packet_selection": packet_audit.get("selection", {}),
        "mechanism_agreement": mechanism_agreement,
        "decision": {
            "independent_confirmation_ready": status == "independent_confirmation_ready_diagnostic_only",
            "can_start_gate": False,
            "can_claim_label_distribution_fixed": False,
            "next_step": (
                "Fill independent review fields for all packet rows using a separate reviewer or independent pass."
                if status == "awaiting_independent_confirmation"
                else "Fix incomplete/invalid independent review fields before mechanism interpretation."
                if status == "partial_or_invalid_independent_confirmation"
                else "Use as diagnostic-only mechanism interpretation; keep Evid-A distribution blocker active."
            ),
        },
    }

    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# Label-noise mechanism confirmation audit",
        "",
        f"- status: {status}",
        f"- rows: {n_rows}",
        f"- rows with any independent field: {filled_rows}",
        f"- complete independent-review rows: {complete_rows}",
        f"- missing columns: {missing_cols}",
        "",
        "Boundary: this audit only checks offline independent confirmation. It cannot change labels, train Gate, select thresholds, create online features, or override the Evid-A distribution blocker.",
        "",
        "## Valid Mechanism Labels",
        "",
    ]
    lines.extend(f"- {item}" for item in sorted(VALID_MECHANISM))
    lines.append("")
    out_md.write_text("\n".join(lines), encoding="utf-8")

    print(json.dumps({"status": status, "rows": n_rows, "complete_rows": complete_rows}, indent=2))


if __name__ == "__main__":
    main()
