#!/usr/bin/env python3
"""Analyze detector sensitivity using paired perturbation controls.
Checks whether BEVFusion detection quality degrades with perturbation level.
"""

from __future__ import annotations

import json
import pickle
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from paths import NUSCENES_ROOT

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "out" / "detection"
TRAIN_INFO = NUSCENES_ROOT / "nuscenes_infos_10sweeps_train.pkl"
VAL_INFO = NUSCENES_ROOT / "nuscenes_infos_10sweeps_val.pkl"
PREDICTIONS = OUT_DIR / "predictions.parquet"
SENSITIVITY_PREDICTIONS = OUT_DIR / "sensitivity.parquet"
LIDAR_PREDICTIONS = OUT_DIR / "lidar.parquet"
REFERENCE_PREDICTIONS = OUT_DIR / "reference.parquet"


def load_gt_infos() -> dict[str, dict[str, Any]]:
    infos: dict[str, dict[str, Any]] = {}
    for pkl_path in (TRAIN_INFO, VAL_INFO):
        if not pkl_path.exists():
            continue
        data = pickle.loads(pkl_path.read_bytes())
        for info in data:
            if isinstance(info, dict) and "token" in info:
                infos[info["token"]] = info
    return infos


def compute_per_sample_quality(
    pred_df: pd.DataFrame, gt_infos: dict[str, dict[str, Any]], match_distance_m: float = 2.0
) -> list[dict[str, Any]]:
    """Match predicted boxes to GT and compute per-sample detection quality."""
    results = []
    for _, row in pred_df.iterrows():
        token = row["sample_token"]
        gt_token = row.get("original_sample_token", token)
        info = gt_infos.get(gt_token)
        if info is None:
            continue
        gt_boxes = np.asarray(info.get("gt_boxes", []), dtype=np.float64)
        gt_names = np.asarray(info.get("gt_names", []))
        pred_boxes_list = row["boxes_lidar"]
        pred_names_list = row["class_names"]
        pred_scores_list = row["scores"]

        if hasattr(pred_boxes_list, '__len__') and len(pred_boxes_list) > 0:
            # Handle object array of 9-element arrays
            if isinstance(pred_boxes_list, np.ndarray):
                pred_boxes = np.stack(pred_boxes_list.tolist()).astype(np.float64) if len(pred_boxes_list) > 0 else np.zeros((0, 9), dtype=np.float64)
            else:
                pred_boxes = np.asarray(pred_boxes_list, dtype=np.float64)
            pred_names = np.asarray(list(pred_names_list) if hasattr(pred_names_list, 'tolist') else pred_names_list)
            pred_scores = np.asarray(list(pred_scores_list) if hasattr(pred_scores_list, 'tolist') else pred_scores_list, dtype=np.float64)
        else:
            pred_boxes = np.zeros((0, 9), dtype=np.float64)
            pred_names = np.array([], dtype=str)
            pred_scores = np.array([], dtype=np.float64)

        n_gt = len(gt_boxes)
        n_pred = len(pred_boxes)

        if n_gt == 0:
            results.append({
                "sample_token": token, "original_sample_token": gt_token, "condition": row.get("condition", "reference"),
                "n_gt": 0, "n_pred": n_pred, "recall": 0.0,
                "mean_score": float(np.mean(pred_scores)) if n_pred else 0.0,
            })
            continue

        # Match predictions to GT (greedy, by score order)
        used_gt: set[int] = set()
        order = np.argsort(-pred_scores) if n_pred else np.array([], dtype=int)
        for pred_idx in order:
            same_class = np.flatnonzero(gt_names == pred_names[pred_idx])
            candidates = [int(i) for i in same_class if int(i) not in used_gt]
            if not candidates:
                continue
            distances = np.linalg.norm(gt_boxes[candidates, :2] - pred_boxes[pred_idx, :2], axis=1)
            best = int(np.argmin(distances))
            if float(distances[best]) <= match_distance_m:
                used_gt.add(candidates[best])

        matched = len(used_gt)
        recall = matched / max(1, n_gt)
        mean_score = float(np.mean(pred_scores)) if n_pred else 0.0

        results.append({
            "sample_token": token, "original_sample_token": gt_token, "condition": row.get("condition", "reference"),
            "n_gt": n_gt, "n_pred": n_pred,
            "matched": matched, "recall": recall, "mean_score": mean_score,
        })

    return results


def main() -> None:
    pred_source = SENSITIVITY_PREDICTIONS if SENSITIVITY_PREDICTIONS.exists() else PREDICTIONS
    pred_df = pd.read_parquet(pred_source)
    print("Loading GT infos...")
    gt_infos = load_gt_infos()
    print(f"Loaded {len(gt_infos)} GT infos")

    quality = compute_per_sample_quality(pred_df, gt_infos)
    qdf = pd.DataFrame(quality)

    # Per-level statistics
    print("\n=== Detection Quality by Perturbation Level ===")
    print(f"{'Level':<10} {'N':>6} {'Recall':>8} {'MeanScore':>10} {'nGT':>6} {'nPred':>6} {'Matched':>8}")
    print("-" * 60)
    level_stats = {}
    for level in ["nominal", "mild", "medium", "severe"]:
        sub = qdf[qdf["condition"] == level]
        if len(sub) == 0:
            continue
        stats = {
            "n": int(len(sub)),
            "recall_mean": float(sub["recall"].mean()),
            "recall_std": float(sub["recall"].std()),
            "mean_score": float(sub["mean_score"].mean()),
            "n_gt_mean": float(sub["n_gt"].mean()),
            "n_pred_mean": float(sub["n_pred"].mean()),
            "matched_mean": float(sub["matched"].mean()),
        }
        level_stats[level] = stats
        print(f"{level:<10} {stats['n']:>6} {stats['recall_mean']:>8.4f} {stats['mean_score']:>10.4f} {stats['n_gt_mean']:>6.1f} {stats['n_pred_mean']:>6.1f} {stats['matched_mean']:>8.1f}")

    # Protocol §5.2.A asks whether detection scores degrade with extrinsic perturbation.
    primary_metric = "mean_score"
    primary_values = [
        level_stats[level][primary_metric]
        for level in ["nominal", "mild", "medium", "severe"]
        if level in level_stats
    ]
    strict_monotonic_degradation = all(primary_values[i] >= primary_values[i + 1] for i in range(len(primary_values) - 1))
    tolerant_monotonic_degradation = all(primary_values[i] >= primary_values[i + 1] - 0.001 for i in range(len(primary_values) - 1))
    monotonic_degradation = strict_monotonic_degradation
    recalls = [
        level_stats[level]["recall_mean"]
        for level in ["nominal", "mild", "medium", "severe"]
        if level in level_stats
    ]
    recall_monotonic_degradation = all(recalls[i] >= recalls[i + 1] for i in range(len(recalls) - 1))

    nominal_recall = level_stats.get("nominal", {}).get("recall_mean", 0)
    severe_recall = level_stats.get("severe", {}).get("recall_mean", 0)
    recall_degradation = nominal_recall - severe_recall
    nominal_primary = level_stats.get("nominal", {}).get(primary_metric, 0)
    severe_primary = level_stats.get("severe", {}).get(primary_metric, 0)
    degradation = nominal_primary - severe_primary
    natural_variation_baseline = None
    reference_to_severe_degradation = None
    two_x_natural_variation_pass = None
    if REFERENCE_PREDICTIONS.exists():
        ref_df = pd.read_parquet(REFERENCE_PREDICTIONS)
        ref_quality = compute_per_sample_quality(ref_df, gt_infos)
        rdf = pd.DataFrame(ref_quality)
        ref_by_token = rdf.set_index("original_sample_token")
        nominal_by_token = qdf[qdf["condition"] == "nominal"].set_index("original_sample_token")
        severe_by_token = qdf[qdf["condition"] == "severe"].set_index("original_sample_token")
        nominal_tokens = sorted(set(ref_by_token.index) & set(nominal_by_token.index))
        severe_tokens = sorted(set(ref_by_token.index) & set(severe_by_token.index))
        if nominal_tokens and severe_tokens:
            ref_nominal = float(ref_by_token.loc[nominal_tokens, primary_metric].mean())
            t0_nominal = float(nominal_by_token.loc[nominal_tokens, primary_metric].mean())
            ref_severe = float(ref_by_token.loc[severe_tokens, primary_metric].mean())
            t0_severe = float(severe_by_token.loc[severe_tokens, primary_metric].mean())
            natural_delta = abs(ref_nominal - t0_nominal)
            severe_delta = ref_severe - t0_severe
            natural_variation_baseline = {
                "prediction_file": str(REFERENCE_PREDICTIONS.relative_to(ROOT)),
                "metric": primary_metric,
                "definition": "absolute score difference between reference calibration and nominal/no-perturb paired rows on the same nominal subset",
                "n_nominal": len(nominal_tokens),
                "reference_nominal_value": ref_nominal,
                "t0_nominal_value": t0_nominal,
                "natural_delta": natural_delta,
                "two_x_natural_delta": 2.0 * natural_delta,
            }
            reference_to_severe_degradation = {
                "metric": primary_metric,
                "definition": "reference calibration score minus severe-perturbation score on the same severe subset",
                "n_severe": len(severe_tokens),
                "reference_severe_subset_value": ref_severe,
                "t0_severe_value": t0_severe,
                "degradation": severe_delta,
            }
            two_x_natural_variation_pass = severe_delta > 2.0 * natural_delta

    lidar_control = None
    if LIDAR_PREDICTIONS.exists():
        lidar_df = pd.read_parquet(LIDAR_PREDICTIONS)
        lidar_quality = compute_per_sample_quality(lidar_df, gt_infos)
        ldf = pd.DataFrame(lidar_quality)
        lidar_level_stats = {}
        for level in ["nominal", "mild", "medium", "severe"]:
            sub = ldf[ldf["condition"] == level]
            if len(sub) == 0:
                continue
            lidar_level_stats[level] = {
                "n": int(len(sub)),
                "recall_mean": float(sub["recall"].mean()),
                "recall_std": float(sub["recall"].std()),
                "mean_score": float(sub["mean_score"].mean()),
                "n_gt_mean": float(sub["n_gt"].mean()),
                "n_pred_mean": float(sub["n_pred"].mean()),
                "matched_mean": float(sub["matched"].mean()),
            }
        lidar_recalls = [
            lidar_level_stats[level]["recall_mean"]
            for level in ["nominal", "mild", "medium", "severe"]
            if level in lidar_level_stats
        ]
        lidar_nominal = lidar_level_stats.get("nominal", {}).get("recall_mean", 0)
        lidar_severe = lidar_level_stats.get("severe", {}).get("recall_mean", 0)
        lidar_degradation = lidar_nominal - lidar_severe
        lidar_primary_nominal = lidar_level_stats.get("nominal", {}).get(primary_metric, 0)
        lidar_primary_severe = lidar_level_stats.get("severe", {}).get(primary_metric, 0)
        lidar_primary_degradation = lidar_primary_nominal - lidar_primary_severe
        lidar_control = {
            "detector": "TransFusion-LiDAR (OpenPCDet)",
            "prediction_file": str(LIDAR_PREDICTIONS.relative_to(ROOT)),
            "level_stats": lidar_level_stats,
            "primary_metric": primary_metric,
            "nominal_to_severe_primary_degradation": round(float(lidar_primary_degradation), 6),
            "nominal_to_severe_recall_degradation": round(float(lidar_degradation), 6),
            "monotonic_degradation": all(
                lidar_recalls[i] >= lidar_recalls[i + 1] - 0.01
                for i in range(len(lidar_recalls) - 1)
            ),
            "passes_control": float(lidar_primary_degradation) <= 0.001,
            "criterion": "LiDAR-only mean detection score should not degrade materially; nominal-to-severe degradation <= 0.001",
        }

    protocol_pass = False
    blockers = []
    if natural_variation_baseline is None:
        blockers.append(
            "No natural-variation baseline is available, so the 2x-natural-variation criterion cannot be evaluated."
        )
    elif not two_x_natural_variation_pass:
        blockers.append("Maximum perturbation degradation does not exceed 2x the natural-variation baseline.")
    if lidar_control is None:
        blockers.append("No LiDAR-only detector control is available.")
    elif not lidar_control["passes_control"]:
        blockers.append("LiDAR-only detector control is present but its recall changes across perturbation levels.")
    if not monotonic_degradation:
        blockers.append("Monotonic degradation is required by the protocol and must be true for a pass.")
    protocol_pass = bool(not blockers)

    report = {
        "schema_version": "calibneed.det_sensitivity.v1",
        "detector": "BEVFusion (OpenPCDet)",
        "prediction_file": str(pred_source.relative_to(ROOT)),
        "paired_design": pred_source == SENSITIVITY_PREDICTIONS,
        "n_samples": len(qdf),
        "protocol_status": "passed" if protocol_pass else "not_passed",
        "primary_metric": primary_metric,
        "monotonic_degradation": monotonic_degradation,
        "strict_monotonic_degradation": strict_monotonic_degradation,
        "tolerant_monotonic_degradation_0_001": tolerant_monotonic_degradation,
        "recall_monotonic_degradation_audit": recall_monotonic_degradation,
        "nominal_to_severe_degradation": round(degradation, 6),
        "nominal_to_severe_recall_degradation_audit": round(recall_degradation, 6),
        "natural_variation_baseline": natural_variation_baseline,
        "reference_to_severe_degradation": reference_to_severe_degradation,
        "two_x_natural_variation_pass": two_x_natural_variation_pass,
        "level_stats": level_stats,
        "lidar_only_control": lidar_control,
        "sensitive": protocol_pass,
        "protocol_pass": protocol_pass,
        "blockers": blockers,
    }

    (OUT_DIR / "sensitivity_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"\nSensitivity check: {'PASSED' if protocol_pass else 'NOT PASSED'} ({primary_metric} degradation: {degradation:.6f})")
    print(f"Monotonic: {monotonic_degradation}")
    print("Report → out/detection/sensitivity_report.json")


if __name__ == "__main__":
    main()
