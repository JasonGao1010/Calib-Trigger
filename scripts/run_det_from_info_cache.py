#!/usr/bin/env python3
"""Run BEVFusion on an existing CalibNeed T0 info cache."""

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
import torch
from nuscenes.nuscenes import NuScenes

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
NUSCENES_ROOT = DATA_ROOT / "nuscenes"
PERTURB_MANIFEST = ROOT / "out" / "perturb" / "manifest.csv"

INFO_CACHE = Path(
    os.environ.get(
        "CALIBNEED_DET_INFO_CACHE",
        str(NUSCENES_ROOT / "calibneed_det_2k_T0.pkl"),
    )
)
INFO_NAME = os.environ.get("CALIBNEED_DET_INFO_NAME", INFO_CACHE.name)
OUT_NAME = os.environ.get("CALIBNEED_DET_OUT", "t0_1500_pred.parquet")
REPORT_NAME = os.environ.get("CALIBNEED_DET_REPORT", "t0_1500_manifest.json")


def sample_to_scene_map() -> dict[str, str]:
    nusc = NuScenes(version="v1.0-trainval", dataroot=str(NUSCENES_ROOT), verbose=False)
    out: dict[str, str] = {}
    for scene in nusc.scene:
        token = scene["first_sample_token"]
        while token:
            out[token] = scene["token"]
            token = nusc.get("sample", token)["next"]
    return out


def load_level_by_scene() -> dict[str, str]:
    with PERTURB_MANIFEST.open(newline="", encoding="utf-8") as f:
        return {row["scene_id"]: row["level"] for row in csv.DictReader(f)}


def row_token(info: dict[str, Any]) -> str:
    return str(info.get("calibneed_token") or info.get("calibneed_sample_token") or info.get("token"))


def main() -> None:
    if not INFO_CACHE.exists():
        raise FileNotFoundError(f"Missing info cache: {INFO_CACHE}")

    info_rows: list[dict[str, Any]] = pickle.loads(INFO_CACHE.read_bytes())
    work_info = NUSCENES_ROOT / INFO_NAME
    if work_info.resolve() != INFO_CACHE.resolve():
        work_info.write_bytes(pickle.dumps(info_rows))

    sample_to_scene = sample_to_scene_map()
    level_by_scene = load_level_by_scene()
    rows = []
    for info in info_rows:
        token = row_token(info)
        scene_id = sample_to_scene.get(token)
        rows.append(
            {
                "sample_token": token,
                "scene_id": scene_id,
                "level": level_by_scene.get(scene_id, "unknown"),
            }
        )

    sys.path.insert(0, str(OPENPCDET_ROOT))
    sys.path.insert(0, str(OPENPCDET_TOOLS))
    import _init_path  # noqa: F401
    import logging
    from pcdet.config import cfg, cfg_from_yaml_file
    from pcdet.datasets import build_dataloader
    from pcdet.models import build_network, load_data_to_gpu

    logger = logging.getLogger("det_from_info_cache")
    logging.basicConfig(level=logging.WARNING)

    old_cwd = os.getcwd()
    try:
        os.chdir(str(OPENPCDET_TOOLS))
        cfg_from_yaml_file(str(CFG_FILE), cfg)
    finally:
        os.chdir(old_cwd)

    cfg.DATA_CONFIG.DATA_PATH = str(OPENPCDET_ROOT / "data" / "nuscenes")
    cfg.DATA_CONFIG.MAX_SWEEPS = max(1, 10)
    cfg.DATA_CONFIG.INFO_PATH["test"] = [INFO_NAME]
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

    print(f"Running BEVFusion on info cache: {INFO_CACHE} ({len(loader)} samples)")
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

    out_path = OUT_DIR / OUT_NAME
    pd.DataFrame(records).to_parquet(out_path, index=False)
    report = {
        "schema_version": "calibneed.det_cache.v1",
        "detector": "BEVFusion (OpenPCDet)",
        "checkpoint_path": str(CKPT),
        "checkpoint_sha256": sha256_file(CKPT),
        "info_cache": str(INFO_CACHE),
        "n_samples": len(records),
        "current_t0": True,
        "gtfree": True,
        "post": False,
        "output": str(out_path.relative_to(ROOT)),
        "level_counts": {str(k): int(v) for k, v in pd.Series([r["level"] for r in records]).value_counts().to_dict().items()},
    }
    (OUT_DIR / REPORT_NAME).write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Done. {len(records)} detection results -> {out_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
