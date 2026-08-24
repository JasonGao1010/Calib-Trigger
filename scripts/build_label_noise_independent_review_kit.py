#!/usr/bin/env python3
"""Build a two-pass independent review kit for label-noise mechanism confirmation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LABEL_DIR = ROOT / "out" / "labelgen"
KIT_DIR = LABEL_DIR / "independent_review_kit"
PACKET = LABEL_DIR / "label_noise_mechanism_confirmation_packet.csv"
CONFIRM_AUDIT = LABEL_DIR / "label_noise_mechanism_confirmation_audit.json"

MANIFEST = KIT_DIR / "review_kit_manifest.json"
CODEBOOK = KIT_DIR / "reviewer_codebook.md"
VISUAL_PASS = KIT_DIR / "visual_first_pass_blinded.csv"
ADJUDICATION_PASS = KIT_DIR / "mechanism_second_pass_adjudication.csv"


VALID_PROJECTION = ["yes", "no", "uncertain"]
VALID_SUPPORT = ["none", "weak", "medium", "strong", "uncertain"]
VALID_MECHANISM = [
    "weak_object_support_boundary",
    "strict_statistical_boundary",
    "backend_effect_suppression",
    "possible_true_backend_conflict",
    "stable_harmful_anchor",
    "backend_specific_harmful_call",
    "context_control_or_beneficial_anchor",
    "other_uncertain",
]
VALID_CONFIDENCE = ["low", "medium", "high"]


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def count_map(series: pd.Series) -> dict[str, int]:
    return {str(k): int(v) for k, v in series.value_counts(dropna=False).to_dict().items()}


def case_ids(n: int) -> list[str]:
    return [f"lnm-{idx:04d}" for idx in range(1, n + 1)]


def blank_review_cols(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["independent_projection_plausible"] = ""
    out["independent_object_support_strength"] = ""
    out["independent_mechanism_label"] = ""
    out["independent_reviewer_confidence"] = ""
    out["independent_notes"] = ""
    return out


def main() -> None:
    KIT_DIR.mkdir(parents=True, exist_ok=True)
    packet = pd.read_csv(PACKET).sort_values(["backend_relation", "sample_token"]).reset_index(drop=True)
    packet.insert(0, "case_id", case_ids(len(packet)))

    visual = packet[packet["panel"].notna()].copy().reset_index(drop=True)
    visual = blank_review_cols(visual)
    visual_cols = [
        "case_id",
        "sample_token",
        "panel",
        "visible_projected_lidar_points",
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
    ]
    for col in visual_cols:
        if col not in visual.columns:
            visual[col] = ""
    visual[visual_cols].to_csv(VISUAL_PASS, index=False)

    adjudication = blank_review_cols(packet)
    adjudication_cols = [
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
    ]
    for col in adjudication_cols:
        if col not in adjudication.columns:
            adjudication[col] = ""
    adjudication[adjudication_cols].to_csv(ADJUDICATION_PASS, index=False)

    confirm_audit = read_json(CONFIRM_AUDIT)
    manifest = {
        "schema_version": "calibneed.label_noise_independent_review_kit.v1",
        "protocol_version": "v1.8",
        "status": "review_kit_ready_awaiting_independent_review",
        "online_boundary": {
            "offline_review_only": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
            "does_not_release_gate": True,
        },
        "inputs": {
            "packet": str(PACKET.relative_to(ROOT)),
            "confirmation_audit": str(CONFIRM_AUDIT.relative_to(ROOT)),
        },
        "outputs": {
            "visual_first_pass": str(VISUAL_PASS.relative_to(ROOT)),
            "mechanism_second_pass": str(ADJUDICATION_PASS.relative_to(ROOT)),
            "reviewer_codebook": str(CODEBOOK.relative_to(ROOT)),
            "manifest": str(MANIFEST.relative_to(ROOT)),
        },
        "review_design": {
            "visual_first_pass_rows": int(len(visual)),
            "mechanism_second_pass_rows": int(len(adjudication)),
            "visual_first_pass_blinds_backend_labels": True,
            "second_pass_excludes_prior_mechanism_hint": True,
            "second_pass_excludes_prior_manual_explanation": True,
            "required_final_confirmation_rows": int(len(packet)),
            "current_complete_rows": confirm_audit.get("review_progress", {}).get("complete_independent_review_rows"),
        },
        "packet_summary": {
            "backend_relation_counts": count_map(packet["backend_relation"]),
            "visual_rows": int(packet["panel"].notna().sum()),
        },
        "valid_values": {
            "independent_projection_plausible": VALID_PROJECTION,
            "independent_object_support_strength": VALID_SUPPORT,
            "independent_mechanism_label": VALID_MECHANISM,
            "independent_reviewer_confidence": VALID_CONFIDENCE,
        },
        "return_contract": {
            "reviewer_may_edit_columns": [
                "independent_projection_plausible",
                "independent_object_support_strength",
                "independent_mechanism_label",
                "independent_reviewer_confidence",
                "independent_notes",
            ],
            "must_not_edit_non_review_columns": True,
            "merge_gate_rejects": [
                "missing required review fields",
                "invalid enum values",
                "duplicate sample_token rows",
                "missing or extra sample_token rows",
                "non-review context/evidence column drift",
            ],
            "validation_commands": [
                "python scripts/audit_label_noise_review_kit_blinding.py",
                "python scripts/merge_label_noise_independent_review_kit.py",
                "python scripts/audit_label_noise_mechanism_confirmation.py --packet out/labelgen/label_noise_mechanism_confirmation_packet_reviewed.csv --out-json out/labelgen/label_noise_mechanism_confirmation_reviewed_audit.json --out-md out/labelgen/label_noise_mechanism_confirmation_reviewed_audit.md",
            ],
        },
        "decision": {
            "can_start_gate": False,
            "can_claim_mechanism_confirmed": False,
            "next_step": "Complete only the independent review columns, leave all context/evidence columns unchanged, run merge_label_noise_independent_review_kit.py, then run audit_label_noise_mechanism_confirmation.py with --packet out/labelgen/label_noise_mechanism_confirmation_packet_reviewed.csv.",
        },
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    codebook_lines = [
        "# Label-noise Independent Review Codebook",
        "",
        "This kit is offline review material only. It must not be used as an online feature, label rewrite, threshold-selection input, or Gate-training input.",
        "",
        "## Pass 1: Visual Blinded Review",
        "",
        f"File: `{VISUAL_PASS.relative_to(ROOT)}`",
        "",
        "Use this pass only for rows with a rendered panel. Do not look up backend labels while filling visual fields.",
        "",
        "Fields to fill:",
        "- `independent_projection_plausible`: yes / no / uncertain",
        "- `independent_object_support_strength`: none / weak / medium / strong / uncertain",
        "- `independent_reviewer_confidence`: low / medium / high",
        "- `independent_notes`: short reason",
        "",
        "Do not edit any other columns. The merge gate will reject changed tokens, changed case IDs, changed panel/context/evidence values, duplicate rows, missing rows, or extra rows.",
        "",
        "## Pass 2: Mechanism Adjudication",
        "",
        f"File: `{ADJUDICATION_PASS.relative_to(ROOT)}`",
        "",
        "Use backend/effect columns only in this second pass. The prior mechanism hint is intentionally absent.",
        "",
        "Allowed `independent_mechanism_label` values:",
    ]
    codebook_lines.extend(f"- {item}" for item in VALID_MECHANISM)
    codebook_lines.extend(
        [
            "",
            "Return contract: edit only `independent_projection_plausible`, `independent_object_support_strength`, `independent_mechanism_label`, `independent_reviewer_confidence`, and `independent_notes`. Do not edit `sample_token`, `case_id`, labels, backend/effect columns, panel paths, context columns, or row order.",
            "",
            "Completion condition: every row in the original packet must have independent projection/object-support/mechanism/confidence fields filled with valid values. Then run `python scripts/audit_label_noise_review_kit_blinding.py` and `python scripts/merge_label_noise_independent_review_kit.py`; only after merge writes the reviewed packet should you run `python scripts/audit_label_noise_mechanism_confirmation.py --packet out/labelgen/label_noise_mechanism_confirmation_packet_reviewed.csv --out-json out/labelgen/label_noise_mechanism_confirmation_reviewed_audit.json --out-md out/labelgen/label_noise_mechanism_confirmation_reviewed_audit.md`.",
            "",
        ]
    )
    CODEBOOK.write_text("\n".join(codebook_lines), encoding="utf-8")

    print(
        json.dumps(
            {
                "status": manifest["status"],
                "visual_rows": len(visual),
                "mechanism_rows": len(adjudication),
                "kit_dir": str(KIT_DIR.relative_to(ROOT)),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
