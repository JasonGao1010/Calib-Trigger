#!/usr/bin/env python3
"""Generate protocol-style per-box labels from T0 and backend Tb detections."""

from __future__ import annotations

import json
import os
import pickle
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from detection import batch_tokens, forbidden_label_keys, pair_predictions, strip_labels
from geometry import patch_cam_front_from_lidar2cam
from paths import DATA_ROOT, NUSCENES_ROOT, OPENPCDET_ROOT, resolve_path
from scipy.optimize import linear_sum_assignment
from scipy.stats import binomtest, rankdata, wilcoxon
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "out" / "labels"
OUT_DIR.mkdir(parents=True, exist_ok=True)

DATA = DATA_ROOT
OPENPCDET = OPENPCDET_ROOT
OPENPCDET_TOOLS = OPENPCDET / "tools"
CFG = OPENPCDET_TOOLS / "cfgs" / "nuscenes_models" / "bevfusion.yaml"
CKPT = DATA / "checkpoints" / "openpcdet_bevfusion" / "openpcdet-bevfusion.pth"
SWINT = DATA / "checkpoints" / "openpcdet_bevfusion" / "swint-nuimages-pretrained.pth"
TRAIN_PKL = NUSCENES_ROOT / "nuscenes_infos_10sweeps_train.pkl"
VAL_PKL = NUSCENES_ROOT / "nuscenes_infos_10sweeps_val.pkl"
CALIBRATIONS = resolve_path(os.environ.get("CALIBNEED_CALIBRATION_OUT", str(ROOT / "out" / "calibration" / "predictions.jsonl")))
DETECTIONS = resolve_path(os.environ.get("CALIBNEED_DET_PRED", str(ROOT / "out" / "detection" / "predictions.parquet")))
N_SAMPLES = int(os.environ.get("CALIBNEED_SAMPLE_COUNT", "500"))
TB_INFO_NAME = "calibneed_perbox_Tb.pkl"
IOU_THRESH = 0.3


def load_infos() -> dict[str, dict[str, Any]]:
    infos: dict[str, dict[str, Any]] = {}
    for pkl_path in (TRAIN_PKL, VAL_PKL):
        if not pkl_path.exists():
            continue
        for row in pickle.loads(pkl_path.read_bytes()):
            if isinstance(row, dict) and "token" in row:
                infos[row["token"]] = row
    return infos


def as_box_array(value: Any) -> np.ndarray:
    if value is None:
        return np.zeros((0, 9), dtype=np.float64)
    if isinstance(value, np.ndarray):
        if value.size == 0:
            return np.zeros((0, 9), dtype=np.float64)
        arr = np.asarray(value.tolist() if value.dtype == object else value, dtype=np.float64)
    else:
        arr = np.asarray(value, dtype=np.float64)
    if arr.size == 0:
        return np.zeros((0, 9), dtype=np.float64)
    return arr.reshape(-1, arr.shape[-1])


def box_polygon(box: np.ndarray) -> Polygon:
    x, y, dx, dy, yaw = float(box[0]), float(box[1]), float(box[3]), float(box[4]), float(box[6])
    corners = np.array(
        [
            [dx / 2, dy / 2],
            [dx / 2, -dy / 2],
            [-dx / 2, -dy / 2],
            [-dx / 2, dy / 2],
        ],
        dtype=np.float64,
    )
    c, s = np.cos(yaw), np.sin(yaw)
    rot = np.array([[c, -s], [s, c]], dtype=np.float64)
    return Polygon(corners @ rot.T + np.array([x, y]))


def iou3d(box_a: np.ndarray, box_b: np.ndarray) -> float:
    pa = box_polygon(box_a)
    pb = box_polygon(box_b)
    if not pa.is_valid or not pb.is_valid:
        return 0.0
    inter_area = pa.intersection(pb).area
    if inter_area <= 0:
        return 0.0
    za_min = float(box_a[2] - box_a[5] / 2)
    za_max = float(box_a[2] + box_a[5] / 2)
    zb_min = float(box_b[2] - box_b[5] / 2)
    zb_max = float(box_b[2] + box_b[5] / 2)
    inter_h = max(0.0, min(za_max, zb_max) - max(za_min, zb_min))
    if inter_h <= 0:
        return 0.0
    inter_vol = inter_area * inter_h
    vol_a = max(0.0, float(box_a[3] * box_a[4] * box_a[5]))
    vol_b = max(0.0, float(box_b[3] * box_b[4] * box_b[5]))
    union = vol_a + vol_b - inter_vol
    return float(inter_vol / union) if union > 0 else 0.0


def match_boxes(gt_boxes: np.ndarray, gt_names: np.ndarray, pred_boxes: np.ndarray, pred_names: np.ndarray) -> tuple[list[dict[str, Any]], list[int]]:
    n_gt, n_pred = len(gt_boxes), len(pred_boxes)
    if n_gt == 0:
        return [], []
    if n_pred == 0:
        return [], list(range(n_gt))

    cost = np.full((n_gt, n_pred), 1e6, dtype=np.float64)
    iou_cache = np.zeros((n_gt, n_pred), dtype=np.float64)
    for gi in range(n_gt):
        for pi in range(n_pred):
            if str(gt_names[gi]) != str(pred_names[pi]):
                continue
            iou = iou3d(gt_boxes[gi], pred_boxes[pi])
            iou_cache[gi, pi] = iou
            if iou >= IOU_THRESH:
                cost[gi, pi] = 1.0 - iou

    rows, cols = linear_sum_assignment(cost)
    matches: list[dict[str, Any]] = []
    matched_gt: set[int] = set()
    for gi, pi in zip(rows, cols):
        if cost[gi, pi] >= 1e6:
            continue
        matched_gt.add(int(gi))
        matches.append(
            {
                "gt_idx": int(gi),
                "ate": float(np.linalg.norm(gt_boxes[gi, :3] - pred_boxes[pi, :3])),
                "iou": float(iou_cache[gi, pi]),
            }
        )
    missed = [i for i in range(n_gt) if i not in matched_gt]
    return matches, missed


def paired_rank_biserial(differences: np.ndarray) -> float:
    """Measure paired change direction without treating boxes as independent groups."""
    nonzero = differences[~np.isclose(differences, 0.0)]
    if len(nonzero) == 0:
        return 0.0
    ranks = rankdata(np.abs(nonzero))
    positive = float(ranks[nonzero > 0].sum())
    negative = float(ranks[nonzero < 0].sum())
    return (positive - negative) / float(ranks.sum())


def wilcoxon_p(a: np.ndarray, b: np.ndarray, alternative: str) -> float:
    try:
        if np.allclose(a, b):
            return 1.0
        return float(wilcoxon(a, b, alternative=alternative).pvalue)
    except ValueError:
        return 1.0


def generate_label(t0_matches: list[dict[str, Any]], t0_missed: list[int], tb_matches: list[dict[str, Any]], tb_missed: list[int], n_gt: int) -> dict[str, Any]:
    t0m = {m["gt_idx"]: m for m in t0_matches}
    tbm = {m["gt_idx"]: m for m in tb_matches}
    common = sorted(set(t0m) & set(tbm))
    n_paired = len(common)
    if n_paired < 5:
        return {"label": "U", "confidence": 0.0, "n_paired": n_paired, "reason": "too_few_paired_gt"}

    t0a = np.array([t0m[g]["ate"] for g in common], dtype=np.float64)
    tba = np.array([tbm[g]["ate"] for g in common], dtype=np.float64)
    t0i = np.array([t0m[g]["iou"] for g in common], dtype=np.float64)
    tbi = np.array([tbm[g]["iou"] for g in common], dtype=np.float64)

    ate_better_p = wilcoxon_p(t0a, tba, "greater")
    ate_worse_p = wilcoxon_p(tba, t0a, "greater")
    iou_better_p = wilcoxon_p(tbi, t0i, "greater")
    iou_worse_p = wilcoxon_p(t0i, tbi, "greater")

    t0_miss_set = set(t0_missed)
    tb_miss_set = set(tb_missed)
    t0_only_miss = len(t0_miss_set - tb_miss_set)
    tb_only_miss = len(tb_miss_set - t0_miss_set)
    discordant = t0_only_miss + tb_only_miss
    miss_p = float(binomtest(min(t0_only_miss, tb_only_miss), discordant, p=0.5).pvalue) if discordant else 1.0

    ate_improved = ate_better_p < 0.05 and float(np.median(t0a)) > float(np.median(tba))
    iou_improved = iou_better_p < 0.05 and float(np.median(tbi)) > float(np.median(t0i))
    miss_improved = miss_p < 0.05 and t0_only_miss > tb_only_miss

    ate_worse = ate_worse_p < 0.05 and float(np.median(tba)) > float(np.median(t0a))
    iou_worse = iou_worse_p < 0.05 and float(np.median(t0i)) > float(np.median(tbi))
    miss_worse = miss_p < 0.05 and tb_only_miss > t0_only_miss

    n_improved = int(ate_improved) + int(iou_improved) + int(miss_improved)
    n_worse = int(ate_worse) + int(iou_worse) + int(miss_worse)
    n_sig = sum(p < 0.05 for p in [ate_better_p, ate_worse_p, iou_better_p, iou_worse_p, miss_p])

    ate_effect = paired_rank_biserial(t0a - tba)
    iou_effect = paired_rank_biserial(tbi - t0i)
    miss_delta = (tb_only_miss - t0_only_miss) / max(1, n_gt)

    if n_improved >= 2 and n_worse == 0:
        label, confidence, reason = "+", min(1.0, n_improved / 3), "beneficial_2of3"
    elif n_worse >= 2 and n_improved == 0:
        label, confidence, reason = "-", min(1.0, n_worse / 3), "harmful_2of3"
    elif abs(ate_effect) < 0.1 and abs(iou_effect) < 0.1 and abs(miss_delta) < 0.05 and n_sig <= 1:
        label, confidence, reason = "0", max(0.0, 1.0 - max(abs(ate_effect), abs(iou_effect), abs(miss_delta) / 0.05)), "equivalent_effect"
    else:
        label, confidence, reason = "U", 0.0, "mixed_or_weak_signal"

    return {
        "label": label,
        "confidence": float(confidence),
        "reason": reason,
        "n_paired": int(n_paired),
        "ate_better_p": ate_better_p,
        "ate_worse_p": ate_worse_p,
        "iou_better_p": iou_better_p,
        "iou_worse_p": iou_worse_p,
        "miss_exact_p": miss_p,
        "ate_effect": ate_effect,
        "iou_effect": iou_effect,
        "miss_delta": miss_delta,
        "t0_only_miss": int(t0_only_miss),
        "tb_only_miss": int(tb_only_miss),
    }


def build_tb_infos(common: list[str], tb_preds: dict[str, dict[str, Any]], infos: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    tb_infos: list[dict[str, Any]] = []
    for token in common:
        info = infos.get(token)
        pred = tb_preds.get(token)
        if info is None or pred is None:
            continue
        tb = np.array(pred["Tb_lidar_to_camera"], dtype=np.float64).reshape(4, 4)
        # Ground-truth annotations are used only after inference to construct
        # offline labels; the detector itself receives deployment-visible data.
        tb_info = patch_cam_front_from_lidar2cam(strip_labels(info), tb)
        tb_info["calibneed_sample_token"] = token
        tb_infos.append(tb_info)
    return tb_infos


def run_bevfusion_tb(tb_infos: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    residual_labels = sorted({key for info in tb_infos for key in forbidden_label_keys(info)})
    if residual_labels:
        raise ValueError(f"candidate-extrinsic detector inputs contain annotations: {residual_labels}")
    info_path = NUSCENES_ROOT / TB_INFO_NAME
    info_path.write_bytes(pickle.dumps(tb_infos))

    sys.path.insert(0, str(OPENPCDET))
    sys.path.insert(0, str(OPENPCDET_TOOLS))
    import logging

    import _init_path  # noqa: F401
    import torch
    from pcdet.config import cfg, cfg_from_yaml_file
    from pcdet.datasets import build_dataloader
    from pcdet.models import build_network, load_data_to_gpu

    logger = logging.getLogger("perbox")
    logging.basicConfig(level=logging.WARNING)

    old_cwd = os.getcwd()
    try:
        os.chdir(str(OPENPCDET_TOOLS))
        cfg_from_yaml_file(str(CFG), cfg)
    finally:
        os.chdir(old_cwd)

    cfg.DATA_CONFIG.DATA_PATH = str(NUSCENES_ROOT)
    cfg.DATA_CONFIG.MAX_SWEEPS = max(1, 10)
    cfg.DATA_CONFIG.INFO_PATH["test"] = [TB_INFO_NAME]
    cfg.DATA_CONFIG.DATA_PROCESSOR[1].SHUFFLE_ENABLED["test"] = False
    if hasattr(cfg.MODEL, "IMAGE_BACKBONE"):
        cfg.MODEL.IMAGE_BACKBONE.INIT_CFG.checkpoint = str(SWINT)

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

    output_by_token: dict[str, dict[str, Any]] = {}
    with torch.no_grad():
        for idx, batch_dict in enumerate(loader):
            tokens = batch_tokens(batch_dict)
            load_data_to_gpu(batch_dict)
            pred_dicts, _ = model(batch_dict)
            annotations = dataset.generate_prediction_dicts(batch_dict, pred_dicts, cfg.CLASS_NAMES)
            for token, annotation in pair_predictions(tokens, annotations):
                if token in output_by_token:
                    raise ValueError(f"duplicate candidate-extrinsic detector output for {token}")
                output_by_token[token] = annotation
            if (idx + 1) % 50 == 0:
                print(f"  T_b detector progress: {idx + 1}/{len(loader)}")
    return output_by_token


def main() -> None:
    print("Loading data...")
    infos = load_infos()
    detection_df = pd.read_parquet(DETECTIONS)
    if detection_df["sample_token"].duplicated().any():
        raise ValueError("current-extrinsic detections contain duplicate sample tokens")
    tb_preds: dict[str, dict[str, Any]] = {}
    with CALIBRATIONS.open(encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            if row["sample_token"] in tb_preds:
                raise ValueError(f"duplicate calibration output for {row['sample_token']}")
            tb_preds[row["sample_token"]] = row

    common = [t for t in detection_df["sample_token"].tolist() if t in tb_preds and t in infos][:N_SAMPLES]
    print(f"Processing {len(common)} samples with T0 detector cache and backend Tb")
    tb_infos = build_tb_infos(common, tb_preds, infos)
    tb_annos = run_bevfusion_tb(tb_infos)
    missing = sorted(set(common) - set(tb_annos))
    extra = sorted(set(tb_annos) - set(common))
    if missing or extra:
        raise ValueError(f"candidate detector identity mismatch: missing={len(missing)}, extra={len(extra)}")

    labels: list[dict[str, Any]] = []
    for token in common:
        anno = tb_annos[token]
        info = infos[token]
        gt_boxes = as_box_array(info.get("gt_boxes", []))
        gt_names = np.asarray(info.get("gt_names", []))

        t0_row = detection_df.loc[detection_df["sample_token"] == token].iloc[0]
        t0_boxes = as_box_array(t0_row["boxes_lidar"])
        t0_names = np.asarray(list(t0_row["class_names"]))

        tb_boxes = as_box_array(anno.get("boxes_lidar", []))
        tb_names = np.asarray(anno.get("name", []))

        t0_matches, t0_missed = match_boxes(gt_boxes, gt_names, t0_boxes, t0_names)
        tb_matches, tb_missed = match_boxes(gt_boxes, gt_names, tb_boxes, tb_names)
        label = generate_label(t0_matches, t0_missed, tb_matches, tb_missed, len(gt_boxes))
        label["sample_token"] = token
        label["n_gt"] = int(len(gt_boxes))
        label["n_t0_match"] = int(len(t0_matches))
        label["n_tb_match"] = int(len(tb_matches))
        labels.append(label)

    ldf = pd.DataFrame(labels)
    labels_out = resolve_path(os.environ.get("CALIBNEED_LABELS_OUT", str(OUT_DIR / "labels.csv")))
    labels_out.parent.mkdir(parents=True, exist_ok=True)
    ldf.to_csv(labels_out, index=False)

    dist = ldf["label"].value_counts().to_dict() if len(ldf) else {}
    rates = {str(key): int(value) / len(ldf) for key, value in dist.items()} if len(ldf) else {}
    distribution_pass = rates.get("+", 0.0) >= 0.03 and rates.get("-", 0.0) >= 0.03
    blockers = []
    if rates.get("+", 0.0) < 0.03:
        blockers.append("beneficial label rate is below 3%")
    if rates.get("-", 0.0) < 0.03:
        blockers.append("harmful label rate is below 3%")
    report = {
        "schema_version": "calibneed.perbox.v2",
        "protocol_status": "labelgen_ready" if len(ldf) else "failed",
        "n": int(len(ldf)),
        "dist": {str(k): int(v) for k, v in dist.items()},
        "rates": rates,
        "distribution_pass": distribution_pass,
        "distribution_requirement": "beneficial and harmful labels each >= 3%",
        "blockers": blockers,
        "matching": "class + 3D IoU >= 0.3 + Hungarian",
        "tests": "bidirectional Wilcoxon + exact binomial test on discordant misses",
        "det_prediction_file": str(DETECTIONS),
        "calibration_file": str(CALIBRATIONS),
        "output": str(labels_out),
    }
    report_path = resolve_path(os.environ.get("CALIBNEED_LABELS_REPORT", str(OUT_DIR / "report.json")))
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Done. Labels -> {labels_out}; dist={report['dist']}")


if __name__ == "__main__":
    main()
