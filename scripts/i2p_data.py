#!/usr/bin/env python3
"""Prepare an I2PNet test split whose initial transform is the current calibration.

I2PNet's nuScenes loader always applies an internal deterministic transform
``Pr`` before inference:

    init_extrinsic = Pr @ Tr

The backend must receive the already-materialized current
extrinsic T0.  This script writes a custom I2PNet split where

    Tr_for_loader = inv(Pr) @ T0

so the loader reconstructs ``init_extrinsic == T0`` without exposing GT,
delta truth, or post-calibration information to the backend.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import pickle
import random
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from geometry import cam2lidar_to_lidar2cam, patch_cam_front_with_t0, sensor2lidar_to_cam2lidar
from paths import DATA_ROOT, I2PNET_ROOT, NUSCENES_ROOT

ROOT = Path(__file__).resolve().parents[1]
NUSCENES = NUSCENES_ROOT
I2PNET_SPLIT = I2PNET_ROOT / "nuScenes_datasplit" / "test_dataset_randominfo_proj_day.list"
I2PNET_DATA_ROOT = DATA_ROOT / "I2PNet" / "nuscenes_root"
OUT_DIR = ROOT / "out" / "i2p"
OUT_DIR.mkdir(parents=True, exist_ok=True)

DET_PRED = ROOT / "out" / "detection" / "predictions.parquet"
PERTURB_MANIFEST = ROOT / "out" / "perturb" / "manifest.csv"
INFO_FILES = (NUSCENES / "nuscenes_infos_10sweeps_train.pkl", NUSCENES / "nuscenes_infos_10sweeps_val.pkl")
DEFAULT_SPLIT = OUT_DIR / "split.list"
DEFAULT_MANIFEST = OUT_DIR / "manifest.csv"
DEFAULT_REPORT = OUT_DIR / "report.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--det-pred", type=Path, default=DET_PRED)
    parser.add_argument("--split-out", type=Path, default=DEFAULT_SPLIT)
    parser.add_argument("--manifest-out", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--report-out", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--eval-seed", type=int, default=0)
    parser.add_argument("--max-samples", type=int, default=0, help="0 means all rows in det cache order")
    parser.add_argument("--install", action="store_true", help="Install the generated split into I2PNet's fixed test split path")
    return parser.parse_args()


def angles2rotation_matrix(angles: list[float]) -> np.ndarray:
    rx = np.array([[1, 0, 0], [0, np.cos(angles[0]), -np.sin(angles[0])], [0, np.sin(angles[0]), np.cos(angles[0])]])
    ry = np.array([[np.cos(angles[1]), 0, np.sin(angles[1])], [0, 1, 0], [-np.sin(angles[1]), 0, np.cos(angles[1])]])
    rz = np.array([[np.cos(angles[2]), -np.sin(angles[2]), 0], [np.sin(angles[2]), np.cos(angles[2]), 0], [0, 0, 1]])
    return rz @ ry @ rx


def i2pnet_pr() -> np.ndarray:
    # Mirrors I2PNet nuScenesLoader defaults in test mode.
    t = [random.uniform(-10.0, 10.0), random.uniform(-0.0, 0.0), random.uniform(-10.0, 10.0)]
    angles = [random.uniform(-0.0, 0.0), random.uniform(-(2.0 * math.pi), 2.0 * math.pi), random.uniform(-0.0, 0.0)]
    pr = np.eye(4, dtype=np.float64)
    pr[:3, :3] = angles2rotation_matrix(angles)
    pr[:3, 3] = t
    return pr


def load_infos() -> dict[str, dict[str, Any]]:
    infos: dict[str, dict[str, Any]] = {}
    for info_file in INFO_FILES:
        for info in pickle.loads(info_file.read_bytes()):
            if isinstance(info, dict) and info.get("token"):
                infos[str(info["token"])] = info
    return infos


def load_perturbations() -> dict[str, dict[str, str]]:
    with PERTURB_MANIFEST.open(newline="", encoding="utf-8") as handle:
        return {row["scene_id"]: row for row in csv.DictReader(handle)}


def ensure_link(path: Path, target: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink() and Path(path.readlink()) == target:
        return "ok"
    if path.exists() and not path.is_symlink():
        return "exists_not_symlink"
    if path.is_symlink():
        path.unlink()
    path.symlink_to(target, target_is_directory=True)
    return "created"


def install_split(split_out: Path) -> str:
    I2PNET_SPLIT.parent.mkdir(parents=True, exist_ok=True)
    I2PNET_SPLIT.write_bytes(split_out.read_bytes())
    return str(I2PNET_SPLIT)


def main() -> None:
    args = parse_args()
    det = pd.read_parquet(args.det_pred)
    if args.max_samples > 0:
        det = det.head(args.max_samples)
    infos = load_infos()
    perturbations = load_perturbations()
    random.seed(args.eval_seed)

    split_rows = []
    manifest_rows = []
    failures = []
    max_init_abs_error = 0.0

    for row_index, row in enumerate(det.itertuples(index=False)):
        token = str(row.sample_token)
        source_info = infos.get(token)
        perturbation = perturbations.get(str(row.scene_id))
        if source_info is None or perturbation is None:
            failures.append(f"missing source info or perturbation for {token}")
            continue
        delta_deg = tuple(float(perturbation[name]) for name in ("roll_deg", "pitch_deg", "yaw_deg"))
        delta_cm = tuple(float(perturbation[name]) for name in ("tx_cm", "ty_cm", "tz_cm"))
        info = patch_cam_front_with_t0(source_info, delta_deg, delta_cm)
        cam = info["cams"]["CAM_FRONT"]
        t0_cam2lidar = sensor2lidar_to_cam2lidar(cam["sensor2lidar_rotation"], cam["sensor2lidar_translation"])
        t0_lidar2cam = cam2lidar_to_lidar2cam(t0_cam2lidar)
        pr = i2pnet_pr()
        tr_for_loader = np.linalg.inv(pr) @ t0_lidar2cam
        reconstructed_init = pr @ tr_for_loader
        init_abs_error = float(np.max(np.abs(reconstructed_init - t0_lidar2cam)))
        max_init_abs_error = max(max_init_abs_error, init_abs_error)
        if init_abs_error > 1e-8:
            failures.append(f"init reconstruction error {init_abs_error:.3e} for {token}")
        split_rows.append(
            (
                (info["lidar_path"], cam["data_path"]),
                np.asarray(cam["camera_intrinsics"], dtype=np.float32),
                tr_for_loader.astype(np.float32),
                False,
            )
        )
        manifest_rows.append(
            {
                "row_index": row_index,
                "sample_token": token,
                "scene_id": str(row.scene_id),
                "lidar_path": info["lidar_path"],
                "cam_front_path": cam["data_path"],
                "eval_seed": args.eval_seed,
                "pr_flat": " ".join(f"{v:.9g}" for v in pr.reshape(-1)),
                "t0_lidar2cam_flat": " ".join(f"{v:.9g}" for v in t0_lidar2cam.reshape(-1)),
                "tr_for_loader_flat": " ".join(f"{v:.9g}" for v in tr_for_loader.reshape(-1)),
                "init_abs_error": f"{init_abs_error:.12g}",
            }
        )

    args.split_out.parent.mkdir(parents=True, exist_ok=True)
    with args.split_out.open("wb") as handle:
        pickle.dump(split_rows, handle, protocol=pickle.HIGHEST_PROTOCOL)
    with args.manifest_out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(manifest_rows[0]) if manifest_rows else ["row_index"])
        writer.writeheader()
        writer.writerows(manifest_rows)

    link_state = {
        "trainval": ensure_link(I2PNET_DATA_ROOT / "trainval", NUSCENES),
        "test": ensure_link(I2PNET_DATA_ROOT / "test", NUSCENES),
    }
    installed_to = install_split(args.split_out) if args.install else None
    report = {
        "schema_version": "calibneed.i2p_split.v1",
        "ready": bool(split_rows) and not failures,
        "n_rows": len(split_rows),
        "det_prediction_file": str(args.det_pred.relative_to(ROOT)),
        "split_out": str(args.split_out.relative_to(ROOT)),
        "manifest_out": str(args.manifest_out.relative_to(ROOT)),
        "eval_seed": args.eval_seed,
        "requires_i2pnet_num_workers": 0,
        "requires_i2pnet_shuffle": False,
        "compensation_rule": "Tr_for_loader = inv(Pr) @ T0_lidar_to_camera, so I2PNet init_extrinsic = T0",
        "max_init_abs_error": max_init_abs_error,
        "backend_input_contains_reference_or_labels": False,
        "installed_to": installed_to,
        "i2pnet_data_root": str(I2PNET_DATA_ROOT),
        "link_state": link_state,
        "next_command": (
            "cd $CALIBNEED_I2PNET_ROOT && "
            "PYTHONPATH=src/projectPN/fused_conv_select:$PYTHONPATH "
            "python evaluation_proj.py --batch_size 4 --num_workers 0 --gpu 0 "
            "--dataset nus_corr_nolidar "
            "--log_dir $CALIBNEED_DATA_ROOT/checkpoints/i2pnet/nus_large/log_nus_corr_proj_raw_xyzcenter "
            "--checkpoint_path model_rotation_best.pt --network modellearn_proj_center "
            "--modelcfg config_proj_lidarcenter_nus --rot_test 10 --eval_seed "
            f"{args.eval_seed}"
        ),
        "prediction_parser": "python scripts/i2p_result.py",
        "failures": failures,
    }
    args.report_out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"ready": report["ready"], "n_rows": len(split_rows), "max_init_abs_error": max_init_abs_error, "failures": failures[:5]}, indent=2))
    if not report["ready"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
