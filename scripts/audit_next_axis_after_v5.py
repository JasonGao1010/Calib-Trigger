#!/usr/bin/env python3
"""Choose the next protocol-safe evidence axis after v5 failed to reproduce."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
LABEL_DIR = ROOT / "out" / "labelgen"
AUDIT_DIR = ROOT / "out" / "audit"
AUDIT_DIR.mkdir(parents=True, exist_ok=True)

OUT_JSON = LABEL_DIR / "next_axis_after_v5_audit.json"
OUT_MD = LABEL_DIR / "next_axis_after_v5_audit.md"


def read_json(path: str) -> dict[str, Any]:
    p = ROOT / path
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


def fmt_pct(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:.2%}"


def main() -> None:
    protocol = read_json("out/audit/protocol_execution_v1_8.json")
    labels = read_json("out/labelgen/label_audit.json")
    backend = read_json("out/labelgen/backend_instability_label_noise_audit.json")
    discordant = read_json("out/labelgen/discordant_decisive_label_review.json")
    semantics = read_json("out/labelgen/harmful_scarcity_backend_semantics_audit.json")
    v3 = read_json("out/labelgen/strict_enrichment_rescue_v3_result_audit.json")
    v3_arm = read_json("out/labelgen/strict_enrichment_rescue_v3_arm_autopsy.json")
    v4 = read_json("out/labelgen/harmful_specific_rescue_v4_result_audit.json")
    v5 = read_json("out/labelgen/harmful_neighbor_tight_rescue_v5_result_audit.json")
    visual = read_json("out/labelgen/discordant_decisive_visual_review/visual_label_instability_correlation_report.json")
    mv2d = read_json("out/det/mv2d_current_t0_tiny/runtime_probe_report.json")
    backend_obs = read_json("out/obs/backend_specific_obs_diagnostic.json")

    label_counts = labels.get("label_counts", {})
    n = int(labels.get("n", 0))
    plus = int(label_counts.get("+", 0))
    minus = int(label_counts.get("-", 0))
    plus_rate = plus / n if n else 0.0
    minus_rate = minus / n if n else 0.0

    v4_best_arm = (v4.get("arm_summary") or [{}])[0]
    v5_dist = v5.get("v5_distribution", {})
    stable_counts = backend.get("decisive_retention", {}).get("stable_decisive_counts", {})
    harmful_summary = semantics.get("sign_summary", {}).get("harmful", {})
    visual_summary = visual.get("summary_numbers", {})
    mv2d_runtime = mv2d.get("runtime", {})

    repeated_sampling_ruled_out = bool(
        v3.get("status") == "beneficial_enriched_harmful_blocked"
        and v3_arm.get("status") == "no_v3_arm_solves_harmful_scarcity"
        and v4.get("status") == "harmful_improved_but_still_below_gate"
        and v5.get("status") == "tight_harmful_neighbor_exhausted_not_reproduced"
    )
    mv2d_blocked = bool(mv2d.get("status") == "runtime_probe_blocked" and not mv2d_runtime.get("prediction_exists"))
    backend_union_relabel_blocked = bool(semantics.get("decision", {}).get("can_relabel_by_backend_union") is False)
    backend_specific_obs_diagnostic = bool(backend_obs.get("status") == "diagnostic_only_label_distribution_blocked")

    axes = [
        {
            "axis": "label_noise_mechanism_and_independent_confirmation",
            "recommendation": "next",
            "why": [
                "The main blocker is no longer a missing artifact; it is strict +/- label semantics around backend-specific boundary samples.",
                f"Stable same-sign decisive labels are only {stable_counts}, while harmful union is {harmful_summary.get('union_count')} but stable harmful is {harmful_summary.get('stable_same_sign_count')}.",
                f"Discordant decisive rows are mostly boundary/statistical fragility: {discordant.get('instability_type_counts', {}).get('two_of_three_fragility')} two-of-three and {discordant.get('instability_type_counts', {}).get('statistical_threshold_fragility')} statistical-threshold cases.",
                f"Visual initial review found coarse projection plausible in {visual.get('projection_plausible_counts', {}).get('yes')}/40 and weak object support in {visual_summary.get('weak_support_rows')}/40.",
            ],
            "next_executable_action": "Build an independent-confirmation packet over harmful-union and decisive-discordant rows, then audit whether the issue is weak-object support, low-power statistics, or backend effect suppression.",
            "allowed_under_v1_8": True,
            "changes_main_label_table": False,
            "releases_gate": False,
        },
        {
            "axis": "new_gt_free_evidence_source_design",
            "recommendation": "secondary",
            "why": [
                "Existing Evid-B features are materialized but weak; a new online evidence source may be needed after the label-noise mechanism is understood.",
                "This should stay design/audit-only until Evid-A and Obs are both strong enough.",
            ],
            "next_executable_action": "Design a GT-free feature feasibility audit from current detector uncertainty, multi-camera consistency, or temporal stability without using labels as online inputs.",
            "allowed_under_v1_8": True,
            "changes_main_label_table": False,
            "releases_gate": False,
        },
        {
            "axis": "alternate_detector_or_backend",
            "recommendation": "blocked_until_runtime_changes",
            "why": [
                "MV2D is the only current camera-LiDAR detector candidate, but tiny runtime timed out without prediction.",
                "Repeating the same runtime probe is not justified unless the local runtime stack changes.",
            ],
            "next_executable_action": "Do not rerun MV2D tiny; first change/repair the runtime stack or choose a different available detector.",
            "allowed_under_v1_8": True,
            "changes_main_label_table": False,
            "releases_gate": False,
        },
        {
            "axis": "repeat_tight_harmful_neighbor_sampling",
            "recommendation": "do_not_repeat",
            "why": [
                f"v4's local best arm reached harmful {fmt_pct(v4_best_arm.get('rates', {}).get('-'))}, but v5 found only {v5.get('candidate_design', {}).get('n_candidates')}/{v5.get('candidate_design', {}).get('target_n')} remaining candidates.",
                f"v5 harmful rate was {fmt_pct(v5_dist.get('rates', {}).get('-'))}, so the local signal did not reproduce.",
            ],
            "next_executable_action": "No further same-axis sampling unless the candidate universe or hypothesis changes.",
            "allowed_under_v1_8": False,
            "changes_main_label_table": False,
            "releases_gate": False,
        },
        {
            "axis": "backend_union_relabel",
            "recommendation": "forbidden",
            "why": [
                "Backend union would make harmful numerically sufficient, but stable same-sign harmful remains too sparse.",
                "Using the union as labels would encode backend-specific label noise and violate the strict LabelGen boundary.",
            ],
            "next_executable_action": "Keep it as diagnostic evidence only.",
            "allowed_under_v1_8": False,
            "changes_main_label_table": False,
            "releases_gate": False,
        },
    ]

    first_blocker = protocol.get("first_hard_blocker", {})
    report = {
        "schema_version": "calibneed.next_axis_after_v5.v1",
        "protocol_version": "v1.8",
        "status": "next_axis_selected_label_noise_mechanism",
        "online_boundary": {
            "diagnostic_only": True,
            "does_not_train_trigger": True,
            "does_not_select_threshold": True,
            "does_not_change_main_label_table": True,
            "does_not_create_online_features": True,
            "does_not_release_gate": True,
            "keeps_protocol_v1_8_sequence": True,
        },
        "current_first_hard_blocker": first_blocker,
        "main_label_distribution": {
            "n": n,
            "counts": label_counts,
            "plus_rate": plus_rate,
            "minus_rate": minus_rate,
            "plus_needed_for_3pct": max(0, int(0.03 * n + 0.999999) - plus),
            "minus_needed_for_3pct": max(0, int(0.03 * n + 0.999999) - minus),
        },
        "route_closure": {
            "repeated_sampling_ruled_out": repeated_sampling_ruled_out,
            "tight_harmful_neighbor_pool_exhausted": bool(v5.get("boundary", {}).get("candidate_pool_exhausted")),
            "backend_union_relabel_blocked": backend_union_relabel_blocked,
            "mv2d_runtime_blocked": mv2d_blocked,
            "backend_specific_obs_diagnostic_only": backend_specific_obs_diagnostic,
        },
        "axis_rank": axes,
        "decision": {
            "recommended_next_axis": "label_noise_mechanism_and_independent_confirmation",
            "why": "v3-v5 rule out more same-family sampling; the strongest remaining live evidence points to backend-specific strict-label semantics and weak-object/scene-boundary fragility.",
            "next_required_artifact": "out/labelgen/label_noise_mechanism_confirmation_packet.csv plus a companion audit",
            "can_start_gate": False,
            "can_claim_protocol_complete": False,
        },
    }

    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# Next Axis After v5 Audit",
        "",
        "- status: next_axis_selected_label_noise_mechanism",
        f"- first hard blocker: {first_blocker.get('stage')}",
        f"- main labels: +={plus}/{n} ({plus_rate:.2%}), -={minus}/{n} ({minus_rate:.2%})",
        f"- repeated tight harmful-neighbor sampling ruled out: {repeated_sampling_ruled_out}",
        f"- MV2D runtime blocked: {mv2d_blocked}",
        "",
        "## Decision",
        "",
        "The next protocol-safe axis is label-noise mechanism and independent confirmation. This does not change labels, does not train Gate, and does not release the protocol blocker.",
        "",
        "## Axis Rank",
        "",
    ]
    for axis in axes:
        lines.append(f"- {axis['axis']}: {axis['recommendation']}")
    lines.append("")
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")

    print(json.dumps({"status": report["status"], "recommended_next_axis": report["decision"]["recommended_next_axis"]}, indent=2))


if __name__ == "__main__":
    main()
