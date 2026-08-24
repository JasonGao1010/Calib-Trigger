#!/usr/bin/env python3
"""Run a LiDAR-only detector control on the current-extrinsic sample."""

from __future__ import annotations

import json
import csv
import os
import pickle
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import torch

from detection import batch_tokens, pair_predictions
from geometry import sha256_file
from paths import DATA_ROOT, NUSCENES_ROOT, OPENPCDET_ROOT

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "out" / "detection"
OUT_DIR.mkdir(parents=True, exist_ok=True)

OPENPCDET_TOOLS = OPENPCDET_ROOT / "tools"

CFG_FILE = OPENPCDET_TOOLS / "cfgs" / "nuscenes_models" / "transfusion_lidar.yaml"
CKPT = DATA_ROOT / "checkpoints" / "openpcdet_transfusion" / "transfusion_lidar.pth"
INFO_NAME = "current.pkl"
INFO_PATH = NUSCENES_ROOT / INFO_NAME
DETECTION_REPORT = OUT_DIR / "report.json"
PERTURB_MANIFEST = ROOT / "out" / "perturb" / "manifest.csv"


def load_sample_rows() -> list[dict[str, Any]]:
    manifest = json.loads(DETECTION_REPORT.read_text(encoding="utf-8"))
    sample_tokens = manifest.get("sample_tokens", [])
    info_rows = pickle.loads(INFO_PATH.read_bytes())
    rows = []
    for info in info_rows:
        token = info.get("calibneed_sample_token") or info.get("token")
        rows.append(
            {
                "sample_token": token,
                "scene_id": info.get("calibneed_scene_id"),
            }
        )
    if len(sample_tokens) == len(rows):
        for token, row in zip(sample_tokens, rows):
            row["sample_token"] = token
    return rows


def main() -> None:
    if not INFO_PATH.exists():
        raise FileNotFoundError(f"Missing current-extrinsic info file: {INFO_PATH}")
    if not CKPT.exists():
        raise FileNotFoundError(f"Missing TransFusion-LiDAR checkpoint: {CKPT}")

    with PERTURB_MANIFEST.open(newline="", encoding="utf-8") as handle:
        condition_by_scene = {row["scene_id"]: row["level"] for row in csv.DictReader(handle)}
    rows = load_sample_rows()

    sys.path.insert(0, str(OPENPCDET_ROOT))
    sys.path.insert(0, str(OPENPCDET_TOOLS))
    import _init_path  # noqa: F401
    import logging
    from pcdet.config import cfg, cfg_from_yaml_file
    from pcdet.datasets import build_dataloader
    from pcdet.models import build_network, load_data_to_gpu

    logger = logging.getLogger("lidar_control")
    logging.basicConfig(level=logging.WARNING)

    old_cwd = os.getcwd()
    try:
        os.chdir(str(OPENPCDET_TOOLS))
        cfg_from_yaml_file(str(CFG_FILE), cfg)
    finally:
        os.chdir(old_cwd)

    cfg.DATA_CONFIG.DATA_PATH = str(NUSCENES_ROOT)
    cfg.DATA_CONFIG.MAX_SWEEPS = max(1, 10)
    cfg.DATA_CONFIG.INFO_PATH["test"] = [INFO_NAME]
    cfg.DATA_CONFIG.DATA_PROCESSOR[1].SHUFFLE_ENABLED["test"] = False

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

    print(f"Running TransFusion-LiDAR control on {len(loader)} samples...")
    output_by_token: dict[str, dict[str, Any]] = {}
    with torch.no_grad():
        for i, batch_dict in enumerate(loader):
            tokens = batch_tokens(batch_dict)
            load_data_to_gpu(batch_dict)
            pred_dicts, _ = model(batch_dict)
            annotations = dataset.generate_prediction_dicts(batch_dict, pred_dicts, cfg.CLASS_NAMES)
            for token, annotation in pair_predictions(tokens, annotations):
                if token in output_by_token:
                    raise ValueError(f"duplicate LiDAR detector output for {token}")
                output_by_token[token] = annotation
            if (i + 1) % 50 == 0:
                print(f"  Progress: {i + 1}/{len(loader)}")

    rows_by_token = {row["sample_token"]: row for row in rows}
    if set(rows_by_token) != set(output_by_token):
        raise ValueError("LiDAR-control outputs do not match requested sample tokens")
    records = []
    for token, row in rows_by_token.items():
        anno = output_by_token[token]
        boxes = anno.get("boxes_lidar", np.array([]))
        scores = anno.get("score", np.array([]))
        names = anno.get("name", np.array([]))
        records.append(
            {
                "sample_token": token,
                "scene_id": row["scene_id"],
                "condition": condition_by_scene.get(row["scene_id"]),
                "n_boxes": len(boxes),
                "boxes_lidar": boxes.tolist() if len(boxes) else [],
                "scores": scores.tolist() if len(scores) else [],
                "class_names": names.tolist() if len(names) else [],
            }
        )

    pd.DataFrame(records).to_parquet(OUT_DIR / "lidar.parquet", index=False)
    report = {
        "schema_version": "calibneed.detection_lidar.v1",
        "detector": "TransFusion-LiDAR (OpenPCDet)",
        "checkpoint_path": str(CKPT),
        "checkpoint_sha256": sha256_file(CKPT),
        "n_samples": len(records),
        "input_info": str(INFO_PATH),
        "uses_camera": False,
        "uses_camera_lidar_extrinsic": False,
        "sample_identity_verified": True,
        "control_purpose": "LiDAR-only control for detector sensitivity",
        "output": "out/detection/lidar.parquet",
    }
    (OUT_DIR / "lidar_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Done. {len(records)} LiDAR-only detection results -> out/detection/lidar.parquet")


if __name__ == "__main__":
    main()
