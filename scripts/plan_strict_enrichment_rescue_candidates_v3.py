#!/usr/bin/env python3
"""Plan a changed diagnostic-only candidate set from weak enrichment slices.

The output is only a sampling plan for the next BEVCalib-only diagnostic rescue.
It does not run Det/LabelGen, change labels, train a trigger, select thresholds,
or release Gate.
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
RESCUE_V2_LABELS = ROOT / "out" / "labelgen" / "harmful_rescue_v2_perbox_labels.csv"
EVID_X = ROOT / "out" / "evid" / "x.csv"
ENRICHMENT = ROOT / "out" / "labelgen" / "strict_label_enrichment_feasibility_slices.csv"

OUT_CSV = ROOT / "out" / "labelgen" / "strict_enrichment_rescue_candidates_v3.csv"
OUT_REPORT = ROOT / "out" / "labelgen" / "strict_enrichment_rescue_candidates_v3_report.json"
TARGET_N = 800
QUOTAS = {
    "weak_slice_neighbor": 260,
    "parking_context": 180,
    "intersection_context": 180,
    "medium_severe_context": 180,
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
    desc: dict[str, str] = {}
    for scene in nusc.scene:
        desc[scene["token"]] = str(scene.get("description", "")).lower()
        token = scene["first_sample_token"]
        idx = 0
        while token:
            order[token] = (scene["token"], idx)
            token = nusc.get("sample", token)["next"]
            idx += 1
    return order, desc


def ctx_flags(desc: str) -> dict[str, bool]:
    return {
        "ctx_is_parking": "parking" in desc,
        "ctx_is_intersection": "intersection" in desc or "cross" in desc,
        "ctx_is_rain_or_night": "rain" in desc or "night" in desc,
    }


def labeled_tokens() -> set[str]:
    tokens: set[str] = set()
    for path in (MAIN_LABELS, RESCUE_V2_LABELS):
        if path.exists():
            df = pd.read_csv(path)
            tokens |= set(df["sample_token"].astype(str))
    return tokens


def weak_slice_anchors() -> dict[str, list[int]]:
    if not ENRICHMENT.exists() or not EVID_X.exists():
        return {}
    slices = pd.read_csv(ENRICHMENT)
    weak = slices[
        (slices["source"] == "main_3000")
        & (slices["passes_point_3pct_both"].astype(bool))
        & (~slices["passes_wilson_3pct_both"].astype(bool))
    ]
    x = pd.read_csv(EVID_X)
    if "level" not in x.columns and MAIN_LABELS.exists():
        labels = pd.read_csv(MAIN_LABELS)[["sample_token", "level"]]
        x = x.merge(labels, on="sample_token", how="left", validate="one_to_one")
    masks = []
    for row in weak.itertuples(index=False):
        name = str(row.slice)
        value = str(row.value)
        if name == "ctx_is_parking x geo_in_image_ratio_tertile":
            # strongest weak slice from the audit: parking + high visible projection ratio
            masks.append((x["ctx_is_parking"].eq(1.0)) & (x["geo_in_image_ratio"] > 0.0908))
        elif name == "ctx_is_parking x det_score_mean_tertile":
            masks.append((x["ctx_is_parking"].eq(1.0)) & (x["det_score_mean"].gt(0.0565)) & (x["det_score_mean"].le(0.159)))
        elif name == "ctx_is_intersection x det_score_mean_tertile":
            masks.append((x["ctx_is_intersection"].eq(1.0)) & (x["det_score_mean"].gt(0.0565)) & (x["det_score_mean"].le(0.159)))
        elif name == "level x det_score_mean_tertile" and value.startswith(("medium", "severe")):
            level = value.split(" | ", 1)[0]
            masks.append((x["level"].eq(level)) & (x["det_score_mean"].gt(0.0565)) & (x["det_score_mean"].le(0.159)))
        elif name == "det_score_mean_quintile":
            masks.append((x["det_score_mean"].gt(0.074)) & (x["det_score_mean"].le(0.144)))
    if not masks:
        return {}
    mask = masks[0]
    for extra in masks[1:]:
        mask = mask | extra
    anchors: dict[str, list[int]] = {}
    for row in x.loc[mask, ["scene_id", "scene_idx"]].itertuples(index=False):
        anchors.setdefault(str(row.scene_id), []).append(int(row.scene_idx))
    return anchors


def min_distance(idx: int, anchors: list[int]) -> int | None:
    if not anchors:
        return None
    return min(abs(idx - anchor) for anchor in anchors)


def add_rows(
    selected: list[dict[str, Any]],
    seen: set[str],
    rows: list[dict[str, Any]],
    arm: str,
    quota: int,
) -> None:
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
    anchors = weak_slice_anchors()
    excluded = labeled_tokens()

    candidate_rows: list[dict[str, Any]] = []
    for token, info in infos.items():
        if token in excluded or token not in order:
            continue
        scene_id, scene_idx = order[token]
        pert = manifest.get(scene_id)
        if pert is None:
            continue
        desc = desc_by_scene.get(scene_id, "")
        flags = ctx_flags(desc)
        n_gt = int(len(info.get("gt_boxes", [])))
        anchor_distance = min_distance(scene_idx, anchors.get(scene_id, []))
        base = {
            "token": token,
            "scene_id": scene_id,
            "level": pert["level"],
            "scene_idx": scene_idx,
            "n_gt": n_gt,
            "ctx_is_parking": int(flags["ctx_is_parking"]),
            "ctx_is_intersection": int(flags["ctx_is_intersection"]),
            "ctx_is_rain_or_night": int(flags["ctx_is_rain_or_night"]),
            "nearest_weak_slice_distance": anchor_distance if anchor_distance is not None else "",
        }
        if anchor_distance is not None and anchor_distance <= 8 and 8 <= n_gt <= 90:
            candidate_rows.append(
                {
                    **base,
                    "rescue_arm": "weak_slice_neighbor",
                    "priority": 4000 - anchor_distance * 120 + min(n_gt, 90),
                }
            )
        if flags["ctx_is_parking"] and 8 <= n_gt <= 90:
            candidate_rows.append(
                {
                    **base,
                    "rescue_arm": "parking_context",
                    "priority": 3000 + min(n_gt, 90) + (80 if pert["level"] in {"medium", "severe"} else 0),
                }
            )
        if flags["ctx_is_intersection"] and 8 <= n_gt <= 90:
            candidate_rows.append(
                {
                    **base,
                    "rescue_arm": "intersection_context",
                    "priority": 2800 + min(n_gt, 90) + (80 if pert["level"] in {"medium", "severe"} else 0),
                }
            )
        if pert["level"] in {"medium", "severe"} and 15 <= n_gt <= 75:
            candidate_rows.append(
                {
                    **base,
                    "rescue_arm": "medium_severe_context",
                    "priority": 2200 + (75 - abs(38 - n_gt)) * 4,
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
        "nearest_weak_slice_distance",
    ]
    with OUT_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(selected)

    df = pd.DataFrame(selected)
    arm_counts = {str(k): int(v) for k, v in df["rescue_arm"].value_counts().to_dict().items()} if len(df) else {}
    report = {
        "schema_version": "calibneed.strict_enrichment_rescue_candidates.v3",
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
        "excluded_labeled_tokens": int(len(excluded)),
        "weak_slice_anchor_scene_count": int(len(anchors)),
        "outputs": {"candidate_csv": str(OUT_CSV.relative_to(ROOT)), "report": str(OUT_REPORT.relative_to(ROOT))},
        "online_boundary": {
            "diagnostic_sampling_plan_only": True,
            "uses_offline_gt_count_for_sampling": True,
            "uses_prior_offline_labels_for_exclusion_and_anchors": True,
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
            "why": "This is only a changed diagnostic candidate set based on weak enrichment slices; it must be validated by BEVFusion/BEVCalib strict labels before any claim.",
        },
        "next_commands": [
            "CALIBNEED_TOKEN_CSV=out/labelgen/strict_enrichment_rescue_candidates_v3.csv CALIBNEED_INFO_OUT=/home/jasongao/Data/CalibGuard/nuscenes/calibneed_strict_enrichment_rescue_v3_T0.pkl python scripts/build_t0_info_cache_from_tokens.py",
            "CALIBNEED_DET_INFO_CACHE=/home/jasongao/Data/CalibGuard/nuscenes/calibneed_strict_enrichment_rescue_v3_T0.pkl CALIBNEED_DET_INFO_NAME=calibneed_strict_enrichment_rescue_v3_T0.pkl CALIBNEED_DET_OUT=strict_enrichment_rescue_v3_pred.parquet CALIBNEED_DET_REPORT=strict_enrichment_rescue_v3_manifest.json python scripts/run_det_from_info_cache.py",
            "CALIBNEED_DET_PRED=out/det/strict_enrichment_rescue_v3_pred.parquet CALIBNEED_LABELGEN_OUT=out/labelgen/strict_enrichment_rescue_v3_calib_results.jsonl CALIBNEED_LABELGEN_REPORT=out/labelgen/strict_enrichment_rescue_v3_full_report.json CALIBNEED_LABELGEN_N=800 python scripts/run_labelgen_full.py",
            "CALIBNEED_LABELGEN_OUT=out/labelgen/strict_enrichment_rescue_v3_calib_results.jsonl CALIBNEED_DET_PRED=out/det/strict_enrichment_rescue_v3_pred.parquet CALIBNEED_PERBOX_LABELS_OUT=out/labelgen/strict_enrichment_rescue_v3_perbox_labels.csv CALIBNEED_PERBOX_REPORT=out/labelgen/strict_enrichment_rescue_v3_perbox_report.json CALIBNEED_PERBOX_N=800 python scripts/run_perbox_labels.py",
        ],
    }
    OUT_REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "n_candidates": report["n_candidates"], "arm_counts": arm_counts}, indent=2))


if __name__ == "__main__":
    main()
