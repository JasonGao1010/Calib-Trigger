#!/usr/bin/env python3
"""Summarize LabelGen rescue attempts and their effect on label distribution."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "labelgen"


def summarize(path: Path) -> dict[str, Any]:
    df = pd.read_csv(path)
    n = len(df)
    counts = {str(k): int(v) for k, v in df["label"].value_counts().to_dict().items()}
    rates = {k: v / n for k, v in counts.items()}
    return {
        "path": str(path.relative_to(ROOT)),
        "n": n,
        "counts": counts,
        "rates": rates,
        "distribution_pass": rates.get("+", 0.0) >= 0.03 and rates.get("-", 0.0) >= 0.03,
    }


def main() -> None:
    candidates = [
        OUT / "combined_3000_perbox_labels.csv",
        OUT / "targeted_harmful_perbox_labels.csv",
        OUT / "perbox_labels.csv",
    ]
    summaries = [summarize(p) for p in candidates if p.exists()]
    report = {
        "schema_version": "calibneed.label_rescue.v1",
        "protocol_version": "v1.8",
        "verdict": "rescue_attempt_did_not_pass_distribution_gate",
        "attempts": summaries,
        "interpretation": (
            "The targeted harmful expansion increased sample count and paired-GT quality, "
            "but harmful labels remain rare under the strict v1.8 per-box statistical rule."
        ),
        "next_options": [
            "Continue evidence expansion with a different sampling strategy or backend/detector.",
            "Run v1.8 Evid rescue diagnostics for backend instability and label noise.",
            "If harmful remains rare after rescue, treat risk head as rare-risk setting rather than starting Gate."
        ],
    }
    (OUT / "label_rescue_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    lines = [
        "# Label Rescue Report",
        "",
        f"- verdict: {report['verdict']}",
        "",
    ]
    for item in summaries:
        lines.append(f"- {item['path']}: n={item['n']}, counts={item['counts']}, rates={ {k: round(v, 4) for k, v in item['rates'].items()} }, pass={item['distribution_pass']}")
    lines.append("")
    lines.append(report["interpretation"])
    lines.append("")
    (OUT / "label_rescue_report.md").write_text("\n".join(lines), encoding="utf-8")
    print(report["verdict"])


if __name__ == "__main__":
    main()
