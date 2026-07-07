#!/usr/bin/env python3
"""Audit strict enrichment rescue v3 after Det/LabelGen/per-box labels."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LABEL_DIR = ROOT / "out" / "labelgen"
DET_DIR = ROOT / "out" / "det"

MAIN_LABELS = LABEL_DIR / "perbox_labels.csv"
V3_CANDIDATES = LABEL_DIR / "strict_enrichment_rescue_candidates_v3.csv"
V3_CANDIDATE_REPORT = LABEL_DIR / "strict_enrichment_rescue_candidates_v3_report.json"
V3_DET = DET_DIR / "strict_enrichment_rescue_v3_pred.parquet"
V3_DET_REPORT = DET_DIR / "strict_enrichment_rescue_v3_manifest.json"
V3_INFO_AUDIT = DET_DIR / "strict_enrichment_rescue_v3_T0_forbidden_key_audit.json"
V3_LABELGEN_REPORT = LABEL_DIR / "strict_enrichment_rescue_v3_full_report.json"
V3_LABELGEN = LABEL_DIR / "strict_enrichment_rescue_v3_calib_results.jsonl"
V3_LABELS = LABEL_DIR / "strict_enrichment_rescue_v3_perbox_labels.csv"
V3_PERBOX_REPORT = LABEL_DIR / "strict_enrichment_rescue_v3_perbox_report.json"

OUT_JSON = LABEL_DIR / "strict_enrichment_rescue_v3_result_audit.json"
OUT_MD = LABEL_DIR / "strict_enrichment_rescue_v3_result_audit.md"


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def label_counts(df: pd.DataFrame) -> dict[str, int]:
    return {str(k): int(v) for k, v in df["label"].value_counts().to_dict().items()}


def label_rates(counts: dict[str, int], n: int) -> dict[str, float]:
    return {k: (v / n if n else 0.0) for k, v in counts.items()}


def main() -> None:
    main_labels = pd.read_csv(MAIN_LABELS)
    v3_labels = pd.read_csv(V3_LABELS)
    candidates = pd.read_csv(V3_CANDIDATES)
    pred = pd.read_parquet(V3_DET)

    v3_counts = label_counts(v3_labels)
    main_counts = label_counts(main_labels)
    combined = pd.concat(
        [main_labels.assign(source="main_3000"), v3_labels.assign(source="strict_enrichment_v3")],
        ignore_index=True,
    )
    combined_counts = label_counts(combined)
    n_v3 = len(v3_labels)
    n_main = len(main_labels)
    n_combined = len(combined)

    candidate_tokens = set(candidates["token"])
    pred_tokens = set(pred["sample_token"])
    v3_label_tokens = set(v3_labels["sample_token"])
    main_tokens = set(main_labels["sample_token"])

    info_audit = read_json(V3_INFO_AUDIT)
    det_report = read_json(V3_DET_REPORT)
    candidate_report = read_json(V3_CANDIDATE_REPORT)
    labelgen_report = read_json(V3_LABELGEN_REPORT)
    perbox_report = read_json(V3_PERBOX_REPORT)
    labelgen_lines = sum(1 for _ in V3_LABELGEN.open(encoding="utf-8")) if V3_LABELGEN.exists() else 0

    v3_rates = label_rates(v3_counts, n_v3)
    combined_rates = label_rates(combined_counts, n_combined)
    beneficial_pass_v3 = v3_rates.get("+", 0.0) >= 0.03
    harmful_pass_v3 = v3_rates.get("-", 0.0) >= 0.03
    beneficial_pass_combined = combined_rates.get("+", 0.0) >= 0.03
    harmful_pass_combined = combined_rates.get("-", 0.0) >= 0.03

    complete = (
        n_v3 == 800
        and len(candidates) == 800
        and det_report.get("n_samples") == 800
        and labelgen_report.get("n_samples") == 800
        and perbox_report.get("n") == 800
        and labelgen_lines == 800
        and not (candidate_tokens - pred_tokens)
        and not (pred_tokens - candidate_tokens)
        and not (candidate_tokens - v3_label_tokens)
        and not (v3_label_tokens - candidate_tokens)
        and not (candidate_tokens & main_tokens)
    )
    protocol_pass = bool(
        complete
        and info_audit.get("forbidden_key_pass") is True
        and det_report.get("current_t0") is True
        and det_report.get("gtfree") is True
        and labelgen_report.get("v1_8_compliant") is True
        and perbox_report.get("v1_8_compliant") is True
    )

    status = (
        "beneficial_enriched_harmful_blocked"
        if protocol_pass and beneficial_pass_v3 and not harmful_pass_v3
        else "diagnostic_failed_or_incomplete"
    )
    report = {
        "schema_version": "calibneed.strict_enrichment_rescue_v3_result_audit.v1",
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
            "candidate_csv": str(V3_CANDIDATES.relative_to(ROOT)),
            "candidate_report": str(V3_CANDIDATE_REPORT.relative_to(ROOT)),
            "t0_info_forbidden_key_audit": str(V3_INFO_AUDIT.relative_to(ROOT)),
            "det_pred": str(V3_DET.relative_to(ROOT)),
            "det_report": str(V3_DET_REPORT.relative_to(ROOT)),
            "labelgen": str(V3_LABELGEN.relative_to(ROOT)),
            "labelgen_report": str(V3_LABELGEN_REPORT.relative_to(ROOT)),
            "perbox_labels": str(V3_LABELS.relative_to(ROOT)),
            "perbox_report": str(V3_PERBOX_REPORT.relative_to(ROOT)),
        },
        "integrity": {
            "candidate_rows": int(len(candidates)),
            "det_rows": int(len(pred)),
            "labelgen_lines": int(labelgen_lines),
            "perbox_rows": int(n_v3),
            "candidate_pred_missing": int(len(candidate_tokens - pred_tokens)),
            "candidate_pred_extra": int(len(pred_tokens - candidate_tokens)),
            "candidate_label_missing": int(len(candidate_tokens - v3_label_tokens)),
            "candidate_label_extra": int(len(v3_label_tokens - candidate_tokens)),
            "overlap_with_main_3000": int(len(candidate_tokens & main_tokens)),
            "duplicate_candidate_tokens": int(candidates["token"].duplicated().sum()),
            "duplicate_label_tokens": int(v3_labels["sample_token"].duplicated().sum()),
            "t0_cache_forbidden_key_pass": bool(info_audit.get("forbidden_key_pass")),
            "t0_cache_residual_forbidden_keys": info_audit.get("residual_forbidden_keys", []),
            "det_current_t0": bool(det_report.get("current_t0")),
            "det_gtfree": bool(det_report.get("gtfree")),
            "labelgen_v1_8_compliant": bool(labelgen_report.get("v1_8_compliant")),
            "perbox_v1_8_compliant": bool(perbox_report.get("v1_8_compliant")),
        },
        "v3_distribution": {
            "n": int(n_v3),
            "counts": v3_counts,
            "rates": v3_rates,
            "beneficial_pass_3pct": beneficial_pass_v3,
            "harmful_pass_3pct": harmful_pass_v3,
        },
        "main_3000_distribution": {
            "n": int(n_main),
            "counts": main_counts,
            "rates": label_rates(main_counts, n_main),
        },
        "combined_main_plus_v3_diagnostic": {
            "n": int(n_combined),
            "counts": combined_counts,
            "rates": combined_rates,
            "beneficial_pass_3pct": beneficial_pass_combined,
            "harmful_pass_3pct": harmful_pass_combined,
            "valid_gate_release": False,
            "why": "This merge is diagnostic only; the main v1.8 label table remains unchanged, and harmful is still below 3%.",
        },
        "candidate_arm_counts": candidate_report.get("arm_counts", {}),
        "decision": {
            "can_claim_beneficial_enrichment": bool(protocol_pass and beneficial_pass_v3),
            "can_claim_harmful_enrichment": bool(protocol_pass and harmful_pass_v3),
            "can_release_gate": False,
            "can_claim_sampling_success": False,
            "next_blocker": "harmful labels remain sparse under strict per-box LabelGen.",
        },
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# Strict enrichment rescue v3 result audit",
        "",
        f"- status: {status}",
        f"- protocol pass: {protocol_pass}",
        f"- v3 labels: {v3_counts}",
        f"- v3 rates: +={v3_rates.get('+', 0.0):.2%}, -={v3_rates.get('-', 0.0):.2%}",
        f"- diagnostic main+v3 rates: +={combined_rates.get('+', 0.0):.2%}, -={combined_rates.get('-', 0.0):.2%}",
        f"- T0 cache forbidden-key pass: {info_audit.get('forbidden_key_pass')}",
        "",
        "Boundary: v3 improves beneficial density but harmful remains below the 3% line. "
        "It does not change the main label table, train a trigger, select a threshold, or release Gate.",
    ]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {OUT_JSON.relative_to(ROOT)}")
    print(f"Wrote {OUT_MD.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
