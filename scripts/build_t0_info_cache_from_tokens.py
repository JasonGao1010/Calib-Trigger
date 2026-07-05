#!/usr/bin/env python3
"""Build a CalibNeed T0 info cache from a token list CSV."""

from __future__ import annotations

import csv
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


def main() -> None:
    infos = load_infos()
    manifest = load_manifest()
    rows = list(csv.DictReader(TOKEN_CSV.open(newline="", encoding="utf-8")))
    out_rows = []
    missing = []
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
        patched = patch_cam_front_with_t0(info, delta_deg, delta_cm)
        patched["calibneed_token"] = token
        patched["calibneed_scene_id"] = scene_id
        patched["calibneed_level"] = row.get("level", pert["level"])
        out_rows.append(patched)

    OUT_INFO.parent.mkdir(parents=True, exist_ok=True)
    OUT_INFO.write_bytes(pickle.dumps(out_rows))
    print(f"Wrote {len(out_rows)} T0 infos -> {OUT_INFO}")
    if missing:
        print(f"Missing {len(missing)} tokens")


if __name__ == "__main__":
    main()
