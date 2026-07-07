#!/usr/bin/env python3
"""Audit backend-specific label instability and strict-label noise risks."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "labelgen"
BEV = OUT / "perbox_labels.csv"
I2P = OUT / "i2p_perbox_labels.csv"
OUT_JSON = OUT / "backend_instability_label_noise_audit.json"
OUT_MD = OUT / "backend_instability_label_noise_audit.md"
OUT_REVIEW = OUT / "backend_instability_discordant_review.csv"


def counts(series: pd.Series) -> dict[str, int]:
    return {str(k): int(v) for k, v in series.value_counts(dropna=False).to_dict().items()}


def rates(count_map: dict[str, int], n: int) -> dict[str, float]:
    return {k: (v / n if n else 0.0) for k, v in count_map.items()}


def signal_tests(row: pd.Series, suffix: str) -> dict[str, Any]:
    ate_effect = float(row[f"ate_effect_{suffix}"])
    iou_effect = float(row[f"iou_effect_{suffix}"])
    miss_delta = float(row[f"miss_delta_{suffix}"])
    tests = {
        "ate_better": float(row[f"ate_better_p_{suffix}"]) < 0.05 and ate_effect > 0,
        "iou_better": float(row[f"iou_better_p_{suffix}"]) < 0.05 and iou_effect > 0,
        "miss_better": float(row[f"mcnemar_exact_p_{suffix}"]) < 0.05 and miss_delta < 0,
        "ate_worse": float(row[f"ate_worse_p_{suffix}"]) < 0.05 and ate_effect < 0,
        "iou_worse": float(row[f"iou_worse_p_{suffix}"]) < 0.05 and iou_effect < 0,
        "miss_worse": float(row[f"mcnemar_exact_p_{suffix}"]) < 0.05 and miss_delta > 0,
    }
    return {
        "benefit_tests": int(tests["ate_better"]) + int(tests["iou_better"]) + int(tests["miss_better"]),
        "harm_tests": int(tests["ate_worse"]) + int(tests["iou_worse"]) + int(tests["miss_worse"]),
        "max_abs_effect": max(abs(ate_effect), abs(iou_effect), abs(miss_delta)),
    }


def corr_pair(df: pd.DataFrame, key: str) -> dict[str, float | None]:
    a = df[f"{key}_bev"].to_numpy(dtype=float)
    b = df[f"{key}_i2p"].to_numpy(dtype=float)
    valid = np.isfinite(a) & np.isfinite(b)
    a = a[valid]
    b = b[valid]
    if len(a) < 2 or np.std(a) == 0 or np.std(b) == 0:
        return {"pearson": None, "sign_agreement": None}
    pearson = float(np.corrcoef(a, b)[0, 1])
    if not np.isfinite(pearson):
        pearson = None
    return {
        "pearson": pearson,
        "sign_agreement": float(np.mean(np.sign(a) == np.sign(b))),
    }


def main() -> None:
    bev = pd.read_csv(BEV)
    i2p = pd.read_csv(I2P)
    merged = bev.merge(i2p, on="sample_token", how="inner", suffixes=("_bev", "_i2p"))
    n = int(len(merged))
    merged["both_same"] = merged["label_bev"] == merged["label_i2p"]
    merged["decisive_union"] = merged["label_bev"].isin(["+", "-"]) | merged["label_i2p"].isin(["+", "-"])
    merged["stable_decisive"] = (
        merged["label_bev"].isin(["+", "-"])
        & (merged["label_bev"] == merged["label_i2p"])
    )
    merged["opposite_decisive"] = (
        ((merged["label_bev"] == "+") & (merged["label_i2p"] == "-"))
        | ((merged["label_bev"] == "-") & (merged["label_i2p"] == "+"))
    )
    merged["bev_decisive_i2p_not"] = merged["label_bev"].isin(["+", "-"]) & ~merged["label_i2p"].isin(["+", "-"])
    merged["i2p_decisive_bev_not"] = merged["label_i2p"].isin(["+", "-"]) & ~merged["label_bev"].isin(["+", "-"])

    signal_rows = []
    for row in merged.itertuples(index=False):
        series = pd.Series(row._asdict())
        b = signal_tests(series, "bev")
        i = signal_tests(series, "i2p")
        signal_rows.append(
            {
                "sample_token": series["sample_token"],
                "bev_benefit_tests": b["benefit_tests"],
                "bev_harm_tests": b["harm_tests"],
                "i2p_benefit_tests": i["benefit_tests"],
                "i2p_harm_tests": i["harm_tests"],
                "bev_max_abs_effect": b["max_abs_effect"],
                "i2p_max_abs_effect": i["max_abs_effect"],
            }
        )
    signal_df = pd.DataFrame(signal_rows)
    merged = merged.merge(signal_df, on="sample_token", how="left")

    matrix = pd.crosstab(merged["label_bev"], merged["label_i2p"])
    decisive = merged[merged["decisive_union"]].copy()
    stable = merged[merged["stable_decisive"]].copy()
    discordant = decisive[~decisive["stable_decisive"]].copy()

    review_cols = [
        "sample_token",
        "level_bev",
        "label_bev",
        "label_i2p",
        "reason_bev",
        "reason_i2p",
        "confidence_bev",
        "confidence_i2p",
        "n_paired_bev",
        "n_paired_i2p",
        "ate_effect_bev",
        "ate_effect_i2p",
        "iou_effect_bev",
        "iou_effect_i2p",
        "miss_delta_bev",
        "miss_delta_i2p",
        "bev_benefit_tests",
        "bev_harm_tests",
        "i2p_benefit_tests",
        "i2p_harm_tests",
    ]
    discordant[review_cols].to_csv(OUT_REVIEW, index=False)

    bev_decisive_n = int(merged["label_bev"].isin(["+", "-"]).sum())
    i2p_decisive_n = int(merged["label_i2p"].isin(["+", "-"]).sum())
    stable_counts = counts(stable["label_bev"]) if len(stable) else {}
    report: dict[str, Any] = {
        "schema_version": "calibneed.backend_instability_label_noise.v1",
        "protocol_version": "v1.8",
        "status": "diagnostic_only",
        "online_boundary": {
            "offline_label_audit_only": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
        },
        "n_common": n,
        "label_matrix_bev_rows_i2p_cols": {
            str(idx): {str(col): int(matrix.loc[idx, col]) for col in matrix.columns}
            for idx in matrix.index
        },
        "agreement": {
            "all_label_rate": float(merged["both_same"].mean()),
            "decisive_union_n": int(len(decisive)),
            "decisive_union_agreement_rate": float(decisive["stable_decisive"].mean()) if len(decisive) else 0.0,
            "opposite_decisive_n": int(merged["opposite_decisive"].sum()),
        },
        "decisive_retention": {
            "bev_decisive_n": bev_decisive_n,
            "i2p_decisive_n": i2p_decisive_n,
            "stable_decisive_n": int(len(stable)),
            "stable_decisive_counts": stable_counts,
            "bev_decisive_retained_by_i2p_rate": int(len(stable)) / bev_decisive_n if bev_decisive_n else 0.0,
            "i2p_decisive_retained_by_bev_rate": int(len(stable)) / i2p_decisive_n if i2p_decisive_n else 0.0,
            "bev_decisive_i2p_not_n": int(merged["bev_decisive_i2p_not"].sum()),
            "i2p_decisive_bev_not_n": int(merged["i2p_decisive_bev_not"].sum()),
        },
        "effect_consistency": {
            key: corr_pair(merged, key)
            for key in ["ate_effect", "iou_effect", "miss_delta"]
        },
        "reason_matrix": {
            "bev_reason_counts": counts(merged["reason_bev"]),
            "i2p_reason_counts": counts(merged["reason_i2p"]),
            "discordant_reason_pairs_top20": {
                f"{a} -> {b}": int(v)
                for (a, b), v in discordant.groupby(["reason_bev", "reason_i2p"]).size().sort_values(ascending=False).head(20).to_dict().items()
            },
        },
        "review_packet": str(OUT_REVIEW.relative_to(ROOT)),
        "diagnosis": [
            "All-label backend agreement is dominated by the large 0/U mass, so kappa passing does not mean +/- labels are stable.",
            "Only a small minority of backend-decisive samples stay decisive with the same sign across BEVCalib and I2P.",
            "The main blocker is label semantics/backend instability around boundary samples, not missing cross-backend artifacts.",
            "A single backend-agnostic Gate would be premature; next work should be backend-specific diagnostics, label-noise review, or alternate detector/backend evidence.",
        ],
        "allowed_next_steps": [
            "Manually review discordant decisive samples and separate backend instability from statistical-test fragility.",
            "Run backend-specific Obs diagnostics without training Gate or selecting thresholds.",
            "Test an alternate detector/backend only as diagnostic evidence until strict distribution and observability pass.",
        ],
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# Backend Instability and Label Noise Audit",
        "",
        "- status: diagnostic_only",
        f"- common samples: {n}",
        f"- all-label agreement: {report['agreement']['all_label_rate']:.4f}",
        f"- decisive union: {report['agreement']['decisive_union_n']}",
        f"- decisive agreement rate: {report['agreement']['decisive_union_agreement_rate']:.4f}",
        f"- stable decisive counts: {stable_counts}",
        f"- opposite decisive count: {report['agreement']['opposite_decisive_n']}",
        f"- review packet: `{report['review_packet']}`",
        "",
        "## Diagnosis",
        "",
    ]
    lines.extend(f"- {item}" for item in report["diagnosis"])
    lines.extend(["", "## Allowed Next Steps", ""])
    lines.extend(f"- {item}" for item in report["allowed_next_steps"])
    lines.append("")
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"status": report["status"], "stable_decisive": report["decisive_retention"], "review_packet": report["review_packet"]}, indent=2))


if __name__ == "__main__":
    main()
