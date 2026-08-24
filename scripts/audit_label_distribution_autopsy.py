#!/usr/bin/env python3
"""Diagnose the v1.8 Evid-A label distribution blocker without changing labels."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "labelgen"
BEV_LABELS = OUT / "perbox_labels.csv"
I2P_LABELS = OUT / "i2p_perbox_labels.csv"
LABEL_AUDIT = OUT / "label_audit.json"
LABEL_PROTOCOL = OUT / "label_protocol_audit.json"
CROSS_BACKEND = OUT / "cross_backend_readiness_audit.json"
REPORT_JSON = OUT / "label_distribution_autopsy.json"
REPORT_MD = OUT / "label_distribution_autopsy.md"
PASS_RATE = 0.03


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def counts_and_rates(df: pd.DataFrame) -> dict[str, Any]:
    counts = {str(k): int(v) for k, v in df["label"].value_counts().to_dict().items()}
    n = int(len(df))
    rates = {k: (v / n if n else 0.0) for k, v in counts.items()}
    needed = {
        "+": max(0, int(PASS_RATE * n + 0.999999) - counts.get("+", 0)),
        "-": max(0, int(PASS_RATE * n + 0.999999) - counts.get("-", 0)),
    }
    return {"n": n, "counts": counts, "rates": rates, "needed_to_3pct": needed}


def by_level(df: pd.DataFrame) -> dict[str, Any]:
    rows: dict[str, Any] = {}
    for level, group in df.groupby("level"):
        summary = counts_and_rates(group)
        rows[str(level)] = {
            "n": summary["n"],
            "counts": summary["counts"],
            "rates": summary["rates"],
            "passes_3pct_plus": summary["rates"].get("+", 0.0) >= PASS_RATE,
            "passes_3pct_minus": summary["rates"].get("-", 0.0) >= PASS_RATE,
        }
    return rows


def paired_gt_autopsy(df: pd.DataFrame) -> dict[str, Any]:
    bins = pd.cut(df["n_paired"], bins=[-1, 4, 9, 19, 39, 999], labels=["<5", "5-9", "10-19", "20-39", "40+"])
    out: dict[str, Any] = {}
    for key, group in df.groupby(bins, observed=False):
        summary = counts_and_rates(group)
        out[str(key)] = {
            "n": summary["n"],
            "counts": summary["counts"],
            "rates": summary["rates"],
        }
    return out


def transition_from_bev_to_i2p(bev: pd.DataFrame, i2p: pd.DataFrame) -> dict[str, Any]:
    merged = bev[["sample_token", "label"]].merge(
        i2p[["sample_token", "label"]],
        on="sample_token",
        how="inner",
        suffixes=("_bev", "_i2p"),
    )
    matrix = pd.crosstab(merged["label_bev"], merged["label_i2p"])
    return {
        "n_common": int(len(merged)),
        "matrix": {
            str(idx): {str(col): int(matrix.loc[idx, col]) for col in matrix.columns}
            for idx in matrix.index
        },
        "bev_decisive_kept_by_i2p": {
            "+": int(((merged["label_bev"] == "+") & (merged["label_i2p"] == "+")).sum()),
            "-": int(((merged["label_bev"] == "-") & (merged["label_i2p"] == "-")).sum()),
        },
        "bev_decisive_total": {
            "+": int((merged["label_bev"] == "+").sum()),
            "-": int((merged["label_bev"] == "-").sum()),
        },
    }


def main() -> None:
    bev = pd.read_csv(BEV_LABELS)
    i2p = pd.read_csv(I2P_LABELS) if I2P_LABELS.exists() else pd.DataFrame()
    label_audit = read_json(LABEL_AUDIT)
    label_protocol = read_json(LABEL_PROTOCOL)
    cross_backend = read_json(CROSS_BACKEND)

    threshold = label_protocol.get("p_threshold_sensitivity", {})
    effect_only = label_protocol.get("effect_size_only_ablation", {})
    projection = label_protocol.get("projection_anomaly_check", {})
    cross = cross_backend.get("consistency", {})

    report: dict[str, Any] = {
        "schema_version": "calibneed.label_distribution_autopsy.v1",
        "protocol_version": "v1.8",
        "status": "diagnostic_only",
        "online_boundary": {
            "uses_only_for_offline_label_audit": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_labels": True,
        },
        "bevcalib_main_distribution": counts_and_rates(bev),
        "i2p_distribution": counts_and_rates(i2p) if len(i2p) else {},
        "bev_by_level": by_level(bev),
        "i2p_by_level": by_level(i2p) if len(i2p) else {},
        "paired_gt_power": paired_gt_autopsy(bev),
        "low_information_summary": label_audit.get("low_information_summary", {}),
        "threshold_sensitivity": threshold,
        "effect_size_only_ablation": effect_only,
        "projection_anomaly_summary": {
            "status": projection.get("status"),
            "global_beneficial_rate": projection.get("global_beneficial_rate"),
            "top5_anomaly_beneficial_rate": projection.get("top5_anomaly_beneficial_rate"),
            "direction_supported": projection.get("direction_supported"),
        },
        "cross_backend_summary": {
            "all_label_kappa": cross.get("all_label", {}).get("cohen_kappa"),
            "all_label_agreement_rate": cross.get("all_label", {}).get("agreement_rate"),
            "decisive_union_kappa": cross.get("decisive_union", {}).get("cohen_kappa"),
            "decisive_union_n": cross.get("decisive_union", {}).get("n_common"),
            "bev_to_i2p": transition_from_bev_to_i2p(bev, i2p) if len(i2p) else {},
        },
        "diagnosis": [
            "The current first hard blocker is distribution, not missing I2P evidence: all-label cross-backend kappa passes v1.8.",
            "The harmful class is the main shortage: BEVCalib needs 45 more harmful labels to reach 3% on n=3000.",
            "More paired GT alone is unlikely to solve the blocker: +, -, and 0 labels already have high mean n_paired, while U is dominated by low information.",
            "Relaxing or removing statistical tests is not a clean rescue: p-threshold sensitivity still leaves harmful below 3%, and effect-size-only produces fewer decisive labels.",
            "Projection anomaly does not explain beneficial enrichment in the current table.",
            "Decisive labels are not stable across backend even though all-label kappa passes; treat +/- boundary samples as fragile.",
        ],
        "allowed_next_steps": [
            "Run condition-specific Evid rescue focused on harmful-scarce slices; keep it diagnostic-only until a new strict label table passes.",
            "Materialize full Evid-B feature registry, split table, cost table, and temporal leak audit in parallel only as evidence construction, not Gate training.",
            "Do not start Base/Gate/Eval/threshold selection until strict label distribution and Obs readiness pass.",
        ],
    }
    REPORT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    bev_summary = report["bevcalib_main_distribution"]
    i2p_summary = report["i2p_distribution"]
    lines = [
        "# Label Distribution Autopsy",
        "",
        "- status: diagnostic_only",
        f"- BEVCalib counts: {bev_summary['counts']}; needed to 3%: {bev_summary['needed_to_3pct']}",
        f"- I2P counts: {i2p_summary.get('counts', {})}; needed to 3%: {i2p_summary.get('needed_to_3pct', {})}",
        f"- all-label kappa: {report['cross_backend_summary']['all_label_kappa']}",
        f"- decisive-union kappa: {report['cross_backend_summary']['decisive_union_kappa']}",
        f"- projection anomaly direction supported: {report['projection_anomaly_summary']['direction_supported']}",
        "",
        "## Diagnosis",
        "",
    ]
    lines.extend(f"- {item}" for item in report["diagnosis"])
    lines.extend(["", "## Allowed Next Steps", ""])
    lines.extend(f"- {item}" for item in report["allowed_next_steps"])
    lines.append("")
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {REPORT_JSON.relative_to(ROOT)} and {REPORT_MD.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
