#!/usr/bin/env python3
"""Run BEVFusion on a deterministic, stratified current-extrinsic sample."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import pickle
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import torch

from geometry import patch_cam_front_with_t0, sha256_file
from detection import batch_tokens, forbidden_label_keys, pair_predictions, strip_labels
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
PERTURB_MANIFEST = ROOT / "out" / "perturb" / "manifest.csv"
SAMPLE_COUNT = int(os.environ.get("CALIBNEED_SAMPLE_COUNT", "500"))
INFO_NAME = "current.pkl"
LEVELS = ("nominal", "mild", "medium", "severe")
SPLITS = ("train", "dev", "test")


def apply_perturbation(
    info: dict[str, Any],
    delta_deg: tuple[float, float, float],
    delta_cm: tuple[float, float, float],
) -> dict[str, Any]:
    """Apply camera-frame perturbation δ to CAM_FRONT calibration in info dict.

    The current transform is T_i^0 = T_i^ref · δ_i (right-multiply).
    δ is defined in camera coordinate frame.
    """
    return patch_cam_front_with_t0(info, delta_deg, delta_cm)


def load_all_infos() -> dict[str, dict[str, Any]]:
    """Load all nuScenes info files into sample_token → info dict."""
    infos: dict[str, dict[str, Any]] = {}
    for pkl_path in (TRAIN_INFO, VAL_INFO):
        if not pkl_path.exists():
            continue
        data = pickle.loads(pkl_path.read_bytes())
        for info in data:
            if isinstance(info, dict) and "token" in info:
                infos[info["token"]] = info
    return infos


def select_samples(
    manifest: list[dict[str, str]],
    sample_to_scene: dict[str, str],
    available_tokens: set[str],
    total: int,
) -> list[dict[str, str]]:
    """Select deterministic split-by-level rows with at most three frames per scene."""
    by_scene = {row["scene_id"]: row for row in manifest}
    groups = {(split, level): [] for split in SPLITS for level in LEVELS}
    for token, scene_id in sample_to_scene.items():
        row = by_scene.get(scene_id)
        if token in available_tokens and row is not None:
            groups[(row["split"], row["level"])].append((token, scene_id))

    for candidates in groups.values():
        candidates.sort(key=lambda item: hashlib.sha256(f"42:{item[0]}".encode()).digest())

    quotas = {key: total // len(groups) for key in groups}
    for key in list(groups)[: total % len(groups)]:
        quotas[key] += 1

    selected: list[dict[str, str]] = []
    scene_counts: dict[str, int] = {}
    used: set[str] = set()

    def take(key: tuple[str, str], limit: int) -> None:
        for token, scene_id in groups[key]:
            if len(selected) >= total:
                break
            if sum(row["split"] == key[0] and row["level"] == key[1] for row in selected) >= limit:
                break
            if token in used or scene_counts.get(scene_id, 0) >= 3:
                continue
            selected.append({"sample_token": token, "scene_id": scene_id, "split": key[0], "level": key[1]})
            used.add(token)
            scene_counts[scene_id] = scene_counts.get(scene_id, 0) + 1

    for key, quota in quotas.items():
        take(key, quota)
    if len(selected) != total:
        for key in groups:
            take(key, total)
            if len(selected) == total:
                break
    if len(selected) != total:
        raise ValueError(f"requested {total} samples but only {len(selected)} satisfy the sampling constraints")
    return selected


def main() -> None:
    with PERTURB_MANIFEST.open(newline="", encoding="utf-8") as f:
        manifest = list(csv.DictReader(f))

    # Load nuScenes info files
    print("Loading nuScenes info files...")
    all_infos = load_all_infos()
    print(f"  Loaded {len(all_infos)} sample infos")

    # Match sample_ids from manifest to nuScenes tokens
    # The perturb manifest has scene_id but not sample_tokens. We need to match via nuScenes.
    from nuscenes.nuscenes import NuScenes
    nusc = NuScenes(version="v1.0-trainval", dataroot=str(NUSCENES_ROOT), verbose=False)

    # Build sample_token → scene_id map
    sample_to_scene: dict[str, str] = {}
    for scene in nusc.scene:
        token = scene["first_sample_token"]
        while token:
            sample_to_scene[token] = scene["token"]
            sample = nusc.get("sample", token)
            token = sample["next"]

    selected = select_samples(manifest, sample_to_scene, set(all_infos), SAMPLE_COUNT)
    selected_by_token = {row["sample_token"]: row for row in selected}
    manifest_by_scene = {row["scene_id"]: row for row in manifest}
    current_infos: list[dict[str, Any]] = []
    current_rows: list[dict[str, Any]] = []

    for selection in selected:
        token = selection["sample_token"]
        scene_id = selection["scene_id"]
        row = manifest_by_scene[scene_id]
        info = strip_labels(all_infos[token])

        delta_deg = (float(row["roll_deg"]), float(row["pitch_deg"]), float(row["yaw_deg"]))
        delta_cm = (float(row["tx_cm"]), float(row["ty_cm"]), float(row["tz_cm"]))
        patched = apply_perturbation(info, delta_deg, delta_cm)
        patched["calibneed_sample_token"] = token
        patched["calibneed_scene_id"] = scene_id
        current_infos.append(patched)
        current_rows.append({"sample_token": token, "scene_id": scene_id})

    residual_labels = sorted({key for info in current_infos for key in forbidden_label_keys(info)})
    if residual_labels:
        raise ValueError(f"online detector inputs contain annotation fields: {residual_labels}")
    print(f"Prepared {len(current_infos)} samples")
    info_path = NUSCENES_ROOT / INFO_NAME
    info_path.write_bytes(pickle.dumps(current_infos))

    # Setup OpenPCDet
    sys.path.insert(0, str(OPENPCDET_ROOT))
    sys.path.insert(0, str(OPENPCDET_TOOLS))
    import _init_path  # noqa: F401
    from pcdet.config import cfg, cfg_from_yaml_file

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
    if hasattr(cfg.MODEL, "IMAGE_BACKBONE"):
        cfg.MODEL.IMAGE_BACKBONE.INIT_CFG.checkpoint = str(SWINT)

    # Build model and loader
    from pcdet.datasets import build_dataloader
    from pcdet.models import build_network, load_data_to_gpu
    import logging
    logger = logging.getLogger("detection")
    logging.basicConfig(level=logging.WARNING)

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

    # Run inference
    print(f"Running BEVFusion inference on {len(current_infos)} samples...")
    output_by_token: dict[str, dict[str, Any]] = {}
    with torch.no_grad():
        for i, batch_dict in enumerate(loader):
            tokens = batch_tokens(batch_dict)
            load_data_to_gpu(batch_dict)
            pred_dicts, _ = model(batch_dict)
            annotations = dataset.generate_prediction_dicts(batch_dict, pred_dicts, cfg.CLASS_NAMES)
            for token, annotation in pair_predictions(tokens, annotations):
                if token in output_by_token:
                    raise ValueError(f"duplicate detector output for {token}")
                output_by_token[token] = annotation
            if (i + 1) % 50 == 0:
                print(f"  Progress: {i + 1}/{len(loader)}")

    # Save results
    expected_tokens = [row["sample_token"] for row in current_rows]
    missing = sorted(set(expected_tokens) - set(output_by_token))
    extra = sorted(set(output_by_token) - set(expected_tokens))
    if missing or extra:
        raise ValueError(f"detector identity mismatch: missing={len(missing)}, extra={len(extra)}")

    records = []
    for token in expected_tokens:
        anno = output_by_token[token]
        row = selected_by_token[token]
        boxes = anno.get("boxes_lidar", np.array([]))
        scores = anno.get("score", np.array([]))
        names = anno.get("name", np.array([]))
        records.append({
            "sample_token": row["sample_token"],
            "scene_id": row["scene_id"],
            "n_boxes": len(boxes),
            "boxes_lidar": boxes.tolist() if len(boxes) else [],
            "scores": scores.tolist() if len(scores) else [],
            "class_names": names.tolist() if len(names) else [],
        })

    df = pd.DataFrame(records)
    df.to_parquet(OUT_DIR / "predictions.parquet", index=False)

    manifest_out = {
        "schema_version": "calibneed.detection.v1",
        "detector": "BEVFusion (OpenPCDet)",
        "checkpoint_path": str(CKPT),
        "checkpoint_sha256": sha256_file(CKPT) if CKPT.exists() else None,
        "n_samples": len(records),
        "current_t0": True,
        "t0_composition": "T0_cam2lidar = Tref_cam2lidar @ delta_camera",
        "pre": True,
        "gtfree": True,
        "post": False,
        "has_metric": False,
        "leakage_audit": {
            "contains_delta_truth_columns": False,
            "forbidden_online_fields": [
                "T_ref",
                "delta",
                "roll_deg",
                "pitch_deg",
                "yaw_deg",
                "tx_cm",
                "ty_cm",
                "tz_cm"
            ]
        },
        "sampling": "deterministic split-by-level strata with at most three frames per scene",
        "sample_identity_verified": True,
        "sample_tokens": [r["sample_token"] for r in current_rows],
    }
    (OUT_DIR / "report.json").write_text(
        json.dumps(manifest_out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"Done. {len(records)} detection results → out/detection/predictions.parquet")


if __name__ == "__main__":
    main()
