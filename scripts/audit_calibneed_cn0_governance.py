#!/usr/bin/env python3
"""Audit CalibNeed workspace governance markers."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
REPORT = OUTPUTS / "calibneed_cn0_workspace_governance_audit.json"

REQUIRED_ROOT_FILES = ["README.md", "artifact_index.md", "worklog.md", "AGENTS.md"]
ALLOWED_ROOT_INFRA_FILES = [".gitignore"]
REQUIRED_DOCS = [
    "docs/calibneed_problem_definition.md",
    "docs/calibneed_information_boundary.md",
    "docs/calibneed_claim_evidence_map.md",
    "docs/calibneed_cn1e_evid_plus_protocol.md",
    "docs/calibneed_cn1e_mat1_feature_materialization.md",
    "docs/calibneed_cn1e_mat2_final_evidence_materialization.md",
    "docs/calibneed_cnraw0_raw_asset.md",
    "docs/calibneed_cnraw1_projection_edge.md",
    "docs/calibneed_cnraw2_detector_support.md",
]
REQUIRED_OUTPUTS = [
    "outputs/cn1_report.json",
    "outputs/cn2_obs_report.json",
    "outputs/cn1e_materialization_report.json",
    "outputs/cn2e_obs_plus_report.json",
    "outputs/cn1e_mat2_report.json",
    "outputs/cn2f_obs_report.json",
    "outputs/raw_asset_report.json",
    "outputs/raw_proj_report.json",
    "outputs/raw1_proj_sanity_report.json",
    "outputs/raw2_det_report.json",
]


def git_text(*args: str) -> str:
    try:
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True, stderr=subprocess.DEVNULL).strip()
    except subprocess.CalledProcessError:
        return ""


def exists(path: str) -> bool:
    return (ROOT / path).exists()


def read_json(path: str) -> dict[str, Any]:
    file_path = ROOT / path
    if not file_path.exists():
        return {}
    return json.loads(file_path.read_text(encoding="utf-8"))


def main() -> None:
    root_entries = sorted(item.name for item in ROOT.iterdir() if item.is_file())
    project_root_files = sorted(name for name in root_entries if name not in ALLOWED_ROOT_INFRA_FILES)
    root_file_ok = project_root_files == sorted(REQUIRED_ROOT_FILES)
    doc_status = {path: exists(path) for path in REQUIRED_DOCS}
    output_status = {path: exists(path) for path in REQUIRED_OUTPUTS}
    raw2 = read_json("outputs/raw2_det_report.json")

    checks = {
        "root_files_are_calibneed_only": root_file_ok,
        "required_docs_present": all(doc_status.values()),
        "required_outputs_present": all(output_status.values()),
        "project_name_is_calibneed": git_text("remote", "get-url", "origin").endswith("/CalibNeed.git"),
        "raw2_detector_blocker_preserved": raw2.get("result_level") == "DetSourceBlocked"
        and raw2.get("det_blocker") == "no_current_detector_prediction_cache",
    }

    payload = {
        "schema_version": "calibneed.cn0.workspace_governance.v2",
        "ready": all(checks.values()),
        "branch": git_text("branch", "--show-current"),
        "remote": git_text("remote", "get-url", "origin"),
        "root_files": root_entries,
        "project_root_files": project_root_files,
        "allowed_root_infra_files": ALLOWED_ROOT_INFRA_FILES,
        "docs": doc_status,
        "outputs": output_status,
        "checks": checks,
        "boundary": {
            "online_actions": ["trigger_calibration", "defer"],
            "trigger_training_started": False,
            "threshold_selected": False,
            "cn3_base_run": False,
            "cn4_gate_run": False,
            "benefit_compute_pareto_established": False,
        },
    }
    REPORT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
