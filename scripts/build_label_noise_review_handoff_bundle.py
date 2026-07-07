#!/usr/bin/env python3
"""Build a reviewer-facing bundle for label-noise independent review."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
KIT_DIR = ROOT / "out" / "labelgen" / "independent_review_kit"
VISUAL_REVIEW_DIR = ROOT / "out" / "labelgen" / "discordant_decisive_visual_review"
BUNDLE_DIR = KIT_DIR / "external_reviewer_bundle"

CODEBOOK = KIT_DIR / "reviewer_codebook.md"
VISUAL_PASS = KIT_DIR / "visual_first_pass_blinded.csv"
MECHANISM_PASS = KIT_DIR / "mechanism_second_pass_adjudication.csv"
HANDOFF_AUDIT = KIT_DIR / "review_kit_handoff_audit.json"
CONTACT_SHEET = VISUAL_REVIEW_DIR / "contact_sheet.png"

OUT_JSON = BUNDLE_DIR / "bundle_manifest.json"
OUT_MD = BUNDLE_DIR / "README.md"


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def copy_if_safe(src: Path, dst: Path) -> dict[str, Any]:
    record: dict[str, Any] = {
        "source": rel(src),
        "target": rel(dst),
        "source_exists": src.exists(),
        "target_preexisted": dst.exists(),
        "status": "pending",
        "sha256": sha256(src),
        "bytes": src.stat().st_size if src.exists() else None,
    }
    if not src.exists():
        record["status"] = "missing_source"
        return record
    if dst.exists() and sha256(dst) != sha256(src):
        record["status"] = "target_exists_with_different_content"
        record["target_sha256"] = sha256(dst)
        return record
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        shutil.copy2(src, dst)
    record["status"] = "copied_or_already_identical"
    return record


def panel_sources() -> list[Path]:
    visual = pd.read_csv(VISUAL_PASS)
    panels = sorted(
        {
            str(value).strip()
            for value in visual["panel"].fillna("").tolist()
            if str(value).strip()
        }
    )
    return [VISUAL_REVIEW_DIR / panel for panel in panels]


def main() -> None:
    handoff = read_json(HANDOFF_AUDIT)
    files_to_copy: list[tuple[Path, Path]] = [
        (CODEBOOK, BUNDLE_DIR / "reviewer_codebook.md"),
        (VISUAL_PASS, BUNDLE_DIR / "visual_first_pass_blinded.csv"),
        (MECHANISM_PASS, BUNDLE_DIR / "mechanism_second_pass_adjudication.csv"),
        (CONTACT_SHEET, BUNDLE_DIR / "contact_sheet.png"),
    ]
    files_to_copy.extend(
        (panel, BUNDLE_DIR / "panels" / panel.name)
        for panel in panel_sources()
    )

    copied = [copy_if_safe(src, dst) for src, dst in files_to_copy]
    blocking_reasons: list[str] = []
    if handoff.get("status") != "handoff_ready_awaiting_external_review":
        blocking_reasons.append("handoff audit is not ready")
    bad_copies = [item for item in copied if item["status"] != "copied_or_already_identical"]
    if bad_copies:
        blocking_reasons.append("bundle copy has missing source or conflicting target")

    status = "bundle_ready_for_external_review" if not blocking_reasons else "bundle_blocked"
    report = {
        "schema_version": "calibneed.label_noise_review_handoff_bundle.v1",
        "protocol_version": "v1.8",
        "status": status,
        "online_boundary": {
            "external_review_material_only": True,
            "does_not_complete_independent_review": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
            "does_not_release_gate": True,
        },
        "inputs": {
            "handoff_audit": rel(HANDOFF_AUDIT),
            "visual_panel_root": rel(VISUAL_REVIEW_DIR),
        },
        "outputs": {
            "bundle_dir": rel(BUNDLE_DIR),
            "manifest": rel(OUT_JSON),
            "readme": rel(OUT_MD),
        },
        "copy_policy": {
            "overwrite_different_existing_targets": False,
            "allow_identical_existing_targets": True,
        },
        "files": copied,
        "summary": {
            "n_files": len(copied),
            "n_panel_files": sum(1 for item in copied if "/panels/" in item["target"]),
            "n_bad_files": len(bad_copies),
        },
        "blocking_reasons": blocking_reasons,
        "decision": {
            "ready_for_external_reviewer": status == "bundle_ready_for_external_review",
            "can_start_gate": False,
            "can_claim_mechanism_confirmed": False,
            "next_step": (
                "Send this bundle directory to the independent reviewer; do not merge until all review fields are completed."
                if status == "bundle_ready_for_external_review"
                else "Fix handoff readiness or bundle copy conflicts before sending materials."
            ),
        },
    }
    BUNDLE_DIR.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    OUT_MD.write_text(
        "\n".join(
            [
                "# Label-noise Independent Review Bundle",
                "",
                "This bundle is for offline independent review only. It must not be used as an online feature source, label rewrite, threshold-selection input, or Gate-training input.",
                "",
                "Fill only the independent review columns in the two CSV files. Do not edit sample tokens, case IDs, labels, backend/effect columns, panel paths, context columns, or row order.",
                "",
                "Return the completed CSV files for merge-gate validation. A completed review still remains diagnostic-only and cannot release the Evid-A label-distribution blocker.",
                "",
                f"Bundle status: `{status}`",
                f"Panel files: `{report['summary']['n_panel_files']}`",
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(json.dumps({"status": status, "n_files": len(copied), "n_bad_files": len(bad_copies)}, indent=2))


if __name__ == "__main__":
    main()
