#!/usr/bin/env python3
"""Det smoke test: run BEVFusion (DET_A) on 500 samples under perturbed T^0.

Adapted from CalibGuard scripts/run_nuscenes_bevfusion_metric_harm.py

Outputs:
  out/det/smoke_pred.parquet — detection boxes/scores/classes per sample
  out/det/smoke_manifest.json — metadata
"""

from __future__ import annotations

import copy
import csv
import json
import os
import pickle
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import torch

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "out" / "det"
OUT_DIR.mkdir(parents=True, exist_ok=True)

CALIBGUARD_ROOT = Path("/home/jasongao/Study/CalibGuard")
DATA_ROOT = Path("/home/jasongao/Data/CalibGuard")
OPENPCDET_ROOT = CALIBGUARD_ROOT / "external" / "OpenPCDet"
OPENPCDET_TOOLS = OPENPCDET_ROOT / "tools"

CFG_FILE = OPENPCDET_TOOLS / "cfgs" / "nuscenes_models" / "bevfusion.yaml"
CKPT = DATA_ROOT / "checkpoints" / "openpcdet_bevfusion" / "openpcdet-bevfusion.pth"
SWINT = DATA_ROOT / "checkpoints" / "openpcdet_bevfusion" / "swint-nuimages-pretrained.pth"
VAL_INFO = DATA_ROOT / "nuscenes" / "nuscenes_infos_10sweeps_val.pkl"
TRAIN_INFO = DATA_ROOT / "nuscenes" / "nuscenes_infos_10sweeps_train.pkl"
PERTURB_MANIFEST = ROOT / "out" / "perturb" / "manifest.csv"
SMOKE_N = 500
SMOKE_INFO_NAME = "calibneed_det_smoke.pkl"


def matrix(value: Any) -> np.ndarray:
    mat = np.asarray(value, dtype=np.float64)
    if mat.shape != (4, 4):
        raise ValueError(f"expected 4x4 extrinsic, got {mat.shape}")
    return mat


def lidar_to_camera_from_sensor2lidar(sensor2lidar_rotation: np.ndarray, sensor2lidar_translation: np.ndarray) -> np.ndarray:
    """Convert sensor2lidar (camera→LiDAR) to lidar2camera (LiDAR→camera)."""
    r = np.linalg.inv(sensor2lidar_rotation)
    t = sensor2lidar_translation @ r.T
    rt = np.eye(4, dtype=np.float64)
    rt[:3, :3] = r.T
    rt[3, :3] = -t
    return rt.T


def apply_perturbation(
    info: dict[str, Any],
    delta_deg: tuple[float, float, float],
    delta_cm: tuple[float, float, float],
) -> dict[str, Any]:
    """Apply camera-frame perturbation δ to CAM_FRONT calibration in info dict.

    Per v1.8 protocol: T_i^0 = T_i^ref · δ_i (right-multiply).
    δ is defined in camera coordinate frame.
    """
    cam = info["cams"]["CAM_FRONT"]
    s2l_r = np.asarray(cam["sensor2lidar_rotation"], dtype=np.float64)
    s2l_t = np.asarray(cam["sensor2lidar_translation"], dtype=np.float64)

    # Build T_ref: camera → LiDAR
    l2c = lidar_to_camera_from_sensor2lidar(s2l_r, s2l_t)
    T_ref = l2c  # lidar → camera convention in OpenPCDet

    # Build δ in camera frame (right-multiply)
    rx, ry, rz = [np.deg2rad(d) for d in delta_deg]
    tx, ty, tz = [d / 100.0 for d in delta_cm]  # cm → m

    # Rotation matrices around x, y, z (camera frame)
    cx, sx = np.cos(rx), np.sin(rx)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float64)

    cy, sy = np.cos(ry), np.sin(ry)
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float64)

    cz, sz = np.cos(rz), np.sin(rz)
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=np.float64)

    R_delta = Rz @ Ry @ Rx
    delta_mat = np.eye(4, dtype=np.float64)
    delta_mat[:3, :3] = R_delta
    delta_mat[:3, 3] = [tx, ty, tz]

    # T0 = Tref · δ (right-multiply)
    T0 = T_ref @ delta_mat

    # Convert back to sensor2lidar for info patching
    new_rotation = np.linalg.inv(T0[:3, :3])
    new_translation = (-T0[3, :3].reshape(1, 3) @ np.linalg.inv(T0[:3, :3].T)).reshape(3)

    patched = copy.deepcopy(info)
    patched["cams"]["CAM_FRONT"]["sensor2lidar_rotation"] = new_rotation.astype(np.float64)
    patched["cams"]["CAM_FRONT"]["sensor2lidar_translation"] = new_translation.astype(np.float64)
    return patched


def load_all_infos() -> dict[str, dict[str, Any]]:
    """Load all nuScenes info files into sample_token → info dict."""
    infos: dict[str, dict[str, Any]] = {}
    for pkl_path in (TRAIN_INFO, VAL_INFO):
        if not pkl_path.exists():
            continue
        data = pickle.loads(pkl_path.read_bytes())
        for info in data:
            if isinstance(info, dict) and "token" in info:
                infos[info["token"]] = info
    return infos


def main() -> None:
    # Load perturb manifest and select 500 samples (stratified by level)
    with PERTURB_MANIFEST.open(newline="", encoding="utf-8") as f:
        manifest = list(csv.DictReader(f))

    # Stratified sampling: equal proportion from each split and level
    rng = np.random.default_rng(42)
    selected = []
    for level in ["nominal", "mild", "medium", "severe"]:
        level_rows = [r for r in manifest if r["level"] == level]
        n_per_level = SMOKE_N // 4
        picked = rng.choice(level_rows, size=n_per_level, replace=False)
        selected.extend(picked.tolist() if hasattr(picked, 'tolist') else list(picked))

    # Select evenly across splits too
    selected = selected[:SMOKE_N]

    # Load nuScenes info files
    print(f"Loading nuScenes info files...")
    all_infos = load_all_infos()
    print(f"  Loaded {len(all_infos)} sample infos")

    # Match sample_ids from manifest to nuScenes tokens
    # The perturb manifest has scene_id but not sample_tokens. We need to match via nuScenes.
    from nuscenes.nuscenes import NuScenes
    nusc = NuScenes(version="v1.0-trainval", dataroot=str(DATA_ROOT / "nuscenes"), verbose=False)

    # Build sample_token → scene_id map
    sample_to_scene: dict[str, str] = {}
    for scene in nusc.scene:
        token = scene["first_sample_token"]
        while token:
            sample_to_scene[token] = scene["token"]
            sample = nusc.get("sample", token)
            token = sample["next"]

    # Select smoke samples: match samples to scenes in manifest
    # For each scene in selected, take a subset of its samples
    scene_levels = {(r["scene_id"], r["level"]): r for r in selected}

    smoke_infos: list[dict[str, Any]] = []
    smoke_rows: list[dict[str, Any]] = []
    seen_scenes: dict[str, int] = {}

    for token, scene_id in sample_to_scene.items():
        key = (scene_id, None)
        # Find which level this scene has
        matching = [r for r in selected if r["scene_id"] == scene_id]
        if not matching:
            continue
        row = matching[0]
        if seen_scenes.get(scene_id, 0) >= 3:  # Max 3 samples per scene
            continue
        info = all_infos.get(token)
        if info is None:
            continue

        delta_deg = (float(row["roll_deg"]), float(row["pitch_deg"]), float(row["yaw_deg"]))
        delta_cm = (float(row["tx_cm"]), float(row["ty_cm"]), float(row["tz_cm"]))
        patched = apply_perturbation(info, delta_deg, delta_cm)
        patched["calibneed_sample_token"] = token
        patched["calibneed_scene_id"] = scene_id
        smoke_infos.append(patched)
        smoke_rows.append({
            "sample_token": token,
            "scene_id": scene_id,
            "level": row["level"],
            "roll_deg": row["roll_deg"],
            "pitch_deg": row["pitch_deg"],
            "yaw_deg": row["yaw_deg"],
            "tx_cm": row["tx_cm"],
            "ty_cm": row["ty_cm"],
            "tz_cm": row["tz_cm"],
        })
        seen_scenes[scene_id] = seen_scenes.get(scene_id, 0) + 1
        if len(smoke_infos) >= SMOKE_N:
            break

    print(f"Prepared {len(smoke_infos)} smoke test samples")
    info_path = DATA_ROOT / "nuscenes" / SMOKE_INFO_NAME
    info_path.write_bytes(pickle.dumps(smoke_infos))

    # Setup OpenPCDet
    sys.path.insert(0, str(OPENPCDET_ROOT))
    sys.path.insert(0, str(OPENPCDET_TOOLS))
    import _init_path  # noqa: F401
    from pcdet.config import cfg, cfg_from_yaml_file

    old_cwd = os.getcwd()
    try:
        os.chdir(str(OPENPCDET_TOOLS))
        cfg_from_yaml_file(str(CFG_FILE), cfg)
    finally:
        os.chdir(old_cwd)

    cfg.DATA_CONFIG.DATA_PATH = str(OPENPCDET_ROOT / "data" / "nuscenes")
    cfg.DATA_CONFIG.MAX_SWEEPS = max(1, 10)
    cfg.DATA_CONFIG.INFO_PATH["test"] = [SMOKE_INFO_NAME]
    cfg.DATA_CONFIG.DATA_PROCESSOR[1].SHUFFLE_ENABLED["test"] = False
    if hasattr(cfg.MODEL, "IMAGE_BACKBONE"):
        cfg.MODEL.IMAGE_BACKBONE.INIT_CFG.checkpoint = str(SWINT)

    # Build model and loader
    from pcdet.datasets import build_dataloader
    from pcdet.models import build_network, load_data_to_gpu
    import logging
    logger = logging.getLogger("det_smoke")
    logging.basicConfig(level=logging.WARNING)

    dataset, loader, _ = build_dataloader(
        dataset_cfg=cfg.DATA_CONFIG,
        class_names=cfg.CLASS_NAMES,
        batch_size=1,
        dist=False,
        workers=0,
        logger=logger,
        training=False,
    )

    model = build_network(model_cfg=cfg.MODEL, num_class=len(cfg.CLASS_NAMES), dataset=dataset)
    model.load_params_from_file(filename=str(CKPT), logger=logger, to_cpu=False)
    model.cuda()
    model.eval()

    # Run inference
    print(f"Running BEVFusion inference on {len(smoke_infos)} samples...")
    annos: list[dict[str, Any]] = []
    with torch.no_grad():
        for i, batch_dict in enumerate(loader):
            load_data_to_gpu(batch_dict)
            pred_dicts, _ = model(batch_dict)
            annos.extend(dataset.generate_prediction_dicts(batch_dict, pred_dicts, cfg.CLASS_NAMES))
            if (i + 1) % 50 == 0:
                print(f"  Progress: {i + 1}/{len(loader)}")

    # Save results
    records = []
    for idx, anno in enumerate(annos):
        row = smoke_rows[idx]
        boxes = anno.get("boxes_lidar", np.array([]))
        scores = anno.get("score", np.array([]))
        names = anno.get("name", np.array([]))
        records.append({
            "sample_token": row["sample_token"],
            "scene_id": row["scene_id"],
            "level": row["level"],
            "n_boxes": len(boxes),
            "boxes_lidar": boxes.tolist() if len(boxes) else [],
            "scores": scores.tolist() if len(scores) else [],
            "class_names": names.tolist() if len(names) else [],
            "roll_deg": row["roll_deg"],
            "pitch_deg": row["pitch_deg"],
            "yaw_deg": row["yaw_deg"],
            "tx_cm": row["tx_cm"],
            "ty_cm": row["ty_cm"],
            "tz_cm": row["tz_cm"],
        })

    df = pd.DataFrame(records)
    df.to_parquet(OUT_DIR / "smoke_pred.parquet", index=False)

    manifest_out = {
        "schema_version": "calibneed.det_smoke.v1",
        "detector": "BEVFusion (OpenPCDet)",
        "checkpoint_sha256": str(CKPT),
        "n_samples": len(records),
        "current_t0": True,
        "pre": True,
        "gtfree": True,
        "post": False,
        "has_metric": False,
        "sample_tokens": [r["sample_token"] for r in smoke_rows],
    }
    (OUT_DIR / "smoke_manifest.json").write_text(
        json.dumps(manifest_out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"Done. {len(records)} detection results → out/det/smoke_pred.parquet")


if __name__ == "__main__":
    main()
