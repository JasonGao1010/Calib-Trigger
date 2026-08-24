#!/usr/bin/env python3
"""Plan a diagnostic-only harmful-scarce rescue candidate set."""

from __future__ import annotations

import csv
import hashlib
import json
import pickle
from pathlib import Path
from typing import Any

import pandas as pd
from nuscenes.nuscenes import NuScenes

ROOT = Path(__file__).resolve().parents[1]
DATA = Path("/home/jasongao/Data/CalibGuard")
NUSCENES = DATA / "nuscenes"
TRAIN_INFO = NUSCENES / "nuscenes_infos_10sweeps_train.pkl"
VAL_INFO = NUSCENES / "nuscenes_infos_10sweeps_val.pkl"
PERTURB_MANIFEST = ROOT / "out" / "perturb" / "manifest.csv"
BEV_LABELS = ROOT / "out" / "labelgen" / "perbox_labels.csv"
I2P_LABELS = ROOT / "out" / "labelgen" / "i2p_perbox_labels.csv"
OUT_CSV = ROOT / "out" / "labelgen" / "harmful_rescue_candidates_v2.csv"
OUT_REPORT = ROOT / "out" / "labelgen" / "harmful_rescue_candidates_v2_report.json"
TARGET_N = 1500
QUOTAS = {
    "harmful_neighbor": 600,
    "backend_instability_neighbor": 500,
    "mid_density_power": 400,
}


def stable_hash(value: str) -> int:
    return int(hashlib.sha1(value.encode("utf-8")).hexdigest()[:12], 16)


def load_infos() -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for pkl_path in (TRAIN_INFO, VAL_INFO):
        for row in pickle.loads(pkl_path.read_bytes()):
            if isinstance(row, dict) and "token" in row:
                rows[str(row["token"])] = row
    return rows


def load_manifest() -> dict[str, dict[str, str]]:
    with PERTURB_MANIFEST.open(newline="", encoding="utf-8") as handle:
        return {row["scene_id"]: row for row in csv.DictReader(handle)}


def sample_order() -> dict[str, tuple[str, int]]:
    nusc = NuScenes(version="v1.0-trainval", dataroot=str(NUSCENES), verbose=False)
    out: dict[str, tuple[str, int]] = {}
    for scene in nusc.scene:
        token = scene["first_sample_token"]
        idx = 0
        while token:
            out[token] = (scene["token"], idx)
            token = nusc.get("sample", token)["next"]
            idx += 1
    return out


def min_distance(idx: int, anchors: list[int]) -> int | None:
    if not anchors:
        return None
    return min(abs(idx - anchor) for anchor in anchors)


def append_unique(selected: list[dict[str, Any]], seen: set[str], rows: list[dict[str, Any]], quota: int) -> None:
    for row in rows:
        if len([item for item in selected if item["rescue_arm"] == row["rescue_arm"]]) >= quota:
            break
        token = row["token"]
        if token in seen:
            continue
        seen.add(token)
        selected.append(row)


def main() -> None:
    infos = load_infos()
    manifest = load_manifest()
    order = sample_order()
    bev = pd.read_csv(BEV_LABELS)
    i2p = pd.read_csv(I2P_LABELS)
    labeled = set(bev["sample_token"]) | set(i2p["sample_token"])

    bev_order = bev[["sample_token", "label"]].merge(
        pd.DataFrame(
            [
                {"sample_token": token, "scene_id": scene_id, "scene_idx": idx}
                for token, (scene_id, idx) in order.items()
            ]
        ),
        on="sample_token",
        how="left",
    )
    i2p_order = i2p[["sample_token", "label"]].merge(
        pd.DataFrame(
            [
                {"sample_token": token, "scene_id": scene_id, "scene_idx": idx}
                for token, (scene_id, idx) in order.items()
            ]
        ),
        on="sample_token",
        how="left",
    )
    harmful_by_scene: dict[str, list[int]] = {}
    for frame in (bev_order, i2p_order):
        for row in frame[frame["label"] == "-"].itertuples(index=False):
            if pd.isna(row.scene_id) or pd.isna(row.scene_idx):
                continue
            harmful_by_scene.setdefault(str(row.scene_id), []).append(int(row.scene_idx))

    merged = bev[["sample_token", "label"]].merge(
        i2p[["sample_token", "label"]],
        on="sample_token",
        how="inner",
        suffixes=("_bev", "_i2p"),
    )
    decisive_disagreement = merged[
        (merged["label_bev"] != merged["label_i2p"])
        & (merged["label_bev"].isin(["+", "-"]) | merged["label_i2p"].isin(["+", "-"]))
    ].merge(bev_order[["sample_token", "scene_id", "scene_idx"]], on="sample_token", how="left")
    instability_by_scene: dict[str, list[int]] = {}
    for row in decisive_disagreement.itertuples(index=False):
        if pd.isna(row.scene_id) or pd.isna(row.scene_idx):
            continue
        instability_by_scene.setdefault(str(row.scene_id), []).append(int(row.scene_idx))

    candidates: list[dict[str, Any]] = []
    for token, info in infos.items():
        if token in labeled or token not in order:
            continue
        scene_id, scene_idx = order[token]
        pert = manifest.get(scene_id)
        if pert is None:
            continue
        n_gt = int(len(info.get("gt_boxes", [])))
        harmful_distance = min_distance(scene_idx, harmful_by_scene.get(scene_id, []))
        instability_distance = min_distance(scene_idx, instability_by_scene.get(scene_id, []))
        base = {
            "token": token,
            "scene_id": scene_id,
            "level": pert["level"],
            "scene_idx": scene_idx,
            "n_gt": n_gt,
            "nearest_harmful_distance": harmful_distance if harmful_distance is not None else "",
            "nearest_instability_distance": instability_distance if instability_distance is not None else "",
        }
        if harmful_distance is not None and harmful_distance <= 10 and 10 <= n_gt <= 80:
            candidates.append(
                {
                    **base,
                    "rescue_arm": "harmful_neighbor",
                    "priority": 3000 - harmful_distance * 80 + min(n_gt, 80),
                }
            )
        if instability_distance is not None and instability_distance <= 10 and 10 <= n_gt <= 80:
            candidates.append(
                {
                    **base,
                    "rescue_arm": "backend_instability_neighbor",
                    "priority": 2200 - instability_distance * 60 + min(n_gt, 80),
                }
            )
        if 20 <= n_gt <= 45:
            candidates.append(
                {
                    **base,
                    "rescue_arm": "mid_density_power",
                    "priority": 1000 + (45 - abs(32 - n_gt)) * 5,
                }
            )

    by_arm: dict[str, list[dict[str, Any]]] = {}
    for row in candidates:
        by_arm.setdefault(row["rescue_arm"], []).append(row)
    for rows in by_arm.values():
        rows.sort(key=lambda row: (-float(row["priority"]), stable_hash(row["token"])))

    selected: list[dict[str, Any]] = []
    seen: set[str] = set()
    for arm, quota in QUOTAS.items():
        append_unique(selected, seen, by_arm.get(arm, []), quota)

    if len(selected) < TARGET_N:
        fillers = sorted(
            [row for row in candidates if row["token"] not in seen],
            key=lambda row: (-float(row["priority"]), stable_hash(row["token"])),
        )
        for row in fillers:
            if len(selected) >= TARGET_N:
                break
            seen.add(row["token"])
            selected.append(row)

    selected = selected[:TARGET_N]
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "token",
        "scene_id",
        "level",
        "scene_idx",
        "n_gt",
        "rescue_arm",
        "priority",
        "nearest_harmful_distance",
        "nearest_instability_distance",
    ]
    with OUT_CSV.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(selected)

    selected_df = pd.DataFrame(selected)
    report = {
        "schema_version": "calibneed.harmful_rescue_candidates.v1",
        "protocol_version": "v1.8",
        "status": "candidate_design_only",
        "n_candidates": int(len(selected)),
        "target_n": TARGET_N,
        "quotas": QUOTAS,
        "output": str(OUT_CSV.relative_to(ROOT)),
        "online_boundary": {
            "diagnostic_only": True,
            "uses_offline_labels_or_gt_for_sampling": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
        },
        "arm_counts": {str(k): int(v) for k, v in selected_df["rescue_arm"].value_counts().to_dict().items()},
        "quota_shortfall": {
            arm: max(0, quota - int(selected_df["rescue_arm"].value_counts().to_dict().get(arm, 0)))
            for arm, quota in QUOTAS.items()
        },
        "quota_note": "If an arm has shortfall, the remaining rows are filled by the highest-priority remaining diagnostic candidates; this is not a claim that the quota arm is saturated.",
        "level_counts": {str(k): int(v) for k, v in selected_df["level"].value_counts().to_dict().items()},
        "n_gt_summary": {
            "min": int(selected_df["n_gt"].min()) if len(selected_df) else None,
            "median": float(selected_df["n_gt"].median()) if len(selected_df) else None,
            "max": int(selected_df["n_gt"].max()) if len(selected_df) else None,
        },
        "next_commands": [
            "CALIBNEED_TOKEN_CSV=out/labelgen/harmful_rescue_candidates_v2.csv CALIBNEED_INFO_OUT=/home/jasongao/Data/CalibGuard/nuscenes/calibneed_harmful_rescue_v2_T0.pkl python scripts/build_t0_info_cache_from_tokens.py",
            "CALIBNEED_DET_INFO_CACHE=/home/jasongao/Data/CalibGuard/nuscenes/calibneed_harmful_rescue_v2_T0.pkl CALIBNEED_DET_INFO_NAME=calibneed_harmful_rescue_v2_T0.pkl CALIBNEED_DET_OUT=harmful_rescue_v2_pred.parquet CALIBNEED_DET_REPORT=harmful_rescue_v2_manifest.json python scripts/run_det_from_info_cache.py",
            "CALIBNEED_DET_PRED=out/det/harmful_rescue_v2_pred.parquet CALIBNEED_LABELGEN_OUT=out/labelgen/harmful_rescue_v2_calib_results.jsonl CALIBNEED_LABELGEN_REPORT=out/labelgen/harmful_rescue_v2_full_report.json CALIBNEED_LABELGEN_N=1500 python scripts/run_labelgen_full.py",
            "CALIBNEED_LABELGEN_OUT=out/labelgen/harmful_rescue_v2_calib_results.jsonl CALIBNEED_DET_PRED=out/det/harmful_rescue_v2_pred.parquet CALIBNEED_PERBOX_LABELS_OUT=out/labelgen/harmful_rescue_v2_perbox_labels.csv CALIBNEED_PERBOX_REPORT=out/labelgen/harmful_rescue_v2_perbox_report.json CALIBNEED_PERBOX_N=1500 python scripts/run_perbox_labels.py",
        ],
    }
    OUT_REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"n_candidates": len(selected), "arm_counts": report["arm_counts"], "level_counts": report["level_counts"]}, indent=2))


if __name__ == "__main__":
    main()
