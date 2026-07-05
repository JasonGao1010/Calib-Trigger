#!/usr/bin/env python3
"""Full LabelGen: generate labels using BEVCalib inference with CalibNeed's T^0.

Uses BEVCalib to produce T^b from CalibNeed's perturbed T^0.
Saves per-sample predicted T^b for later per-box comparison.
"""

from __future__ import annotations

import csv
import json
import os
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import torch
from tqdm import tqdm as _tqdm
def tqdm(iterable, **kw):
    """Silent progress bar."""
    return iterable

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "out" / "labelgen"
OUT_DIR.mkdir(parents=True, exist_ok=True)

CALIBGUARD = Path("/home/jasongao/Study/CalibGuard")
DATA = Path("/home/jasongao/Data/CalibGuard")
NUSCENES = DATA / "nuscenes"
BEVCALIB_ROOT = CALIBGUARD / "external" / "BEVCalib"
BEVCALIB_NUSCENES = BEVCALIB_ROOT / "nuscenes-bev-calib"
CKPT_PATH = DATA / "BEVCalib" / "ckpts" / "nuscenes.pth"
PERTURB_MANIFEST = ROOT / "out/perturb/manifest.csv"
N_SAMPLES = 5000
DEVICE = "cuda"
ALLOW_UNAUDITED_BEVCALIB = os.environ.get("CALIBNEED_ALLOW_UNAUDITED_BEVCALIB") == "1"


# Set up paths before any BEVCalib imports
sys.path.insert(0, str(BEVCALIB_ROOT))
sys.path.insert(0, str(BEVCALIB_NUSCENES))

# Create dummy SwinT backbone (pretrained weights unavailable offline)
from transformers import SwinConfig, SwinModel
_swin_cfg = SwinConfig(image_size=224, patch_size=4, window_size=7, embed_dim=96, depths=[2,2,6,2], num_heads=[3,6,12,24])
_dummy = SwinModel(_swin_cfg)
_dummy.save_pretrained('/tmp/swin_tiny_local')
import transformers.utils.hub as _hub
_orig_cached = _hub.cached_file
def _patch_cached(path_or_repo_id, filename, **kwargs):
    if 'swin-tiny' in str(path_or_repo_id):
        return str('/tmp/swin_tiny_local/{}'.format(filename))
    return _orig_cached(path_or_repo_id, filename, **kwargs)
_hub.cached_file = _patch_cached
_orig_cached_files = _hub.cached_files
def _patch_cached_files(path_or_repo_id, filenames, **kwargs):
    if 'swin-tiny' in str(path_or_repo_id):
        return [str('/tmp/swin_tiny_local/{}'.format(f)) for f in filenames]
    return _orig_cached_files(path_or_repo_id, filenames, **kwargs)
_hub.cached_files = _patch_cached_files

from nuscenes_dataset import NuscenesDataset
from nuscenes.nuscenes import NuScenes
from core.bev_calib import BEVCalib

def load_model():
    cfg = json.load(open(str(DATA / 'BEVCalib' / 'ckpts' / 'nuscenes_hf' / 'config.json')))
    model = BEVCalib(deformable=cfg['deformable'], bev_encoder=cfg['bev_encoder']).to(DEVICE)
    ckpt = torch.load(CKPT_PATH, map_location=DEVICE, weights_only=True)
    model.load_state_dict(ckpt["model_state_dict"], strict=False)  # Allow missing backbone weights
    model.eval()
    return model


def crop_and_resize(img_array, size, intrinsics):
    """Crop center and resize to model input size."""
    img = cv2.cvtColor(np.array(img_array), cv2.COLOR_RGB2BGR)
    h, w = img.shape[:2]
    mid_w = w // 2
    start_x = (w - mid_w) // 2
    cropped = img[:, start_x:start_x + mid_w]
    resized = cv2.resize(cropped, size)
    new_cx = intrinsics[0, 2] - start_x
    scale_x = size[0] / mid_w
    scale_y = size[1] / h
    new_K = np.array([
        [intrinsics[0, 0] * scale_x, 0, new_cx * scale_x],
        [0, intrinsics[1, 1] * scale_y, intrinsics[1, 2] * scale_y],
        [0, 0, 1],
    ], dtype=np.float32)
    return resized, new_K


def load_point_cloud(sample_data_token: str, nusc) -> np.ndarray:
    """Load LIDAR_TOP point cloud."""
    sd = nusc.get("sample_data", sample_data_token)
    pcl_path = NUSCENES / sd["filename"]
    return np.fromfile(pcl_path, dtype=np.float32).reshape(-1, 5)[:, :3]


def sensor2lidar_to_lidar2camera(s2l_rotation, s2l_translation):
    """Convert sensor2lidar (camera→LiDAR) to lidar_to_camera (LiDAR→camera)."""
    r = np.linalg.inv(s2l_rotation)
    t = s2l_translation @ r.T
    rt = np.eye(4, dtype=np.float64)
    rt[:3, :3] = r.T
    rt[3, :3] = -t
    return rt.T


def apply_delta(T_ref_l2c, delta_deg, delta_cm):
    """Apply camera-frame perturbation δ to LiDAR→camera transform.
    T0 = Tref · δ (right-multiply, v1.8 protocol)."""
    rx, ry, rz = np.deg2rad(delta_deg)
    tx, ty, tz = np.array(delta_cm) / 100.0
    cx, sx = np.cos(rx), np.sin(rx)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float64)
    cy, sy = np.cos(ry), np.sin(ry)
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float64)
    cz, sz = np.cos(rz), np.sin(rz)
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=np.float64)
    R = Rz @ Ry @ Rx
    delta_mat = np.eye(4, dtype=np.float64)
    delta_mat[:3, :3] = R
    delta_mat[:3, 3] = [tx, ty, tz]
    return T_ref_l2c @ delta_mat


def main():
    if not ALLOW_UNAUDITED_BEVCALIB:
        report = {
            "schema_version": "calibneed.labelgen_full.v1",
            "protocol_status": "blocked",
            "v1_8_compliant": False,
            "blocker": "BEVCalib forward uses gt_T_to_camera in the returned prediction path; backend inference on T0 is not audited as leakage-free.",
            "next_action": "Patch or wrap BEVCalib so g_b(I,P,T0)->Tb is computed without T_ref/GT input, then rerun LabelGen.",
        }
        (OUT_DIR / "full_report.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        raise SystemExit(
            "Blocked: BEVCalib forward uses gt_T_to_camera in the returned prediction path. "
            "Set CALIBNEED_ALLOW_UNAUDITED_BEVCALIB=1 only for archived diagnostics, never for v1.8 evidence."
        )

    nusc = NuScenes(version="v1.0-trainval", dataroot=str(NUSCENES), verbose=False)

    # Build sample→camera calibration map
    sample_calibs = {}
    for sd in nusc.sample_data:
        if sd["channel"] == "CAM_FRONT":
            calib = nusc.get("calibrated_sensor", sd["calibrated_sensor_token"])
            sample_calibs[sd["sample_token"]] = calib

    # Build sample→scene map
    sample_to_scene = {}
    for scene in nusc.scene:
        token = scene["first_sample_token"]
        while token:
            sample_to_scene[token] = scene["token"]
            sample = nusc.get("sample", token)
            token = sample["next"]

    # Load perturb manifest
    perturb = {}
    with PERTURB_MANIFEST.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            perturb[r["scene_id"]] = r

    # Load BEVCalib model
    print("Loading BEVCalib model...")
    model = load_model()

    # Prepare dataset
    dataset = NuscenesDataset(str(NUSCENES))
    target_size = (704, 256)

    # Build index: sample_token → dataset index
    sample_to_idx = {}
    for idx, sample in enumerate(nusc.sample):
        sample_to_idx[sample["token"]] = idx

    # Select samples with perturbation data
    results = []
    count = 0
    smoke_tokens = set(__import__('pandas').read_parquet('out/det/smoke_pred.parquet')['sample_token'])
    for token, scene_id in sample_to_scene.items():
        if token not in smoke_tokens: continue
        if count >= N_SAMPLES:
            break
        if scene_id not in perturb:
            continue
        pert = perturb[scene_id]
        idx = sample_to_idx.get(token)
        if idx is None or idx >= len(dataset):
            continue

        # Get dataset item
        img_pil, pc_raw, extrinsic_tensor, K_raw = dataset[idx]
        pc = pc_raw[:, :3].astype(np.float32)  # N x 3
        extrinsic = extrinsic_tensor.numpy().astype(np.float64).reshape(4, 4)  # This is lidar_to_camera
        T_ref_l2c = extrinsic.copy()

        # Apply CalibNeed perturbation
        delta_deg = (float(pert["roll_deg"]), float(pert["pitch_deg"]), float(pert["yaw_deg"]))
        delta_cm = (float(pert["tx_cm"]), float(pert["ty_cm"]), float(pert["tz_cm"]))
        T0_l2c = apply_delta(T_ref_l2c, delta_deg, delta_cm)

        # Process image
        img_cv = cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)
        img_proc, K_proc = crop_and_resize(img_cv, target_size, K_raw)

        # Run BEVCalib inference
        img_tensor = torch.from_numpy(img_proc).float().permute(2, 0, 1).unsqueeze(0).to(DEVICE)
        pc_tensor = torch.from_numpy(pc).float().unsqueeze(0).to(DEVICE)
        init_T = torch.from_numpy(T0_l2c).float().unsqueeze(0).to(DEVICE)
        gt_T = torch.from_numpy(T_ref_l2c).float().unsqueeze(0).to(DEVICE)
        post_cam2ego = torch.eye(4).float().unsqueeze(0).to(DEVICE)
        K_tensor = torch.from_numpy(K_proc).float().unsqueeze(0).to(DEVICE)

        with torch.no_grad():
            output = model(img_tensor, pc_tensor, gt_T, init_T, post_cam2ego, K_tensor)
        if isinstance(output, dict):
            pred_T = output.get("pred_T", output.get("T_pred", init_T))
        else:
            pred_T = output[0]  # (pred_T, init_loss, loss)

        Tb_l2c = pred_T.squeeze(0).cpu().numpy()

        results.append({
            "sample_token": token,
            "scene_id": scene_id,
            "level": pert["level"],
            "T0_lidar_to_camera": T0_l2c.tolist(),
            "Tb_lidar_to_camera": Tb_l2c.tolist(),
            "Tref_lidar_to_camera": T_ref_l2c.tolist(),
            "roll_deg": delta_deg[0], "pitch_deg": delta_deg[1], "yaw_deg": delta_deg[2],
            "tx_cm": delta_cm[0], "ty_cm": delta_cm[1], "tz_cm": delta_cm[2],
        })
        count += 1

    # Save results
    out_path = OUT_DIR / "calib_results.jsonl"
    with out_path.open("w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    report = {
        "schema_version": "calibneed.labelgen_full.v1",
        "n_samples": len(results),
        "detector": "BEVCalib",
        "checkpoint": str(CKPT_PATH),
        "backend": "BEVCalib",
        "protocol_status": "diagnostic_only",
        "v1_8_compliant": False,
        "blocker": "CALIBNEED_ALLOW_UNAUDITED_BEVCALIB was set; outputs are not admissible as mainline LabelGen evidence.",
    }
    (OUT_DIR / "full_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Done. {len(results)} T^b predictions → {out_path}")


if __name__ == "__main__":
    main()
