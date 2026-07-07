#!/usr/bin/env python3
"""Check whether v1.8 cross-backend label consistency can be computed."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "labelgen"
CALIBGUARD_OUT = Path("/home/jasongao/Study/CalibGuard/outputs")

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
    report = {
        "schema_version": "calibneed.cross_backend_readiness.v1",
        "protocol_version": "v1.8",
        "status": status,
        "split_ready": split_ready,
        "expected_local_artifacts": [str(p.relative_to(ROOT)) for p in EXPECTED_LOCAL],
        "local_existing": local_existing,
        "external_i2p_assets_found": len(external_i2p),
        "external_i2p_assets_sample": external_i2p,
        "reuse_decision": (
            "Do not reuse CalibGuard I2PNet stage outputs for CalibNeed v1.8 cross-backend consistency unless they are regenerated as sample-level labels with the same T0, detector, per-box matching, and label schema."
        ),
        "next_required_step": "Run I2PNet with the CalibNeed T0-compensated split, parse i2p_calib_results.jsonl, then run the shared per-box label script to produce i2p_perbox_labels.csv and compute Cohen kappa.",
    }
    (OUT / "cross_backend_readiness_audit.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    lines = [
        "# Cross-Backend Readiness Audit",
        "",
        f"- status: {report['status']}",
        f"- split ready: {split_ready}",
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
