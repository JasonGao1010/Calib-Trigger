#!/usr/bin/env python3
"""Measure agreement between labels produced by two calibration backends."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "labels"
PRIMARY = OUT / "labels.csv"
SECONDARY = OUT / "i2p.csv"
LABEL_ORDER = ["+", "-", "0", "U"]


def kappa(first: pd.Series, second: pd.Series) -> dict[str, object]:
    matrix = pd.crosstab(
        pd.Categorical(first, categories=LABEL_ORDER),
        pd.Categorical(second, categories=LABEL_ORDER),
        dropna=False,
    )
    count = int(matrix.to_numpy().sum())
    if count == 0:
        raise ValueError("the two backends have no common labeled samples")
    observed = float(matrix.to_numpy().trace() / count)
    expected = float(((matrix.sum(axis=1) / count) * (matrix.sum(axis=0) / count)).sum())
    score = (observed - expected) / (1.0 - expected) if expected < 1.0 else 0.0
    return {
        "n_common": count,
        "agreement_rate": observed,
        "expected_agreement": expected,
        "cohen_kappa": score,
        "confusion_matrix": {
            row: {column: int(matrix.loc[row, column]) for column in LABEL_ORDER}
            for row in LABEL_ORDER
        },
    }


def main() -> None:
    first = pd.read_csv(PRIMARY, usecols=["sample_token", "label"])
    second = pd.read_csv(SECONDARY, usecols=["sample_token", "label"])
    merged = first.merge(second, on="sample_token", suffixes=("_primary", "_secondary"), validate="one_to_one")
    all_labels = kappa(merged["label_primary"], merged["label_secondary"])
    decisive = merged[
        merged["label_primary"].isin(["+", "-"])
        | merged["label_secondary"].isin(["+", "-"])
    ]
    decisive_result = (
        kappa(decisive["label_primary"], decisive["label_secondary"])
        if len(decisive)
        else None
    )
    report = {
        "schema_version": "calibneed.backend_agreement.v1",
        "status": "diagnostic_only",
        "all_labels": all_labels,
        "decisive_union": decisive_result,
        "claim_boundary": "Agreement is a reliability diagnostic and cannot merge or replace backend-specific labels.",
    }
    (OUT / "agreement.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "n_common": all_labels["n_common"]}, indent=2))


if __name__ == "__main__":
    main()
