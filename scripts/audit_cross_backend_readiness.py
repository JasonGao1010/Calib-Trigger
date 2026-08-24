#!/usr/bin/env python3
"""Check v1.8 cross-backend label consistency readiness and Cohen kappa."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from calibneed_paths import LEGACY_ROOT

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "labelgen"
CALIBGUARD_OUT = LEGACY_ROOT / "outputs"
BEV_LABELS = OUT / "perbox_labels.csv"
I2P_LABELS = OUT / "i2p_perbox_labels.csv"
BEV_REPORT = OUT / "perbox_report.json"
I2P_REPORT = OUT / "i2p_perbox_report.json"
KAPPA_PASS_THRESHOLD = 0.2

EXPECTED_LOCAL = [
    OUT.parent / "i2p" / "calibneed_i2p_split_report.json",
    OUT.parent / "i2p" / "calibneed_i2p_split_manifest.csv",
    OUT / "i2p_calib_results.jsonl",
    OUT / "i2p_calib_results_report.json",
    OUT / "i2p_perbox_labels.csv",
    OUT / "i2p_perbox_report.json",
]


def list_existing(paths: list[Path]) -> list[str]:
    return [str(p.relative_to(ROOT) if p.is_relative_to(ROOT) else p) for p in paths if p.exists()]


def read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def cohen_kappa(a: pd.Series, b: pd.Series, labels: list[str]) -> dict:
    matrix = pd.crosstab(
        pd.Categorical(a, categories=labels),
        pd.Categorical(b, categories=labels),
        dropna=False,
    )
    n = int(matrix.to_numpy().sum())
    if n == 0:
        return {
            "n_common": 0,
            "agreement_rate": 0.0,
            "expected_agreement": 0.0,
            "cohen_kappa": 0.0,
            "confusion_matrix": {},
        }
    observed = float(matrix.to_numpy().trace() / n)
    row_marginal = matrix.sum(axis=1).to_numpy(dtype=float) / n
    col_marginal = matrix.sum(axis=0).to_numpy(dtype=float) / n
    expected = float((row_marginal * col_marginal).sum())
    kappa = 0.0 if expected >= 1.0 else float((observed - expected) / (1.0 - expected))
    return {
        "n_common": n,
        "agreement_rate": observed,
        "expected_agreement": expected,
        "cohen_kappa": kappa,
        "confusion_matrix": {
            str(idx): {str(col): int(matrix.loc[idx, col]) for col in matrix.columns}
            for idx in matrix.index
        },
    }


def compute_consistency() -> dict:
    missing = [str(p.relative_to(ROOT)) for p in [BEV_LABELS, I2P_LABELS] if not p.exists()]
    if missing:
        return {
            "status": "missing_required_labels",
            "passes": False,
            "threshold": KAPPA_PASS_THRESHOLD,
            "missing": missing,
        }
    bev = pd.read_csv(BEV_LABELS)
    i2p = pd.read_csv(I2P_LABELS)
    merged = bev[["sample_token", "label"]].merge(
        i2p[["sample_token", "label"]],
        on="sample_token",
        how="inner",
        suffixes=("_bev", "_i2p"),
    )
    all_kappa = cohen_kappa(merged["label_bev"], merged["label_i2p"], ["+", "-", "0", "U"])
    decisive = merged[merged["label_bev"].isin(["+", "-"]) | merged["label_i2p"].isin(["+", "-"])].copy()
    decisive_kappa = cohen_kappa(decisive["label_bev"], decisive["label_i2p"], ["+", "-", "0", "U"])
    passes = bool(all_kappa["cohen_kappa"] > KAPPA_PASS_THRESHOLD)
    return {
        "status": "passed" if passes else "failed",
        "passes": passes,
        "threshold": KAPPA_PASS_THRESHOLD,
        "bev_label_file": str(BEV_LABELS.relative_to(ROOT)),
        "i2p_label_file": str(I2P_LABELS.relative_to(ROOT)),
        "bev_report": read_json(BEV_REPORT),
        "i2p_report": read_json(I2P_REPORT),
        "bev_distribution": {str(k): int(v) for k, v in bev["label"].value_counts().to_dict().items()},
        "i2p_distribution": {str(k): int(v) for k, v in i2p["label"].value_counts().to_dict().items()},
        "n_bev": int(len(bev)),
        "n_i2p": int(len(i2p)),
        "n_common": int(len(merged)),
        "all_label": all_kappa,
        "decisive_union": decisive_kappa,
        "interpretation": (
            "Cohen kappa is computed over the shared sample_token set using labels {+, -, 0, U}; v1.8 passes cross-backend consistency only when all-label kappa > 0.2."
        ),
    }


def main() -> None:
    local_existing = list_existing(EXPECTED_LOCAL)
    split_report = OUT.parent / "i2p" / "calibneed_i2p_split_report.json"
    i2p_results = OUT / "i2p_calib_results.jsonl"
    i2p_perbox = OUT / "i2p_perbox_labels.csv"
    split_ready = False
    if split_report.exists():
        split_ready = bool(json.loads(split_report.read_text(encoding="utf-8")).get("ready"))
    external_i2p = sorted(str(p) for p in CALIBGUARD_OUT.glob("*i2pnet*") if p.is_file())[:40]
    ready = bool(i2p_perbox.exists())
    if ready:
        status = "ready"
    elif i2p_results.exists():
        status = "blocked_missing_i2p_perbox_labels"
    elif split_ready:
        status = "blocked_missing_i2p_prediction"
    else:
        status = "blocked_missing_calibneed_i2p_split"
    consistency = compute_consistency()
    report = {
        "schema_version": "calibneed.cross_backend_readiness.v1",
        "protocol_version": "v1.8",
        "status": status,
        "split_ready": split_ready,
        "consistency_status": consistency["status"],
        "passes_consistency_gate": bool(consistency.get("passes")),
        "expected_local_artifacts": [str(p.relative_to(ROOT)) for p in EXPECTED_LOCAL],
        "local_existing": local_existing,
        "external_i2p_assets_found": len(external_i2p),
        "external_i2p_assets_sample": external_i2p,
        "consistency": consistency,
        "reuse_decision": (
            "Do not reuse CalibGuard I2PNet stage outputs for CalibNeed v1.8 cross-backend consistency unless they are regenerated as sample-level labels with the same T0, detector, per-box matching, and label schema."
        ),
        "next_required_step": (
            "Cross-backend consistency passes; continue only as supplemental evidence while the main Evid-A label distribution remains the first hard blocker."
            if consistency.get("passes")
            else "If I2P labels are missing, run I2PNet and shared per-box labeling; if present but kappa fails, treat cross-backend instability as an Evid-A blocker."
        ),
    }
    (OUT / "cross_backend_readiness_audit.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    lines = [
        "# Cross-Backend Readiness Audit",
        "",
        f"- status: {report['status']}",
        f"- consistency: {report['consistency_status']}",
        f"- split ready: {split_ready}",
        f"- all-label kappa: {consistency.get('all_label', {}).get('cohen_kappa', 'n/a')}",
        f"- agreement rate: {consistency.get('all_label', {}).get('agreement_rate', 'n/a')}",
        f"- local existing: {local_existing or 'none'}",
        f"- external I2P assets found: {report['external_i2p_assets_found']}",
        "- reuse decision: external CalibGuard I2P assets are not v1.8 CalibNeed labels.",
        f"- next: {report['next_required_step']}",
        "",
    ]
    (OUT / "cross_backend_readiness_audit.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote cross-backend readiness audit: {report['status']}")


if __name__ == "__main__":
    main()
