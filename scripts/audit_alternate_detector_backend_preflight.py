#!/usr/bin/env python3
"""Audit protocol-safe alternate detector/backend options for CalibNeed v1.8."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "audit"
OUT.mkdir(parents=True, exist_ok=True)

DATA = Path("/home/jasongao/Data/CalibGuard")
CALIBGUARD = Path("/home/jasongao/Study/CalibGuard")

REPORT_JSON = OUT / "alternate_detector_backend_preflight.json"
REPORT_MD = OUT / "alternate_detector_backend_preflight.md"


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def exists(path: Path) -> dict[str, Any]:
    return {"path": str(path), "exists": path.exists()}


def main() -> None:
    mv2d_old = read_json(CALIBGUARD / "outputs" / "stage20a_mv2d_output_sensitivity_smoke_report.json")
    candidates = {
        "bevfusion_openpcdet": {
            "role": "current primary camera_lidar_detector",
            "checkpoint": exists(DATA / "checkpoints" / "openpcdet_bevfusion" / "openpcdet-bevfusion.pth"),
            "status": "already_used_in_calibneed_v1_8",
            "protocol_note": "This is the current DET_A path, so it is not an alternate detector diagnostic.",
        },
        "transfusion_lidar": {
            "role": "lidar_only_control",
            "checkpoint": exists(DATA / "checkpoints" / "openpcdet_transfusion" / "transfusion_lidar.pth"),
            "status": "control_only_not_labelgen_alternate",
            "protocol_note": "LiDAR-only inference does not use camera-LiDAR extrinsic and cannot replace a calibration-sensitive detector for LabelGen.",
        },
        "mv2d": {
            "role": "candidate_camera_lidar_detector_diagnostic",
            "checkpoint": exists(DATA / "checkpoints" / "mv2d" / "mv2d_t_r50_two_frames_ep72.pth"),
            "repo": exists(CALIBGUARD / "external" / "MV2D"),
            "config": exists(CALIBGUARD / "external" / "MV2D" / "configs" / "mv2d" / "exp" / "mv2d_r50_frcnn_two_frames_1408x512_ep72.py"),
            "status": "candidate_but_not_calibneed_ready",
            "protocol_note": "MV2D has a repo and checkpoint, but CalibNeed v1.8 still needs a current-T0 info package, inference parser, and detector-cache schema audit before it can be used.",
            "prior_calibguard_smoke": {
                "source": str(CALIBGUARD / "outputs" / "stage20a_mv2d_output_sensitivity_smoke_report.json"),
                "ready": mv2d_old.get("ready"),
                "input_contract_passed": mv2d_old.get("input_contract_passed"),
                "runtime_blocker": mv2d_old.get("runtime", {}).get("blocker"),
                "completed_all_conditions": mv2d_old.get("runtime", {}).get("completed_all_conditions"),
                "reuse_boundary": "CalibGuard Stage20-A is not CalibNeed v1.8 evidence; use it only as engineering risk context.",
            },
        },
        "third_calibration_backend": {
            "role": "alternate_calibration_backend",
            "status": "none_ready_beyond_bevcalib_i2pnet",
            "protocol_note": "BEVCalib and I2PNet same-protocol labels already exist; no third backend with CalibNeed T0 adapter and parser is ready locally.",
        },
    }
    report = {
        "schema_version": "calibneed.alternate_detector_backend_preflight.v1",
        "protocol_version": "v1.8",
        "status": "diagnostic_preflight_only",
        "online_boundary": {
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
            "does_not_release_gate": True,
        },
        "candidates": candidates,
        "decision": {
            "safe_next_detector_diagnostic": "mv2d_current_t0_prepare_only",
            "why": "MV2D is the only located camera-LiDAR detector candidate beyond current BEVFusion; TransFusion-LiDAR is control-only.",
            "blockers_before_use_as_evidence": [
                "Build a CalibNeed current-T0 MV2D info package for a tiny sample subset.",
                "Verify MV2D runtime in the local environment without reusing CalibGuard Stage20 outputs as evidence.",
                "Parse predictions into the same detector-cache schema used by LabelGen.",
                "Run detector-cache leakage audit: no T_ref, delta truth, GT labels, backend output, or post-calibration outcome columns.",
                "Treat any result as diagnostic-only until strict label distribution and observability pass.",
            ],
        },
    }
    REPORT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    REPORT_MD.write_text(
        "\n".join(
            [
                "# Alternate Detector/Backend Preflight",
                "",
                f"- status: `{report['status']}`",
                "- BEVFusion/OpenPCDet: current primary detector, not an alternate diagnostic.",
                "- TransFusion-LiDAR: valid control only; not calibration-sensitive.",
                "- MV2D: repo/checkpoint/config found, but not CalibNeed-ready until current-T0 package, runtime, parser, and leakage audit exist.",
                "- Third calibration backend: none ready beyond BEVCalib and I2PNet.",
                "",
                "Boundary: this preflight does not train a trigger, select a threshold, change the main label table, create online features, or release Gate.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"status": report["status"], "safe_next_detector_diagnostic": report["decision"]["safe_next_detector_diagnostic"]}, indent=2))


if __name__ == "__main__":
    main()
