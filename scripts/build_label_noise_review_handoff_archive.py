#!/usr/bin/env python3
"""Build a deterministic single-file archive for external label-noise review."""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import tarfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
KIT_DIR = ROOT / "out" / "labelgen" / "independent_review_kit"
BUNDLE_DIR = KIT_DIR / "external_reviewer_bundle"
BUNDLE_MANIFEST = BUNDLE_DIR / "bundle_manifest.json"
ARCHIVE = KIT_DIR / "external_reviewer_bundle.tar.gz"
TMP_ARCHIVE = KIT_DIR / ".external_reviewer_bundle.tmp.tar.gz"
OUT_JSON = KIT_DIR / "external_reviewer_bundle_archive_manifest.json"
OUT_MD = KIT_DIR / "external_reviewer_bundle_archive_manifest.md"

ALLOWED_EXACT = {
    "README.md",
    "bundle_manifest.json",
    "reviewer_codebook.md",
    "visual_first_pass_blinded.csv",
    "mechanism_second_pass_adjudication.csv",
    "contact_sheet.png",
}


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


def is_allowed_bundle_path(path: Path) -> bool:
    rel_path = path.relative_to(BUNDLE_DIR).as_posix()
    if rel_path in ALLOWED_EXACT:
        return True
    return rel_path.startswith("panels/") and path.suffix.lower() == ".png"


def discover_bundle_files() -> list[Path]:
    if not BUNDLE_DIR.exists():
        return []
    files = [path for path in BUNDLE_DIR.rglob("*") if path.is_file()]
    return sorted(files, key=lambda p: p.relative_to(BUNDLE_DIR).as_posix())


def write_deterministic_archive(files: list[Path], target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
            with tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT) as tar:
                for path in files:
                    arcname = Path("external_reviewer_bundle") / path.relative_to(BUNDLE_DIR)
                    data = path.read_bytes()
                    info = tarfile.TarInfo(arcname.as_posix())
                    info.size = len(data)
                    info.mtime = 0
                    info.mode = 0o644
                    info.uid = 0
                    info.gid = 0
                    info.uname = ""
                    info.gname = ""
                    tar.addfile(info, fileobj=io.BytesIO(data))


def archive_names(path: Path) -> list[str]:
    if not path.exists():
        return []
    with tarfile.open(path, "r:gz") as tar:
        return sorted(member.name for member in tar.getmembers() if member.isfile())


def main() -> None:
    bundle_manifest = read_json(BUNDLE_MANIFEST)
    files = discover_bundle_files()
    allowed_files = [path for path in files if is_allowed_bundle_path(path)]
    disallowed_files = [path for path in files if not is_allowed_bundle_path(path)]
    missing_required = sorted(
        str(item)
        for item in ALLOWED_EXACT
        if not (BUNDLE_DIR / item).exists()
    )
    panel_files = [
        path for path in allowed_files
        if path.relative_to(BUNDLE_DIR).as_posix().startswith("panels/")
    ]

    blocking_reasons: list[str] = []
    if bundle_manifest.get("status") != "bundle_ready_for_external_review":
        blocking_reasons.append("external reviewer bundle is not ready")
    if missing_required:
        blocking_reasons.append("required reviewer-facing files are missing")
    if len(panel_files) != 40:
        blocking_reasons.append("expected exactly 40 panel files")
    if disallowed_files:
        blocking_reasons.append("bundle directory contains disallowed files")

    archive_written = False
    archive_conflict = False
    archive_sha: str | None = None
    archive_bytes: int | None = None
    archive_member_names: list[str] = []

    if not blocking_reasons:
        write_deterministic_archive(allowed_files, TMP_ARCHIVE)
        tmp_sha = sha256(TMP_ARCHIVE)
        if ARCHIVE.exists() and sha256(ARCHIVE) != tmp_sha:
            archive_conflict = True
            blocking_reasons.append("archive target already exists with different content")
        else:
            if not ARCHIVE.exists():
                TMP_ARCHIVE.replace(ARCHIVE)
                archive_written = True
            else:
                archive_written = False
                TMP_ARCHIVE.unlink(missing_ok=True)
            archive_sha = sha256(ARCHIVE)
            archive_bytes = ARCHIVE.stat().st_size if ARCHIVE.exists() else None
            archive_member_names = archive_names(ARCHIVE)
    TMP_ARCHIVE.unlink(missing_ok=True)

    expected_names = sorted(
        (Path("external_reviewer_bundle") / path.relative_to(BUNDLE_DIR)).as_posix()
        for path in allowed_files
    )
    archive_content_matches = archive_member_names == expected_names if ARCHIVE.exists() else False
    if not archive_content_matches and not blocking_reasons:
        blocking_reasons.append("archive content does not match allowed bundle files")

    status = "archive_ready_for_external_review" if not blocking_reasons else "archive_blocked"
    report = {
        "schema_version": "calibneed.label_noise_review_handoff_archive.v1",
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
            "bundle_dir": rel(BUNDLE_DIR),
            "bundle_manifest": rel(BUNDLE_MANIFEST),
            "bundle_status": bundle_manifest.get("status"),
        },
        "outputs": {
            "archive": rel(ARCHIVE),
            "manifest": rel(OUT_JSON),
            "markdown": rel(OUT_MD),
        },
        "copy_policy": {
            "overwrite_different_existing_archive": False,
            "allow_identical_existing_archive": True,
            "deterministic_tar_gz": True,
        },
        "summary": {
            "n_bundle_files_seen": len(files),
            "n_allowed_files": len(allowed_files),
            "n_disallowed_files": len(disallowed_files),
            "n_panel_files": len(panel_files),
            "missing_required_files": missing_required,
            "archive_written": archive_written,
            "archive_conflict": archive_conflict,
            "archive_content_matches_allowed_files": archive_content_matches,
            "archive_bytes": archive_bytes,
            "archive_sha256": archive_sha,
        },
        "allowed_files": [
            {
                "path": path.relative_to(BUNDLE_DIR).as_posix(),
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
            }
            for path in allowed_files
        ],
        "disallowed_files": [path.relative_to(BUNDLE_DIR).as_posix() for path in disallowed_files],
        "archive_members": archive_member_names,
        "blocking_reasons": blocking_reasons,
        "decision": {
            "ready_for_external_reviewer": status == "archive_ready_for_external_review",
            "can_start_gate": False,
            "can_claim_mechanism_confirmed": False,
            "next_step": (
                "Send the archive to the independent reviewer, then validate returned CSVs through the merge gate."
                if status == "archive_ready_for_external_review"
                else "Fix bundle readiness, missing files, disallowed files, or archive conflict before sending."
            ),
        },
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    OUT_MD.write_text(
        "\n".join(
            [
                "# External Reviewer Bundle Archive Audit",
                "",
                f"- Status: `{status}`",
                f"- Archive: `{rel(ARCHIVE)}`",
                f"- Files in archive: `{len(archive_member_names)}`",
                f"- Panel files: `{len(panel_files)}`",
                f"- SHA256: `{archive_sha}`",
                "",
                "This archive is offline reviewer material only. It does not complete independent review, confirm the label-noise mechanism, change labels, create online features, train a trigger, select thresholds, or release Gate.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "status": status,
                "archive": rel(ARCHIVE),
                "n_allowed_files": len(allowed_files),
                "n_panel_files": len(panel_files),
                "n_disallowed_files": len(disallowed_files),
                "archive_sha256": archive_sha,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
