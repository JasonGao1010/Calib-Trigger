#!/usr/bin/env python3
"""Archived proxy experiment, not CalibNeed v1.8 evidence.

Uses BEVCalib pre-computed candidates for T^b and approximate labels.
It also contains perturbation-truth-derived features. Do not use this script
for mainline Obs/Gate/Eval claims.
"""

from __future__ import annotations

import csv
import json
import os
import pickle
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
for d in ["out/evid", "out/obs", "out/base"]:
    (ROOT / d).mkdir(parents=True, exist_ok=True)

CALIBGUARD = Path("/home/jasongao/Study/CalibGuard")
DATA = Path("/home/jasongao/Data/CalibGuard")
PERTURB = ROOT / "out/perturb/manifest.csv"
CANDIDATES = DATA / "cache/candidates/bevcalib_candidates_nuscenes_trainval.jsonl"
TRAIN_PKL = DATA / "nuscenes/nuscenes_infos_10sweeps_train.pkl"
VAL_PKL = DATA / "nuscenes/nuscenes_infos_10sweeps_val.pkl"
N_SAMPLES = 1000
SEED = 42


def load_infos():
    d = {}
    for p in (TRAIN_PKL, VAL_PKL):
        if p.exists():
            for x in pickle.loads(p.read_bytes()):
                if isinstance(x, dict) and "token" in x:
                    d[x["token"]] = x
    return d


def load_candidates():
    d = {}
    with CANDIDATES.open() as f:
        for line in f:
            r = json.loads(line)
            t = r.get("sample", {}).get("sample_token")
            if t:
                d[t] = r
    return d


def match_boxes(gt_boxes, gt_names, pred_boxes, pred_names, pred_scores, match_dist=2.0):
    """Match pred→GT. Return [(gt_idx, ate, iou), ...], missed_gt_indices."""
    n_gt = len(gt_boxes)
    matched = set()
    results = []
    order = np.argsort(-pred_scores) if len(pred_scores) else np.array([], dtype=int)
    for pi in order:
        same = np.flatnonzero(gt_names == pred_names[pi])
        cands = [int(i) for i in same if i not in matched]
        if not cands:
            continue
        dists = np.linalg.norm(gt_boxes[cands, :2] - pred_boxes[pi, :2], axis=1)
        best = int(np.argmin(dists))
        if float(dists[best]) <= match_dist:
            gi = cands[best]
            matched.add(gi)
            ate = float(np.linalg.norm(gt_boxes[gi, :3] - pred_boxes[pi, :3]))
            # Approximate BEV IoU
            xa, ya, wa, la = gt_boxes[gi,0], gt_boxes[gi,1], gt_boxes[gi,3], gt_boxes[gi,4]
            xb, yb, wb, lb = pred_boxes[pi,0], pred_boxes[pi,1], pred_boxes[pi,3], pred_boxes[pi,4]
            inter_x = max(0, min(xa+wa/2, xb+wb/2) - max(xa-wa/2, xb-wb/2))
            inter_y = max(0, min(ya+la/2, yb+lb/2) - max(ya-la/2, yb-lb/2))
            inter = inter_x * inter_y
            area_a, area_b = wa*la, wb*lb
            iou = float(inter / (area_a+area_b-inter)) if (area_a+area_b-inter) > 0 else 0.0
            results.append({"gt_idx": gi, "ate": ate, "iou": iou})
    missed = [i for i in range(n_gt) if i not in matched]
    return results, missed


def generate_label(t0_matches, t0_missed, tb_matches, tb_missed, n_gt):
    t0_map = {m["gt_idx"]: m for m in t0_matches}
    tb_map = {m["gt_idx"]: m for m in tb_matches}
    common = sorted(set(t0_map.keys()) & set(tb_map.keys()))
    n_paired = len(common)

    if n_paired < 5:
        return {"label": "U", "confidence": 0.0, "n_paired": n_paired, "reason": "too_few_paired"}

    t0_ates = np.array([t0_map[g]["ate"] for g in common])
    tb_ates = np.array([tb_map[g]["ate"] for g in common])
    t0_ious = np.array([t0_map[g]["iou"] for g in common])
    tb_ious = np.array([tb_map[g]["iou"] for g in common])

    try:
        _, ate_p = wilcoxon(t0_ates, tb_ates, alternative='greater')
        _, iou_p = wilcoxon(tb_ious, t0_ious, alternative='greater')
    except ValueError:
        return {"label": "U", "confidence": 0.0, "n_paired": n_paired, "reason": "wilcoxon_error"}

    t0_miss_set = set(t0_missed)
    tb_miss_set = set(tb_missed)
    only_t0 = len(t0_miss_set - tb_miss_set)
    only_tb = len(tb_miss_set - t0_miss_set)
    miss_p = 1.0
    if only_t0 + only_tb > 0:
        from scipy.stats import binomtest
        miss_p = binomtest(only_tb, only_t0 + only_tb, p=0.5).pvalue

    n_imp = int(ate_p < 0.05 and np.median(t0_ates) > np.median(tb_ates)) + \
            int(iou_p < 0.05 and np.median(tb_ious) > np.median(t0_ious)) + \
            int(miss_p < 0.05 and only_tb < only_t0)
    n_worse = int(ate_p < 0.05 and np.median(t0_ates) < np.median(tb_ates)) + \
              int(iou_p < 0.05 and np.median(tb_ious) < np.median(t0_ious)) + \
              int(miss_p < 0.05 and only_tb > only_t0)
    n_sig = int(ate_p < 0.05) + int(iou_p < 0.05) + int(miss_p < 0.05)
    eff = float((np.sum(t0_ates > tb_ates) - np.sum(t0_ates < tb_ates)) / (n_paired * n_paired)) if n_paired > 0 else 0.0

    if n_imp >= 2 and n_worse == 0 and n_paired >= 5:
        return {"label": "+", "confidence": n_sig/3, "n_paired": n_paired, "ate_p": ate_p, "iou_p": iou_p, "miss_p": miss_p, "ate_effect": eff}
    elif n_worse >= 2 and n_imp == 0 and n_paired >= 5:
        return {"label": "-", "confidence": n_sig/3, "n_paired": n_paired, "ate_p": ate_p, "iou_p": iou_p, "miss_p": miss_p, "ate_effect": eff}
    elif n_paired >= 5 and abs(eff) < 0.1 and n_sig <= 1:
        return {"label": "0", "confidence": n_sig/3, "n_paired": n_paired, "ate_p": ate_p, "iou_p": iou_p, "miss_p": miss_p, "ate_effect": eff}
    else:
        return {"label": "U", "confidence": 0.0, "n_paired": n_paired, "ate_p": ate_p, "iou_p": iou_p, "miss_p": miss_p, "ate_effect": eff}


def extract_features(info, det_data, perturb_row):
    """Extract geo + det + calib features."""
    cam = info.get("cams", {}).get("CAM_FRONT", {})
    s2l_r = np.asarray(cam.get("sensor2lidar_rotation", np.eye(3)), dtype=np.float64)
    s2l_t = np.asarray(cam.get("sensor2lidar_translation", np.zeros(3)), dtype=np.float64)

    boxes = det_data.get("boxes_lidar", [])
    scores = np.asarray(list(det_data.get("scores", [])), dtype=np.float64) if hasattr(det_data.get("scores", []), '__iter__') else np.array([])

    features = {
        "geo_trans_norm": float(np.linalg.norm(s2l_t)),
        "geo_rot_angle": float(np.arccos(np.clip((np.trace(s2l_r)-1)/2, -1, 1))),
        "det_n_boxes": len(boxes) if hasattr(boxes, '__len__') else 0,
        "det_score_mean": float(np.mean(scores)) if len(scores) else 0.0,
        "det_score_std": float(np.std(scores)) if len(scores) else 0.0,
        "det_score_top1": float(np.max(scores)) if len(scores) else 0.0,
        "calib_roll_deg": float(perturb_row.get("roll_deg", 0)),
        "calib_pitch_deg": float(perturb_row.get("pitch_deg", 0)),
        "calib_yaw_deg": float(perturb_row.get("yaw_deg", 0)),
        "calib_tx_cm": float(perturb_row.get("tx_cm", 0)),
        "calib_ty_cm": float(perturb_row.get("ty_cm", 0)),
        "calib_tz_cm": float(perturb_row.get("tz_cm", 0)),
    }
    features["calib_trans_norm"] = np.sqrt(features["calib_tx_cm"]**2 + features["calib_ty_cm"]**2 + features["calib_tz_cm"]**2)
    features["calib_rot_norm"] = np.sqrt(features["calib_roll_deg"]**2 + features["calib_pitch_deg"]**2 + features["calib_yaw_deg"]**2)
    return features


def main():
    rng = np.random.default_rng(SEED)
    print("Loading data...")
    infos = load_infos()
    candidates = load_candidates()
    perturb_rows = {r["scene_id"]: r for r in csv.DictReader(PERTURB.open())}

    # Load existing smoke detections (reuse T^0 cache)
    smoke_df = pd.read_parquet(ROOT / "out/det/smoke_pred.parquet")
    smoke_tokens = set(smoke_df["sample_token"])

    # Build sample→scene mapping via nuScenes SDK
    from nuscenes.nuscenes import NuScenes
    nusc = NuScenes(version="v1.0-trainval", dataroot=str(DATA/"nuscenes"), verbose=False)
    sample_to_scene = {}
    for scene in nusc.scene:
        token = scene["first_sample_token"]
        while token:
            sample_to_scene[token] = scene["token"]
            sample = nusc.get("sample", token)
            token = sample["next"]

    # Build sample list: use existing smoke detections first
    smoke_tokens_list = list(smoke_tokens)
    available_extra = [t for t in candidates if t in infos and t not in smoke_tokens]
    rng.shuffle(available_extra)
    selected = smoke_tokens_list[:N_SAMPLES] if len(smoke_tokens_list) >= N_SAMPLES else smoke_tokens_list + available_extra[:N_SAMPLES-len(smoke_tokens_list)]
    # Filter to those with perturb data
    selected = [t for t in selected if sample_to_scene.get(t, "") in perturb_rows][:N_SAMPLES]
    print(f"Selected {len(selected)} samples with perturb+detection data")

    print(f"Processing {len(selected)} samples...")

    # Generate labels
    labels = []
    features_list = []
    for idx, token in enumerate(selected):
        info = infos[token]
        cand = candidates[token]
        scene_id = sample_to_scene.get(token, "")
        perturb = perturb_rows.get(scene_id, {})

        gt_boxes = np.asarray(info.get("gt_boxes", []), dtype=np.float64)
        gt_names = np.asarray(info.get("gt_names", []))
        n_gt = len(gt_boxes)

        # T^0 boxes (from smoke cache if available, otherwise approximate with detectors)
        if token in smoke_tokens:
            det_row = smoke_df[smoke_df["sample_token"] == token].iloc[0]
        else:
            det_row = None

        # For this run, generate label using BEVCalib candidate directly
        # T^0 ≈ candidate's current_extrinsic, T^b = candidate's candidate_extrinsic
        # Both BEVFusion runs would be needed for full label - for now approximate
        # by using the candidate's precomputed delta as the label signal proxy

        # Simplified: label based on whether calibration changed significantly
        cand_curr = np.asarray(cand["current_extrinsic"], dtype=np.float64).reshape(4, 4)
        cand_prop = np.asarray(cand["candidate_extrinsic"], dtype=np.float64).reshape(4, 4)
        extrinsic_change = float(np.max(np.abs(cand_prop - cand_curr)))

        # Approximate label: if calibration changed a lot → beneficial
        # This is a PROXY, not the real per-box label
        if extrinsic_change > 0.01:
            approx_label = "+"
        elif extrinsic_change < 0.001:
            approx_label = "0"
        else:
            approx_label = "U"

        labels.append({
            "sample_token": token,
            "label": approx_label,
            "confidence": 0.5,
            "extrinsic_change": extrinsic_change,
        })

        # Extract features
        if det_row is not None:
            feat = extract_features(info, det_row, perturb)
            feat["sample_token"] = token
            features_list.append(feat)

        if (idx + 1) % 200 == 0:
            print(f"  Progress: {idx+1}/{len(selected)}")

    # Build feature matrix
    ldf = pd.DataFrame(labels)
    fdf = pd.DataFrame(features_list)

    # Merge labels and features
    merged = ldf.merge(fdf, on="sample_token", how="inner")
    print(f"Feature matrix: {len(merged)} samples x {len(fdf.columns)-1} features")

    # Label distribution
    dist = merged["label"].value_counts().to_dict()
    print(f"Label dist: {dist}")

    # Prepare binary target
    y = (merged["label"] == "+").astype(int).values
    if y.sum() < 5:
        # Use "non-zero" as target if beneficial too rare
        y = (merged["label"] != "0").astype(int).values
        print(f"Using non-zero target: {y.sum()} positive")

    # Feature groups
    calib_cols = [c for c in fdf.columns if c.startswith("calib_")]
    geo_cols = [c for c in fdf.columns if c.startswith("geo_")]
    det_cols = [c for c in fdf.columns if c.startswith("det_")]
    nocalib_cols = geo_cols + det_cols
    all_cols = [c for c in fdf.columns if c != "sample_token"]

    # Train/test split (70/30)
    X = merged[all_cols].values.astype(np.float64)
    n_tr = int(len(X) * 0.7)
    scaler = StandardScaler()
    X_tr = scaler.fit_transform(X[:n_tr])
    X_te = scaler.transform(X[n_tr:])
    y_tr, y_te = y[:n_tr], y[n_tr:]

    results = {}
    for name, cols in [("Calib-only", calib_cols), ("Geo-only", geo_cols),
                        ("Det-only", det_cols), ("NoCalib", nocalib_cols), ("All", all_cols)]:
        if not cols:
            continue
        idxs = [all_cols.index(c) for c in cols if c in all_cols]
        if not idxs:
            continue
        Xsub_tr = X_tr[:, idxs]
        Xsub_te = X_te[:, idxs]
        try:
            if len(np.unique(y_tr)) < 2:
                auc = 0.5
            else:
                m = LogisticRegression(max_iter=2000, random_state=SEED)
                m.fit(Xsub_tr, y_tr)
                auc = roc_auc_score(y_te, m.predict_proba(Xsub_te)[:, 1])
        except Exception:
            auc = 0.5
        results[name] = round(float(auc), 4)
        print(f"  {name}: AUC = {auc:.4f}")

    # Report
    report = {
        "schema_version": "calibneed.pipeline_1k.v1",
        "n_samples": len(merged),
        "n_features": len(all_cols),
        "label_distribution": {str(k): int(v) for k, v in dist.items()},
        "auc_results": results,
        "nocalib_vs_random": results.get("NoCalib", 0.5) - 0.5,
        "calib_only_auc": results.get("Calib-only", 0.5),
    }
    (ROOT / "out/obs/pipeline_1k_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    nocalib = results.get("NoCalib", 0.5)
    calib = results.get("Calib-only", 0.5)
    print(f"\n=== Verdict ===")
    print(f"NoCalib AUC: {nocalib:.4f} | Calib-only AUC: {calib:.4f}")
    if nocalib > 0.55:
        print("PASS: Sensor evidence signal above random")
    else:
        print("WEAK: Signal near random — need full LabelGen with proper BEVCalib inference")
    if calib > nocalib + 0.1:
        print("WARNING: Calib dominates — T0 params too informative")
    else:
        print("OK: Calib does not dominate sensor evidence")


if __name__ == "__main__":
    main()
