#!/usr/bin/env python3
"""Plan a harmful-specific diagnostic rescue candidate set after v3 failed.

This is a sampling plan only. It uses offline labels and GT counts to target
diagnostic samples, but it does not create online features, train a trigger,
select thresholds, change the main label table, or release Gate.
"""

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

MAIN_LABELS = ROOT / "out" / "labelgen" / "perbox_labels.csv"
I2P_LABELS = ROOT / "out" / "labelgen" / "i2p_perbox_labels.csv"
RESCUE_V2_LABELS = ROOT / "out" / "labelgen" / "harmful_rescue_v2_perbox_labels.csv"
V3_LABELS = ROOT / "out" / "labelgen" / "strict_enrichment_rescue_v3_perbox_labels.csv"
V3_ARM_AUTOPSY = ROOT / "out" / "labelgen" / "strict_enrichment_rescue_v3_arm_autopsy.json"

OUT_CSV = ROOT / "out" / "labelgen" / "harmful_specific_rescue_candidates_v4.csv"
OUT_REPORT = ROOT / "out" / "labelgen" / "harmful_specific_rescue_candidates_v4_report.json"

TARGET_N = 800
QUOTAS = {
    "stable_harmful_neighbor": 180,
    "any_harmful_neighbor_tight": 240,
    "backend_boundary_harmful_neighbor": 220,
    "mild_rain_night_tail": 160,
}


def stable_hash(value: str) -> int:
    return int(hashlib.sha1(value.encode("utf-8")).hexdigest()[:12], 16)


def load_infos() -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for path in (TRAIN_INFO, VAL_INFO):
        for row in pickle.loads(path.read_bytes()):
            if isinstance(row, dict) and "token" in row:
                rows[str(row["token"])] = row
    return rows


def load_manifest() -> dict[str, dict[str, str]]:
    with PERTURB_MANIFEST.open(newline="", encoding="utf-8") as handle:
        return {row["scene_id"]: row for row in csv.DictReader(handle)}


def sample_order_and_desc() -> tuple[dict[str, tuple[str, int]], dict[str, str]]:
    nusc = NuScenes(version="v1.0-trainval", dataroot=str(NUSCENES), verbose=False)
    order: dict[str, tuple[str, int]] = {}
    desc_by_scene: dict[str, str] = {}
    for scene in nusc.scene:
        scene_id = str(scene["token"])
        desc_by_scene[scene_id] = str(scene.get("description", "")).lower()
        token = scene["first_sample_token"]
        idx = 0
        while token:
            order[token] = (scene_id, idx)
            token = nusc.get("sample", token)["next"]
            idx += 1
    return order, desc_by_scene


def labeled_tokens() -> set[str]:
    tokens: set[str] = set()
    for path in (MAIN_LABELS, I2P_LABELS, RESCUE_V2_LABELS, V3_LABELS):
        if not path.exists():
            continue
        df = pd.read_csv(path)
        tokens |= set(df["sample_token"].astype(str))
    return tokens


def add_anchor(anchor_map: dict[str, list[int]], order: dict[str, tuple[str, int]], token: str) -> None:
    item = order.get(token)
    if item is None:
        return
    scene_id, idx = item
    anchor_map.setdefault(scene_id, []).append(idx)


def min_distance(idx: int, anchors: list[int]) -> int | None:
    if not anchors:
        return None
    return min(abs(idx - anchor) for anchor in anchors)


def anchor_maps(order: dict[str, tuple[str, int]]) -> tuple[dict[str, list[int]], dict[str, list[int]], dict[str, list[int]], dict[str, Any]]:
    bev = pd.read_csv(MAIN_LABELS)
    i2p = pd.read_csv(I2P_LABELS)
    merged = bev[["sample_token", "label"]].merge(
        i2p[["sample_token", "label"]],
        on="sample_token",
        how="inner",
        suffixes=("_bev", "_i2p"),
    )
    stable_harmful: dict[str, list[int]] = {}
    any_harmful: dict[str, list[int]] = {}
    boundary_harmful: dict[str, list[int]] = {}
    for row in merged.itertuples(index=False):
        token = str(row.sample_token)
        bev_harm = row.label_bev == "-"
        i2p_harm = row.label_i2p == "-"
        if bev_harm or i2p_harm:
            add_anchor(any_harmful, order, token)
        if bev_harm and i2p_harm:
            add_anchor(stable_harmful, order, token)
        if bev_harm != i2p_harm:
            add_anchor(boundary_harmful, order, token)

    for path in (RESCUE_V2_LABELS, V3_LABELS):
        if not path.exists():
            continue
        df = pd.read_csv(path)
        for token in df.loc[df["label"] == "-", "sample_token"].astype(str):
            add_anchor(any_harmful, order, token)

    metadata = {
        "stable_harmful_anchor_count": int(sum(len(v) for v in stable_harmful.values())),
        "any_harmful_anchor_count": int(sum(len(v) for v in any_harmful.values())),
        "boundary_harmful_anchor_count": int(sum(len(v) for v in boundary_harmful.values())),
        "stable_harmful_scene_count": int(len(stable_harmful)),
        "any_harmful_scene_count": int(len(any_harmful)),
        "boundary_harmful_scene_count": int(len(boundary_harmful)),
    }
    return stable_harmful, any_harmful, boundary_harmful, metadata


def desc_flags(desc: str) -> dict[str, int]:
    return {
        "ctx_is_parking": int("parking" in desc),
        "ctx_is_intersection": int("intersection" in desc or "cross" in desc),
        "ctx_is_rain_or_night": int("rain" in desc or "night" in desc),
    }


def add_rows(selected: list[dict[str, Any]], seen: set[str], rows: list[dict[str, Any]], arm: str, quota: int) -> None:
    count = sum(1 for row in selected if row["rescue_arm"] == arm)
    for row in rows:
        if count >= quota:
            return
        token = row["token"]
        if token in seen:
            continue
        selected.append(row)
        seen.add(token)
        count += 1


def main() -> None:
    infos = load_infos()
    manifest = load_manifest()
    order, desc_by_scene = sample_order_and_desc()
    excluded = labeled_tokens()
    stable_harmful, any_harmful, boundary_harmful, anchor_meta = anchor_maps(order)
    v3_autopsy = json.loads(V3_ARM_AUTOPSY.read_text(encoding="utf-8")) if V3_ARM_AUTOPSY.exists() else {}

    candidate_rows: list[dict[str, Any]] = []
    for token, info in infos.items():
        if token in excluded or token not in order:
            continue
        scene_id, scene_idx = order[token]
        pert = manifest.get(scene_id)
        if pert is None:
            continue
        desc = desc_by_scene.get(scene_id, "")
        flags = desc_flags(desc)
        level = str(pert["level"])
        n_gt = int(len(info.get("gt_boxes", [])))
        stable_dist = min_distance(scene_idx, stable_harmful.get(scene_id, []))
        any_dist = min_distance(scene_idx, any_harmful.get(scene_id, []))
        boundary_dist = min_distance(scene_idx, boundary_harmful.get(scene_id, []))
        base = {
            "token": token,
            "scene_id": scene_id,
            "level": level,
            "scene_idx": int(scene_idx),
            "n_gt": n_gt,
            "ctx_is_parking": flags["ctx_is_parking"],
            "ctx_is_intersection": flags["ctx_is_intersection"],
            "ctx_is_rain_or_night": flags["ctx_is_rain_or_night"],
            "nearest_stable_harmful_distance": stable_dist if stable_dist is not None else "",
            "nearest_any_harmful_distance": any_dist if any_dist is not None else "",
            "nearest_boundary_harmful_distance": boundary_dist if boundary_dist is not None else "",
        }
        if stable_dist is not None and stable_dist <= 18 and 5 <= n_gt <= 90:
            candidate_rows.append(
                {
                    **base,
                    "rescue_arm": "stable_harmful_neighbor",
                    "priority": 5000 - stable_dist * 120 + min(n_gt, 90),
                }
            )
        if any_dist is not None and any_dist <= 8 and 5 <= n_gt <= 90:
            candidate_rows.append(
                {
                    **base,
                    "rescue_arm": "any_harmful_neighbor_tight",
                    "priority": 4200 - any_dist * 110 + min(n_gt, 90),
                }
            )
        if boundary_dist is not None and boundary_dist <= 12 and 5 <= n_gt <= 90:
            candidate_rows.append(
                {
                    **base,
                    "rescue_arm": "backend_boundary_harmful_neighbor",
                    "priority": 3600 - boundary_dist * 90 + min(n_gt, 90),
                }
            )
        if level == "mild" and flags["ctx_is_rain_or_night"] and 5 <= n_gt <= 90:
            candidate_rows.append(
                {
                    **base,
                    "rescue_arm": "mild_rain_night_tail",
                    "priority": 2600 + min(n_gt, 90) + (80 if any_dist is not None and any_dist <= 20 else 0),
                }
            )

    by_arm: dict[str, list[dict[str, Any]]] = {}
    for row in candidate_rows:
        by_arm.setdefault(row["rescue_arm"], []).append(row)
    for rows in by_arm.values():
        rows.sort(key=lambda row: (-float(row["priority"]), stable_hash(row["token"])))

    selected: list[dict[str, Any]] = []
    seen: set[str] = set()
    for arm, quota in QUOTAS.items():
        add_rows(selected, seen, by_arm.get(arm, []), arm, quota)

    if len(selected) < TARGET_N:
        fillers = sorted(
            [row for row in candidate_rows if row["token"] not in seen],
            key=lambda row: (-float(row["priority"]), stable_hash(row["token"])),
        )
        for row in fillers:
            if len(selected) >= TARGET_N:
                break
            selected.append(row)
            seen.add(row["token"])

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
        "ctx_is_parking",
        "ctx_is_intersection",
        "ctx_is_rain_or_night",
        "nearest_stable_harmful_distance",
        "nearest_any_harmful_distance",
        "nearest_boundary_harmful_distance",
    ]
    with OUT_CSV.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(selected)

    df = pd.DataFrame(selected)
    arm_counts = {str(k): int(v) for k, v in df["rescue_arm"].value_counts().to_dict().items()} if len(df) else {}
    report = {
        "schema_version": "calibneed.harmful_specific_rescue_candidates.v4",
        "protocol_version": "v1.8",
        "status": "candidate_design_only",
        "n_candidates": int(len(df)),
        "target_n": TARGET_N,
        "quotas": QUOTAS,
        "arm_counts": arm_counts,
        "quota_shortfall": {arm: max(0, quota - arm_counts.get(arm, 0)) for arm, quota in QUOTAS.items()},
        "level_counts": {str(k): int(v) for k, v in df["level"].value_counts().to_dict().items()} if len(df) else {},
        "n_gt_summary": {
            "min": int(df["n_gt"].min()) if len(df) else None,
            "median": float(df["n_gt"].median()) if len(df) else None,
            "max": int(df["n_gt"].max()) if len(df) else None,
        },
        "anchor_metadata": anchor_meta,
        "excluded_labeled_tokens": int(len(excluded)),
        "v3_autopsy_status": v3_autopsy.get("status"),
        "outputs": {"candidate_csv": str(OUT_CSV.relative_to(ROOT)), "report": str(OUT_REPORT.relative_to(ROOT))},
        "online_boundary": {
            "diagnostic_sampling_plan_only": True,
            "uses_offline_labels_for_anchors": True,
            "uses_offline_gt_count_for_sampling": True,
            "does_not_run_detector": True,
            "does_not_run_labelgen": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
            "does_not_release_gate": True,
        },
        "decision": {
            "ready_for_diagnostic_det_run": bool(len(df) > 0),
            "can_release_gate": False,
            "can_claim_sampling_success": False,
            "why": "This is only a harmful-specific diagnostic candidate set after v3 failed to enrich harmful labels.",
            "next_commands": [
                "CALIBNEED_TOKEN_CSV=out/labelgen/harmful_specific_rescue_candidates_v4.csv CALIBNEED_INFO_OUT=/home/jasongao/Data/CalibGuard/nuscenes/calibneed_harmful_specific_rescue_v4_T0.pkl CALIBNEED_INFO_AUDIT_OUT=out/det/harmful_specific_rescue_v4_T0_forbidden_key_audit.json python scripts/build_t0_info_cache_from_tokens.py",
                "CALIBNEED_DET_INFO_CACHE=/home/jasongao/Data/CalibGuard/nuscenes/calibneed_harmful_specific_rescue_v4_T0.pkl CALIBNEED_DET_INFO_NAME=calibneed_harmful_specific_rescue_v4_T0.pkl CALIBNEED_DET_OUT=harmful_specific_rescue_v4_pred.parquet CALIBNEED_DET_REPORT=harmful_specific_rescue_v4_manifest.json python scripts/run_det_from_info_cache.py",
                "CALIBNEED_DET_PRED=out/det/harmful_specific_rescue_v4_pred.parquet CALIBNEED_LABELGEN_OUT=out/labelgen/harmful_specific_rescue_v4_calib_results.jsonl CALIBNEED_LABELGEN_REPORT=out/labelgen/harmful_specific_rescue_v4_full_report.json CALIBNEED_LABELGEN_N=800 python scripts/run_labelgen_full.py",
                "CALIBNEED_LABELGEN_OUT=out/labelgen/harmful_specific_rescue_v4_calib_results.jsonl CALIBNEED_DET_PRED=out/det/harmful_specific_rescue_v4_pred.parquet CALIBNEED_PERBOX_LABELS_OUT=out/labelgen/harmful_specific_rescue_v4_perbox_labels.csv CALIBNEED_PERBOX_REPORT=out/labelgen/harmful_specific_rescue_v4_perbox_report.json CALIBNEED_PERBOX_N=800 python scripts/run_perbox_labels.py",
            ],
        },
    }
    OUT_REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "n_candidates": report["n_candidates"], "arm_counts": arm_counts}, indent=2))


if __name__ == "__main__":
    main()
