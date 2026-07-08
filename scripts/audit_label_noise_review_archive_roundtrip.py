#!/usr/bin/env python3
"""Roundtrip-audit the external reviewer archive by extracting and rechecking it."""

from __future__ import annotations

import hashlib
import json
import tarfile
import tempfile
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
KIT_DIR = ROOT / "out" / "labelgen" / "independent_review_kit"
ARCHIVE = KIT_DIR / "external_reviewer_bundle.tar.gz"
ARCHIVE_MANIFEST = KIT_DIR / "external_reviewer_bundle_archive_manifest.json"
OUT_JSON = KIT_DIR / "external_reviewer_bundle_archive_roundtrip_audit.json"
OUT_MD = KIT_DIR / "external_reviewer_bundle_archive_roundtrip_audit.md"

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
REQUIRED_EXACT = {
    "README.md",
    "bundle_manifest.json",
    "reviewer_codebook.md",
    "visual_first_pass_blinded.csv",
    "mechanism_second_pass_adjudication.csv",
    "contact_sheet.png",
}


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


def safe_member_name(name: str) -> bool:
    p = Path(name)
    if p.is_absolute():
        return False
    return ".." not in p.parts and name.startswith("external_reviewer_bundle/")


def nonblank_counts(df: pd.DataFrame, cols: list[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for col in cols:
        if col not in df.columns:
            counts[col] = -1
        else:
            counts[col] = int(df[col].fillna("").astype(str).str.strip().ne("").sum())
    return counts


def main() -> None:
    archive_manifest = read_json(ARCHIVE_MANIFEST)
    blocking_reasons: list[str] = []
    if archive_manifest.get("status") != "archive_ready_for_external_review":
        blocking_reasons.append("archive manifest is not ready")
    if not ARCHIVE.exists():
        blocking_reasons.append("archive file is missing")

    archive_members: list[str] = []
    unsafe_members: list[str] = []
    hash_mismatches: list[dict[str, Any]] = []
    missing_members: list[str] = []
    extra_members: list[str] = []
    extracted_file_count = 0
    panel_count = 0
    exact_present: dict[str, bool] = {}
    visual_rows: int | None = None
    mechanism_rows: int | None = None
    visual_review_nonblank: dict[str, int] = {}
    mechanism_review_nonblank: dict[str, int] = {}
    archive_sha = sha256(ARCHIVE)

    expected_hashes = {
        f"external_reviewer_bundle/{item['path']}": item["sha256"]
        for item in archive_manifest.get("allowed_files", [])
    }
    expected_members = sorted(expected_hashes)

    if not blocking_reasons:
        with tempfile.TemporaryDirectory(prefix="calibneed_archive_roundtrip_") as tmp:
            tmp_path = Path(tmp)
            with tarfile.open(ARCHIVE, "r:gz") as tar:
                members = [m for m in tar.getmembers() if m.isfile()]
                archive_members = sorted(m.name for m in members)
                unsafe_members = sorted(m.name for m in members if not safe_member_name(m.name))
                if not unsafe_members:
                    for member in members:
                        extracted = tar.extractfile(member)
                        if extracted is None:
                            continue
                        target = tmp_path / member.name
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes(extracted.read())

            missing_members = sorted(set(expected_members) - set(archive_members))
            extra_members = sorted(set(archive_members) - set(expected_members))
            extracted_root = tmp_path / "external_reviewer_bundle"
            extracted_files = sorted(path for path in extracted_root.rglob("*") if path.is_file())
            extracted_file_count = len(extracted_files)
            panel_count = len(list((extracted_root / "panels").glob("*.png")))
            exact_present = {name: (extracted_root / name).exists() for name in sorted(REQUIRED_EXACT)}

            for member_name, expected_sha in expected_hashes.items():
                extracted_path = tmp_path / member_name
                actual_sha = sha256(extracted_path)
                if actual_sha != expected_sha:
                    hash_mismatches.append(
                        {
                            "member": member_name,
                            "expected_sha256": expected_sha,
                            "actual_sha256": actual_sha,
                        }
                    )

            visual_path = extracted_root / "visual_first_pass_blinded.csv"
            mechanism_path = extracted_root / "mechanism_second_pass_adjudication.csv"
            if visual_path.exists():
                visual = pd.read_csv(visual_path)
                visual_rows = int(len(visual))
                visual_review_nonblank = nonblank_counts(visual, VISUAL_REVIEW_COLS)
            if mechanism_path.exists():
                mechanism = pd.read_csv(mechanism_path)
                mechanism_rows = int(len(mechanism))
                mechanism_review_nonblank = nonblank_counts(mechanism, MECHANISM_REVIEW_COLS)

    if unsafe_members:
        blocking_reasons.append("archive contains unsafe member paths")
    if missing_members or extra_members:
        blocking_reasons.append("archive member list does not match manifest")
    if hash_mismatches:
        blocking_reasons.append("archive extracted file hashes do not match manifest")
    if any(not ok for ok in exact_present.values()):
        blocking_reasons.append("required reviewer-facing files are missing after extraction")
    if panel_count != 40:
        blocking_reasons.append("archive extraction does not contain exactly 40 panel files")
    if visual_rows != 40:
        blocking_reasons.append("visual review CSV row count after extraction is not 40")
    if mechanism_rows != 131:
        blocking_reasons.append("mechanism review CSV row count after extraction is not 131")
    if visual_review_nonblank and any(v != 0 for v in visual_review_nonblank.values()):
        blocking_reasons.append("visual review fields are not blank in archive")
    if mechanism_review_nonblank and any(v != 0 for v in mechanism_review_nonblank.values()):
        blocking_reasons.append("mechanism review fields are not blank in archive")

    status = "archive_roundtrip_passed" if not blocking_reasons else "archive_roundtrip_blocked"
    report = {
        "schema_version": "calibneed.label_noise_review_archive_roundtrip.v1",
        "protocol_version": "v1.8",
        "status": status,
        "online_boundary": {
            "archive_delivery_audit_only": True,
            "does_not_complete_independent_review": True,
            "does_not_merge_review": True,
            "does_not_write_reviewed_packet": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
            "does_not_release_gate": True,
        },
        "inputs": {
            "archive": rel(ARCHIVE),
            "archive_manifest": rel(ARCHIVE_MANIFEST),
            "archive_manifest_status": archive_manifest.get("status"),
            "archive_sha256": archive_sha,
        },
        "checks": {
            "archive_members": archive_members,
            "expected_member_count": len(expected_members),
            "actual_member_count": len(archive_members),
            "unsafe_members": unsafe_members,
            "missing_members": missing_members,
            "extra_members": extra_members,
            "hash_mismatches": hash_mismatches,
            "extracted_file_count": extracted_file_count,
            "panel_count": panel_count,
            "required_exact_present": exact_present,
            "visual_rows": visual_rows,
            "mechanism_rows": mechanism_rows,
            "visual_review_field_nonblank_counts": visual_review_nonblank,
            "mechanism_review_field_nonblank_counts": mechanism_review_nonblank,
        },
        "blocking_reasons": blocking_reasons,
        "decision": {
            "archive_can_be_sent": status == "archive_roundtrip_passed",
            "can_start_gate": False,
            "can_claim_mechanism_confirmed": False,
            "next_step": (
                "Send the archive for independent review and validate returned CSVs through intake precheck and merge gate."
                if status == "archive_roundtrip_passed"
                else "Fix archive extraction, member, hash, row-count, or blank-field issues before sending."
            ),
        },
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    OUT_MD.write_text(
        "\n".join(
            [
                "# External Reviewer Archive Roundtrip Audit",
                "",
                f"- status: `{status}`",
                f"- archive: `{rel(ARCHIVE)}`",
                f"- archive sha256: `{archive_sha}`",
                f"- files after extraction: `{extracted_file_count}`",
                f"- panel files: `{panel_count}`",
                f"- visual rows: `{visual_rows}`",
                f"- mechanism rows: `{mechanism_rows}`",
                f"- blocking reasons: `{blocking_reasons}`",
                "",
                "Boundary: this audit only checks that the external-review archive can be extracted and matches the allowed manifest. It does not complete independent review, merge returned files, confirm a mechanism, change labels, train Gate, select thresholds, or release the Evid-A blocker.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(json.dumps({"status": status, "blocking_reasons": blocking_reasons}, indent=2))


if __name__ == "__main__":
    main()
