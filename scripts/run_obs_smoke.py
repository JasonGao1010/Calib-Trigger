#!/usr/bin/env python3
"""Obs smoke: scene-disjoint observability checks for CalibNeed labels."""

from __future__ import annotations

import json
import os
import pickle
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.preprocessing import StandardScaler

from calibneed_geometry import cam2lidar_to_lidar2cam, sensor2lidar_to_cam2lidar

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "out" / "obs"
OUT_DIR.mkdir(parents=True, exist_ok=True)

DATA_ROOT = Path("/home/jasongao/Data/CalibGuard")
NUSCENES = DATA_ROOT / "nuscenes"
TRAIN_INFO = NUSCENES / "nuscenes_infos_10sweeps_train.pkl"
VAL_INFO = NUSCENES / "nuscenes_infos_10sweeps_val.pkl"
LABEL_FILE = Path(os.environ.get("CALIBNEED_LABEL_FILE", str(ROOT / "out" / "labelgen" / "perbox_labels.csv")))
SMOKE_PRED = Path(os.environ.get("CALIBNEED_DET_PRED", str(ROOT / "out" / "det" / "smoke_pred.parquet")))
SMOKE_INFO = NUSCENES / "calibneed_det_smoke.pkl"
LABEL_AUDIT = ROOT / "out" / "labelgen" / "label_audit.json"


def load_infos() -> dict[str, dict[str, Any]]:
    infos: dict[str, dict[str, Any]] = {}
    for pkl_path in (TRAIN_INFO, VAL_INFO):
        if not pkl_path.exists():
            continue
        for row in pickle.loads(pkl_path.read_bytes()):
            if isinstance(row, dict) and "token" in row:
                infos[row["token"]] = row
    return infos


def load_t0_infos() -> dict[str, dict[str, Any]]:
    if not SMOKE_INFO.exists():
        return {}
    out: dict[str, dict[str, Any]] = {}
    for info in pickle.loads(SMOKE_INFO.read_bytes()):
        token = info.get("calibneed_sample_token") or info.get("token")
        if token:
            out[token] = info
    return out


def safe_array(value: Any) -> np.ndarray:
    if value is None:
        return np.array([])
    if isinstance(value, np.ndarray):
        return np.asarray(value.tolist() if value.dtype == object else value)
    return np.asarray(value)


def compute_calib_features(info: dict[str, Any]) -> dict[str, float]:
    cam = info.get("cams", {}).get("CAM_FRONT", {})
    rot = np.asarray(cam.get("sensor2lidar_rotation", np.eye(3)), dtype=np.float64)
    trans = np.asarray(cam.get("sensor2lidar_translation", np.zeros(3)), dtype=np.float64)
    return {
        "calib_t0_trans_norm": float(np.linalg.norm(trans)),
        "calib_t0_rot_angle_rad": float(np.arccos(np.clip((np.trace(rot) - 1) / 2, -1, 1))),
        "calib_t0_det": float(np.linalg.det(rot)),
    }


def image_shape(info: dict[str, Any]) -> tuple[int, int]:
    cam = info.get("cams", {}).get("CAM_FRONT", {})
    img_path = NUSCENES / cam.get("data_path", "")
    img = cv2.imread(str(img_path))
    if img is None:
        return 900, 1600
    h, w = img.shape[:2]
    return h, w


def compute_geo_features(info: dict[str, Any]) -> dict[str, float]:
    cam = info.get("cams", {}).get("CAM_FRONT", {})
    lidar_path = NUSCENES / info.get("lidar_path", "")
    if not lidar_path.exists():
        return {
            "geo_point_count": 0.0,
            "geo_front_ratio": 0.0,
            "geo_in_image_ratio": 0.0,
            "geo_depth_mean": 0.0,
            "geo_depth_std": 0.0,
            "geo_depth_q10": 0.0,
            "geo_depth_q90": 0.0,
        }

    points = np.fromfile(lidar_path, dtype=np.float32).reshape(-1, 5)[:, :3].astype(np.float64)
    cam2lidar = sensor2lidar_to_cam2lidar(cam["sensor2lidar_rotation"], cam["sensor2lidar_translation"])
    lidar2cam = cam2lidar_to_lidar2cam(cam2lidar)
    homo = np.concatenate([points, np.ones((len(points), 1), dtype=np.float64)], axis=1)
    p_cam = (lidar2cam @ homo.T).T[:, :3]
    depth = p_cam[:, 2]
    front = depth > 1e-3
    h, w = image_shape(info)
    if not np.any(front):
        in_image = np.zeros_like(front)
        d_front = np.array([], dtype=np.float64)
    else:
        k = np.asarray(cam.get("camera_intrinsics", np.eye(3)), dtype=np.float64)
        uvw = (k @ p_cam[front].T).T
        uv = uvw[:, :2] / np.maximum(uvw[:, 2:3], 1e-6)
        in_front = (uv[:, 0] >= 0) & (uv[:, 0] < w) & (uv[:, 1] >= 0) & (uv[:, 1] < h)
        in_image = np.zeros_like(front)
        in_image[np.flatnonzero(front)] = in_front
        d_front = depth[front]

    return {
        "geo_point_count": float(len(points)),
        "geo_front_ratio": float(np.mean(front)),
        "geo_in_image_ratio": float(np.mean(in_image)),
        "geo_depth_mean": float(np.mean(d_front)) if len(d_front) else 0.0,
        "geo_depth_std": float(np.std(d_front)) if len(d_front) else 0.0,
        "geo_depth_q10": float(np.quantile(d_front, 0.1)) if len(d_front) else 0.0,
        "geo_depth_q90": float(np.quantile(d_front, 0.9)) if len(d_front) else 0.0,
    }


def compute_det_features(det_row: pd.Series) -> dict[str, float]:
    boxes = safe_array(det_row.get("boxes_lidar", []))
    scores = safe_array(det_row.get("scores", [])).astype(np.float64)
    names = list(det_row.get("class_names", []))
    n_boxes = int(len(boxes)) if boxes.ndim >= 1 else 0
    if n_boxes == 0 or len(scores) == 0:
        return {
            "det_n_boxes": 0.0,
            "det_score_mean": 0.0,
            "det_score_std": 0.0,
            "det_score_top1": 0.0,
            "det_score_q10": 0.0,
            "det_low_score_ratio": 0.0,
            "det_class_entropy": 0.0,
        }
    _, counts = np.unique(names, return_counts=True)
    probs = counts / max(1, counts.sum())
    entropy = -float(np.sum(probs * np.log(np.maximum(probs, 1e-12))))
    return {
        "det_n_boxes": float(n_boxes),
        "det_score_mean": float(np.mean(scores)),
        "det_score_std": float(np.std(scores)),
        "det_score_top1": float(np.max(scores)),
        "det_score_q10": float(np.quantile(scores, 0.1)),
        "det_low_score_ratio": float(np.mean(scores < 0.1)),
        "det_class_entropy": entropy,
    }


def choose_scene_split(df: pd.DataFrame, targets: dict[str, pd.Series]) -> tuple[set[str], set[str], int]:
    scenes = np.array(sorted(df["scene_id"].astype(str).unique()))
    for seed in range(100):
        rng = np.random.default_rng(seed)
        shuffled = scenes.copy()
        rng.shuffle(shuffled)
        n_train = max(1, int(len(shuffled) * 0.7))
        train_scenes = set(shuffled[:n_train])
        test_scenes = set(shuffled[n_train:])
        ok = True
        train_mask = df["scene_id"].astype(str).isin(train_scenes).to_numpy()
        test_mask = df["scene_id"].astype(str).isin(test_scenes).to_numpy()
        for target in targets.values():
            y = target.to_numpy()
            if (
                len(np.unique(y[train_mask])) < 2
                or len(np.unique(y[test_mask])) < 2
                or int(y[train_mask].sum()) < 3
                or int(y[test_mask].sum()) < 3
            ):
                ok = False
                break
        if ok:
            return train_scenes, test_scenes, seed
    n_train = max(1, int(len(scenes) * 0.7))
    return set(scenes[:n_train]), set(scenes[n_train:]), -1


def eval_one_model(model: Any, df: pd.DataFrame, train_mask: np.ndarray, test_mask: np.ndarray, cols: list[str], y: np.ndarray) -> dict[str, Any]:
    y_train = y[train_mask]
    y_test = y[test_mask]
    if not cols or len(np.unique(y_train)) < 2 or len(np.unique(y_test)) < 2:
        return {"auc": None, "ap": None, "n_train_pos": int(y_train.sum()), "n_test_pos": int(y_test.sum())}
    x_train_raw = df.loc[train_mask, cols].to_numpy(dtype=np.float64)
    x_test_raw = df.loc[test_mask, cols].to_numpy(dtype=np.float64)
    if isinstance(model, LogisticRegression):
        scaler = StandardScaler()
        x_train = scaler.fit_transform(x_train_raw)
        x_test = scaler.transform(x_test_raw)
    else:
        x_train, x_test = x_train_raw, x_test_raw
    model.fit(x_train, y_train)
    prob = model.predict_proba(x_test)[:, 1]
    return {
        "auc": round(float(roc_auc_score(y_test, prob)), 4),
        "ap": round(float(average_precision_score(y_test, prob)), 4),
        "n_train_pos": int(y_train.sum()),
        "n_test_pos": int(y_test.sum()),
    }


def eval_group(df: pd.DataFrame, train_mask: np.ndarray, test_mask: np.ndarray, cols: list[str], y: np.ndarray) -> dict[str, Any]:
    return {
        "linear": eval_one_model(
            LogisticRegression(max_iter=2000, random_state=42, class_weight="balanced"),
            df,
            train_mask,
            test_mask,
            cols,
            y,
        ),
        "extra_trees": eval_one_model(
            ExtraTreesClassifier(n_estimators=500, random_state=42, class_weight="balanced", min_samples_leaf=2),
            df,
            train_mask,
            test_mask,
            cols,
            y,
        ),
    }


def main() -> None:
    print("Loading data...")
    infos = load_infos()
    t0_infos = load_t0_infos()
    labels_df = pd.read_csv(LABEL_FILE)
    smoke_df = pd.read_parquet(SMOKE_PRED)
    smoke_by_token = smoke_df.set_index("sample_token", drop=False)

    rows: list[dict[str, Any]] = []
    for _, label_row in labels_df.iterrows():
        token = label_row["sample_token"]
        if token not in smoke_by_token.index:
            continue
        info = t0_infos.get(token) or infos.get(token)
        if info is None:
            continue
        det_row = smoke_by_token.loc[token]
        row = {
            "sample_token": token,
            "scene_id": str(det_row["scene_id"]),
            "label": label_row["label"],
            **compute_calib_features(info),
            **compute_geo_features(info),
            **compute_det_features(det_row),
        }
        rows.append(row)

    fdf = pd.DataFrame(rows)
    if fdf.empty:
        report = {
            "schema_version": "calibneed.obs_smoke.v2",
            "protocol_status": "failed_no_feature_rows",
            "v1_8_compliant": False,
            "gate_ready": False,
            "blockers": [
                "No overlapping rows between labels, detector cache, and info files."
            ],
            "label_file": str(LABEL_FILE),
            "det_prediction_file": str(SMOKE_PRED),
        }
        (OUT_DIR / "smoke_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        raise SystemExit("No overlapping rows between labels and detector cache")
    label_counts = {str(k): int(v) for k, v in fdf["label"].value_counts().to_dict().items()}
    print(f"Feature matrix: {len(fdf)} samples x {len(fdf.columns) - 3} features")
    print(f"Label distribution: {label_counts}")

    eval_labels = fdf["label"].isin(["+", "-", "0"])
    targets = {
        "benefit": ((fdf["label"] == "+") & eval_labels).astype(int),
        "risk": ((fdf["label"] == "-") & eval_labels).astype(int),
        "waste": ((fdf["label"] == "0") & eval_labels).astype(int),
        "unknown": (fdf["label"] == "U").astype(int),
    }
    train_scenes, test_scenes, split_seed = choose_scene_split(fdf, targets)
    train_mask_all = fdf["scene_id"].isin(train_scenes).to_numpy()
    test_mask_all = fdf["scene_id"].isin(test_scenes).to_numpy()

    calib_cols = [c for c in fdf.columns if c.startswith("calib_")]
    geo_cols = [c for c in fdf.columns if c.startswith("geo_")]
    det_cols = [c for c in fdf.columns if c.startswith("det_")]
    groups = {
        "Calib-only": calib_cols,
        "Geo-only": geo_cols,
        "Det-only": det_cols,
        "Geo+Det (NoCalib)": geo_cols + det_cols,
        "All": calib_cols + geo_cols + det_cols,
    }

    results: dict[str, dict[str, Any]] = {}
    for name, target in targets.items():
        if name in {"benefit", "risk", "waste"}:
            valid = eval_labels.to_numpy()
        else:
            valid = np.ones(len(fdf), dtype=bool)
        y = target.to_numpy()[valid]
        sub = fdf.loc[valid].reset_index(drop=True)
        train_mask = sub["scene_id"].isin(train_scenes).to_numpy()
        test_mask = sub["scene_id"].isin(test_scenes).to_numpy()
        results[name] = {}
        for group_name, cols in groups.items():
            results[name][group_name] = eval_group(sub, train_mask, test_mask, cols, y)
            metric = results[name][group_name]
            lin = metric["linear"]
            xt = metric["extra_trees"]
            print(
                f"{name:>8} | {group_name:<18} "
                f"linear_auc={lin['auc']} linear_ap={lin['ap']} "
                f"xt_auc={xt['auc']} xt_ap={xt['ap']}"
            )

    nocalib_benefit_linear = results.get("benefit", {}).get("Geo+Det (NoCalib)", {}).get("linear", {})
    nocalib_benefit_xt = results.get("benefit", {}).get("Geo+Det (NoCalib)", {}).get("extra_trees", {})
    linear_pass = nocalib_benefit_linear.get("auc") is not None and nocalib_benefit_linear.get("auc") > 0.55
    nonlinear_warn = nocalib_benefit_xt.get("auc") is not None and nocalib_benefit_xt.get("auc") > 0.55
    protocol_pass = bool(linear_pass and nocalib_benefit_linear.get("ap", 0) > 0.05)
    benefit_sparse = int(label_counts.get("+", 0)) < 30 or int(nocalib_benefit_linear.get("n_test_pos", 0)) < 10
    label_audit = {}
    if LABEL_AUDIT.exists():
        label_audit = json.loads(LABEL_AUDIT.read_text(encoding="utf-8"))
    label_distribution_pass = bool(label_audit.get("distribution_pass", False))
    if protocol_pass and benefit_sparse:
        protocol_status = "sparse_benefit_signal"
    elif protocol_pass and not label_distribution_pass:
        protocol_status = "label_distribution_blocked_signal"
    elif protocol_pass:
        protocol_status = "passed"
    elif nonlinear_warn:
        protocol_status = "nonlinear_partial_signal"
    else:
        protocol_status = "signal_weak_not_passed"
    blockers = []
    if benefit_sparse:
        blockers.append("Benefit positives are sparse, so this is not enough for Gate training or threshold selection.")
    if not label_distribution_pass:
        blockers.extend(label_audit.get("blockers", ["Label distribution audit has not passed."]))
    report = {
        "schema_version": "calibneed.obs_smoke.v2",
        "protocol_status": protocol_status,
        "v1_8_compliant": True,
        "smoke_threshold_pass": protocol_pass,
        "gate_ready": bool(protocol_pass and not benefit_sparse and label_distribution_pass),
        "blockers": blockers,
        "n_samples": int(len(fdf)),
        "label_file": str(LABEL_FILE),
        "det_prediction_file": str(SMOKE_PRED),
        "label_distribution_pass": label_distribution_pass,
        "label_distribution": label_counts,
        "split": {
            "type": "scene_disjoint",
            "seed": split_seed,
            "n_train_scenes": len(train_scenes),
            "n_test_scenes": len(test_scenes),
            "n_train_samples": int(train_mask_all.sum()),
            "n_test_samples": int(test_mask_all.sum()),
        },
        "feature_groups": {k: len(v) for k, v in groups.items()},
        "tasks": results,
        "online_feature_leakage": {
            "uses_delta_truth": False,
            "uses_perturb_manifest": False,
            "uses_post_calibration_output": False,
            "uses_Tb_or_label_features": False,
        },
        "verdict": (
            "NoCalib benefit signal is above the smoke threshold, but positives are sparse."
            if protocol_pass and benefit_sparse
            else (
                "NoCalib benefit signal is above smoke threshold."
                if protocol_pass
                else "NoCalib benefit signal is not yet stable enough for a main claim."
            )
        ),
    }
    (OUT_DIR / "smoke_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
