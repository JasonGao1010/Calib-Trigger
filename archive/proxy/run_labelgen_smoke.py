#!/usr/bin/env python3
"""Archived proxy LabelGen smoke, not CalibNeed v1.8 evidence.

Uses pre-computed BEVCalib candidates as T^b source. Runs BEVFusion under T^b,
then compares T^0 (already cached) and T^b detection results to generate labels.
This does not implement g_b(I,P,T0)->Tb and must not be used for mainline
LabelGen/Obs/Gate claims.
"""

from __future__ import annotations

import copy
import json
import os
import pickle
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import torch
from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "out" / "labelgen"
OUT_DIR.mkdir(parents=True, exist_ok=True)

CALIBGUARD_ROOT = Path("/home/jasongao/Study/CalibGuard")
DATA_ROOT = Path("/home/jasongao/Data/CalibGuard")
OPENPCDET_ROOT = CALIBGUARD_ROOT / "external" / "OpenPCDet"
OPENPCDET_TOOLS = OPENPCDET_ROOT / "tools"

CFG_FILE = OPENPCDET_TOOLS / "cfgs" / "nuscenes_models" / "bevfusion.yaml"
CKPT = DATA_ROOT / "checkpoints" / "openpcdet_bevfusion" / "openpcdet-bevfusion.pth"
SWINT = DATA_ROOT / "checkpoints" / "openpcdet_bevfusion" / "swint-nuimages-pretrained.pth"
CANDIDATES_FILE = DATA_ROOT / "cache" / "candidates" / "bevcalib_candidates_nuscenes_trainval.jsonl"
TRAIN_INFO = DATA_ROOT / "nuscenes" / "nuscenes_infos_10sweeps_train.pkl"
VAL_INFO = DATA_ROOT / "nuscenes" / "nuscenes_infos_10sweeps_val.pkl"
SMOKE_PRED = ROOT / "out" / "det" / "smoke_pred.parquet"
SMOKE_INFO_NAME = "calibneed_labelgen_smoke_Tb.pkl"
N_LABELGEN = 100  # LabelGen smoke on 100 samples


def matrix(value: Any) -> np.ndarray:
    mat = np.asarray(value, dtype=np.float64)
    if mat.shape != (4, 4):
        raise ValueError(f"expected 4x4 extrinsic, got {mat.shape}")
    return mat


def set_cam_front_lidar_to_camera(info: dict[str, Any], lidar_to_camera: np.ndarray) -> dict[str, Any]:
    """Patch info dict with new lidar_to_camera extrinsic (4x4 matrix)."""
    patched = copy.deepcopy(info)
    cam = patched["cams"]["CAM_FRONT"]
    rotation = lidar_to_camera[:3, :3]
    translation = lidar_to_camera[:3, 3]
    sensor2lidar_rotation = np.linalg.inv(rotation)
    sensor2lidar_translation = (-translation.reshape(1, 3) @ np.linalg.inv(rotation.T)).reshape(3)
    cam["sensor2lidar_rotation"] = sensor2lidar_rotation.astype(np.float64)
    cam["sensor2lidar_translation"] = sensor2lidar_translation.astype(np.float64)
    return patched


def load_infos() -> dict[str, Any]:
    infos: dict[str, Any] = {}
    for pkl_path in (TRAIN_INFO, VAL_INFO):
        if not pkl_path.exists():
            continue
        data = pickle.loads(pkl_path.read_bytes())
        for info in data:
            if isinstance(info, dict) and "token" in info:
                infos[info["token"]] = info
    return infos


def load_candidates() -> dict[str, dict[str, Any]]:
    """Load BEVCalib candidates indexed by sample_token."""
    cands: dict[str, dict[str, Any]] = {}
    with CANDIDATES_FILE.open(encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            token = row.get("sample", {}).get("sample_token")
            if token:
                cands[token] = row
    return cands


def match_boxes(gt_boxes: np.ndarray, gt_names: np.ndarray, pred_boxes: np.ndarray, pred_names: np.ndarray, pred_scores: np.ndarray, match_dist: float = 2.0):
    """Match predictions to GT, return per-GT ATE, IoU, and miss flags."""
    n_gt = len(gt_boxes)
    results = []
    matched_gt: set[int] = set()
    order = np.argsort(-pred_scores) if len(pred_scores) else np.array([], dtype=int)

    for pred_idx in order:
        same_class = np.flatnonzero(gt_names == pred_names[pred_idx])
        candidates_list = [int(i) for i in same_class if int(i) not in matched_gt]
        if not candidates_list:
            continue
        distances = np.linalg.norm(gt_boxes[candidates_list, :2] - pred_boxes[pred_idx, :2], axis=1)
        best = int(np.argmin(distances))
        if float(distances[best]) <= match_dist:
            gt_idx = candidates_list[best]
            matched_gt.add(gt_idx)

            # Compute ATE (3D center distance)
            ate = float(np.linalg.norm(gt_boxes[gt_idx, :3] - pred_boxes[pred_idx, :3]))

            # Compute 3D IoU (approximate: use 2D BEV IoU as proxy)
            gt_box = gt_boxes[gt_idx]
            pr_box = pred_boxes[pred_idx]
            # Simple BEV IoU between two rotated boxes (center x,y + w,l + rot)
            iou = _bev_iou(gt_box, pr_box)

            results.append({
                "gt_idx": gt_idx,
                "ate": ate,
                "iou_2d": iou,
                "matched": True,
            })

    # Check which GTs were missed
    missed = [i for i in range(n_gt) if i not in matched_gt]

    return results, missed


def _bev_iou(box_a: np.ndarray, box_b: np.ndarray) -> float:
    """Compute approximate BEV IoU between two boxes [x,y,z,w,l,h,rot,...]."""
    import numpy as np
    # Simple axis-aligned IoU approximation (no rotation)
    xa, ya = box_a[0] - box_a[3]/2, box_a[1] - box_a[4]/2
    xb, yb = box_a[0] + box_a[3]/2, box_a[1] + box_a[4]/2
    xc, yc = box_b[0] - box_b[3]/2, box_b[1] - box_b[4]/2
    xd, yd = box_b[0] + box_b[3]/2, box_b[1] + box_b[4]/2
    inter_x = max(0, min(xb, xd) - max(xa, xc))
    inter_y = max(0, min(yb, yd) - max(ya, yc))
    inter = inter_x * inter_y
    area_a = box_a[3] * box_a[4]
    area_b = box_b[3] * box_b[4]
    union = area_a + area_b - inter
    return float(inter / union) if union > 0 else 0.0


def generate_label(t0_matches: list, t0_missed: list, tb_matches: list, tb_missed: list, n_gt: int) -> dict[str, Any]:
    """Generate label by comparing T^0 and T^b per-box results."""
    paired_gt = set()
    t0_ate_map = {}
    tb_ate_map = {}
    t0_iou_map = {}
    tb_iou_map = {}

    for m in t0_matches:
        paired_gt.add(m["gt_idx"])
        t0_ate_map[m["gt_idx"]] = m["ate"]
        t0_iou_map[m["gt_idx"]] = m["iou_2d"]

    for m in tb_matches:
        paired_gt.add(m["gt_idx"])
        tb_ate_map[m["gt_idx"]] = m["ate"]
        tb_iou_map[m["gt_idx"]] = m["iou_2d"]

    # Keep only GTs matched in BOTH
    common = [g for g in paired_gt if g in t0_ate_map and g in tb_ate_map]
    n_paired = len(common)

    if n_paired < 5:
        return {"label": "U", "confidence": 0.0, "n_paired": n_paired,
                "reason": "too_few_paired_gt"}

    t0_ates = np.array([t0_ate_map[g] for g in common])
    tb_ates = np.array([tb_ate_map[g] for g in common])
    t0_ious = np.array([t0_iou_map[g] for g in common])
    tb_ious = np.array([tb_iou_map[g] for g in common])

    # Wilcoxon signed-rank tests
    try:
        _, ate_p = wilcoxon(t0_ates, tb_ates, alternative='greater')  # T^0 ATE > T^b ATE = improvement
        _, iou_p = wilcoxon(tb_ious, t0_ious, alternative='greater')  # T^b IoU > T^0 IoU = improvement
    except ValueError:
        return {"label": "U", "confidence": 0.0, "n_paired": n_paired,
                "reason": "wilcoxon_error"}

    # Miss rate comparison
    t0_miss_set = set(t0_missed)
    tb_miss_set = set(tb_missed)
    t0_only_miss = len(t0_miss_set - tb_miss_set)
    tb_only_miss = len(tb_miss_set - t0_miss_set)
    # Simple sign test for miss rate
    miss_p = 1.0
    if t0_only_miss + tb_only_miss > 0:
        from scipy.stats import binomtest
        miss_p = binomtest(tb_only_miss, t0_only_miss + tb_only_miss, p=0.5).pvalue if (t0_only_miss + tb_only_miss) > 0 else 1.0

    # Determine direction
    ate_improved = ate_p < 0.05 and np.median(t0_ates) > np.median(tb_ates)
    iou_improved = iou_p < 0.05 and np.median(tb_ious) > np.median(t0_ious)
    miss_improved = miss_p < 0.05 and tb_only_miss < t0_only_miss

    ate_worse = ate_p < 0.05 and np.median(t0_ates) < np.median(tb_ates)
    iou_worse = iou_p < 0.05 and np.median(tb_ious) < np.median(t0_ious)
    miss_worse = miss_p < 0.05 and tb_only_miss > t0_only_miss

    n_improved = int(ate_improved) + int(iou_improved) + int(miss_improved)
    n_worse = int(ate_worse) + int(iou_worse) + int(miss_worse)
    n_sig = int(ate_p < 0.05) + int(iou_p < 0.05) + int(miss_p < 0.05)

    # Compute effect sizes
    ate_effect = _cliff_delta(t0_ates, tb_ates)

    # Label assignment per protocol §5.2 sub-stage E
    if n_improved >= 2 and n_worse == 0 and n_paired >= 5:
        label, confidence = "+", n_sig / 3
    elif n_worse >= 2 and n_improved == 0 and n_paired >= 5:
        label, confidence = "-", n_sig / 3
    elif n_paired >= 5 and abs(ate_effect) < 0.1 and n_sig <= 1:
        label, confidence = "0", n_sig / 3
    else:
        label, confidence = "U", 0.0

    return {
        "label": label, "confidence": confidence, "n_paired": n_paired,
        "ate_p": ate_p, "iou_p": iou_p, "miss_p": miss_p,
        "ate_effect": ate_effect,
        "n_improved": n_improved, "n_worse": n_worse,
        "t0_only_miss": t0_only_miss, "tb_only_miss": tb_only_miss,
    }


def _cliff_delta(a: np.ndarray, b: np.ndarray) -> float:
    """Cliff's delta effect size."""
    n_a, n_b = len(a), len(b)
    count = 0
    for x in a:
        for y in b:
            if x > y: count += 1
            elif x < y: count -= 1
    return float(count / (n_a * n_b)) if n_a * n_b > 0 else 0.0


def main() -> None:
    print("Loading candidates and infos...")
    candidates = load_candidates()
    infos = load_infos()
    smoke_df = pd.read_parquet(SMOKE_PRED)

    # Select first N_LABELGEN samples
    sample_tokens = smoke_df["sample_token"].tolist()[:N_LABELGEN]
    print(f"LabelGen smoke: {len(sample_tokens)} samples")

    # Build T^b info pkl
    print("Building T^b info files...")
    tb_infos: list[dict[str, Any]] = []
    label_rows: list[dict[str, Any]] = []
    skipped = 0

    for token in sample_tokens:
        info = infos.get(token)
        cand = candidates.get(token)
        if info is None or cand is None:
            skipped += 1
            continue
        candidate_ext = np.asarray(cand["candidate_extrinsic"], dtype=np.float64).reshape(4, 4)
        tb_info = set_cam_front_lidar_to_camera(info, candidate_ext)
        tb_info["calibneed_sample_token"] = token
        tb_infos.append(tb_info)
        label_rows.append({"sample_token": token, "candidate": cand})

    print(f"  Prepared {len(tb_infos)} T^b infos (skipped {skipped} unmatched)")

    # Run BEVFusion under T^b
    info_path = DATA_ROOT / "nuscenes" / SMOKE_INFO_NAME
    info_path.write_bytes(pickle.dumps(tb_infos))

    sys.path.insert(0, str(OPENPCDET_ROOT))
    sys.path.insert(0, str(OPENPCDET_TOOLS))
    import _init_path  # noqa: F401
    from pcdet.config import cfg, cfg_from_yaml_file
    from pcdet.datasets import build_dataloader
    from pcdet.models import build_network, load_data_to_gpu
    import logging
    logger = logging.getLogger("labelgen")
    logging.basicConfig(level=logging.WARNING)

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

    dataset, loader, _ = build_dataloader(
        dataset_cfg=cfg.DATA_CONFIG, class_names=cfg.CLASS_NAMES,
        batch_size=1, dist=False, workers=0, logger=logger, training=False,
    )
    model = build_network(model_cfg=cfg.MODEL, num_class=len(cfg.CLASS_NAMES), dataset=dataset)
    model.load_params_from_file(filename=str(CKPT), logger=logger, to_cpu=False)
    model.cuda()
    model.eval()

    print(f"Running BEVFusion T^b inference on {len(tb_infos)} samples...")
    tb_annos: list[dict[str, Any]] = []
    with torch.no_grad():
        for batch_dict in loader:
            load_data_to_gpu(batch_dict)
            pred_dicts, _ = model(batch_dict)
            tb_annos.extend(dataset.generate_prediction_dicts(batch_dict, pred_dicts, cfg.CLASS_NAMES))

    print(f"Generating labels...")
    labels = []
    for idx, (row, t0_row) in enumerate(zip(label_rows[:len(tb_annos)], smoke_df.iloc[:len(tb_annos)].iterrows())):
        token = row["sample_token"]
        info = infos.get(token)
        if info is None:
            continue

        gt_boxes = np.asarray(info.get("gt_boxes", []), dtype=np.float64)
        gt_names = np.asarray(info.get("gt_names", []))

        # T^0 detection results (from smoke_pred)
        t0_data = t0_row[1]
        t0_boxes_list = t0_data["boxes_lidar"]
        t0_names_list = t0_data["class_names"]
        t0_scores_list = t0_data["scores"]
        if hasattr(t0_boxes_list, 'shape') and len(t0_boxes_list) > 0:
            t0_boxes = np.stack(t0_boxes_list.tolist()).astype(np.float64)
            t0_names = np.asarray(list(t0_names_list))
            t0_scores = np.asarray(list(t0_scores_list), dtype=np.float64)
        else:
            t0_boxes = np.zeros((0, 9))
            t0_names = np.array([])
            t0_scores = np.array([])

        # T^b detection results
        tb_anno = tb_annos[idx]
        tb_boxes = np.asarray(tb_anno.get("boxes_lidar", []), dtype=np.float64)
        tb_names = np.asarray(tb_anno.get("name", []))
        tb_scores = np.asarray(tb_anno.get("score", []), dtype=np.float64)

        n_gt = len(gt_boxes)
        t0_matches, t0_missed = match_boxes(gt_boxes, gt_names, t0_boxes, t0_names, t0_scores)
        tb_matches, tb_missed = match_boxes(gt_boxes, gt_names, tb_boxes, tb_names, tb_scores)

        label = generate_label(t0_matches, t0_missed, tb_matches, tb_missed, n_gt)
        label["sample_token"] = token
        label["level"] = t0_data.get("level", "unknown")
        label["n_gt"] = n_gt
        labels.append(label)

    # Save labels
    ldf = pd.DataFrame(labels)
    ldf.to_csv(OUT_DIR / "smoke_labels.csv", index=False)

    # Compute label distribution
    dist = ldf["label"].value_counts().to_dict()
    print(f"\n=== Label Distribution ===")
    for lbl in ["+", "-", "0", "U"]:
        print(f"  {lbl}: {dist.get(lbl, 0)}")

    by_level = ldf.groupby("level")["label"].value_counts().unstack(fill_value=0)
    print(f"\n=== By Level ===")
    print(by_level.to_string())

    report = {
        "schema_version": "calibneed.labelgen_smoke.v1",
        "n_samples": len(labels),
        "detector": "BEVFusion (OpenPCDet)",
        "backend": "BEVCalib",
        "label_distribution": {str(k): int(v) for k, v in dist.items()},
    }
    (OUT_DIR / "smoke_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"\nLabels saved to out/labelgen/smoke_labels.csv")


if __name__ == "__main__":
    main()
