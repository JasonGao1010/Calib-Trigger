#!/usr/bin/env python3
"""Review discordant decisive BEVCalib/I2P labels for instability type."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "labelgen"
INPUT = OUT / "backend_instability_discordant_review.csv"
OUT_JSON = OUT / "discordant_decisive_label_review.json"
OUT_MD = OUT / "discordant_decisive_label_review.md"
OUT_CSV = OUT / "discordant_decisive_label_review_classified.csv"
OUT_PACKET = OUT / "discordant_decisive_label_review_packet.csv"


def is_decisive(label: str) -> bool:
    return label in {"+", "-"}


def relevant_tests(row: pd.Series, backend: str, sign: str) -> int:
    if sign == "+":
        return int(row[f"{backend}_benefit_tests"])
    if sign == "-":
        return int(row[f"{backend}_harm_tests"])
    return 0


def max_abs_effect(row: pd.Series, backend: str) -> float:
    return max(
        abs(float(row[f"ate_effect_{backend}"])),
        abs(float(row[f"iou_effect_{backend}"])),
        abs(float(row[f"miss_delta_{backend}"])),
    )


def classify(row: pd.Series) -> tuple[str, str]:
    b = str(row["label_bev"])
    i = str(row["label_i2p"])
    if is_decisive(b) and is_decisive(i) and b != i:
        return "opposite_decisive_direction", "Both backends are decisive but disagree on sign."

    if is_decisive(b):
        decisive_backend, other_backend, sign = "bev", "i2p", b
        other_label = i
    elif is_decisive(i):
        decisive_backend, other_backend, sign = "i2p", "bev", i
        other_label = b
    else:
        return "non_decisive_pair", "Neither backend is decisive; this row should not be in decisive discordance."

    dec_tests = relevant_tests(row, decisive_backend, sign)
    other_tests = relevant_tests(row, other_backend, sign)
    n_dec = int(row[f"n_paired_{decisive_backend}"])
    n_other = int(row[f"n_paired_{other_backend}"])
    other_effect = max_abs_effect(row, other_backend)

    if other_label == "U" and min(n_dec, n_other) < 10:
        return "low_power_boundary", "The non-decisive backend is unknown with low paired-GT support."
    if other_label == "U":
        return "mixed_or_weak_boundary", "The non-decisive backend is unknown despite enough paired boxes."
    if other_label == "0" and other_tests >= 1:
        return "statistical_threshold_fragility", "The non-decisive backend has partial same-sign statistical support."
    if other_label == "0" and other_effect >= 0.08:
        return "effect_threshold_fragility", "The non-decisive backend is near the equivalence effect boundary."
    if other_label == "0" and dec_tests == 2:
        return "two_of_three_fragility", "The decisive backend barely passes the 2-of-3 rule while the other is equivalent."
    if other_label == "0":
        return "backend_effect_suppression", "The other backend is cleanly equivalent while one backend is decisive."
    return "other_backend_discordance", "Discordance pattern is uncommon."


def choose_review_packet(df: pd.DataFrame) -> pd.DataFrame:
    parts = []
    for category, group in df.groupby("instability_type"):
        x = group.copy()
        x["review_priority"] = (
            x[["confidence_bev", "confidence_i2p"]].max(axis=1)
            + x[["bev_max_abs_effect", "i2p_max_abs_effect"]].max(axis=1)
            + (x["label_bev"].isin(["+", "-"]).astype(int) + x["label_i2p"].isin(["+", "-"]).astype(int))
        )
        parts.append(x.sort_values("review_priority", ascending=False).head(8))
    if not parts:
        return pd.DataFrame()
    return pd.concat(parts, ignore_index=True)


def main() -> None:
    df = pd.read_csv(INPUT)
    labels = []
    notes = []
    for _, row in df.iterrows():
        label, note = classify(row)
        labels.append(label)
        notes.append(note)
    df["instability_type"] = labels
    df["instability_note"] = notes
    df["bev_max_abs_effect"] = df.apply(lambda row: max_abs_effect(row, "bev"), axis=1)
    df["i2p_max_abs_effect"] = df.apply(lambda row: max_abs_effect(row, "i2p"), axis=1)
    df.to_csv(OUT_CSV, index=False)

    packet = choose_review_packet(df)
    packet.to_csv(OUT_PACKET, index=False)

    type_counts = {str(k): int(v) for k, v in df["instability_type"].value_counts().to_dict().items()}
    type_rates = {k: v / len(df) for k, v in type_counts.items()}
    sign_matrix = pd.crosstab(df["label_bev"], df["label_i2p"])
    by_level = pd.crosstab(df["level_bev"], df["instability_type"])
    report: dict[str, Any] = {
        "schema_version": "calibneed.discordant_decisive_label_review.v1",
        "protocol_version": "v1.8",
        "status": "diagnostic_only",
        "online_boundary": {
            "offline_label_review_only": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
        },
        "n_rows": int(len(df)),
        "instability_type_counts": type_counts,
        "instability_type_rates": type_rates,
        "label_matrix_bev_rows_i2p_cols": {
            str(idx): {str(col): int(sign_matrix.loc[idx, col]) for col in sign_matrix.columns}
            for idx in sign_matrix.index
        },
        "by_level": {
            str(idx): {str(col): int(by_level.loc[idx, col]) for col in by_level.columns}
            for idx in by_level.index
        },
        "classified_output": str(OUT_CSV.relative_to(ROOT)),
        "review_packet": str(OUT_PACKET.relative_to(ROOT)),
        "diagnosis": [
            "Most decisive discordance is not direct opposite-sign conflict; it is one backend calling +/- while the other calls 0 or U.",
            "This points to backend-specific effect suppression and 2-of-3 statistical fragility around the strict label boundary.",
            "The right next step is manual/image-level review of representative discordant rows and alternate backend/detector diagnostics, not Gate training.",
        ],
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# Discordant Decisive Label Review",
        "",
        "- status: diagnostic_only",
        f"- rows: {len(df)}",
        f"- instability types: {type_counts}",
        f"- classified output: `{report['classified_output']}`",
        f"- review packet: `{report['review_packet']}`",
        "",
        "## Diagnosis",
        "",
    ]
    lines.extend(f"- {item}" for item in report["diagnosis"])
    lines.append("")
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"status": report["status"], "n_rows": len(df), "instability_type_counts": type_counts}, indent=2))


if __name__ == "__main__":
    main()
