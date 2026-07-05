#!/usr/bin/env python3
"""Run BEVFusion on the same smoke samples with reference calibration."""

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

CFG_FILE = OPENPCDET_TOOLS / "cfgs" / "nuscenes_models" / "bevfusion.yaml"
CKPT = DATA_ROOT / "checkpoints" / "openpcdet_bevfusion" / "openpcdet-bevfusion.pth"
SWINT = DATA_ROOT / "checkpoints" / "openpcdet_bevfusion" / "swint-nuimages-pretrained.pth"
VAL_INFO = DATA_ROOT / "nuscenes" / "nuscenes_infos_10sweeps_val.pkl"
TRAIN_INFO = DATA_ROOT / "nuscenes" / "nuscenes_infos_10sweeps_train.pkl"
SMOKE_PRED = OUT_DIR / "smoke_pred.parquet"
REF_INFO_NAME = "calibneed_det_ref_smoke.pkl"


def load_all_infos() -> dict[str, dict[str, Any]]:
    infos: dict[str, dict[str, Any]] = {}
    for pkl_path in (TRAIN_INFO, VAL_INFO):
        if not pkl_path.exists():
            continue
        for info in pickle.loads(pkl_path.read_bytes()):
            if isinstance(info, dict) and "token" in info:
                infos[info["token"]] = info
    return infos


def main() -> None:
    smoke_df = pd.read_parquet(SMOKE_PRED)
    all_infos = load_all_infos()

    ref_infos: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    for _, row in smoke_df.iterrows():
        token = row["sample_token"]
        info = all_infos.get(token)
        if info is None:
            continue
        info_copy = pickle.loads(pickle.dumps(info))
        info_copy["calibneed_sample_token"] = token
        info_copy["calibneed_scene_id"] = row["scene_id"]
        ref_infos.append(info_copy)
        rows.append(
            {
                "sample_token": token,
                "scene_id": row["scene_id"],
                "level": row["level"],
            }
        )

    info_path = DATA_ROOT / "nuscenes" / REF_INFO_NAME
    info_path.write_bytes(pickle.dumps(ref_infos))

    sys.path.insert(0, str(OPENPCDET_ROOT))
    sys.path.insert(0, str(OPENPCDET_TOOLS))
    import _init_path  # noqa: F401
    import logging
    from pcdet.config import cfg, cfg_from_yaml_file
    from pcdet.datasets import build_dataloader
    from pcdet.models import build_network, load_data_to_gpu

    logger = logging.getLogger("det_ref_smoke")
    logging.basicConfig(level=logging.WARNING)

    old_cwd = os.getcwd()
    try:
        os.chdir(str(OPENPCDET_TOOLS))
        cfg_from_yaml_file(str(CFG_FILE), cfg)
    finally:
        os.chdir(old_cwd)

    cfg.DATA_CONFIG.DATA_PATH = str(OPENPCDET_ROOT / "data" / "nuscenes")
    cfg.DATA_CONFIG.MAX_SWEEPS = max(1, 10)
    cfg.DATA_CONFIG.INFO_PATH["test"] = [REF_INFO_NAME]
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

    print(f"Running BEVFusion reference-calibration smoke on {len(loader)} samples...")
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
        boxes = anno.get("boxes_lidar", np.array([]))
        scores = anno.get("score", np.array([]))
        names = anno.get("name", np.array([]))
        records.append(
            {
                "sample_token": row["sample_token"],
                "scene_id": row["scene_id"],
                "level": row["level"],
                "n_boxes": len(boxes),
                "boxes_lidar": boxes.tolist() if len(boxes) else [],
                "scores": scores.tolist() if len(scores) else [],
                "class_names": names.tolist() if len(names) else [],
            }
        )

    pd.DataFrame(records).to_parquet(OUT_DIR / "ref_pred.parquet", index=False)
    report = {
        "schema_version": "calibneed.det_reference_smoke.v1",
        "detector": "BEVFusion (OpenPCDet)",
        "checkpoint_path": str(CKPT),
        "checkpoint_sha256": sha256_file(CKPT),
        "n_samples": len(records),
        "calibration": "reference/no-perturb",
        "purpose": "Natural-variation baseline for v1.8 detector sensitivity substage A",
        "output": "out/det/ref_pred.parquet",
    }
    (OUT_DIR / "ref_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Done. {len(records)} reference detection results -> out/det/ref_pred.parquet")


if __name__ == "__main__":
    main()
