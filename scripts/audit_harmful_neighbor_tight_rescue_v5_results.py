#!/usr/bin/env python3
"""Audit harmful-neighbor tight rescue v5 after diagnostic execution."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LABEL_DIR = ROOT / "out" / "labelgen"
DET_DIR = ROOT / "out" / "det"

MAIN_LABELS = LABEL_DIR / "perbox_labels.csv"
V2_LABELS = LABEL_DIR / "harmful_rescue_v2_perbox_labels.csv"
V3_LABELS = LABEL_DIR / "strict_enrichment_rescue_v3_perbox_labels.csv"
V4_LABELS = LABEL_DIR / "harmful_specific_rescue_v4_perbox_labels.csv"
V5_CANDIDATES = LABEL_DIR / "harmful_neighbor_tight_rescue_candidates_v5.csv"
V5_CANDIDATE_REPORT = LABEL_DIR / "harmful_neighbor_tight_rescue_candidates_v5_report.json"
V5_INFO_AUDIT = DET_DIR / "harmful_neighbor_tight_rescue_v5_T0_forbidden_key_audit.json"
V5_DET = DET_DIR / "harmful_neighbor_tight_rescue_v5_pred.parquet"
V5_DET_REPORT = DET_DIR / "harmful_neighbor_tight_rescue_v5_manifest.json"
V5_LABELGEN = LABEL_DIR / "harmful_neighbor_tight_rescue_v5_calib_results.jsonl"
V5_LABELGEN_REPORT = LABEL_DIR / "harmful_neighbor_tight_rescue_v5_full_report.json"
V5_LABELS = LABEL_DIR / "harmful_neighbor_tight_rescue_v5_perbox_labels.csv"
V5_PERBOX_REPORT = LABEL_DIR / "harmful_neighbor_tight_rescue_v5_perbox_report.json"

OUT_JSON = LABEL_DIR / "harmful_neighbor_tight_rescue_v5_result_audit.json"
OUT_MD = LABEL_DIR / "harmful_neighbor_tight_rescue_v5_result_audit.md"


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def distribution(df: pd.DataFrame) -> dict[str, Any]:
    counts = {str(k): int(v) for k, v in df["label"].value_counts().to_dict().items()}
    n = len(df)
    rates = {k: (v / n if n else 0.0) for k, v in counts.items()}
    return {
        "n": int(n),
        "counts": counts,
        "rates": rates,
        "beneficial_pass_3pct": rates.get("+", 0.0) >= 0.03,
        "harmful_pass_3pct": rates.get("-", 0.0) >= 0.03,
    }


def group_summary(df: pd.DataFrame, col: str) -> list[dict[str, Any]]:
    out = []
    for value, group in df.groupby(col, dropna=False):
        out.append({"group": str(value), **distribution(group)})
    return sorted(out, key=lambda row: (-row["rates"].get("-", 0.0), -row["rates"].get("+", 0.0), row["group"]))


def main() -> None:
    candidates = pd.read_csv(V5_CANDIDATES)
    labels = pd.read_csv(V5_LABELS)
    pred = pd.read_parquet(V5_DET)
    main_labels = pd.read_csv(MAIN_LABELS)
    v2 = pd.read_csv(V2_LABELS)
    v3 = pd.read_csv(V3_LABELS)
    v4 = pd.read_csv(V4_LABELS)

    candidate_report = read_json(V5_CANDIDATE_REPORT)
    info_audit = read_json(V5_INFO_AUDIT)
    det_report = read_json(V5_DET_REPORT)
    labelgen_report = read_json(V5_LABELGEN_REPORT)
    perbox_report = read_json(V5_PERBOX_REPORT)
    labelgen_lines = sum(1 for _ in V5_LABELGEN.open(encoding="utf-8")) if V5_LABELGEN.exists() else 0

    candidate_tokens = set(candidates["token"].astype(str))
    pred_tokens = set(pred["sample_token"].astype(str))
    label_tokens = set(labels["sample_token"].astype(str))
    prior_tokens = (
        set(main_labels["sample_token"].astype(str))
        | set(v2["sample_token"].astype(str))
        | set(v3["sample_token"].astype(str))
        | set(v4["sample_token"].astype(str))
    )
    candidate_label = candidates.merge(
        labels,
        left_on="token",
        right_on="sample_token",
        how="inner",
        validate="one_to_one",
        suffixes=("_candidate", "_label"),
    )
    all_diagnostic = pd.concat(
        [
            main_labels.assign(source="main_3000"),
            v2.assign(source="rescue_v2"),
            v3.assign(source="strict_enrichment_v3"),
            v4.assign(source="harmful_specific_v4"),
            labels.assign(source="harmful_neighbor_tight_v5"),
        ],
        ignore_index=True,
    )

    complete = (
        len(candidates) == 79
        and len(pred) == 79
        and len(labels) == 79
        and det_report.get("n_samples") == 79
        and labelgen_report.get("n_samples") == 79
        and perbox_report.get("n") == 79
        and labelgen_lines == 79
        and not (candidate_tokens - pred_tokens)
        and not (pred_tokens - candidate_tokens)
        and not (candidate_tokens - label_tokens)
        and not (label_tokens - candidate_tokens)
        and not (candidate_tokens & prior_tokens)
    )
    protocol_pass = bool(
        complete
        and info_audit.get("forbidden_key_pass") is True
        and det_report.get("current_t0") is True
        and det_report.get("gtfree") is True
        and labelgen_report.get("v1_8_compliant") is True
        and perbox_report.get("v1_8_compliant") is True
    )

    v5_dist = distribution(labels)
    status = "tight_harmful_neighbor_exhausted_not_reproduced" if protocol_pass and not v5_dist["harmful_pass_3pct"] else "diagnostic_failed_or_incomplete"
    arm_summary = group_summary(candidate_label, "rescue_arm")
    report = {
        "schema_version": "calibneed.harmful_neighbor_tight_rescue_v5_result_audit.v1",
        "status": status,
        "protocol_pass": protocol_pass,
        "boundary": {
            "diagnostic_only": True,
            "candidate_pool_exhausted": bool(candidate_report.get("online_boundary", {}).get("candidate_pool_exhausted")),
            "does_not_change_main_label_table": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_release_gate": True,
            "offline_labels_for_audit_only": True,
        },
        "integrity": {
            "candidate_rows": int(len(candidates)),
            "det_rows": int(len(pred)),
            "labelgen_lines": int(labelgen_lines),
            "perbox_rows": int(len(labels)),
            "candidate_pred_missing": int(len(candidate_tokens - pred_tokens)),
            "candidate_pred_extra": int(len(pred_tokens - candidate_tokens)),
            "candidate_label_missing": int(len(candidate_tokens - label_tokens)),
            "candidate_label_extra": int(len(label_tokens - candidate_tokens)),
            "overlap_with_prior_labeled": int(len(candidate_tokens & prior_tokens)),
            "duplicate_candidate_tokens": int(candidates["token"].duplicated().sum()),
            "duplicate_label_tokens": int(labels["sample_token"].duplicated().sum()),
            "t0_cache_forbidden_key_pass": bool(info_audit.get("forbidden_key_pass")),
            "t0_cache_residual_forbidden_keys": info_audit.get("residual_forbidden_keys", []),
            "det_current_t0": bool(det_report.get("current_t0")),
            "det_gtfree": bool(det_report.get("gtfree")),
            "labelgen_v1_8_compliant": bool(labelgen_report.get("v1_8_compliant")),
            "perbox_v1_8_compliant": bool(perbox_report.get("v1_8_compliant")),
        },
        "candidate_design": {
            "n_candidates": candidate_report.get("n_candidates"),
            "target_n": candidate_report.get("target_n"),
            "arm_counts": candidate_report.get("arm_counts", {}),
            "quota_shortfall": candidate_report.get("quota_shortfall", {}),
            "anchor_metadata": candidate_report.get("anchor_metadata", {}),
        },
        "v5_distribution": v5_dist,
        "all_rescue_diagnostic_merge": {
            **distribution(all_diagnostic),
            "valid_gate_release": False,
            "why": "This aggregate mixes diagnostic rescue batches and does not modify the main table; harmful remains below 3%.",
        },
        "arm_summary": arm_summary,
        "decision": {
            "can_claim_v4_local_signal_reproduced": bool(protocol_pass and v5_dist["harmful_pass_3pct"]),
            "can_release_gate": False,
            "can_claim_sampling_success": False,
            "next_blocker": "Tight any-harmful-neighbor pool is nearly exhausted and does not reproduce v4's local 3% harmful signal.",
        },
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# Harmful-neighbor tight rescue v5 result audit",
        "",
        f"- status: {status}",
        f"- protocol pass: {protocol_pass}",
        f"- v5 labels: {v5_dist['counts']}",
        f"- v5 rates: +={v5_dist['rates'].get('+', 0.0):.2%}, -={v5_dist['rates'].get('-', 0.0):.2%}",
        f"- candidate rows: {candidate_report.get('n_candidates')} / target {candidate_report.get('target_n')}",
        f"- best arm by harmful rate: {arm_summary[0] if arm_summary else {}}",
        "",
        "Boundary: diagnostic-only. The tight harmful-neighbor pool is exhausted and does not reproduce v4's local harmful enrichment.",
    ]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {OUT_JSON.relative_to(ROOT)}")
    print(f"Wrote {OUT_MD.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
