#!/usr/bin/env python3
"""Preflight the non-manual full Det/Evid route without running detector inference."""

from __future__ import annotations

import csv
import json
import pickle
import shutil
from pathlib import Path
from typing import Any

import pandas as pd
from nuscenes.nuscenes import NuScenes

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = Path("/home/jasongao/Data/CalibGuard")
NUSCENES_ROOT = DATA_ROOT / "nuscenes"
TRAIN_INFO = NUSCENES_ROOT / "nuscenes_infos_10sweeps_train.pkl"
VAL_INFO = NUSCENES_ROOT / "nuscenes_infos_10sweeps_val.pkl"
PERTURB_MANIFEST = ROOT / "out" / "perturb" / "manifest.csv"

OUT_DIR = ROOT / "out" / "det"
TOKEN_INDEX = OUT_DIR / "full_det_token_index.csv"
OUT_JSON = OUT_DIR / "full_det_evid_preflight_v1_8.json"
OUT_MD = OUT_DIR / "full_det_evid_preflight_v1_8.md"
FULL_INFO_CACHE = NUSCENES_ROOT / "calibneed_full_det_T0.pkl"
FULL_INFO_AUDIT = OUT_DIR / "full_det_T0_forbidden_key_audit.json"
FULL_DET_PRED = OUT_DIR / "full_det_pred.parquet"
FULL_DET_REPORT = OUT_DIR / "full_det_manifest.json"

FORBIDDEN_INFO_KEYS = {
    "ann_infos",
    "annotations",
    "gt_boxes",
    "gt_boxes_token",
    "gt_boxes_velocity",
    "gt_names",
    "num_lidar_pts",
    "num_radar_pts",
    "valid_flag",
}


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def load_infos() -> dict[str, dict[str, Any]]:
    infos: dict[str, dict[str, Any]] = {}
    for path in (TRAIN_INFO, VAL_INFO):
        for row in pickle.loads(path.read_bytes()):
            token = row.get("token") if isinstance(row, dict) else None
            if token:
                infos[str(token)] = row
    return infos


def sample_scene_rows() -> list[dict[str, str]]:
    nusc = NuScenes(version="v1.0-trainval", dataroot=str(NUSCENES_ROOT), verbose=False)
    rows: list[dict[str, str]] = []
    for scene in nusc.scene:
        token = scene["first_sample_token"]
        while token:
            sample = nusc.get("sample", token)
            rows.append(
                {
                    "token": sample["token"],
                    "scene_id": scene["token"],
                    "scene_name": scene["name"],
                }
            )
            token = sample["next"]
    return rows


def load_manifest_by_scene() -> dict[str, dict[str, str]]:
    with PERTURB_MANIFEST.open(newline="", encoding="utf-8") as f:
        return {row["scene_id"]: row for row in csv.DictReader(f)}


def forbidden_keys_in_info(info: dict[str, Any]) -> list[str]:
    return sorted(key for key in info if key in FORBIDDEN_INFO_KEYS or key.startswith("gt_"))


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    perturb_report = read_json(ROOT / "out" / "perturb" / "report.json")
    det_3000_report = read_json(ROOT / "out" / "det" / "t0_3000_manifest.json")
    evid_report = read_json(ROOT / "out" / "evid" / "rep.json")
    label_audit = read_json(ROOT / "out" / "labelgen" / "label_audit.json")

    manifest_by_scene = load_manifest_by_scene()
    scene_rows = sample_scene_rows()
    infos = load_infos()

    token_rows: list[dict[str, Any]] = []
    missing_manifest_scenes: set[str] = set()
    missing_info_tokens: list[str] = []
    forbidden_key_examples: list[dict[str, Any]] = []
    for row in scene_rows:
        manifest = manifest_by_scene.get(row["scene_id"])
        if manifest is None:
            missing_manifest_scenes.add(row["scene_id"])
            continue
        info = infos.get(row["token"])
        if info is None:
            missing_info_tokens.append(row["token"])
        elif len(forbidden_key_examples) < 5:
            keys = forbidden_keys_in_info(info)
            if keys:
                forbidden_key_examples.append({"token": row["token"], "keys": keys})
        token_rows.append(
            {
                "token": row["token"],
                "scene_id": row["scene_id"],
                "scene_name": row["scene_name"],
                "split": manifest["split"],
                "level": manifest["level"],
            }
        )

    token_df = pd.DataFrame(token_rows).sort_values(["scene_id", "token"]).reset_index(drop=True)
    token_df.to_csv(TOKEN_INDEX, index=False)

    total, used, free = shutil.disk_usage(ROOT)
    data_total, data_used, data_free = shutil.disk_usage(DATA_ROOT)
    existing_3000_tokens = 0
    if (ROOT / "out" / "det" / "t0_3000_pred.parquet").exists():
        existing_3000_tokens = int(pd.read_parquet(ROOT / "out" / "det" / "t0_3000_pred.parquet", columns=["sample_token"])["sample_token"].nunique())

    blocking_reasons: list[str] = []
    if perturb_report.get("total_samples") != 34149:
        blocking_reasons.append("perturb report does not cover 34,149 samples")
    if len(token_df) != 34149:
        blocking_reasons.append("full token index does not contain 34,149 rows")
    if len(manifest_by_scene) != 850:
        blocking_reasons.append("perturb manifest does not contain 850 scenes")
    if missing_manifest_scenes:
        blocking_reasons.append("some nuScenes scenes are missing from perturb manifest")
    if missing_info_tokens:
        blocking_reasons.append("some token rows are missing from train/val info pkl")
    if token_df["token"].duplicated().any():
        blocking_reasons.append("full token index contains duplicate sample tokens")
    if det_3000_report.get("current_t0") is not True or det_3000_report.get("gtfree") is not True:
        blocking_reasons.append("existing 3000 detector cache is not current-T0/GT-free")
    if evid_report.get("status") not in {"materialized_artifact_gate_passed_label_distribution_blocked", "passed"}:
        blocking_reasons.append("3000 Evid-B materialization is not in a usable label-blocked state")
    if free < 100 * 1024**3 or data_free < 100 * 1024**3:
        blocking_reasons.append("less than 100 GiB free on workspace or data volume")

    status = (
        "full_det_evid_preflight_ready_info_cache_pending"
        if not blocking_reasons and not FULL_INFO_CACHE.exists()
        else "full_det_evid_preflight_ready_detector_pending"
        if not blocking_reasons and FULL_INFO_CACHE.exists() and not FULL_DET_PRED.exists()
        else "full_det_evid_preflight_complete_detector_cache_exists"
        if not blocking_reasons and FULL_DET_PRED.exists()
        else "full_det_evid_preflight_blocked"
    )

    report = {
        "schema_version": "calibneed.full_det_evid_preflight.v1",
        "protocol_version": "v1.8",
        "status": status,
        "online_boundary": {
            "preflight_only": True,
            "does_not_run_detector": True,
            "does_not_generate_labels": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_release_gate": True,
            "manual_steps_skipped": True,
        },
        "inputs": {
            "perturb_manifest": rel(PERTURB_MANIFEST),
            "train_info": str(TRAIN_INFO),
            "val_info": str(VAL_INFO),
            "det_3000_report": rel(ROOT / "out" / "det" / "t0_3000_manifest.json"),
            "evid_3000_report": rel(ROOT / "out" / "evid" / "rep.json"),
        },
        "outputs": {
            "token_index": rel(TOKEN_INDEX),
            "preflight_json": rel(OUT_JSON),
            "preflight_md": rel(OUT_MD),
        },
        "coverage": {
            "perturb_total_scenes": perturb_report.get("total_scenes"),
            "perturb_total_samples": perturb_report.get("total_samples"),
            "manifest_scene_count": len(manifest_by_scene),
            "nusc_sample_rows": len(scene_rows),
            "info_token_count": len(infos),
            "token_index_rows": int(len(token_df)),
            "token_index_unique_tokens": int(token_df["token"].nunique()) if not token_df.empty else 0,
            "missing_manifest_scene_count": len(missing_manifest_scenes),
            "missing_info_token_count": len(missing_info_tokens),
            "level_counts": {str(k): int(v) for k, v in token_df["level"].value_counts().to_dict().items()},
            "split_counts": {str(k): int(v) for k, v in token_df["split"].value_counts().to_dict().items()},
            "existing_3000_detector_unique_tokens": existing_3000_tokens,
        },
        "cache_state": {
            "full_info_cache": str(FULL_INFO_CACHE),
            "full_info_cache_exists": FULL_INFO_CACHE.exists(),
            "full_info_cache_bytes": FULL_INFO_CACHE.stat().st_size if FULL_INFO_CACHE.exists() else None,
            "full_info_forbidden_key_audit": rel(FULL_INFO_AUDIT),
            "full_info_forbidden_key_audit_exists": FULL_INFO_AUDIT.exists(),
            "full_detector_pred": rel(FULL_DET_PRED),
            "full_detector_pred_exists": FULL_DET_PRED.exists(),
            "full_detector_report": rel(FULL_DET_REPORT),
            "full_detector_report_exists": FULL_DET_REPORT.exists(),
            "source_info_has_forbidden_keys_examples": forbidden_key_examples,
        },
        "disk": {
            "workspace_free_gib": round(free / 1024**3, 2),
            "data_free_gib": round(data_free / 1024**3, 2),
        },
        "current_blocker": {
            "label_distribution_pass": label_audit.get("distribution_pass"),
            "label_counts": label_audit.get("label_counts"),
            "first_hard_blocker_remains_evid_a": True,
        },
        "blocking_reasons": blocking_reasons,
        "next_nonmanual_commands": [
            "CALIBNEED_TOKEN_CSV=out/det/full_det_token_index.csv CALIBNEED_INFO_OUT=/home/jasongao/Data/CalibGuard/nuscenes/calibneed_full_det_T0.pkl CALIBNEED_INFO_AUDIT_OUT=out/det/full_det_T0_forbidden_key_audit.json python scripts/build_t0_info_cache_from_tokens.py",
            "CALIBNEED_DET_INFO_CACHE=/home/jasongao/Data/CalibGuard/nuscenes/calibneed_full_det_T0.pkl CALIBNEED_DET_INFO_NAME=calibneed_full_det_T0.pkl CALIBNEED_DET_OUT=full_det_pred.parquet CALIBNEED_DET_REPORT=full_det_manifest.json python scripts/run_det_from_info_cache.py",
        ],
        "decision": {
            "can_prepare_full_t0_info_cache": not blocking_reasons,
            "can_start_gate": False,
            "can_claim_full_det_complete": FULL_DET_PRED.exists() and not blocking_reasons,
            "manual_review_required_for_label_noise_confirmation": True,
            "manual_review_currently_skipped": True,
        },
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    OUT_MD.write_text(
        "\n".join(
            [
                "# Full Det/Evid Preflight v1.8",
                "",
                f"- status: `{status}`",
                f"- token index rows: `{len(token_df)}`",
                f"- unique tokens: `{token_df['token'].nunique() if not token_df.empty else 0}`",
                f"- missing info tokens: `{len(missing_info_tokens)}`",
                f"- workspace free GiB: `{round(free / 1024**3, 2)}`",
                f"- data free GiB: `{round(data_free / 1024**3, 2)}`",
                f"- full T0 info cache exists: `{FULL_INFO_CACHE.exists()}`",
                f"- full detector cache exists: `{FULL_DET_PRED.exists()}`",
                f"- blocking reasons: `{blocking_reasons}`",
                "",
                "Boundary: this is a non-manual preflight only. It writes the full token index but does not run detector inference, generate labels, train Gate, select thresholds, change labels, or release the Evid-A blocker.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(json.dumps({"status": status, "token_index_rows": len(token_df), "blocking_reasons": blocking_reasons}, indent=2))


if __name__ == "__main__":
    main()
