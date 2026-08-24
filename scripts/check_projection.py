#!/usr/bin/env python3
"""Check how offline labels vary with GT-free current-extrinsic projection quality."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FEATURES = ROOT / "out" / "evidence" / "features.csv"
LABELS = ROOT / "out" / "labels" / "labels.csv"
OUT = ROOT / "out" / "labels"


def main() -> None:
    features = pd.read_csv(
        FEATURES,
        usecols=["sample_token", "geo_front_ratio", "geo_in_image_ratio", "geo_oob_ratio"],
    )
    labels = pd.read_csv(LABELS, usecols=["sample_token", "label"])
    frame = features.merge(labels, on="sample_token", how="inner", validate="one_to_one")
    if frame.empty:
        raise ValueError("projection features and labels have no overlapping samples")

    # Each term is observable before calibration; no reference extrinsic is used.
    frame["projection_anomaly"] = (
        (1.0 - frame["geo_in_image_ratio"])
        + frame["geo_oob_ratio"]
        + (1.0 - frame["geo_front_ratio"])
    ) / 3.0
    threshold = float(frame["projection_anomaly"].quantile(0.95))
    tail = frame[frame["projection_anomaly"] >= threshold]

    def rates(data: pd.DataFrame) -> dict[str, float]:
        counts = data["label"].value_counts()
        return {str(label): float(count / len(data)) for label, count in counts.items()}

    report = {
        "schema_version": "calibneed.projection_check.v1",
        "status": "diagnostic_only",
        "n_samples": int(len(frame)),
        "tail_quantile": 0.95,
        "tail_threshold": threshold,
        "n_tail": int(len(tail)),
        "all_label_rates": rates(frame),
        "tail_label_rates": rates(tail),
        "uses_reference_extrinsic": False,
        "uses_perturbation_truth": False,
        "claim_boundary": "Association check only; it does not identify calibration error or causality.",
    }
    frame[["sample_token", "projection_anomaly"]].to_csv(OUT / "projection_scores.csv", index=False)
    (OUT / "projection.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "n_samples": report["n_samples"]}, indent=2))


if __name__ == "__main__":
    main()
