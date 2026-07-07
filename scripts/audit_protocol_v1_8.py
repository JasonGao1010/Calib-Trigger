#!/usr/bin/env python3
"""Protocol-order audit for CalibNeed route protocol v1.8."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "audit"
OUT.mkdir(parents=True, exist_ok=True)


def read_json(path: str) -> dict[str, Any]:
    p = ROOT / path
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


def file_exists(path: str) -> bool:
    return (ROOT / path).exists()


def count_csv_rows(path: str) -> int:
    p = ROOT / path
    if not p.exists():
        return 0
    with p.open(newline="", encoding="utf-8") as f:
        return max(0, sum(1 for _ in csv.DictReader(f)))


def status(name: str, verdict: str, evidence: list[str], blockers: list[str] | None = None) -> dict[str, Any]:
    return {"stage": name, "verdict": verdict, "evidence": evidence, "blockers": blockers or []}


def main() -> None:
    gov = read_json("out/gov/rep.json")
    perturb = read_json("out/perturb/report.json")
    det = read_json("out/det/sensitivity_report.json")
    label_full = read_json("out/labelgen/full_report.json")
    perbox = read_json("out/labelgen/perbox_report.json")
    label_audit = read_json("out/labelgen/label_audit.json")
    label_protocol_audit = read_json("out/labelgen/label_protocol_audit.json")
    evid_b = read_json("out/evid/rep.json")
    obs = read_json("out/obs/smoke_report.json")

    label_dist = perbox.get("dist", {})
    n_plus = int(label_dist.get("+", 0))
    n_minus = int(label_dist.get("-", 0))
    n_labels = int(perbox.get("n", 0))
    plus_rate = n_plus / n_labels if n_labels else 0.0
    minus_rate = n_minus / n_labels if n_labels else 0.0

    det_pass = bool(det.get("protocol_pass"))
    label_sparse = (
        not bool(label_audit.get("distribution_pass"))
        if label_audit
        else plus_rate < 0.03 or minus_rate < 0.03
    )
    label_blockers = label_audit.get("blockers") if label_audit else []
    label_blockers = list(label_blockers)
    label_blockers.extend(label_protocol_audit.get("blocking_items", []))
    gate_ready = bool(obs.get("gate_ready"))

    stages = [
        status(
            "0 Gov",
            "usable_with_open_blockers" if gov else "missing",
            ["docs/task.md", "docs/bound.md", "docs/claim.md", "docs/plan.md", "out/gov/rep.json"],
            [] if gov else ["governance report is missing"],
        ),
        status(
            "Perturb",
            "usable" if int(perturb.get("total_scenes", 0)) == 850 and count_csv_rows("out/perturb/manifest.csv") == 850 else "not_ready",
            ["out/perturb/manifest.csv", "out/perturb/report.json", "out/perturb/audit.md"],
        ),
        status(
            "2 Det current-T0 cache",
            "usable_smoke" if file_exists("out/det/smoke_pred.parquet") else "missing",
            ["out/det/smoke_pred.parquet", "out/det/smoke_manifest.json"],
        ),
        status(
            "2 Det sensitivity",
            "not_passed" if not det_pass else "passed",
            ["out/det/sensitivity_report.json"],
            det.get("blockers", []) if not det_pass else [],
        ),
        status(
            "1 Evid-A LabelGen backend",
            "usable_smoke" if label_full.get("v1_8_compliant") else "not_ready",
            ["out/labelgen/full_report.json", "out/labelgen/calib_results.jsonl"],
        ),
        status(
            "1 Evid-A strict per-box labels",
            "usable_sparse" if perbox.get("v1_8_compliant") else "not_ready",
            [
                "out/labelgen/perbox_report.json",
                "out/labelgen/perbox_labels.csv",
                "out/labelgen/label_audit.json",
                "out/labelgen/label_protocol_audit.json",
            ],
            label_blockers
            or [
                f"beneficial/harmful rates are below the v1.8 pre-Obs target: +={n_plus}/{n_labels} ({plus_rate:.2%}), -={n_minus}/{n_labels} ({minus_rate:.2%})"
            ]
            if label_sparse
            else [],
        ),
        status(
            "1 Evid-B online evidence",
            (
                "materialized_label_blocked"
                if evid_b.get("status") == "materialized_artifact_gate_passed_label_distribution_blocked"
                else ("materialized" if evid_b.get("status") == "passed" else "partial_smoke")
            ),
            [
                "out/evid/x.csv",
                "out/evid/reg.csv",
                "out/evid/split.csv",
                "out/evid/c.csv",
                "out/evid/leak.csv",
                "out/evid/leak_temporal.csv",
                "out/evid/rep.json",
                "out/evid/audit.md",
            ]
            if evid_b
            else ["out/obs/smoke_report.json"],
            evid_b.get("blockers", [])
            if evid_b
            else ["full feature universe, feature registry, split table, cost table, and temporal leak audit are not materialized in this workspace"],
        ),
        status("3 Obs", obs.get("protocol_status", "missing"), ["out/obs/smoke_report.json"], obs.get("blockers", [])),
        status("4 Base", "blocked", [], ["Base requires Det sensitivity and stronger/full evidence to pass first"]),
        status("5 Gate", "blocked", [], ["Gate training is not legal while gate_ready=false and +/- labels are sparse"]),
        status("6 Eval", "blocked", [], ["Eval requires trained trigger, dev-only thresholds, baselines, and cost table"]),
        status("7 Abl", "blocked", [], ["Abl requires a trained/evaluated trigger"]),
        status("8 Paper", "blocked", [], ["Paper method claims require Gate + Eval + Abl evidence"]),
        status("Bank", "blocked", [], ["Bank is explicitly allowed only after Eval mainline succeeds"]),
        status("D2", "blocked", [], ["D2 is explicitly allowed only after Eval or Bank has strong results"]),
    ]

    first_blocker = next(
        (
            s
            for s in stages
            if s["verdict"] in {"not_passed", "not_ready", "blocked"}
            or bool(s["blockers"])
            or s["verdict"].startswith("partial")
            or s["verdict"].endswith("sparse")
        ),
        None,
    )
    report = {
        "schema_version": "calibneed.protocol_execution.v1",
        "protocol_version": "v1.8",
        "ordered_execution_verdict": "cannot_legally_complete_full_protocol_yet",
        "first_hard_blocker": first_blocker,
        "stage_status": stages,
        "summary": {
            "perturb_total_scenes": perturb.get("total_scenes"),
            "det_sensitivity_pass": det_pass,
            "label_distribution": label_dist,
            "gate_ready": gate_ready,
        },
    }
    (OUT / "protocol_execution_v1_8.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# CalibNeed v1.8 Protocol Execution Audit",
        "",
        "Verdict: cannot legally complete the full v1.8 route yet.",
        "",
        f"First hard blocker: {first_blocker['stage'] if first_blocker else 'none'}",
        "",
        "| Stage | Verdict | Evidence | Blockers |",
        "|---|---|---|---|",
    ]
    for row in stages:
        evidence = "<br>".join(row["evidence"]) if row["evidence"] else "-"
        blockers = "<br>".join(row["blockers"]) if row["blockers"] else "-"
        lines.append(f"| {row['stage']} | {row['verdict']} | {evidence} | {blockers} |")
    lines.append("")
    (OUT / "protocol_execution_v1_8.md").write_text("\n".join(lines), encoding="utf-8")

    print("Wrote out/audit/protocol_execution_v1_8.json")
    print("Wrote out/audit/protocol_execution_v1_8.md")


if __name__ == "__main__":
    main()
