#!/usr/bin/env python3
"""Build a CalibNeed T0 info cache from a token list CSV."""

from __future__ import annotations

import csv
import json
import os
import pickle
from pathlib import Path
from typing import Any

from calibneed_geometry import patch_cam_front_with_t0

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = Path("/home/jasongao/Data/CalibGuard")
NUSCENES = DATA_ROOT / "nuscenes"
TRAIN_INFO = NUSCENES / "nuscenes_infos_10sweeps_train.pkl"
VAL_INFO = NUSCENES / "nuscenes_infos_10sweeps_val.pkl"
PERTURB_MANIFEST = ROOT / "out" / "perturb" / "manifest.csv"

TOKEN_CSV = Path(os.environ.get("CALIBNEED_TOKEN_CSV", str(ROOT / "out" / "labelgen" / "targeted_harmful_candidates.csv")))
OUT_INFO = Path(os.environ.get("CALIBNEED_INFO_OUT", str(NUSCENES / "calibneed_targeted_harmful_T0.pkl")))
AUDIT_OUT = Path(
    os.environ.get(
        "CALIBNEED_INFO_AUDIT_OUT",
        str(ROOT / "out" / "det" / f"{OUT_INFO.stem}_forbidden_key_audit.json"),
    )
)
FORBIDDEN_EXACT_KEYS = {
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


def load_infos() -> dict[str, dict[str, Any]]:
    infos: dict[str, dict[str, Any]] = {}
    for pkl_path in (TRAIN_INFO, VAL_INFO):
        for row in pickle.loads(pkl_path.read_bytes()):
            if isinstance(row, dict) and "token" in row:
                infos[row["token"]] = row
    return infos


def load_manifest() -> dict[str, dict[str, str]]:
    with PERTURB_MANIFEST.open(newline="", encoding="utf-8") as f:
        return {row["scene_id"]: row for row in csv.DictReader(f)}


def strip_forbidden_online_fields(info: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    clean = dict(info)
    removed = []
    for key in list(clean):
        if key in FORBIDDEN_EXACT_KEYS or key.startswith("gt_"):
            clean.pop(key, None)
            removed.append(key)
    return clean, sorted(removed)


def main() -> None:
    infos = load_infos()
    manifest = load_manifest()
    rows = list(csv.DictReader(TOKEN_CSV.open(newline="", encoding="utf-8")))
    out_rows = []
    missing = []
    removed_counts: dict[str, int] = {}
    for row in rows:
        token = row["token"]
        scene_id = row["scene_id"]
        info = infos.get(token)
        pert = manifest.get(scene_id)
        if info is None or pert is None:
            missing.append(token)
            continue
        delta_deg = (float(pert["roll_deg"]), float(pert["pitch_deg"]), float(pert["yaw_deg"]))
        delta_cm = (float(pert["tx_cm"]), float(pert["ty_cm"]), float(pert["tz_cm"]))
        online_info, removed = strip_forbidden_online_fields(info)
        for key in removed:
            removed_counts[key] = removed_counts.get(key, 0) + 1
        patched = patch_cam_front_with_t0(online_info, delta_deg, delta_cm)
        patched["calibneed_token"] = token
        patched["calibneed_scene_id"] = scene_id
        patched["calibneed_level"] = row.get("level", pert["level"])
        out_rows.append(patched)

    OUT_INFO.parent.mkdir(parents=True, exist_ok=True)
    OUT_INFO.write_bytes(pickle.dumps(out_rows))
    residual_forbidden = sorted(
        {
            key
            for out_row in out_rows
            for key in out_row
            if key in FORBIDDEN_EXACT_KEYS or key.startswith("gt_")
        }
    )
    audit = {
        "schema_version": "calibneed.t0_info_cache_forbidden_key_audit.v1",
        "token_csv": str(TOKEN_CSV),
        "output_info": str(OUT_INFO),
        "n_input_rows": len(rows),
        "n_output_rows": len(out_rows),
        "n_missing": len(missing),
        "removed_forbidden_key_counts": removed_counts,
        "residual_forbidden_keys": residual_forbidden,
        "forbidden_key_pass": not residual_forbidden,
        "current_t0": True,
        "gtfree_online_cache": not residual_forbidden,
        "does_not_run_detector": True,
        "does_not_create_labels": True,
        "does_not_release_gate": True,
    }
    AUDIT_OUT.parent.mkdir(parents=True, exist_ok=True)
    AUDIT_OUT.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(out_rows)} T0 infos -> {OUT_INFO}")
    print(f"Wrote forbidden-key audit -> {AUDIT_OUT}")
    if missing:
        print(f"Missing {len(missing)} tokens")


if __name__ == "__main__":
    main()
