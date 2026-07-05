#!/usr/bin/env python3
"""Run a LiDAR-only detector control on the existing current-T0 smoke set."""

from __future__ import annotations

import json
import os
import pickle
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import torch

from calibneed_geometry import sha256_file

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "out" / "det"
OUT_DIR.mkdir(parents=True, exist_ok=True)

CALIBGUARD_ROOT = Path("/home/jasongao/Study/CalibGuard")
DATA_ROOT = Path("/home/jasongao/Data/CalibGuard")
OPENPCDET_ROOT = CALIBGUARD_ROOT / "external" / "OpenPCDet"
OPENPCDET_TOOLS = OPENPCDET_ROOT / "tools"

CFG_FILE = OPENPCDET_TOOLS / "cfgs" / "nuscenes_models" / "transfusion_lidar.yaml"
CKPT = DATA_ROOT / "checkpoints" / "openpcdet_transfusion" / "transfusion_lidar.pth"
SMOKE_INFO_NAME = "calibneed_det_smoke.pkl"
SMOKE_INFO = DATA_ROOT / "nuscenes" / SMOKE_INFO_NAME
SMOKE_MANIFEST = OUT_DIR / "smoke_manifest.json"


def load_smoke_rows() -> list[dict[str, Any]]:
    manifest = json.loads(SMOKE_MANIFEST.read_text(encoding="utf-8"))
    sample_tokens = manifest.get("sample_tokens", [])
    info_rows = pickle.loads(SMOKE_INFO.read_bytes())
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
    if not SMOKE_INFO.exists():
        raise FileNotFoundError(f"Missing smoke info file: {SMOKE_INFO}")
    if not CKPT.exists():
        raise FileNotFoundError(f"Missing TransFusion-LiDAR checkpoint: {CKPT}")

    smoke_df = pd.read_parquet(OUT_DIR / "smoke_pred.parquet")
    level_by_token = dict(zip(smoke_df["sample_token"], smoke_df["level"]))
    rows = load_smoke_rows()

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

    cfg.DATA_CONFIG.DATA_PATH = str(OPENPCDET_ROOT / "data" / "nuscenes")
    cfg.DATA_CONFIG.MAX_SWEEPS = max(1, 10)
    cfg.DATA_CONFIG.INFO_PATH["test"] = [SMOKE_INFO_NAME]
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
    annos: list[dict[str, Any]] = []
    with torch.no_grad():
        for i, batch_dict in enumerate(loader):
            load_data_to_gpu(batch_dict)
            pred_dicts, _ = model(batch_dict)
            annos.extend(dataset.generate_prediction_dicts(batch_dict, pred_dicts, cfg.CLASS_NAMES))
            if (i + 1) % 50 == 0:
                print(f"  Progress: {i + 1}/{len(loader)}")

    records = []
    for idx, anno in enumerate(annos):
        row = rows[idx]
        token = row["sample_token"]
        boxes = anno.get("boxes_lidar", np.array([]))
        scores = anno.get("score", np.array([]))
        names = anno.get("name", np.array([]))
        records.append(
            {
                "sample_token": token,
                "scene_id": row["scene_id"],
                "level": level_by_token.get(token),
                "n_boxes": len(boxes),
                "boxes_lidar": boxes.tolist() if len(boxes) else [],
                "scores": scores.tolist() if len(scores) else [],
                "class_names": names.tolist() if len(names) else [],
            }
        )

    pd.DataFrame(records).to_parquet(OUT_DIR / "lidar_control_pred.parquet", index=False)
    report = {
        "schema_version": "calibneed.lidar_control_smoke.v1",
        "detector": "TransFusion-LiDAR (OpenPCDet)",
        "checkpoint_path": str(CKPT),
        "checkpoint_sha256": sha256_file(CKPT),
        "n_samples": len(records),
        "input_info": str(SMOKE_INFO),
        "uses_camera": False,
        "uses_camera_lidar_extrinsic": False,
        "control_purpose": "LiDAR-only detector control for v1.8 detector sensitivity substage A",
        "output": "out/det/lidar_control_pred.parquet",
    }
    (OUT_DIR / "lidar_control_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Done. {len(records)} LiDAR-only detection results -> out/det/lidar_control_pred.parquet")


if __name__ == "__main__":
    main()
