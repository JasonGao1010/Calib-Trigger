#!/usr/bin/env python3
"""Check whether v1.8 cross-backend label consistency can be computed."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "labelgen"
CALIBGUARD_OUT = Path("/home/jasongao/Study/CalibGuard/outputs")

EXPECTED_LOCAL = [
    OUT / "i2p_perbox_labels.csv",
    OUT / "i2p_labels.csv",
    OUT / "i2p_calib_results.jsonl",
]


def list_existing(paths: list[Path]) -> list[str]:
    return [str(p.relative_to(ROOT) if p.is_relative_to(ROOT) else p) for p in paths if p.exists()]


def main() -> None:
    local_existing = list_existing(EXPECTED_LOCAL)
    external_i2p = sorted(str(p) for p in CALIBGUARD_OUT.glob("*i2pnet*") if p.is_file())[:40]
    ready = bool(local_existing and (OUT / "i2p_perbox_labels.csv").exists())
    report = {
        "schema_version": "calibneed.cross_backend_readiness.v1",
        "protocol_version": "v1.8",
        "status": "ready" if ready else "blocked_missing_calibneed_i2p_labels",
        "expected_local_artifacts": [str(p.relative_to(ROOT)) for p in EXPECTED_LOCAL],
        "local_existing": local_existing,
        "external_i2p_assets_found": len(external_i2p),
        "external_i2p_assets_sample": external_i2p,
        "reuse_decision": (
            "Do not reuse CalibGuard I2PNet stage outputs for CalibNeed v1.8 cross-backend consistency unless they are regenerated as sample-level labels with the same T0, detector, per-box matching, and label schema."
        ),
        "next_required_step": "Materialize CalibNeed v1.8 I2P backend Tb and per-box labels on the same sample set, then compute Cohen kappa against BEVCalib labels.",
    }
    (OUT / "cross_backend_readiness_audit.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    lines = [
        "# Cross-Backend Readiness Audit",
        "",
        f"- status: {report['status']}",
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
