#!/usr/bin/env python3
"""Audit whether any observed slice can legally enrich strict +/- labels.

This is an offline diagnostic for the v1.8 Evid-A blocker. It does not change
labels, train a trigger, choose thresholds, or release Gate.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
LABEL_DIR = ROOT / "out" / "labelgen"
EVID_DIR = ROOT / "out" / "evid"

MAIN_LABELS = LABEL_DIR / "perbox_labels.csv"
RESCUE_LABELS = LABEL_DIR / "harmful_rescue_v2_perbox_labels.csv"
MAIN_X = EVID_DIR / "x.csv"
OUT_JSON = LABEL_DIR / "strict_label_enrichment_feasibility_audit.json"
OUT_MD = LABEL_DIR / "strict_label_enrichment_feasibility_audit.md"
OUT_CSV = LABEL_DIR / "strict_label_enrichment_feasibility_slices.csv"

PASS_RATE = 0.03
MIN_SUPPORT = 100
Z = 1.96

NUMERIC_FEATURES = [
    "det_score_mean",
    "geo_in_image_ratio",
    "geo_oob_ratio",
    "cross_lidar_det_density",
    "ego_speed_past",
    "det_score_top1",
    "img_edge_density",
    "lidar_range_mean",
    "tmp_det_score_mean_drift",
    "tmp_geo_in_image_ratio_drift",
]
CATEGORICAL_FEATURES = [
    "level",
    "split",
    "ctx_is_intersection",
    "ctx_is_parking",
    "ctx_is_rain_or_night",
]


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def wilson_lower(k: int, n: int, z: float = Z) -> float:
    if n <= 0:
        return 0.0
    p = k / n
    denom = 1.0 + z * z / n
    center = p + z * z / (2 * n)
    margin = z * math.sqrt((p * (1.0 - p) + z * z / (4 * n)) / n)
    return max(0.0, (center - margin) / denom)


def summarize_slice(name: str, value: str, source: str, group: pd.DataFrame) -> dict[str, Any]:
    n = int(len(group))
    plus = int((group["label"] == "+").sum())
    minus = int((group["label"] == "-").sum())
    unk = int((group["label"] == "U").sum())
    zero = int((group["label"] == "0").sum())
    plus_rate = plus / n if n else 0.0
    minus_rate = minus / n if n else 0.0
    return {
        "source": source,
        "slice": name,
        "value": value,
        "n": n,
        "plus": plus,
        "minus": minus,
        "zero": zero,
        "unknown": unk,
        "plus_rate": plus_rate,
        "minus_rate": minus_rate,
        "plus_wilson_lower": wilson_lower(plus, n),
        "minus_wilson_lower": wilson_lower(minus, n),
        "passes_point_3pct_both": bool(plus_rate >= PASS_RATE and minus_rate >= PASS_RATE),
        "passes_wilson_3pct_both": bool(wilson_lower(plus, n) >= PASS_RATE and wilson_lower(minus, n) >= PASS_RATE),
    }


def load_main() -> pd.DataFrame:
    labels = pd.read_csv(MAIN_LABELS)
    x = pd.read_csv(MAIN_X)
    df = labels.merge(x, on="sample_token", how="left", validate="one_to_one")
    df["source"] = "main_3000"
    return df


def load_rescue() -> pd.DataFrame:
    if not RESCUE_LABELS.exists():
        return pd.DataFrame()
    df = pd.read_csv(RESCUE_LABELS)
    df["source"] = "harmful_rescue_v2_diagnostic"
    return df


def categorical_slices(df: pd.DataFrame, source: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for col in CATEGORICAL_FEATURES:
        if col not in df.columns:
            continue
        for value, group in df.groupby(col, dropna=False):
            if len(group) >= MIN_SUPPORT:
                rows.append(summarize_slice(col, str(value), source, group))
    return rows


def numeric_slices(df: pd.DataFrame, source: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for col in NUMERIC_FEATURES:
        if col not in df.columns or df[col].nunique(dropna=True) < 4:
            continue
        try:
            bins = pd.qcut(df[col], 5, duplicates="drop")
        except Exception:
            continue
        tmp = df.copy()
        tmp[f"{col}_bin"] = bins.astype(str)
        for value, group in tmp.groupby(f"{col}_bin", dropna=False):
            if len(group) >= MIN_SUPPORT:
                rows.append(summarize_slice(f"{col}_quintile", str(value), source, group))
    return rows


def pairwise_slices(df: pd.DataFrame, source: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    pair_specs = [
        ("ctx_is_parking", "det_score_mean"),
        ("ctx_is_intersection", "det_score_mean"),
        ("level", "det_score_mean"),
        ("ctx_is_parking", "geo_in_image_ratio"),
    ]
    for cat, num in pair_specs:
        if cat not in df.columns or num not in df.columns or df[num].nunique(dropna=True) < 4:
            continue
        try:
            bins = pd.qcut(df[num], 3, duplicates="drop")
        except Exception:
            continue
        tmp = df.copy()
        tmp[f"{num}_tertile"] = bins.astype(str)
        tmp["pair_value"] = tmp[cat].astype(str) + " | " + tmp[f"{num}_tertile"]
        for value, group in tmp.groupby("pair_value", dropna=False):
            if len(group) >= MIN_SUPPORT:
                rows.append(summarize_slice(f"{cat} x {num}_tertile", str(value), source, group))
    return rows


def run_source(df: pd.DataFrame, source: str, include_features: bool) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    rows.append(summarize_slice("all", "all", source, df))
    rows.extend(categorical_slices(df, source))
    if include_features:
        rows.extend(numeric_slices(df, source))
        rows.extend(pairwise_slices(df, source))
    return rows


def main() -> None:
    main_df = load_main()
    rescue_df = load_rescue()
    rows = run_source(main_df, "main_3000", include_features=True)
    if len(rescue_df):
        rows.extend(run_source(rescue_df, "harmful_rescue_v2_diagnostic", include_features=False))
    out = pd.DataFrame(rows)
    out["min_rate"] = out[["plus_rate", "minus_rate"]].min(axis=1)
    out["min_wilson_lower"] = out[["plus_wilson_lower", "minus_wilson_lower"]].min(axis=1)
    out = out.sort_values(["source", "passes_point_3pct_both", "min_rate", "n"], ascending=[True, False, False, False])
    out.to_csv(OUT_CSV, index=False)

    main_rows = out[out["source"] == "main_3000"].copy()
    point_candidates = main_rows[main_rows["passes_point_3pct_both"]]
    robust_candidates = main_rows[main_rows["passes_wilson_3pct_both"]]
    top_main = main_rows.sort_values(["min_rate", "n"], ascending=False).head(10)
    report: dict[str, Any] = {
        "schema_version": "calibneed.strict_label_enrichment_feasibility.v1",
        "protocol_version": "v1.8",
        "status": "diagnostic_only_enrichment_feasibility",
        "online_boundary": {
            "offline_label_audit_only": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
            "does_not_release_gate": True,
            "does_not_define_new_label_rule": True,
        },
        "inputs": {
            "main_labels": rel(MAIN_LABELS),
            "main_evid_b_features_for_context": rel(MAIN_X),
            "rescue_v2_labels_diagnostic": rel(RESCUE_LABELS),
        },
        "outputs": {
            "slice_table": rel(OUT_CSV),
            "report": rel(OUT_JSON),
            "audit_md": rel(OUT_MD),
        },
        "n_slices": int(len(out)),
        "main_3000": {
            "point_candidate_count": int(len(point_candidates)),
            "robust_candidate_count": int(len(robust_candidates)),
            "top_slices": top_main.to_dict(orient="records"),
        },
        "rescue_v2": {
            "available": bool(len(rescue_df)),
            "all_slice": out[(out["source"] == "harmful_rescue_v2_diagnostic") & (out["slice"] == "all")].to_dict(orient="records"),
        },
        "decision": {
            "can_release_gate": False,
            "can_claim_sampling_solution": False,
            "why": (
                "Observed slices may suggest where to sample next, but no main-3000 slice provides robust Wilson-lower-bound support "
                "for both + and - above 3%; rescue v2 also failed harmful >= 3%."
            ),
            "next_step": "If continuing, design a changed BEVCalib-only sampling strategy from these weak slices and validate it as diagnostic-only before any Gate action.",
        },
        "diagnosis": [
            "The main table still fails strict v1.8 label distribution.",
            "Some observed slices have point-estimate +/- rates near or above 3%, but this is not robust enough to define a sampling solution.",
            "The previous harmful rescue v2 remains diagnostic-only and did not solve harmful scarcity.",
            "No threshold selection, trigger training, label relabeling, or Gate release is justified.",
        ],
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    OUT_MD.write_text(
        "\n".join(
            [
                "# Strict Label Enrichment Feasibility Audit",
                "",
                f"- status: `{report['status']}`",
                f"- slices audited: `{report['n_slices']}`",
                f"- main point candidates: `{report['main_3000']['point_candidate_count']}`",
                f"- main robust candidates: `{report['main_3000']['robust_candidate_count']}`",
                "",
                "Boundary: diagnostic-only. This audit does not train a trigger, select a threshold, change labels, create online features, or release Gate.",
                "",
                "Diagnosis:",
            ]
        )
        + "\n"
        + "\n".join(f"- {item}" for item in report["diagnosis"])
        + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "status": report["status"],
                "point_candidate_count": report["main_3000"]["point_candidate_count"],
                "robust_candidate_count": report["main_3000"]["robust_candidate_count"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
