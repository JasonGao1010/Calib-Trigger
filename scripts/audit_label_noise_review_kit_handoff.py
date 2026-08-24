#!/usr/bin/env python3
"""Audit that the label-noise review kit is ready for external handoff."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
KIT_DIR = ROOT / "out" / "labelgen" / "independent_review_kit"
VISUAL_REVIEW_DIR = ROOT / "out" / "labelgen" / "discordant_decisive_visual_review"

MANIFEST = KIT_DIR / "review_kit_manifest.json"
CODEBOOK = KIT_DIR / "reviewer_codebook.md"
VISUAL_PASS = KIT_DIR / "visual_first_pass_blinded.csv"
MECHANISM_PASS = KIT_DIR / "mechanism_second_pass_adjudication.csv"
BLINDING_AUDIT = KIT_DIR / "review_kit_blinding_audit.json"
MERGE_AUDIT = KIT_DIR / "merge_readiness_audit.json"
SELFTEST = KIT_DIR / "review_pipeline_selftest.json"
CONTACT_SHEET = VISUAL_REVIEW_DIR / "contact_sheet.png"
OUT_JSON = KIT_DIR / "review_kit_handoff_audit.json"
OUT_MD = KIT_DIR / "review_kit_handoff_audit.md"

VISUAL_REVIEW_COLS = [
    "independent_projection_plausible",
    "independent_object_support_strength",
    "independent_reviewer_confidence",
    "independent_notes",
]
MECHANISM_REVIEW_COLS = [
    "independent_projection_plausible",
    "independent_object_support_strength",
    "independent_mechanism_label",
    "independent_reviewer_confidence",
    "independent_notes",
]
REQUIRED_CODEBOOK_PHRASES = [
    "offline review material only",
    "Do not edit any other columns",
    "Return contract: edit only",
    "Do not edit `sample_token`, `case_id`, labels",
    "audit_label_noise_review_kit_blinding.py",
    "merge_label_noise_independent_review_kit.py",
    "audit_label_noise_mechanism_confirmation.py --packet",
]


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def nonblank_counts(df: pd.DataFrame, cols: list[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for col in cols:
        if col not in df.columns:
            counts[col] = -1
        else:
            counts[col] = int(df[col].fillna("").astype(str).str.strip().ne("").sum())
    return counts


def panel_asset_status(visual: pd.DataFrame) -> dict[str, Any]:
    if "panel" not in visual.columns:
        return {
            "n_referenced_panels": 0,
            "n_unique_referenced_panels": 0,
            "n_existing_panels": 0,
            "missing_panels": ["__missing_panel_column__"],
            "panel_files": {},
        }

    panel_refs = [
        str(value).strip()
        for value in visual["panel"].fillna("").tolist()
        if str(value).strip()
    ]
    panel_files: dict[str, dict[str, Any]] = {}
    missing: list[str] = []
    for ref in sorted(set(panel_refs)):
        path = VISUAL_REVIEW_DIR / ref
        exists = path.exists()
        if not exists:
            missing.append(ref)
        panel_files[ref] = {
            "path": rel(path),
            "exists": exists,
            "sha256": sha256(path),
            "bytes": path.stat().st_size if exists else None,
        }
    return {
        "panel_root": rel(VISUAL_REVIEW_DIR),
        "n_referenced_panels": len(panel_refs),
        "n_unique_referenced_panels": len(set(panel_refs)),
        "n_existing_panels": sum(1 for item in panel_files.values() if item["exists"]),
        "missing_panels": missing,
        "panel_files": panel_files,
    }


def main() -> None:
    KIT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = read_json(MANIFEST)
    blinding = read_json(BLINDING_AUDIT)
    merge = read_json(MERGE_AUDIT)
    selftest = read_json(SELFTEST)
    codebook = CODEBOOK.read_text(encoding="utf-8") if CODEBOOK.exists() else ""

    visual = pd.read_csv(VISUAL_PASS) if VISUAL_PASS.exists() else pd.DataFrame()
    mechanism = pd.read_csv(MECHANISM_PASS) if MECHANISM_PASS.exists() else pd.DataFrame()
    visual_nonblank = nonblank_counts(visual, VISUAL_REVIEW_COLS)
    mechanism_nonblank = nonblank_counts(mechanism, MECHANISM_REVIEW_COLS)
    panels = panel_asset_status(visual)

    files = [
        MANIFEST,
        CODEBOOK,
        VISUAL_PASS,
        MECHANISM_PASS,
        CONTACT_SHEET,
        BLINDING_AUDIT,
        MERGE_AUDIT,
        SELFTEST,
    ]
    file_status = {
        rel(path): {
            "exists": path.exists(),
            "sha256": sha256(path),
            "bytes": path.stat().st_size if path.exists() else None,
        }
        for path in files
    }

    checks: dict[str, Any] = {
        "all_files_exist": all(item["exists"] for item in file_status.values()),
        "manifest_status": manifest.get("status"),
        "manifest_has_return_contract": bool(manifest.get("return_contract", {}).get("must_not_edit_non_review_columns")),
        "codebook_required_phrase_missing": [phrase for phrase in REQUIRED_CODEBOOK_PHRASES if phrase not in codebook],
        "visual_rows": int(len(visual)),
        "mechanism_rows": int(len(mechanism)),
        "visual_review_field_nonblank_counts": visual_nonblank,
        "mechanism_review_field_nonblank_counts": mechanism_nonblank,
        "visual_review_fields_blank": all(value == 0 for value in visual_nonblank.values()),
        "mechanism_review_fields_blank": all(value == 0 for value in mechanism_nonblank.values()),
        "panel_assets": panels,
        "all_visual_panel_assets_exist": panels["n_referenced_panels"] == 40
        and panels["n_unique_referenced_panels"] == 40
        and panels["n_existing_panels"] == 40
        and not panels["missing_panels"],
        "blinding_status": blinding.get("status"),
        "merge_status": merge.get("status"),
        "merge_ready": merge.get("merge_ready"),
        "selftest_status": selftest.get("status"),
        "selftest_tampered_context_blocked": selftest.get("scenarios", {}).get("tampered_context_blocked"),
    }
    blocking_reasons: list[str] = []
    if not checks["all_files_exist"]:
        blocking_reasons.append("handoff files missing")
    if checks["manifest_status"] != "review_kit_ready_awaiting_independent_review":
        blocking_reasons.append("manifest is not in awaiting-review status")
    if not checks["manifest_has_return_contract"]:
        blocking_reasons.append("manifest return contract missing")
    if checks["codebook_required_phrase_missing"]:
        blocking_reasons.append("codebook is missing required return/validation wording")
    if checks["visual_rows"] != 40 or checks["mechanism_rows"] != 131:
        blocking_reasons.append("review table row counts do not match expected handoff counts")
    if not checks["visual_review_fields_blank"] or not checks["mechanism_review_fields_blank"]:
        blocking_reasons.append("review fields are not blank before external handoff")
    if not checks["all_visual_panel_assets_exist"]:
        blocking_reasons.append("visual panel assets are missing or not one-to-one with visual review rows")
    if checks["blinding_status"] != "passed_blinding_and_coverage":
        blocking_reasons.append("blinding audit is not passed")
    if checks["merge_status"] != "merge_blocked_incomplete_or_invalid_review" or checks["merge_ready"] is not False:
        blocking_reasons.append("pre-review merge gate is not blocked as expected")
    if checks["selftest_status"] != "passed" or checks["selftest_tampered_context_blocked"] is not True:
        blocking_reasons.append("review pipeline self-test is not passed")

    status = "handoff_ready_awaiting_external_review" if not blocking_reasons else "handoff_blocked"
    report = {
        "schema_version": "calibneed.label_noise_review_kit_handoff.v1",
        "protocol_version": "v1.8",
        "status": status,
        "online_boundary": {
            "handoff_material_only": True,
            "does_not_complete_independent_review": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
            "does_not_release_gate": True,
        },
        "files": file_status,
        "checks": checks,
        "blocking_reasons": blocking_reasons,
        "decision": {
            "ready_for_external_reviewer": status == "handoff_ready_awaiting_external_review",
            "can_start_gate": False,
            "can_claim_mechanism_confirmed": False,
            "next_step": (
                "Send the codebook, two review CSV files, and visual panel assets to an independent reviewer; merge only after all fields are completed."
                if status == "handoff_ready_awaiting_external_review"
                else "Fix handoff file, wording, row-count, blank-field, blinding, merge, or self-test issues before handoff."
            ),
        },
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# Label-noise review kit handoff audit",
        "",
        f"- status: {status}",
        f"- visual rows: {checks['visual_rows']}",
        f"- mechanism rows: {checks['mechanism_rows']}",
        f"- visual review fields blank: {checks['visual_review_fields_blank']}",
        f"- mechanism review fields blank: {checks['mechanism_review_fields_blank']}",
        f"- visual panel assets: {checks['panel_assets']['n_existing_panels']} / {checks['panel_assets']['n_unique_referenced_panels']}",
        f"- blinding status: {checks['blinding_status']}",
        f"- merge ready: {checks['merge_ready']}",
        f"- self-test status: {checks['selftest_status']}",
        f"- blocking reasons: {blocking_reasons}",
        "",
        "Boundary: this audit only verifies that the review kit can be handed to an independent reviewer. It does not complete independent review, confirm a mechanism, change labels, train Gate, select thresholds, or release the Evid-A blocker.",
        "",
    ]
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"status": status, "blocking_reasons": blocking_reasons}, indent=2))


if __name__ == "__main__":
    main()
