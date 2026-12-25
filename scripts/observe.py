#!/usr/bin/env python3
"""Measure whether pre-calibration evidence predicts offline outcomes."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from paths import resolve_path
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "analysis"
OUT.mkdir(parents=True, exist_ok=True)

FEATURES = resolve_path(os.environ.get("CALIBNEED_FEATURES", ROOT / "out" / "evidence" / "features.csv"))
LABELS = resolve_path(os.environ.get("CALIBNEED_LABEL_FILE", ROOT / "out" / "labels" / "labels.csv"))
LABEL_REPORT = ROOT / "out" / "labels" / "report.json"


def evaluate_model(
    model: Any,
    frame: pd.DataFrame,
    train_mask: np.ndarray,
    dev_mask: np.ndarray,
    columns: list[str],
    target: np.ndarray,
) -> dict[str, Any]:
    y_train = target[train_mask]
    y_dev = target[dev_mask]
    if not columns or len(np.unique(y_train)) < 2 or len(np.unique(y_dev)) < 2:
        return {"auc": None, "ap": None, "n_train_pos": int(y_train.sum()), "n_dev_pos": int(y_dev.sum())}
    train = frame.loc[train_mask, columns].to_numpy(dtype=np.float64)
    dev = frame.loc[dev_mask, columns].to_numpy(dtype=np.float64)
    if isinstance(model, LogisticRegression):
        scaler = StandardScaler()
        train = scaler.fit_transform(train)
        dev = scaler.transform(dev)
    model.fit(train, y_train)
    probability = model.predict_proba(dev)[:, 1]
    return {
        "auc": round(float(roc_auc_score(y_dev, probability)), 4),
        "ap": round(float(average_precision_score(y_dev, probability)), 4),
        "n_train_pos": int(y_train.sum()),
        "n_dev_pos": int(y_dev.sum()),
    }


def evaluate_group(
    frame: pd.DataFrame,
    train_mask: np.ndarray,
    dev_mask: np.ndarray,
    columns: list[str],
    target: np.ndarray,
) -> dict[str, Any]:
    return {
        "linear": evaluate_model(
            LogisticRegression(max_iter=2000, random_state=42, class_weight="balanced"),
            frame,
            train_mask,
            dev_mask,
            columns,
            target,
        ),
        "nonlinear": evaluate_model(
            ExtraTreesClassifier(n_estimators=500, random_state=42, class_weight="balanced", min_samples_leaf=2),
            frame,
            train_mask,
            dev_mask,
            columns,
            target,
        ),
    }


def feature_groups(frame: pd.DataFrame) -> dict[str, list[str]]:
    """Keep scene descriptions and offline outcome columns out of every model."""
    return {
        "calibration": [column for column in frame if column.startswith("calib_")],
        "geometry": [column for column in frame if column.startswith("geo_")],
        "detection": [column for column in frame if column.startswith("det_")],
        "geometry_detection": [
            column for column in frame if column.startswith(("geo_", "det_"))
        ],
        "all": [
            column
            for column in frame
            if column.startswith(("calib_", "geo_", "det_", "img_", "lidar_", "ego_", "tmp_", "cross_"))
        ],
    }


def main() -> None:
    features = pd.read_csv(FEATURES)
    labels = pd.read_csv(LABELS, usecols=["sample_token", "label"])
    if features["sample_token"].duplicated().any() or labels["sample_token"].duplicated().any():
        raise ValueError("features and labels must contain unique sample_token values")

    frame = features.merge(labels, on="sample_token", how="inner", validate="one_to_one")
    if frame.empty:
        raise ValueError("features and labels have no overlapping sample tokens")
    if not {"train", "dev", "test"}.issubset(set(frame["split"])):
        raise ValueError("the shared train/dev/test scene partition is incomplete")

    train_mask_all = (frame["split"] == "train").to_numpy()
    dev_mask_all = (frame["split"] == "dev").to_numpy()
    label_counts = {str(key): int(value) for key, value in frame["label"].value_counts().to_dict().items()}

    groups = feature_groups(frame)
    valid_decisive = frame["label"].isin(["+", "-", "0"])
    targets = {
        "benefit": ((frame["label"] == "+") & valid_decisive).astype(int),
        "risk": ((frame["label"] == "-") & valid_decisive).astype(int),
        "waste": ((frame["label"] == "0") & valid_decisive).astype(int),
        "unknown": (frame["label"] == "U").astype(int),
    }

    results: dict[str, dict[str, Any]] = {}
    for task, target in targets.items():
        valid = valid_decisive.to_numpy() if task != "unknown" else np.ones(len(frame), dtype=bool)
        subset = frame.loc[valid].reset_index(drop=True)
        train_mask = (subset["split"] == "train").to_numpy()
        dev_mask = (subset["split"] == "dev").to_numpy()
        y = target.to_numpy()[valid]
        results[task] = {
            name: evaluate_group(subset, train_mask, dev_mask, columns, y)
            for name, columns in groups.items()
        }

    label_report = json.loads(LABEL_REPORT.read_text(encoding="utf-8")) if LABEL_REPORT.exists() else {}
    report = {
        "schema_version": "calibneed.observability.v1",
        "status": "diagnostic_only",
        "n_samples": int(len(frame)),
        "label_distribution": label_counts,
        "features": str(FEATURES),
        "labels": str(LABELS),
        "split": {
            "source": "shared feature manifest",
            "evaluation_partition": "dev",
            "test_partition_reserved": True,
            "n_train_scenes": int(frame.loc[train_mask_all, "scene_id"].nunique()),
            "n_dev_scenes": int(frame.loc[dev_mask_all, "scene_id"].nunique()),
        },
        "feature_groups": {name: len(columns) for name, columns in groups.items()},
        "tasks": results,
        "label_distribution_pass": bool(label_report.get("distribution_pass", False)),
        "online_feature_boundary": {
            "uses_ground_truth": False,
            "uses_perturbation_truth": False,
            "uses_candidate_calibration": False,
            "uses_post_calibration_outcome": False,
        },
        "claim_boundary": "Development-set observability only; no trigger threshold or test result is produced.",
    }
    (OUT / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "n_samples": report["n_samples"]}, indent=2))


if __name__ == "__main__":
    main()
