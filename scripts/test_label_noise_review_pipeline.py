#!/usr/bin/env python3
"""Self-test the offline label-noise independent review gates."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PACKET = ROOT / "out" / "labelgen" / "label_noise_mechanism_confirmation_packet.csv"
MAIN_REVIEWED_PACKET = ROOT / "out" / "labelgen" / "label_noise_mechanism_confirmation_packet_reviewed.csv"
OUT_JSON = ROOT / "out" / "labelgen" / "independent_review_kit" / "review_pipeline_selftest.json"
OUT_MD = ROOT / "out" / "labelgen" / "independent_review_kit" / "review_pipeline_selftest.md"

VALID_REVIEW = {
    "independent_projection_plausible": "yes",
    "independent_object_support_strength": "weak",
    "independent_mechanism_label": "weak_object_support_boundary",
    "independent_reviewer_confidence": "medium",
    "independent_notes": "fixture review",
}
VISUAL_COLS = [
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
MECHANISM_COLS = [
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


def case_ids(n: int) -> list[str]:
    return [f"lnm-{idx:04d}" for idx in range(1, n + 1)]


def run_command(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, *args],
        cwd=ROOT,
        check=True,
        text=True,
        capture_output=True,
    )


def write_fixture(base: Path, mode: str) -> dict[str, Path]:
    packet = pd.read_csv(PACKET)
    fixture = pd.concat(
        [
            packet[packet["panel"].notna()].head(2),
            packet[packet["panel"].isna()].head(2),
        ],
        ignore_index=True,
    ).sort_values(["backend_relation", "sample_token"]).reset_index(drop=True)
    fixture.insert(0, "case_id", case_ids(len(fixture)))
    for col in VALID_REVIEW:
        fixture[col] = ""

    visual = fixture[fixture["panel"].notna()].copy()
    mechanism = fixture.copy()
    for col in VISUAL_COLS:
        if col not in visual.columns:
            visual[col] = ""
    for col in MECHANISM_COLS:
        if col not in mechanism.columns:
            mechanism[col] = ""
    visual = visual[VISUAL_COLS]
    mechanism = mechanism[MECHANISM_COLS]

    if mode in {"complete", "invalid", "tampered_context"}:
        for col, value in VALID_REVIEW.items():
            if col in visual.columns:
                visual[col] = value
            mechanism[col] = value
    if mode == "invalid":
        mechanism.loc[mechanism.index[0], "independent_mechanism_label"] = "not_a_valid_mechanism"
    if mode == "tampered_context":
        mechanism.loc[mechanism.index[0], "label_bev"] = "tampered_label"

    paths = {
        "packet": base / f"{mode}_packet.csv",
        "visual": base / f"{mode}_visual.csv",
        "mechanism": base / f"{mode}_mechanism.csv",
        "reviewed": base / f"{mode}_reviewed.csv",
        "merge_json": base / f"{mode}_merge.json",
        "merge_md": base / f"{mode}_merge.md",
        "confirm_json": base / f"{mode}_confirm.json",
        "confirm_md": base / f"{mode}_confirm.md",
        "intake_json": base / f"{mode}_intake.json",
        "intake_md": base / f"{mode}_intake.md",
    }
    fixture.to_csv(paths["packet"], index=False)
    visual.to_csv(paths["visual"], index=False)
    mechanism.to_csv(paths["mechanism"], index=False)
    return paths


def run_merge(paths: dict[str, Path]) -> dict[str, Any]:
    run_command(
        [
            "scripts/merge_label_noise_independent_review_kit.py",
            "--packet",
            str(paths["packet"]),
            "--visual-pass",
            str(paths["visual"]),
            "--mechanism-pass",
            str(paths["mechanism"]),
            "--out-packet",
            str(paths["reviewed"]),
            "--out-json",
            str(paths["merge_json"]),
            "--out-md",
            str(paths["merge_md"]),
        ]
    )
    return json.loads(paths["merge_json"].read_text(encoding="utf-8"))


def run_confirmation(paths: dict[str, Path]) -> dict[str, Any]:
    run_command(
        [
            "scripts/audit_label_noise_mechanism_confirmation.py",
            "--packet",
            str(paths["reviewed"]),
            "--out-json",
            str(paths["confirm_json"]),
            "--out-md",
            str(paths["confirm_md"]),
        ]
    )
    return json.loads(paths["confirm_json"].read_text(encoding="utf-8"))


def run_intake(source: dict[str, Path], returned: dict[str, Path]) -> dict[str, Any]:
    run_command(
        [
            "scripts/audit_label_noise_returned_review_intake.py",
            "--source-visual",
            str(source["visual"]),
            "--source-mechanism",
            str(source["mechanism"]),
            "--visual",
            str(returned["visual"]),
            "--mechanism",
            str(returned["mechanism"]),
            "--out-json",
            str(returned["intake_json"]),
            "--out-md",
            str(returned["intake_md"]),
        ]
    )
    return json.loads(returned["intake_json"].read_text(encoding="utf-8"))


def main() -> None:
    if MAIN_REVIEWED_PACKET.exists():
        raise AssertionError(f"Main reviewed packet already exists: {MAIN_REVIEWED_PACKET}")

    with tempfile.TemporaryDirectory(prefix="calibneed_review_gate_") as tmp:
        tmp_path = Path(tmp)

        empty = write_fixture(tmp_path, "empty")
        empty_merge = run_merge(empty)
        assert empty_merge["status"] == "merge_blocked_incomplete_or_invalid_review"
        assert empty_merge["merge_ready"] is False
        assert not empty["reviewed"].exists()

        invalid = write_fixture(tmp_path, "invalid")
        invalid_merge = run_merge(invalid)
        assert invalid_merge["status"] == "merge_blocked_incomplete_or_invalid_review"
        assert invalid_merge["merge_ready"] is False
        assert not invalid["reviewed"].exists()

        tampered = write_fixture(tmp_path, "tampered_context")
        tampered_merge = run_merge(tampered)
        assert tampered_merge["status"] == "merge_blocked_incomplete_or_invalid_review"
        assert tampered_merge["merge_ready"] is False
        assert tampered_merge["integrity"]["mechanism_immutable_drift"]["drift_rows"] > 0
        assert not tampered["reviewed"].exists()

        source = write_fixture(tmp_path, "source")
        missing_returned = write_fixture(tmp_path, "missing_returned")
        missing_returned["visual"].unlink()
        missing_returned["mechanism"].unlink()
        missing_intake = run_intake(source, missing_returned)
        assert missing_intake["status"] == "awaiting_returned_independent_review"
        assert missing_intake["decision"]["ready_for_merge_gate"] is False

        invalid_intake = run_intake(source, invalid)
        assert invalid_intake["status"] == "returned_review_blocked"
        assert invalid_intake["decision"]["ready_for_merge_gate"] is False
        assert invalid_intake["checks"]["invalid_values"]["mechanism.independent_mechanism_label"]

        tampered_intake = run_intake(source, tampered)
        assert tampered_intake["status"] == "returned_review_blocked"
        assert tampered_intake["decision"]["ready_for_merge_gate"] is False
        assert tampered_intake["checks"]["mechanism_immutable_drift"]["drift_rows"] > 0

        complete = write_fixture(tmp_path, "complete")
        complete_intake = run_intake(source, complete)
        assert complete_intake["status"] == "returned_review_ready_for_merge_gate"
        assert complete_intake["decision"]["ready_for_merge_gate"] is True

        complete_merge = run_merge(complete)
        assert complete_merge["status"] == "merge_ready_reviewed_packet_written"
        assert complete_merge["merge_ready"] is True
        assert complete["reviewed"].exists()

        complete_confirmation = run_confirmation(complete)
        assert complete_confirmation["status"] == "independent_confirmation_ready_diagnostic_only"
        assert complete_confirmation["decision"]["independent_confirmation_ready"] is True
        assert complete_confirmation["decision"]["can_start_gate"] is False
        assert complete_confirmation["decision"]["can_claim_label_distribution_fixed"] is False

    if MAIN_REVIEWED_PACKET.exists():
        raise AssertionError(f"Self-test polluted the main reviewed packet: {MAIN_REVIEWED_PACKET}")

    report = {
        "schema_version": "calibneed.label_noise_review_pipeline_selftest.v1",
        "protocol_version": "v1.8",
        "status": "passed",
        "online_boundary": {
            "uses_temporary_fixture_only": True,
            "does_not_write_main_reviewed_packet": True,
            "does_not_change_main_label_table": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_release_gate": True,
        },
        "scenarios": {
            "empty_review_blocked": True,
            "invalid_review_blocked": True,
            "tampered_context_blocked": True,
            "missing_returned_review_intake_waits": True,
            "invalid_returned_review_intake_blocked": True,
            "tampered_returned_review_intake_blocked": True,
            "complete_returned_review_intake_ready": True,
            "complete_review_can_merge": True,
            "complete_review_confirmation_is_diagnostic_only": True,
        },
        "decision": {
            "can_start_gate": False,
            "can_claim_label_distribution_fixed": False,
            "main_reviewed_packet_exists": False,
        },
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    OUT_MD.write_text(
        "\n".join(
            [
                "# Label-noise review pipeline self-test",
                "",
                "- status: passed",
                "- empty review blocked: true",
                "- invalid enum review blocked: true",
                "- tampered context review blocked: true",
                "- returned-review intake waits for missing returned files: true",
                "- returned-review intake blocks invalid enum values: true",
                "- returned-review intake blocks tampered context columns: true",
                "- returned-review intake accepts a complete fixture for merge-gate validation: true",
                "- complete fixture review reaches diagnostic-only confirmation: true",
                "- main reviewed packet exists after self-test: false",
                "",
                "Boundary: this self-test uses temporary fixture files only. It does not create the main reviewed packet, change labels, train Gate, select thresholds, or release the Evid-A blocker.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
