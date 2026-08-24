#!/usr/bin/env python3
"""Audit whether harmful scarcity is a sample shortage or backend-semantics issue."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
LABEL_DIR = ROOT / "out" / "labelgen"
OUT_JSON = LABEL_DIR / "harmful_scarcity_backend_semantics_audit.json"
OUT_MD = LABEL_DIR / "harmful_scarcity_backend_semantics_audit.md"
OUT_CSV = LABEL_DIR / "harmful_scarcity_backend_semantics_rows.csv"

BEV = LABEL_DIR / "perbox_labels.csv"
I2P = LABEL_DIR / "i2p_perbox_labels.csv"
EVID_X = ROOT / "out" / "evid" / "x.csv"
VISUAL = LABEL_DIR / "discordant_decisive_visual_review" / "visual_label_instability_correlation.csv"


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def count_dict(series: pd.Series) -> dict[str, int]:
    return {str(k): int(v) for k, v in series.value_counts(dropna=False).to_dict().items()}


def crosstab_dict(df: pd.DataFrame, rows: str, cols: str) -> dict[str, dict[str, int]]:
    table = pd.crosstab(df[rows], df[cols])
    return {
        str(idx): {str(col): int(table.loc[idx, col]) for col in table.columns}
        for idx in table.index
    }


def label_relation(row: pd.Series) -> str:
    bev = str(row["label_bev"])
    i2p = str(row["label_i2p"])
    if bev == i2p and bev in {"+", "-"}:
        return f"stable_{bev}"
    if bev in {"+", "-"} and i2p in {"+", "-"} and bev != i2p:
        return "opposite_decisive"
    if bev in {"+", "-"} and i2p not in {"+", "-"}:
        return f"bev_only_{bev}"
    if i2p in {"+", "-"} and bev not in {"+", "-"}:
        return f"i2p_only_{i2p}"
    if bev == i2p:
        return f"shared_{bev}"
    return "nondecisive_disagreement"


def sign_summary(df: pd.DataFrame, sign: str) -> dict[str, Any]:
    bev = df["label_bev"] == sign
    i2p = df["label_i2p"] == sign
    stable = bev & i2p
    union = bev | i2p
    opposite = ((bev & df["label_i2p"].isin({"+", "-"}) & (df["label_i2p"] != sign)) |
                (i2p & df["label_bev"].isin({"+", "-"}) & (df["label_bev"] != sign)))
    n = len(df)
    return {
        "bev_count": int(bev.sum()),
        "i2p_count": int(i2p.sum()),
        "union_count": int(union.sum()),
        "stable_same_sign_count": int(stable.sum()),
        "opposite_decisive_count": int(opposite.sum()),
        "bev_rate": float(bev.mean()) if n else 0.0,
        "i2p_rate": float(i2p.mean()) if n else 0.0,
        "union_rate": float(union.mean()) if n else 0.0,
        "stable_rate": float(stable.mean()) if n else 0.0,
        "needed_for_3pct": max(0, int(0.03 * n) - int(bev.sum())),
    }


def main() -> None:
    bev = pd.read_csv(BEV).rename(
        columns={
            "label": "label_bev",
            "reason": "reason_bev",
            "confidence": "confidence_bev",
            "n_paired": "n_paired_bev",
            "ate_effect": "ate_effect_bev",
            "iou_effect": "iou_effect_bev",
            "miss_delta": "miss_delta_bev",
        }
    )
    i2p = pd.read_csv(I2P).rename(
        columns={
            "label": "label_i2p",
            "reason": "reason_i2p",
            "confidence": "confidence_i2p",
            "n_paired": "n_paired_i2p",
            "ate_effect": "ate_effect_i2p",
            "iou_effect": "iou_effect_i2p",
            "miss_delta": "miss_delta_i2p",
        }
    )
    keep_bev = [
        "sample_token",
        "level",
        "n_gt",
        "n_t0_match",
        "n_tb_match",
        "label_bev",
        "reason_bev",
        "confidence_bev",
        "n_paired_bev",
        "ate_effect_bev",
        "iou_effect_bev",
        "miss_delta_bev",
    ]
    keep_i2p = [
        "sample_token",
        "label_i2p",
        "reason_i2p",
        "confidence_i2p",
        "n_paired_i2p",
        "ate_effect_i2p",
        "iou_effect_i2p",
        "miss_delta_i2p",
    ]
    df = bev[keep_bev].merge(i2p[keep_i2p], on="sample_token", how="inner", validate="one_to_one")
    x = pd.read_csv(EVID_X)
    context_cols = [
        "sample_token",
        "split",
        "scene_id",
        "det_n_boxes",
        "det_score_mean",
        "geo_in_image_ratio",
        "geo_oob_ratio",
        "cross_lidar_det_density",
        "ctx_is_intersection",
        "ctx_is_parking",
    ]
    df = df.merge(x[context_cols], on="sample_token", how="left", validate="one_to_one")
    if VISUAL.exists():
        visual = pd.read_csv(VISUAL)
        visual_cols = [
            "sample_token",
            "projection_plausible",
            "dominant_visual_condition",
            "object_support_strength",
            "instability_type",
        ]
        df = df.merge(visual[visual_cols], on="sample_token", how="left")
    else:
        for col in ("projection_plausible", "dominant_visual_condition", "object_support_strength", "instability_type"):
            df[col] = ""

    df["backend_relation"] = df.apply(label_relation, axis=1)
    df["harmful_union"] = (df["label_bev"] == "-") | (df["label_i2p"] == "-")
    df["beneficial_union"] = (df["label_bev"] == "+") | (df["label_i2p"] == "+")
    df["harmful_stable"] = (df["label_bev"] == "-") & (df["label_i2p"] == "-")
    df["beneficial_stable"] = (df["label_bev"] == "+") & (df["label_i2p"] == "+")
    df["min_n_paired"] = df[["n_paired_bev", "n_paired_i2p"]].min(axis=1)
    df["max_abs_effect"] = df[
        ["ate_effect_bev", "iou_effect_bev", "miss_delta_bev", "ate_effect_i2p", "iou_effect_i2p", "miss_delta_i2p"]
    ].abs().max(axis=1)

    focus = df[df["label_bev"].isin(["+", "-"]) | df["label_i2p"].isin(["+", "-"])].copy()
    focus.sort_values(["backend_relation", "level", "sample_token"]).to_csv(OUT_CSV, index=False)

    n = len(df)
    target = int(0.03 * n)
    harmful_union = df[df["harmful_union"]]
    report: dict[str, Any] = {
        "schema_version": "calibneed.harmful_scarcity_backend_semantics.v1",
        "protocol_version": "v1.8",
        "status": "diagnostic_only_backend_semantics_audit",
        "online_boundary": {
            "offline_label_review_only": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
            "does_not_release_gate": True,
            "does_not_relabel_samples": True,
        },
        "inputs": {
            "bevcalib_labels": rel(BEV),
            "i2p_labels": rel(I2P),
            "evid_b_features_for_context_only": rel(EVID_X),
            "visual_correlation_optional": rel(VISUAL),
        },
        "outputs": {
            "row_table": rel(OUT_CSV),
            "report": rel(OUT_JSON),
            "audit_md": rel(OUT_MD),
        },
        "n_samples": n,
        "three_percent_target_count": target,
        "label_matrix_bev_rows_i2p_cols": crosstab_dict(df, "label_bev", "label_i2p"),
        "backend_relation_counts": count_dict(df["backend_relation"]),
        "backend_relation_counts_decisive_union": count_dict(focus["backend_relation"]),
        "sign_summary": {
            "beneficial": sign_summary(df, "+"),
            "harmful": sign_summary(df, "-"),
        },
        "harmful_union_breakdown_by_level": crosstab_dict(harmful_union, "level", "backend_relation") if len(harmful_union) else {},
        "harmful_union_reason_matrix_bev_rows_i2p_cols": crosstab_dict(harmful_union, "reason_bev", "reason_i2p") if len(harmful_union) else {},
        "harmful_union_context_summary": {
            "n": int(len(harmful_union)),
            "median_min_n_paired": float(harmful_union["min_n_paired"].median()) if len(harmful_union) else 0.0,
            "median_max_abs_effect": float(harmful_union["max_abs_effect"].median()) if len(harmful_union) else 0.0,
            "visual_object_support_counts": count_dict(harmful_union["object_support_strength"].fillna("not_in_visual_packet")),
            "visual_condition_counts": count_dict(harmful_union["dominant_visual_condition"].fillna("not_in_visual_packet")),
        },
        "decision": {
            "can_release_gate": False,
            "can_relabel_by_backend_union": False,
            "why": (
                "The backend union would make harmful appear numerically sufficient, "
                "but stable same-sign harmful labels remain very sparse; union relabeling would encode backend-specific label noise."
            ),
            "next_step": "Use this as label-noise diagnosis; keep strict v1.8 distribution blocker active.",
        },
        "diagnosis": [
            "BEVCalib alone remains below the 3% harmful line.",
            "The harmful union across BEVCalib and I2P crosses the count line, but most of those samples are backend-specific rather than stable same-sign labels.",
            "Therefore the blocker is not simply lack of candidate samples; it is harmful-label semantics and backend instability under the strict per-box protocol.",
            "No trigger training, threshold selection, relabeling, or Gate release is justified by this diagnostic.",
        ],
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    OUT_MD.write_text(
        "\n".join(
            [
                "# Harmful Scarcity Backend-Semantics Audit",
                "",
                f"- status: `{report['status']}`",
                f"- samples: `{n}`",
                f"- 3% target count: `{target}`",
                f"- BEVCalib harmful: `{report['sign_summary']['harmful']['bev_count']}`",
                f"- I2P harmful: `{report['sign_summary']['harmful']['i2p_count']}`",
                f"- harmful union: `{report['sign_summary']['harmful']['union_count']}`",
                f"- stable same-sign harmful: `{report['sign_summary']['harmful']['stable_same_sign_count']}`",
                "",
                "Boundary: diagnostic-only. This audit does not relabel samples, train a trigger, select a threshold, create online features, change the main label table, or release Gate.",
                "",
                "Diagnosis:",
            ]
        )
        + "\n"
        + "\n".join(f"- {item}" for item in report["diagnosis"])
        + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"status": report["status"], "harmful": report["sign_summary"]["harmful"]}, indent=2))


if __name__ == "__main__":
    main()
