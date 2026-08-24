#!/usr/bin/env python3
"""Prepare a tiny CalibNeed current-T0 MV2D package without running inference."""

from __future__ import annotations

import copy
import csv
import json
import pickle
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "det" / "mv2d_current_t0_tiny"
OUT.mkdir(parents=True, exist_ok=True)

DATA = Path("/home/jasongao/Data/CalibGuard")
NUSCENES = DATA / "nuscenes"
CALIBGUARD = Path("/home/jasongao/Study/CalibGuard")
MV2D_ROOT = CALIBGUARD / "external" / "MV2D"
MV2D_CONFIG = MV2D_ROOT / "configs" / "mv2d" / "exp" / "mv2d_r50_frcnn_two_frames_1408x512_ep72.py"
MV2D_CKPT = DATA / "checkpoints" / "mv2d" / "mv2d_t_r50_two_frames_ep72.pth"

INFO_CACHES = [
    NUSCENES / "calibneed_det_2k_T0.pkl",
    NUSCENES / "calibneed_targeted_harmful_T0.pkl",
]
VISUAL_REVIEW = ROOT / "out" / "labelgen" / "discordant_decisive_visual_review" / "manual_annotation_initial_review.csv"

INFO_PKL = OUT / "mv2d_current_t0_tiny_infos.pkl"
COCO_JSON = OUT / "mv2d_current_t0_tiny_mono3d.coco.json"
CONFIG_PY = OUT / "mv2d_current_t0_tiny_config.py"
MANIFEST_CSV = OUT / "case_manifest.csv"
CONTRACT_CSV = OUT / "input_contract_audit.csv"
REPORT_JSON = OUT / "report.json"
AUDIT_MD = OUT / "audit.md"

CAMERAS = [
    "CAM_FRONT",
    "CAM_FRONT_RIGHT",
    "CAM_FRONT_LEFT",
    "CAM_BACK",
    "CAM_BACK_LEFT",
    "CAM_BACK_RIGHT",
]
CATEGORIES = [
    "car",
    "truck",
    "trailer",
    "bus",
    "construction_vehicle",
    "bicycle",
    "motorcycle",
    "pedestrian",
    "traffic_cone",
    "barrier",
]
FORBIDDEN_TOP_KEYS = {
    "gt_boxes",
    "gt_boxes_velocity",
    "gt_names",
    "gt_boxes_token",
    "num_lidar_pts",
    "num_radar_pts",
    "label",
    "label_bev",
    "label_i2p",
    "reason_bev",
    "reason_i2p",
    "offline_label",
    "T_ref",
    "T_prop",
    "Tb",
    "delta",
    "DeltaH",
}


def load_infos() -> dict[str, dict[str, Any]]:
    infos: dict[str, dict[str, Any]] = {}
    for path in INFO_CACHES:
        for row in pickle.loads(path.read_bytes()):
            token = str(row.get("token", row.get("calibneed_token", "")))
            if token:
                infos[token] = row
    return infos


def normalize_path(value: str) -> str:
    path = Path(value)
    return str(path if path.is_absolute() else NUSCENES / path)


def intrinsic4(cam_info: dict[str, Any]) -> np.ndarray:
    intrinsic = cam_info.get("cam_intrinsic", cam_info.get("camera_intrinsics"))
    arr = np.asarray(intrinsic, dtype=np.float64)
    out = np.eye(4, dtype=np.float64)
    out[:3, :3] = arr
    return out


def lidar_to_cam_from_sensor2lidar(cam_info: dict[str, Any]) -> np.ndarray:
    sensor2lidar_rotation = np.asarray(cam_info["sensor2lidar_rotation"], dtype=np.float64)
    sensor2lidar_translation = np.asarray(cam_info["sensor2lidar_translation"], dtype=np.float64)
    lidar2camera_r = np.linalg.inv(sensor2lidar_rotation)
    lidar2camera_t = sensor2lidar_translation @ lidar2camera_r.T
    lidar2camera_rt = np.eye(4, dtype=np.float64)
    lidar2camera_rt[:3, :3] = lidar2camera_r.T
    lidar2camera_rt[3, :3] = -lidar2camera_t
    return lidar2camera_rt.T


def camera_payload(info: dict[str, Any], camera: str) -> dict[str, Any]:
    cam = copy.deepcopy(info["cams"][camera])
    cam["data_path"] = normalize_path(str(cam["data_path"]))
    if "cam_intrinsic" not in cam and "camera_intrinsics" in cam:
        cam["cam_intrinsic"] = copy.deepcopy(cam["camera_intrinsics"])
    if "camera_intrinsics" not in cam and "cam_intrinsic" in cam:
        cam["camera_intrinsics"] = copy.deepcopy(cam["cam_intrinsic"])
    transform = lidar_to_cam_from_sensor2lidar(cam)
    k4 = intrinsic4(cam)
    cam["intrinsics"] = k4
    cam["extrinsics"] = transform.T
    cam["lidar2img"] = k4 @ transform
    return cam


def safe_info(info: dict[str, Any], case_index: int) -> dict[str, Any]:
    cams = {camera: camera_payload(info, camera) for camera in CAMERAS}
    return {
        "token": str(info["token"]),
        "lidar_path": normalize_path(str(info["lidar_path"])),
        "timestamp": copy.deepcopy(info.get("timestamp", 0)),
        "ref_from_car": copy.deepcopy(info.get("ref_from_car")),
        "car_from_global": copy.deepcopy(info.get("car_from_global")),
        "cams": cams,
        "sweeps": [
            {
                camera: {
                    key: copy.deepcopy(cams[camera][key])
                    for key in (
                        "data_path",
                        "type",
                        "sample_data_token",
                        "timestamp",
                        "sensor2lidar_rotation",
                        "sensor2lidar_translation",
                        "cam_intrinsic",
                        "intrinsics",
                        "extrinsics",
                        "lidar2img",
                    )
                    if key in cams[camera]
                }
                for camera in CAMERAS
            }
        ],
        "calibneed_mv2d_condition": "current_t0",
        "calibneed_prepare_only_case_index": int(case_index),
    }


def select_cases(infos: dict[str, dict[str, Any]], n: int = 8) -> pd.DataFrame:
    review = pd.read_csv(VISUAL_REVIEW)
    order = [
        "backend_effect_suppression",
        "effect_threshold_fragility",
        "low_power_boundary",
        "mixed_or_weak_boundary",
        "opposite_decisive_direction",
        "statistical_threshold_fragility",
        "two_of_three_fragility",
    ]
    parts = []
    seen: set[str] = set()
    for kind in order:
        rows = review[review["instability_type"] == kind]
        for _, row in rows.iterrows():
            token = str(row["sample_token"])
            if token in infos and token not in seen:
                parts.append(row)
                seen.add(token)
                break
    if len(parts) < n:
        for _, row in review.iterrows():
            token = str(row["sample_token"])
            if token in infos and token not in seen:
                parts.append(row)
                seen.add(token)
            if len(parts) >= n:
                break
    selected = pd.DataFrame(parts[:n]).reset_index(drop=True)
    selected.insert(0, "case_index", range(len(selected)))
    return selected


def write_coco_stub(path: Path, infos: list[dict[str, Any]]) -> None:
    images: list[dict[str, Any]] = []
    seen: set[str] = set()
    for info in infos:
        for camera in CAMERAS:
            cam = info["cams"][camera]
            image_id = str(cam.get("sample_data_token") or f"{info['token']}_{camera}")
            if image_id in seen:
                continue
            seen.add(image_id)
            images.append(
                {
                    "file_name": str(cam["data_path"]),
                    "id": image_id,
                    "token": info["token"],
                    "cam2ego_rotation": cam.get("sensor2ego_rotation", [1.0, 0.0, 0.0, 0.0]),
                    "cam2ego_translation": cam.get("sensor2ego_translation", [0.0, 0.0, 0.0]),
                    "ego2global_rotation": cam.get("ego2global_rotation", [1.0, 0.0, 0.0, 0.0]),
                    "ego2global_translation": cam.get("ego2global_translation", [0.0, 0.0, 0.0]),
                    "cam_intrinsic": np.asarray(cam["cam_intrinsic"], dtype=float).tolist(),
                    "width": 1600,
                    "height": 900,
                }
            )
    payload = {
        "images": images,
        "annotations": [],
        "categories": [{"id": i, "name": name} for i, name in enumerate(CATEGORIES)],
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_config() -> None:
    CONFIG_PY.write_text(
        "\n".join(
            [
                f"_base_ = ['{MV2D_CONFIG.as_posix()}']",
                "",
                "import sys",
                "import numpy as np",
                "sys.modules.setdefault('numpy._core', np.core)",
                "sys.modules.setdefault('numpy._core.multiarray', np.core.multiarray)",
                "sys.modules.setdefault('numpy._core.numeric', np.core.numeric)",
                "",
                f"data_root = '{NUSCENES.as_posix()}/'",
                "data = dict(",
                "    samples_per_gpu=1,",
                "    workers_per_gpu=0,",
                "    test_dataloader=dict(samples_per_gpu=1, workers_per_gpu=0, shuffle=False),",
                "    train=dict(ann_file=r'%s', ann_file_2d=r'%s', load_separate=False, test_mode=True),"
                % (INFO_PKL, COCO_JSON),
                "    val=dict(ann_file=r'%s', ann_file_2d=r'%s', load_separate=False, test_mode=True),"
                % (INFO_PKL, COCO_JSON),
                "    test=dict(ann_file=r'%s', ann_file_2d=r'%s', load_separate=False, test_mode=True),)"
                % (INFO_PKL, COCO_JSON),
                "gpu_ids = [0]",
                "load_from = None",
                "resume_from = None",
                "",
            ]
        ),
        encoding="utf-8",
    )


def flatten_keys(value: Any, prefix: str = "") -> set[str]:
    keys: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            full = f"{prefix}.{key}" if prefix else str(key)
            keys.add(full)
            keys |= flatten_keys(child, full)
    elif isinstance(value, list):
        for child in value[:3]:
            keys |= flatten_keys(child, prefix)
    return keys


def audit_infos(rows: list[dict[str, Any]], selected: pd.DataFrame) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    audit_rows: list[dict[str, Any]] = []
    forbidden_hits: dict[str, list[str]] = {}
    for info in rows:
        keys = flatten_keys(info)
        hits = sorted(
            key
            for key in keys
            if any(part in FORBIDDEN_TOP_KEYS or part.lower().startswith(("gt_", "label_")) for part in key.split("."))
        )
        if hits:
            forbidden_hits[str(info["token"])] = hits
        cam = info["cams"]["CAM_FRONT"]
        k4 = intrinsic4(cam)
        lidar2img = np.asarray(cam["lidar2img"], dtype=np.float64)
        extrinsics = np.asarray(cam["extrinsics"], dtype=np.float64)
        audit_rows.append(
            {
                "sample_token": info["token"],
                "condition": info["calibneed_mv2d_condition"],
                "has_forbidden_keys": bool(hits),
                "forbidden_keys": ";".join(hits),
                "six_camera_payload": set(info["cams"].keys()) == set(CAMERAS),
                "coco_annotations_empty": True,
                "cam_front_lidar2img_shape_ok": lidar2img.shape == (4, 4),
                "cam_front_intrinsics_shape_ok": k4.shape == (4, 4),
                "cam_front_extrinsics_shape_ok": extrinsics.shape == (4, 4),
                "sweep_camera_payload_available": bool(
                    info.get("sweeps")
                    and "CAM_FRONT" in info["sweeps"][0]
                    and all(key in info["sweeps"][0]["CAM_FRONT"] for key in ("lidar2img", "intrinsics", "extrinsics"))
                ),
            }
        )
    package_keys = set().union(*(flatten_keys(info) for info in rows))
    selected_cols = set(selected.columns)
    summary = {
        "n_rows": len(rows),
        "forbidden_package_keys": forbidden_hits,
        "package_forbidden_key_pass": not forbidden_hits,
        "selection_manifest_has_offline_review_columns": bool(
            selected_cols
            & {
                "instability_type",
                "label_bev",
                "label_i2p",
                "reason_bev",
                "reason_i2p",
                "manual_label_instability_explanation",
            }
        ),
        "selection_manifest_not_model_input": True,
        "package_key_count": len(package_keys),
    }
    return audit_rows, summary


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    infos_by_token = load_infos()
    selected = select_cases(infos_by_token)
    selected.to_csv(MANIFEST_CSV, index=False)
    package_rows = [safe_info(infos_by_token[str(row.sample_token)], int(row.case_index)) for row in selected.itertuples(index=False)]
    with INFO_PKL.open("wb") as handle:
        pickle.dump({"infos": package_rows, "metadata": {"version": "v1.0-trainval"}}, handle, protocol=pickle.HIGHEST_PROTOCOL)
    write_coco_stub(COCO_JSON, package_rows)
    write_config()
    audit_rows, summary = audit_infos(package_rows, selected)
    write_csv(CONTRACT_CSV, audit_rows)

    report = {
        "schema_version": "calibneed.mv2d_current_t0_tiny_prepare.v1",
        "protocol_version": "v1.8",
        "status": "prepare_only_no_inference",
        "online_boundary": {
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
            "does_not_release_gate": True,
            "does_not_run_detector_inference": True,
        },
        "mv2d": {
            "repo": str(MV2D_ROOT),
            "config": str(MV2D_CONFIG),
            "checkpoint": str(MV2D_CKPT),
            "repo_exists": MV2D_ROOT.exists(),
            "config_exists": MV2D_CONFIG.exists(),
            "checkpoint_exists": MV2D_CKPT.exists(),
        },
        "outputs": {
            "info_pkl": str(INFO_PKL.relative_to(ROOT)),
            "coco_json": str(COCO_JSON.relative_to(ROOT)),
            "config_py": str(CONFIG_PY.relative_to(ROOT)),
            "case_manifest": str(MANIFEST_CSV.relative_to(ROOT)),
            "input_contract_audit": str(CONTRACT_CSV.relative_to(ROOT)),
        },
        "summary": summary,
        "decision": {
            "ready_for_inference": bool(
                summary["package_forbidden_key_pass"]
                and MV2D_ROOT.exists()
                and MV2D_CONFIG.exists()
                and MV2D_CKPT.exists()
                and len(package_rows) > 0
            ),
            "evidence_status": "not_evidence_prepare_only",
            "next_step": "If no runtime probe report exists yet, run a tiny MV2D runtime probe after accepting the prepare-only boundary; never use this package itself as Gate evidence.",
        },
    }
    REPORT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    AUDIT_MD.write_text(
        "\n".join(
            [
                "# MV2D Current-T0 Tiny Prepare",
                "",
                f"- status: `{report['status']}`",
                f"- rows: `{summary['n_rows']}`",
                f"- package forbidden-key pass: `{summary['package_forbidden_key_pass']}`",
                f"- ready for tiny inference probe: `{report['decision']['ready_for_inference']}`",
                "",
                "Boundary: prepare-only. This step does not run detector inference, train a trigger, select a threshold, change the main label table, create online features, or release Gate.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"status": report["status"], "rows": summary["n_rows"], "forbidden_key_pass": summary["package_forbidden_key_pass"]}, indent=2))


if __name__ == "__main__":
    main()
