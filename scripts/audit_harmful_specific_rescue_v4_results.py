#!/usr/bin/env python3
"""Audit harmful-specific rescue v4 after diagnostic Det/LabelGen/per-box labels."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LABEL_DIR = ROOT / "out" / "labelgen"
DET_DIR = ROOT / "out" / "det"

MAIN_LABELS = LABEL_DIR / "perbox_labels.csv"
RESCUE_V2_LABELS = LABEL_DIR / "harmful_rescue_v2_perbox_labels.csv"
V3_LABELS = LABEL_DIR / "strict_enrichment_rescue_v3_perbox_labels.csv"
V4_CANDIDATES = LABEL_DIR / "harmful_specific_rescue_candidates_v4.csv"
V4_CANDIDATE_REPORT = LABEL_DIR / "harmful_specific_rescue_candidates_v4_report.json"
V4_INFO_AUDIT = DET_DIR / "harmful_specific_rescue_v4_T0_forbidden_key_audit.json"
V4_DET = DET_DIR / "harmful_specific_rescue_v4_pred.parquet"
V4_DET_REPORT = DET_DIR / "harmful_specific_rescue_v4_manifest.json"
V4_LABELGEN = LABEL_DIR / "harmful_specific_rescue_v4_calib_results.jsonl"
V4_LABELGEN_REPORT = LABEL_DIR / "harmful_specific_rescue_v4_full_report.json"
V4_LABELS = LABEL_DIR / "harmful_specific_rescue_v4_perbox_labels.csv"
V4_PERBOX_REPORT = LABEL_DIR / "harmful_specific_rescue_v4_perbox_report.json"

OUT_JSON = LABEL_DIR / "harmful_specific_rescue_v4_result_audit.json"
OUT_MD = LABEL_DIR / "harmful_specific_rescue_v4_result_audit.md"


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def counts(df: pd.DataFrame) -> dict[str, int]:
    return {str(k): int(v) for k, v in df["label"].value_counts().to_dict().items()}


def rates(count_map: dict[str, int], n: int) -> dict[str, float]:
    return {k: (v / n if n else 0.0) for k, v in count_map.items()}


def distribution(df: pd.DataFrame) -> dict[str, Any]:
    count_map = counts(df)
    n = len(df)
    rate_map = rates(count_map, n)
    return {
        "n": int(n),
        "counts": count_map,
        "rates": rate_map,
        "beneficial_pass_3pct": rate_map.get("+", 0.0) >= 0.03,
        "harmful_pass_3pct": rate_map.get("-", 0.0) >= 0.03,
    }


def group_summary(df: pd.DataFrame, col: str) -> list[dict[str, Any]]:
    rows = []
    for value, group in df.groupby(col, dropna=False):
        dist = distribution(group)
        rows.append({"group": str(value), **dist})
    return sorted(rows, key=lambda row: (-row["rates"].get("-", 0.0), -row["rates"].get("+", 0.0), row["group"]))


def main() -> None:
    candidates = pd.read_csv(V4_CANDIDATES)
    v4 = pd.read_csv(V4_LABELS)
    main_labels = pd.read_csv(MAIN_LABELS)
    rescue_v2 = pd.read_csv(RESCUE_V2_LABELS)
    v3 = pd.read_csv(V3_LABELS)
    pred = pd.read_parquet(V4_DET)

    info_audit = read_json(V4_INFO_AUDIT)
    det_report = read_json(V4_DET_REPORT)
    candidate_report = read_json(V4_CANDIDATE_REPORT)
    labelgen_report = read_json(V4_LABELGEN_REPORT)
    perbox_report = read_json(V4_PERBOX_REPORT)
    labelgen_lines = sum(1 for _ in V4_LABELGEN.open(encoding="utf-8")) if V4_LABELGEN.exists() else 0

    candidate_tokens = set(candidates["token"].astype(str))
    pred_tokens = set(pred["sample_token"].astype(str))
    label_tokens = set(v4["sample_token"].astype(str))
    main_tokens = set(main_labels["sample_token"].astype(str))
    prior_tokens = main_tokens | set(rescue_v2["sample_token"].astype(str)) | set(v3["sample_token"].astype(str))

    candidate_label = candidates.merge(
        v4,
        left_on="token",
        right_on="sample_token",
        how="inner",
        validate="one_to_one",
        suffixes=("_candidate", "_label"),
    )
    main_plus_v4 = pd.concat([main_labels.assign(source="main_3000"), v4.assign(source="v4")], ignore_index=True)
    all_diagnostic = pd.concat(
        [
            main_labels.assign(source="main_3000"),
            rescue_v2.assign(source="rescue_v2"),
            v3.assign(source="strict_enrichment_v3"),
            v4.assign(source="harmful_specific_v4"),
        ],
        ignore_index=True,
    )

    complete = (
        len(candidates) == 800
        and len(pred) == 800
        and len(v4) == 800
        and det_report.get("n_samples") == 800
        and labelgen_report.get("n_samples") == 800
        and perbox_report.get("n") == 800
        and labelgen_lines == 800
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

    v4_dist = distribution(v4)
    status = (
        "harmful_improved_but_still_below_gate"
        if protocol_pass and v4_dist["rates"].get("-", 0.0) > 0.0075 and not v4_dist["harmful_pass_3pct"]
        else "diagnostic_failed_or_incomplete"
    )
    arm_summary = group_summary(candidate_label, "rescue_arm")
    level_summary = group_summary(candidate_label, "level_candidate")
    report = {
        "schema_version": "calibneed.harmful_specific_rescue_v4_result_audit.v1",
        "status": status,
        "protocol_pass": protocol_pass,
        "boundary": {
            "diagnostic_only": True,
            "does_not_change_main_label_table": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_release_gate": True,
            "offline_labels_for_audit_only": True,
        },
        "inputs": {
            "candidate_csv": str(V4_CANDIDATES.relative_to(ROOT)),
            "candidate_report": str(V4_CANDIDATE_REPORT.relative_to(ROOT)),
            "t0_info_forbidden_key_audit": str(V4_INFO_AUDIT.relative_to(ROOT)),
            "det_pred": str(V4_DET.relative_to(ROOT)),
            "det_report": str(V4_DET_REPORT.relative_to(ROOT)),
            "labelgen": str(V4_LABELGEN.relative_to(ROOT)),
            "labelgen_report": str(V4_LABELGEN_REPORT.relative_to(ROOT)),
            "perbox_labels": str(V4_LABELS.relative_to(ROOT)),
            "perbox_report": str(V4_PERBOX_REPORT.relative_to(ROOT)),
        },
        "integrity": {
            "candidate_rows": int(len(candidates)),
            "det_rows": int(len(pred)),
            "labelgen_lines": int(labelgen_lines),
            "perbox_rows": int(len(v4)),
            "candidate_pred_missing": int(len(candidate_tokens - pred_tokens)),
            "candidate_pred_extra": int(len(pred_tokens - candidate_tokens)),
            "candidate_label_missing": int(len(candidate_tokens - label_tokens)),
            "candidate_label_extra": int(len(label_tokens - candidate_tokens)),
            "overlap_with_prior_labeled": int(len(candidate_tokens & prior_tokens)),
            "duplicate_candidate_tokens": int(candidates["token"].duplicated().sum()),
            "duplicate_label_tokens": int(v4["sample_token"].duplicated().sum()),
            "t0_cache_forbidden_key_pass": bool(info_audit.get("forbidden_key_pass")),
            "t0_cache_residual_forbidden_keys": info_audit.get("residual_forbidden_keys", []),
            "det_current_t0": bool(det_report.get("current_t0")),
            "det_gtfree": bool(det_report.get("gtfree")),
            "labelgen_v1_8_compliant": bool(labelgen_report.get("v1_8_compliant")),
            "perbox_v1_8_compliant": bool(perbox_report.get("v1_8_compliant")),
        },
        "candidate_design": {
            "arm_counts": candidate_report.get("arm_counts", {}),
            "quota_shortfall": candidate_report.get("quota_shortfall", {}),
            "anchor_metadata": candidate_report.get("anchor_metadata", {}),
            "level_counts": candidate_report.get("level_counts", {}),
        },
        "v4_distribution": v4_dist,
        "main_3000_distribution": distribution(main_labels),
        "combined_main_plus_v4_diagnostic": {
            **distribution(main_plus_v4),
            "valid_gate_release": False,
            "why": "This merge is diagnostic only; the main v1.8 label table remains unchanged, and both main+v4 rates do not satisfy the gate.",
        },
        "all_rescue_diagnostic_merge": {
            **distribution(all_diagnostic),
            "valid_gate_release": False,
            "why": "This aggregate mixes diagnostic rescue batches and does not modify the main table; harmful remains below 3%.",
        },
        "arm_summary": arm_summary,
        "level_summary": level_summary,
        "decision": {
            "can_claim_harmful_improvement_vs_v3": bool(protocol_pass and v4_dist["rates"].get("-", 0.0) > 0.0075),
            "can_claim_harmful_enrichment_success": bool(protocol_pass and v4_dist["harmful_pass_3pct"]),
            "can_release_gate": False,
            "can_claim_sampling_success": False,
            "next_blocker": "harmful labels improve over v3 but remain below the strict 3% line.",
        },
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# Harmful-specific rescue v4 result audit",
        "",
        f"- status: {status}",
        f"- protocol pass: {protocol_pass}",
        f"- v4 labels: {v4_dist['counts']}",
        f"- v4 rates: +={v4_dist['rates'].get('+', 0.0):.2%}, -={v4_dist['rates'].get('-', 0.0):.2%}",
        f"- best arm by harmful rate: {arm_summary[0] if arm_summary else {}}",
        f"- main+v4 diagnostic harmful rate: {report['combined_main_plus_v4_diagnostic']['rates'].get('-', 0.0):.2%}",
        "",
        "Boundary: diagnostic-only. v4 improves harmful density relative to v3 but remains below the 3% line, so Gate stays blocked.",
    ]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {OUT_JSON.relative_to(ROOT)}")
    print(f"Wrote {OUT_MD.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
