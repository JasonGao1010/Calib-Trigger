#!/usr/bin/env python3
"""Check the current offline-label semantics and information boundary."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
from nuscenes.nuscenes import NuScenes

from paths import NUSCENES_ROOT

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "labels"
LABELS = OUT / "labels.csv"
AGREEMENT = OUT / "agreement.json"


def assign_label_at_p(row: pd.Series, p_thresh: float) -> str:
    n_paired = int(row["n_paired"])
    if n_paired < 5:
        return "U"

    ate_improved = row["ate_better_p"] < p_thresh and row["ate_effect"] > 0
    iou_improved = row["iou_better_p"] < p_thresh and row["iou_effect"] > 0
    miss_improved = row["miss_exact_p"] < p_thresh and row["miss_delta"] < 0
    ate_worse = row["ate_worse_p"] < p_thresh and row["ate_effect"] < 0
    iou_worse = row["iou_worse_p"] < p_thresh and row["iou_effect"] < 0
    miss_worse = row["miss_exact_p"] < p_thresh and row["miss_delta"] > 0

    n_improved = int(ate_improved) + int(iou_improved) + int(miss_improved)
    n_worse = int(ate_worse) + int(iou_worse) + int(miss_worse)
    n_sig = sum(
        row[p] < p_thresh
        for p in ["ate_better_p", "ate_worse_p", "iou_better_p", "iou_worse_p", "miss_exact_p"]
    )

    if n_improved >= 2 and n_worse == 0:
        return "+"
    if n_worse >= 2 and n_improved == 0:
        return "-"
    if abs(row["ate_effect"]) < 0.1 and abs(row["iou_effect"]) < 0.1 and abs(row["miss_delta"]) < 0.05 and n_sig <= 1:
        return "0"
    return "U"


def effect_only_label(row: pd.Series) -> str:
    if int(row["n_paired"]) < 5:
        return "U"
    benefit = int(row["ate_effect"] > 0.1) + int(row["iou_effect"] > 0.1) + int(row["miss_delta"] < -0.05)
    harmful = int(row["ate_effect"] < -0.1) + int(row["iou_effect"] < -0.1) + int(row["miss_delta"] > 0.05)
    if benefit >= 2 and harmful == 0:
        return "+"
    if harmful >= 2 and benefit == 0:
        return "-"
    if abs(row["ate_effect"]) < 0.1 and abs(row["iou_effect"]) < 0.1 and abs(row["miss_delta"]) < 0.05:
        return "0"
    return "U"


def counts_and_rates(labels: pd.Series) -> dict[str, Any]:
    counts = {str(k): int(v) for k, v in labels.value_counts().to_dict().items()}
    n = len(labels)
    return {"counts": counts, "rates": {k: v / n for k, v in counts.items()}}


def sample_order() -> dict[str, tuple[str, int]]:
    nusc = NuScenes(version="v1.0-trainval", dataroot=str(NUSCENES_ROOT), verbose=False)
    out = {}
    for scene in nusc.scene:
        token = scene["first_sample_token"]
        idx = 0
        while token:
            out[token] = (scene["token"], idx)
            token = nusc.get("sample", token)["next"]
            idx += 1
    return out


def transition_matrix(df: pd.DataFrame) -> dict[str, Any]:
    order = sample_order()
    rows = []
    for _, row in df.iterrows():
        token = row["sample_token"]
        if token not in order:
            continue
        scene_id, idx = order[token]
        rows.append({"sample_token": token, "scene_id": scene_id, "idx": idx, "label": row["label"]})
    odf = pd.DataFrame(rows).sort_values(["scene_id", "idx"])
    transitions: list[tuple[str, str]] = []
    for _, group in odf.groupby("scene_id"):
        prev = None
        prev_idx = None
        for row in group.itertuples(index=False):
            if prev is not None and row.idx == prev_idx + 1:
                transitions.append((prev, row.label))
            prev = row.label
            prev_idx = row.idx
    if not transitions:
        return {"n_transitions": 0}
    tdf = pd.DataFrame(transitions, columns=["from", "to"])
    matrix = pd.crosstab(tdf["from"], tdf["to"])
    same = int((tdf["from"] == tdf["to"]).sum())
    flips = int((((tdf["from"] == "+") & (tdf["to"] == "-")) | ((tdf["from"] == "-") & (tdf["to"] == "+"))).sum())
    return {
        "n_transitions": int(len(tdf)),
        "label_agreement_rate": same / len(tdf),
        "plus_minus_flip_rate": flips / len(tdf),
        "matrix": {
            str(idx): {str(col): int(matrix.loc[idx, col]) for col in matrix.columns}
            for idx in matrix.index
        },
    }


def main() -> None:
    df = pd.read_csv(LABELS)
    cross_backend = {}
    if AGREEMENT.exists():
        cross_backend = json.loads(AGREEMENT.read_text(encoding="utf-8"))
    backend_kappa = cross_backend.get("all_labels", {}).get("cohen_kappa")
    cross_backend_pass = backend_kappa is not None
    cross_backend_status = cross_backend.get("status")
    base = counts_and_rates(df["label"])
    threshold = {}
    for p in [0.03, 0.05, 0.07]:
        labels = df.apply(lambda row: assign_label_at_p(row, p), axis=1)
        summary = counts_and_rates(labels)
        summary["flip_rate_vs_main"] = float((labels != df["label"]).mean())
        threshold[str(p)] = summary

    effect_labels = df.apply(effect_only_label, axis=1)
    effect_summary = counts_and_rates(effect_labels)
    effect_summary["flip_rate_vs_main"] = float((effect_labels != df["label"]).mean())

    df["n_paired_bin"] = pd.cut(df["n_paired"], bins=[-1, 4, 9, 19, 39, 999], labels=["<5", "5-9", "10-19", "20-39", "40+"])
    power_table = pd.crosstab(df["n_paired_bin"], df["label"])
    power = {
        str(idx): {str(col): int(power_table.loc[idx, col]) for col in power_table.columns}
        for idx in power_table.index
    }
    u_rates = {
        str(idx): float((df[df["n_paired_bin"] == idx]["label"] == "U").mean())
        for idx in power_table.index
    }

    temporal = transition_matrix(df)
    report = {
        "schema_version": "calibneed.label_protocol_audit.v1",
        "base_distribution": base,
        "statistical_power_by_paired_gt": {
            "counts": power,
            "u_rate_by_bin": u_rates,
            "passes_expected_direction": u_rates.get("<5", 0.0) > u_rates.get("40+", 1.0),
        },
        "p_threshold_sensitivity": threshold,
        "effect_size_only_ablation": effect_summary,
        "cross_backend_consistency": cross_backend
        or {
            "status": "missing_required_backend",
            "reason": "Only BEVCalib backend labels are materialized; I2P labels are not available.",
        },
        "temporal_consistency": temporal,
        "blocking_items": [
            *(
                []
                if cross_backend_pass
                else [f"cross-backend consistency not passed: {cross_backend_status or 'missing'}"]
            ),
        ],
    }
    (OUT / "validation.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print("Wrote label semantics check")


if __name__ == "__main__":
    main()
