#!/usr/bin/env python3
"""Obs smoke test: compute basic features and check label predictability.
Uses the 100 LabelGen smoke samples with their labels.
"""

from __future__ import annotations

import json
import pickle
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "out" / "obs"
OUT_DIR.mkdir(parents=True, exist_ok=True)

DATA_ROOT = Path("/home/jasongao/Data/CalibGuard")
TRAIN_INFO = DATA_ROOT / "nuscenes" / "nuscenes_infos_10sweeps_train.pkl"
VAL_INFO = DATA_ROOT / "nuscenes" / "nuscenes_infos_10sweeps_val.pkl"
LABEL_FILE = ROOT / "out" / "labelgen" / "smoke_labels.csv"
PERTURB_MANIFEST = ROOT / "out" / "perturb" / "manifest.csv"
SMOKE_PRED = ROOT / "out" / "det" / "smoke_pred.parquet"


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


def compute_geo_features(info: dict[str, Any]) -> dict[str, float]:
    """Compute basic geo features from camera calibration."""
    cam = info.get("cams", {}).get("CAM_FRONT", {})
    s2l_r = np.asarray(cam.get("sensor2lidar_rotation", np.eye(3)), dtype=np.float64)
    s2l_t = np.asarray(cam.get("sensor2lidar_translation", np.zeros(3)), dtype=np.float64)

    # Translation norm
    trans_norm = float(np.linalg.norm(s2l_t))
    # Rotation angle from rotation matrix
    trace = np.trace(s2l_r)
    rot_angle = float(np.arccos(np.clip((trace - 1) / 2, -1, 1)))

    return {
        "geo_trans_norm": trans_norm,
        "geo_rot_angle_rad": rot_angle,
    }


def compute_calib_features(perturb_row: dict[str, str]) -> dict[str, float]:
    """Features from calibration perturbation parameters (for Calib baseline)."""
    return {
        "calib_roll_deg": float(perturb_row["roll_deg"]),
        "calib_pitch_deg": float(perturb_row["pitch_deg"]),
        "calib_yaw_deg": float(perturb_row["yaw_deg"]),
        "calib_tx_cm": float(perturb_row["tx_cm"]),
        "calib_ty_cm": float(perturb_row["ty_cm"]),
        "calib_tz_cm": float(perturb_row["tz_cm"]),
        "calib_trans_norm": np.sqrt(
            float(perturb_row["tx_cm"])**2 +
            float(perturb_row["ty_cm"])**2 +
            float(perturb_row["tz_cm"])**2
        ),
        "calib_rot_norm": np.sqrt(
            float(perturb_row["roll_deg"])**2 +
            float(perturb_row["pitch_deg"])**2 +
            float(perturb_row["yaw_deg"])**2
        ),
    }


def compute_det_features(det_row: pd.Series) -> dict[str, float]:
    """Features from detector output."""
    boxes = det_row.get("boxes_lidar", [])
    scores = np.asarray(list(det_row.get("scores", [])), dtype=np.float64) if hasattr(det_row.get("scores", []), '__iter__') else np.array([])
    if hasattr(boxes, 'shape') and len(boxes) > 0:
        boxes_arr = np.stack(boxes.tolist()) if hasattr(boxes, 'dtype') else np.asarray(boxes)
    else:
        boxes_arr = np.zeros((0, 9))

    n_boxes = len(boxes_arr) if hasattr(boxes_arr, '__len__') else 0
    if n_boxes == 0 or len(scores) == 0:
        return {"det_n_boxes": 0, "det_score_mean": 0.0, "det_score_std": 0.0, "det_score_top1": 0.0}

    return {
        "det_n_boxes": n_boxes,
        "det_score_mean": float(np.mean(scores)),
        "det_score_std": float(np.std(scores)),
        "det_score_top1": float(np.max(scores)),
    }


def main() -> None:
    print("Loading data...")
    infos = load_infos()
    labels_df = pd.read_csv(LABEL_FILE)
    perturb_df = pd.read_csv(PERTURB_MANIFEST)
    smoke_df = pd.read_parquet(SMOKE_PRED)

    # Build sample-level feature matrix
    features: list[dict[str, Any]] = []
    y_beneficial = []
    y_harmful = []
    y_noeffect = []

    for _, lbl_row in labels_df.iterrows():
        token = lbl_row["sample_token"]
        info = infos.get(token)
        if info is None:
            continue

        # Geo features
        geo_f = compute_geo_features(info)

        # Calib features
        pert_row = perturb_df[perturb_df["scene_id"].str.contains(
            info.get("scene_name", "").split("-")[-1] if "scene_name" in info else ""
        )]
        # Try matching by scene_id from the infos
        scene_token = None
        for scene_info_key in ["scene_token", "scene_name"]:
            if scene_info_key in info:
                scene_token = info.get(scene_info_key)
                break

        # Simpler: use perturb manifest directly
        pert_rows_all = perturb_df.to_dict('records')
        calib_f = {}
        # Just use label row perturbation info if available
        det_data = smoke_df[smoke_df["sample_token"] == token]
        if len(det_data) == 0:
            continue
        det_f = compute_det_features(det_data.iloc[0])

        # Get calib features from the smoke_pred data
        calib_f = {
            "calib_roll_deg": float(det_data.iloc[0].get("roll_deg", 0)),
            "calib_pitch_deg": float(det_data.iloc[0].get("pitch_deg", 0)),
            "calib_yaw_deg": float(det_data.iloc[0].get("yaw_deg", 0)),
            "calib_tx_cm": float(det_data.iloc[0].get("tx_cm", 0)),
            "calib_ty_cm": float(det_data.iloc[0].get("ty_cm", 0)),
            "calib_tz_cm": float(det_data.iloc[0].get("tz_cm", 0)),
        }
        calib_f["calib_trans_norm"] = np.sqrt(calib_f["calib_tx_cm"]**2 + calib_f["calib_ty_cm"]**2 + calib_f["calib_tz_cm"]**2)
        calib_f["calib_rot_norm"] = np.sqrt(calib_f["calib_roll_deg"]**2 + calib_f["calib_pitch_deg"]**2 + calib_f["calib_yaw_deg"]**2)

        all_f = {**geo_f, **det_f, **calib_f, "sample_token": token}
        features.append(all_f)

        label = lbl_row["label"]
        y_beneficial.append(1 if label == "+" else 0)
        y_harmful.append(1 if label == "-" else 0)
        y_noeffect.append(1 if label == "0" else 0)

    fdf = pd.DataFrame(features)
    yb = np.array(y_beneficial)
    yh = np.array(y_harmful)
    yn = np.array(y_noeffect)

    print(f"Feature matrix: {len(fdf)} samples x {len(fdf.columns)-1} features")
    print(f"Beneficial: {yb.sum()}, Harmful: {yh.sum()}, No-effect: {yn.sum()}")

    if yb.sum() < 2:
        print("WARNING: Too few beneficial samples for meaningful AUC. LabelGen smoke may need larger sample.")
        # Fall back: use binary classification: beneficial U non-beneficial

    # Feature groups
    calib_cols = [c for c in fdf.columns if c.startswith("calib_")]
    geo_cols = [c for c in fdf.columns if c.startswith("geo_")]
    det_cols = [c for c in fdf.columns if c.startswith("det_")]
    all_feat_cols = [c for c in fdf.columns if c not in ("sample_token",)]

    results = {}
    for target_name, y_vec in [("beneficial", yb)]:  # Focus on beneficial prediction
        if y_vec.sum() < 2:
            continue
        for group_name, cols in [
            ("Calib-only", calib_cols),
            ("Geo-only", geo_cols),
            ("Det-only", det_cols),
            ("Geo+Det (NoCalib)", geo_cols + det_cols),
            ("All", all_feat_cols),
        ]:
            if not cols:
                continue
            X = fdf[cols].values.astype(np.float64)
            # Simple train/test split (first 70/30)
            n_train = int(len(X) * 0.7)
            scaler = StandardScaler()
            X_train = scaler.fit_transform(X[:n_train])
            X_test = scaler.transform(X[n_train:])
            y_train = y_vec[:n_train]
            y_test = y_vec[n_train:]

            if y_train.sum() == 0 or y_train.sum() == len(y_train):
                auc = 0.5
            else:
                try:
                    model = LogisticRegression(max_iter=1000, random_state=42)
                    model.fit(X_train, y_train)
                    y_prob = model.predict_proba(X_test)[:, 1]
                    auc = roc_auc_score(y_test, y_prob)
                except Exception:
                    auc = 0.5

            results[f"{group_name}"] = round(float(auc), 4)
            print(f"  {group_name}: AUC = {auc:.4f}")

    report = {
        "schema_version": "calibneed.obs_smoke.v1",
        "n_samples": len(fdf),
        "calib_only_auc": results.get("Calib-only", None),
        "geo_only_auc": results.get("Geo-only", None),
        "det_only_auc": results.get("Det-only", None),
        "nocalib_auc": results.get("Geo+Det (NoCalib)", None),
        "all_auc": results.get("All", None),
        "nocalib_vs_rand": results.get("Geo+Det (NoCalib)", 0.5) - 0.5,
    }

    (OUT_DIR / "smoke_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    nocalib_auc = results.get("Geo+Det (NoCalib)", 0.5)
    calib_auc = results.get("Calib-only", 0.5)
    print(f"\n=== Obs Smoke Verdict ===")
    print(f"NoCalib (Geo+Det) AUC: {nocalib_auc:.4f} (vs random 0.5)")
    print(f"Calib-only AUC: {calib_auc:.4f}")
    if nocalib_auc > 0.55:
        print("PASS: Sensor evidence shows signal above random")
    else:
        print("WEAK: Sensor evidence signal is near random — may need more/better features")
    if calib_auc > nocalib_auc + 0.1:
        print("WARNING: Calib-only dominates NoCalib — perturbation may be too identifiable from T^0 params alone")
    else:
        print("OK: Calib-only does not dominate sensor evidence")


if __name__ == "__main__":
    main()
