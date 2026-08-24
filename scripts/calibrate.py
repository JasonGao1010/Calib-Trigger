#!/usr/bin/env python3
"""Run leakage-free BEVCalib backend inference on CalibNeed current T0.

The upstream BEVCalib ``forward`` method takes ``gt_T_to_camera`` and returns a
loss-derived transform. That is valid for BEVCalib evaluation, but not for
CalibNeed LabelGen. This script reuses the trained network modules and stops at
the prediction heads, then composes:

    Tb_lidar_to_camera = inv(predicted_correction) @ T0_lidar_to_camera

No T_ref, delta truth, or GT matrix is passed into the backend prediction path
or written into the mainline cache.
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

from geometry import build_t0_cam2lidar, cam2lidar_to_lidar2cam, lidar2cam_to_cam2lidar
from paths import BEVCALIB_ROOT, DATA_ROOT, NUSCENES_ROOT

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "out" / "calibration"
OUT_DIR.mkdir(parents=True, exist_ok=True)

DATA = DATA_ROOT
NUSCENES = NUSCENES_ROOT
BEVCALIB_NUSCENES = BEVCALIB_ROOT / "nuscenes-bev-calib"
CKPT_PATH = DATA / "BEVCalib" / "ckpts" / "nuscenes.pth"
PERTURB_MANIFEST = ROOT / "out" / "perturb" / "manifest.csv"
DETECTIONS = Path(os.environ.get("CALIBNEED_DET_PRED", str(ROOT / "out" / "detection" / "predictions.parquet")))
N_SAMPLES = int(os.environ.get("CALIBNEED_SAMPLE_COUNT", "500"))
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

sys.path.insert(0, str(BEVCALIB_ROOT))
sys.path.insert(0, str(BEVCALIB_NUSCENES))

from nuscenes.nuscenes import NuScenes  # noqa: E402

MODEL_LOAD_AUDIT: dict[str, int] = {}


def load_model() -> Any:
    global MODEL_LOAD_AUDIT
    from transformers import SwinConfig, SwinModel

    original_from_pretrained = SwinModel.from_pretrained

    def local_from_pretrained(path_or_repo_id: Any, *args: Any, **kwargs: Any) -> SwinModel:
        if "swin-tiny-patch4-window7-224" in str(path_or_repo_id):
            config = SwinConfig(
                image_size=224,
                patch_size=4,
                window_size=7,
                embed_dim=96,
                depths=[2, 2, 6, 2],
                num_heads=[3, 6, 12, 24],
            )
            return SwinModel(config)
        return original_from_pretrained(path_or_repo_id, *args, **kwargs)

    SwinModel.from_pretrained = local_from_pretrained
    from core.bev_calib import BEVCalib

    cfg_path = DATA / "BEVCalib" / "ckpts" / "nuscenes_hf" / "config.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    model = BEVCalib(deformable=cfg["deformable"], bev_encoder=cfg["bev_encoder"]).to(DEVICE)
    ckpt = torch.load(CKPT_PATH, map_location=DEVICE, weights_only=True)
    incompatible = model.load_state_dict(ckpt["model_state_dict"], strict=True)
    MODEL_LOAD_AUDIT = {
        "missing_keys": len(incompatible.missing_keys),
        "unexpected_keys": len(incompatible.unexpected_keys),
    }
    model.eval()
    return model


def crop_and_resize(img_array: np.ndarray, size: tuple[int, int], intrinsics: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    img = cv2.cvtColor(np.array(img_array), cv2.COLOR_RGB2BGR)
    h, w = img.shape[:2]
    mid_w = w // 2
    start_x = (w - mid_w) // 2
    cropped = img[:, start_x:start_x + mid_w]
    resized = cv2.resize(cropped, size)
    new_cx = intrinsics[0, 2] - start_x
    scale_x = size[0] / mid_w
    scale_y = size[1] / h
    new_k = np.array(
        [
            [intrinsics[0, 0] * scale_x, 0, new_cx * scale_x],
            [0, intrinsics[1, 1] * scale_y, intrinsics[1, 2] * scale_y],
            [0, 0, 1],
        ],
        dtype=np.float32,
    )
    return resized, new_k


def apply_delta(t_ref_l2c: np.ndarray, delta_deg: tuple[float, float, float], delta_cm: tuple[float, float, float]) -> np.ndarray:
    t_ref_cam2lidar = lidar2cam_to_cam2lidar(t_ref_l2c)
    t0_cam2lidar = build_t0_cam2lidar(t_ref_cam2lidar, delta_deg, delta_cm)
    return cam2lidar_to_lidar2cam(t0_cam2lidar)


def predict_backend_tb(
    model: Any,
    img_tensor: torch.Tensor,
    pc_tensor: torch.Tensor,
    init_t_l2c: torch.Tensor,
    post_cam2ego: torch.Tensor,
    k_tensor: torch.Tensor,
) -> torch.Tensor:
    img = img_tensor.unsqueeze(1)
    init_t_n = init_t_l2c.unsqueeze(1)
    post_cam2ego_n = post_cam2ego.unsqueeze(1)
    k_n = k_tensor.unsqueeze(1)

    cam2ego_t = torch.inverse(init_t_n)
    cam_bev_feats, cam_bev_mask = model.img_branch(
        cam2ego_T=cam2ego_t,
        cam_intrins=k_n,
        post_cam2ego_T=post_cam2ego_n,
        imgs=img,
    )

    pc_for_model = pc_tensor.permute(0, 2, 1).contiguous()
    pc_bev_feats = model.pc_branch(pc_for_model)
    x = model.conv_fuser(cam_bev_feats, pc_bev_feats)
    if model.bev_encoder_use:
        x = model.bev_encoder(x)
    x = x + model.pose_embed

    if model.deformable:
        x = model.deformable_transformer(x)
        batch, channels, height, width = x.shape
        x = x.permute(0, 2, 3, 1).reshape(batch, height * width, channels)
        bev_mask = cam_bev_mask.reshape(batch, height * width).unsqueeze(-1)
        x = (x * bev_mask).mean(dim=1)
    else:
        batch, channels, height, width = x.shape
        x = x.permute(0, 2, 3, 1).reshape(batch, height * width, channels)
        bev_mask = cam_bev_mask.reshape(batch, height * width)
        max_valid_cnt = int(bev_mask.sum(dim=1).max().item())
        masked_x = torch.zeros(batch, max_valid_cnt, channels, device=x.device, dtype=x.dtype)
        padding_mask = torch.zeros(batch, max_valid_cnt, device=x.device, dtype=torch.bool)
        for i in range(batch):
            n_valid = int(bev_mask[i].sum().item())
            masked_x[i, :n_valid, :] = x[i, bev_mask[i]]
            padding_mask[i, n_valid:] = True
        x = model.transformer(masked_x, src_key_padding_mask=padding_mask).mean(dim=1)

    translation = model.translation_pred(x)
    rotation = model.rotation_pred(x)
    correction = model.get_T_matrix(translation=translation, rotation=rotation)
    return torch.linalg.inv(correction) @ init_t_l2c


def sample_to_scene_map(nusc: NuScenes) -> dict[str, str]:
    out: dict[str, str] = {}
    for scene in nusc.scene:
        token = scene["first_sample_token"]
        while token:
            out[token] = scene["token"]
            sample = nusc.get("sample", token)
            token = sample["next"]
    return out


def load_perturb() -> dict[str, dict[str, str]]:
    with PERTURB_MANIFEST.open(newline="", encoding="utf-8") as f:
        return {row["scene_id"]: row for row in csv.DictReader(f)}


def main() -> None:
    from nuscenes_dataset import NuscenesDataset

    nusc = NuScenes(version="v1.0-trainval", dataroot=str(NUSCENES), verbose=False)
    sample_to_scene = sample_to_scene_map(nusc)
    perturb = load_perturb()

    print("Loading BEVCalib model...")
    model = load_model()

    dataset = NuscenesDataset(str(NUSCENES))
    target_size = (704, 256)
    sample_to_idx = {sample["token"]: idx for idx, sample in enumerate(nusc.sample)}

    if not DETECTIONS.exists():
        raise FileNotFoundError(f"missing authoritative detection sample set: {DETECTIONS}")
    import pandas as pd
    detection_df = pd.read_parquet(DETECTIONS, columns=["sample_token"])
    if detection_df["sample_token"].duplicated().any():
        raise ValueError("detection sample set contains duplicate sample tokens")
    token_iter = detection_df["sample_token"].tolist()

    results: list[dict[str, Any]] = []
    for token in token_iter:
        if len(results) >= N_SAMPLES:
            break
        scene_id = sample_to_scene.get(token)
        if scene_id is None or scene_id not in perturb:
            continue
        idx = sample_to_idx.get(token)
        if idx is None or idx >= len(dataset):
            continue

        pert = perturb[scene_id]
        img_pil, pc_raw, extrinsic_tensor, k_raw = dataset[idx]
        pc = pc_raw[:, :3].astype(np.float32)
        t_ref_l2c = extrinsic_tensor.numpy().astype(np.float64).reshape(4, 4)
        delta_deg = (float(pert["roll_deg"]), float(pert["pitch_deg"]), float(pert["yaw_deg"]))
        delta_cm = (float(pert["tx_cm"]), float(pert["ty_cm"]), float(pert["tz_cm"]))
        t0_l2c = apply_delta(t_ref_l2c, delta_deg, delta_cm)

        # crop_and_resize performs the single RGB->BGR conversion expected by
        # the backend; converting here as well would silently swap back to RGB.
        img_proc, k_proc = crop_and_resize(np.array(img_pil), target_size, k_raw)

        img_tensor = torch.from_numpy(img_proc).float().permute(2, 0, 1).unsqueeze(0).to(DEVICE)
        pc_tensor = torch.from_numpy(pc).float().unsqueeze(0).to(DEVICE)
        init_t = torch.from_numpy(t0_l2c).float().unsqueeze(0).to(DEVICE)
        post_cam2ego = torch.eye(4, device=DEVICE).float().unsqueeze(0)
        k_tensor = torch.from_numpy(k_proc).float().unsqueeze(0).to(DEVICE)

        with torch.no_grad():
            tb_l2c = predict_backend_tb(model, img_tensor, pc_tensor, init_t, post_cam2ego, k_tensor)

        results.append(
            {
                "sample_token": token,
                "scene_id": scene_id,
                "T0_lidar_to_camera": t0_l2c.tolist(),
                "Tb_lidar_to_camera": tb_l2c.squeeze(0).detach().cpu().numpy().tolist(),
            }
        )
        if len(results) % 50 == 0:
            print(f"  Progress: {len(results)}/{N_SAMPLES}")

    out_path = Path(os.environ.get("CALIBNEED_CALIBRATION_OUT", str(OUT_DIR / "predictions.jsonl")))
    with out_path.open("w", encoding="utf-8") as f:
        for row in results:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    report = {
        "schema_version": "calibneed.calibration.v1",
        "n_samples": len(results),
        "detector": "BEVCalib",
        "checkpoint": str(CKPT_PATH),
        "backend": "BEVCalib",
        "protocol_status": "backend_t0_cache_ready" if results else "failed",
        "device": DEVICE,
        "leakage_audit": {
            "uses_gt_T_in_return_path": False,
            "passes_Tref_to_backend_forward": False,
            "writes_Tref_or_delta_truth": False,
            "backend_inference": "Tb = inv(predicted_correction) @ T0",
        },
        "model_load_audit": MODEL_LOAD_AUDIT,
    }
    report["det_prediction_file"] = str(DETECTIONS)
    report["output"] = str(out_path)
    report_path = Path(os.environ.get("CALIBNEED_CALIBRATION_REPORT", str(OUT_DIR / "report.json")))
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Done. {len(results)} T^b predictions -> {out_path}")


if __name__ == "__main__":
    main()
