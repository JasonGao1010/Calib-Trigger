#!/usr/bin/env python3
"""Run BEVFusion on the sampled frames with reference calibration."""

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

from detection import batch_tokens, pair_predictions, strip_labels
from geometry import sha256_file
from paths import DATA_ROOT, NUSCENES_ROOT, OPENPCDET_ROOT

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "out" / "detection"
OUT_DIR.mkdir(parents=True, exist_ok=True)

OPENPCDET_TOOLS = OPENPCDET_ROOT / "tools"

CFG_FILE = OPENPCDET_TOOLS / "cfgs" / "nuscenes_models" / "bevfusion.yaml"
CKPT = DATA_ROOT / "checkpoints" / "openpcdet_bevfusion" / "openpcdet-bevfusion.pth"
SWINT = DATA_ROOT / "checkpoints" / "openpcdet_bevfusion" / "swint-nuimages-pretrained.pth"
VAL_INFO = NUSCENES_ROOT / "nuscenes_infos_10sweeps_val.pkl"
TRAIN_INFO = NUSCENES_ROOT / "nuscenes_infos_10sweeps_train.pkl"
PREDICTIONS = OUT_DIR / "predictions.parquet"
REF_INFO_NAME = "reference.pkl"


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
    sample_df = pd.read_parquet(PREDICTIONS)
    if sample_df["sample_token"].duplicated().any():
        raise ValueError("detection input contains duplicate sample tokens")
    all_infos = load_all_infos()

    ref_infos: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    for _, row in sample_df.iterrows():
        token = row["sample_token"]
        info = all_infos.get(token)
        if info is None:
            continue
        info_copy = strip_labels(info)
        info_copy["calibneed_sample_token"] = token
        info_copy["calibneed_scene_id"] = row["scene_id"]
        ref_infos.append(info_copy)
        rows.append({"sample_token": token, "scene_id": row["scene_id"]})

    info_path = NUSCENES_ROOT / REF_INFO_NAME
    info_path.write_bytes(pickle.dumps(ref_infos))

    sys.path.insert(0, str(OPENPCDET_ROOT))
    sys.path.insert(0, str(OPENPCDET_TOOLS))
    import _init_path  # noqa: F401
    import logging
    from pcdet.config import cfg, cfg_from_yaml_file
    from pcdet.datasets import build_dataloader
    from pcdet.models import build_network, load_data_to_gpu

    logger = logging.getLogger("detection_reference")
    logging.basicConfig(level=logging.WARNING)

    old_cwd = os.getcwd()
    try:
        os.chdir(str(OPENPCDET_TOOLS))
        cfg_from_yaml_file(str(CFG_FILE), cfg)
    finally:
        os.chdir(old_cwd)

    cfg.DATA_CONFIG.DATA_PATH = str(NUSCENES_ROOT)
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

    print(f"Running BEVFusion with reference calibration on {len(loader)} samples...")
    output_by_token: dict[str, dict[str, Any]] = {}
    with torch.no_grad():
        for i, batch_dict in enumerate(loader):
            tokens = batch_tokens(batch_dict)
            load_data_to_gpu(batch_dict)
            pred_dicts, _ = model(batch_dict)
            annotations = dataset.generate_prediction_dicts(batch_dict, pred_dicts, cfg.CLASS_NAMES)
            for token, annotation in pair_predictions(tokens, annotations):
                if token in output_by_token:
                    raise ValueError(f"duplicate reference detector output for {token}")
                output_by_token[token] = annotation
            if (i + 1) % 50 == 0:
                print(f"  Progress: {i + 1}/{len(loader)}")

    expected = [row["sample_token"] for row in rows]
    if set(expected) != set(output_by_token):
        raise ValueError("reference detector outputs do not match requested sample tokens")
    records = []
    for token in expected:
        anno = output_by_token[token]
        row = next(item for item in rows if item["sample_token"] == token)
        boxes = anno.get("boxes_lidar", np.array([]))
        scores = anno.get("score", np.array([]))
        names = anno.get("name", np.array([]))
        records.append(
            {
                "sample_token": row["sample_token"],
                "scene_id": row["scene_id"],
                "n_boxes": len(boxes),
                "boxes_lidar": boxes.tolist() if len(boxes) else [],
                "scores": scores.tolist() if len(scores) else [],
                "class_names": names.tolist() if len(names) else [],
            }
        )

    pd.DataFrame(records).to_parquet(OUT_DIR / "reference.parquet", index=False)
    report = {
        "schema_version": "calibneed.detection_reference.v1",
        "detector": "BEVFusion (OpenPCDet)",
        "checkpoint_path": str(CKPT),
        "checkpoint_sha256": sha256_file(CKPT),
        "n_samples": len(records),
        "calibration": "reference/no-perturb",
        "sample_identity_verified": True,
        "purpose": "Reference-calibration baseline for detector sensitivity",
        "output": "out/detection/reference.parquet",
    }
    (OUT_DIR / "reference_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Done. {len(records)} reference detection results -> out/detection/reference.parquet")


if __name__ == "__main__":
    main()
