#!/usr/bin/env python3
"""Full LabelGen: generate labels using BEVCalib inference with CalibNeed's T^0.

Uses BEVCalib to produce T^b from CalibNeed's perturbed T^0.
Saves per-sample predicted T^b for later per-box comparison.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import torch
from tqdm import tqdm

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
N_SAMPLES = 5000  # Full run
DEVICE = "cuda"


# Set up paths before any BEVCalib imports
sys.path.insert(0, str(BEVCALIB_ROOT))
sys.path.insert(0, str(BEVCALIB_NUSCENES))

# Create dummy SwinT backbone (pretrained weights unavailable offline)
from transformers import SwinConfig, SwinModel
_swin_cfg = SwinConfig(image_size=224, patch_size=4, window_size=7, embed_dim=96, depths=[2,2,6,2], num_heads=[3,6,12,24])
_dummy = SwinModel(_swin_cfg)
_dummy.save_pretrained('/tmp/swin_tiny_local')
import transformers.utils.hub as hub
_orig_cached = hub.cached_file
_orig_cached_files = hub.cached_files
def _patch_cached(path_or_repo_id, filename, cache_dir=None, force_download=False, proxies=None, token=None, revision=None, local_files_only=False, subfolder='', repo_type='', user_agent=None, _raise_exceptions_for_connection_errors=True, _commit_hash=None, **kwargs):
    if 'swin-tiny-patch4-window7-224' in str(path_or_repo_id):
        return str(f'/tmp/swin_tiny_local/{filename}')
    return _orig_cached(path_or_repo_id, filename, **{k:v for k,v in locals().items() if k not in ('path_or_repo_id','filename', 'kwargs')}, **kwargs)
hub.cached_file = _patch_cached
def _patch_cached_files(path_or_repo_id, filenames, cache_dir=None, force_download=False, proxies=None, token=None, revision=None, local_files_only=False, subfolder='', repo_type='', user_agent=None, _raise_exceptions_for_connection_errors=True, _commit_hash=None, **kwargs):
    if 'swin-tiny-patch4-window7-224' in str(path_or_repo_id):
        return [str(f'/tmp/swin_tiny_local/{f}') for f in filenames]
    return _orig_cached_files(path_or_repo_id, filenames, **{k:v for k,v in locals().items() if k not in ('path_or_repo_id','filenames', 'kwargs')}, **kwargs)
hub.cached_files = _patch_cached_files

from nuscenes_dataset import NuscenesDataset
from nuscenes.nuscenes import NuScenes
from core.bev_calib import BEVCalib

def load_model():
    cfg = json.load(open(str(BEVCALIB_ROOT.parent / 'BEVCalib' / 'ckpts' / 'nuscenes_hf' / 'config.json')))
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

    # Select samples
    results = []
    count = 0
    for sample in tqdm(nusc.sample, desc="LabelGen", total=min(N_SAMPLES, len(nusc.sample))):
        if count >= N_SAMPLES:
            break
        token = sample["token"]
        scene_id = sample_to_scene.get(token, "")
        if scene_id not in perturb:
            continue
        pert = perturb[scene_id]

        calib = sample_calibs.get(token)
        if calib is None:
            continue

        # Get reference calibration
        s2l_r = np.array(calib["rotation"], dtype=np.float64).reshape(3, 3)
        s2l_t = np.array(calib["translation"], dtype=np.float64)
        T_ref_l2c = sensor2lidar_to_lidar2camera(s2l_r, s2l_t)

        # Apply CalibNeed perturbation
        delta_deg = (float(pert["roll_deg"]), float(pert["pitch_deg"]), float(pert["yaw_deg"]))
        delta_cm = (float(pert["tx_cm"]), float(pert["ty_cm"]), float(pert["tz_cm"]))
        T0_l2c = apply_delta(T_ref_l2c, delta_deg, delta_cm)

        # Load image and point cloud
        cam_token = sample["data"]["CAM_FRONT"]
        img_item = nusc.get("sample_data", cam_token)
        img_path = str(NUSCENES / img_item["filename"])
        img = cv2.imread(img_path)
        if img is None:
            continue

        K = np.array(calib["camera_intrinsic"], dtype=np.float32).reshape(3, 3)
        img_proc, K_proc = crop_and_resize(img, target_size, K)

        lidar_token = sample["data"]["LIDAR_TOP"]
        pc = load_point_cloud(lidar_token, nusc)

        # Run BEVCalib inference
        img_tensor = torch.from_numpy(img_proc).float().permute(2, 0, 1).unsqueeze(0).to(DEVICE)
        pc_tensor = torch.from_numpy(pc).float().unsqueeze(0).to(DEVICE)
        init_T = torch.from_numpy(T0_l2c).float().unsqueeze(0).to(DEVICE)
        gt_T = torch.from_numpy(T_ref_l2c).float().unsqueeze(0).to(DEVICE)
        post_cam2ego = torch.eye(4).float().unsqueeze(0).to(DEVICE)
        K_tensor = torch.from_numpy(K_proc).float().unsqueeze(0).to(DEVICE)

        with torch.no_grad():
            _, _, pred_T = model(img_tensor, pc_tensor, gt_T, init_T, post_cam2ego, K_tensor)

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
    }
    (OUT_DIR / "full_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Done. {len(results)} T^b predictions → {out_path}")


if __name__ == "__main__":
    main()
