#!/usr/bin/env python3
"""Audit strict per-box label distribution for CalibNeed v1.8."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "out" / "labelgen"
LABELS = OUT_DIR / "perbox_labels.csv"


def counts(series: pd.Series) -> dict[str, int]:
    return {str(k): int(v) for k, v in series.value_counts(dropna=False).to_dict().items()}


def nested_counts(df: pd.DataFrame, row_key: str, col_key: str) -> dict[str, dict[str, int]]:
    table = pd.crosstab(df[row_key], df[col_key])
    return {
        str(idx): {str(col): int(table.loc[idx, col]) for col in table.columns}
        for idx in table.index
    }


def main() -> None:
    df = pd.read_csv(LABELS)
    n = int(len(df))
    label_counts = counts(df["label"])
    label_rates = {k: (v / n if n else 0.0) for k, v in label_counts.items()}
    plus_rate = label_rates.get("+", 0.0)
    minus_rate = label_rates.get("-", 0.0)
    threshold = 0.03
    eps = 1e-12
    distribution_pass = plus_rate + eps >= threshold and minus_rate + eps >= threshold
    blockers = []
    if plus_rate + eps < threshold:
        blockers.append(f"beneficial rate {plus_rate:.2%} is below 3%")
    if minus_rate + eps < threshold:
        blockers.append(f"harmful rate {minus_rate:.2%} is below 3%")

    n_paired_summary: dict[str, Any] = {}
    if "n_paired" in df:
        n_paired_summary = {
            "mean": float(df["n_paired"].mean()),
            "median": float(df["n_paired"].median()),
            "lt_5": int((df["n_paired"] < 5).sum()),
            "lt_10": int((df["n_paired"] < 10).sum()),
            "by_label_mean": {
                str(k): float(v)
                for k, v in df.groupby("label")["n_paired"].mean().to_dict().items()
            },
        }

    report = {
        "schema_version": "calibneed.label_audit.v1",
        "protocol_version": "v1.8",
        "n": n,
        "label_counts": label_counts,
        "label_rates": label_rates,
        "distribution_pass": distribution_pass,
        "distribution_requirement": "beneficial and harmful labels each >= 3% before Obs/Gate",
        "blockers": blockers,
        "by_level": nested_counts(df, "level", "label") if {"level", "label"} <= set(df.columns) else {},
        "by_reason": nested_counts(df, "reason", "label") if {"reason", "label"} <= set(df.columns) else {},
        "n_paired": n_paired_summary,
        "low_information_summary": {
            "too_few_paired_gt": int((df.get("reason") == "too_few_paired_gt").sum()) if "reason" in df else 0,
            "mixed_or_weak_signal": int((df.get("reason") == "mixed_or_weak_signal").sum()) if "reason" in df else 0,
        },
    }

    (OUT_DIR / "label_audit.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    lines = [
        "# Label Audit",
        "",
        f"- n: {n}",
        f"- label counts: {label_counts}",
        f"- label rates: { {k: round(v, 4) for k, v in label_rates.items()} }",
        f"- distribution pass: {distribution_pass}",
        f"- blockers: {report['blockers']}",
        "",
        "## By Level",
        "",
    ]
    for level, row in report["by_level"].items():
        lines.append(f"- {level}: {row}")
    lines.extend(["", "## By Reason", ""])
    for reason, row in report["by_reason"].items():
        lines.append(f"- {reason}: {row}")
    lines.append("")
    (OUT_DIR / "label_audit.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Label distribution pass: {distribution_pass}; counts={label_counts}")


if __name__ == "__main__":
    main()
