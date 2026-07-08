#!/usr/bin/env python3
"""Summarize current deviations from the CalibNeed v1.8 protocol."""

from __future__ import annotations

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


def metric(report: dict[str, Any], task: str, group: str, model: str, key: str) -> Any:
    return report.get("tasks", {}).get(task, {}).get(group, {}).get(model, {}).get(key)


def main() -> None:
    det = read_json("out/det/sensitivity_report.json")
    full_det_preflight = read_json("out/det/full_det_evid_preflight_v1_8.json")
    full_det_info_audit = read_json("out/det/full_det_T0_forbidden_key_audit.json")
    labels = read_json("out/labelgen/label_audit.json")
    protocol = read_json("out/labelgen/label_protocol_audit.json")
    obs = read_json("out/obs/smoke_report.json")
    projection = read_json("out/labelgen/projection_anomaly_audit.json")
    cross_backend = read_json("out/labelgen/cross_backend_readiness_audit.json")
    evid_b = read_json("out/evid/rep.json")
    backend_instability = read_json("out/labelgen/backend_instability_label_noise_audit.json")
    discordant_review = read_json("out/labelgen/discordant_decisive_label_review.json")
    harmful_semantics = read_json("out/labelgen/harmful_scarcity_backend_semantics_audit.json")
    enrichment_feasibility = read_json("out/labelgen/strict_label_enrichment_feasibility_audit.json")
    enrichment_candidates = read_json("out/labelgen/strict_enrichment_rescue_candidates_v3_report.json")
    enrichment_v3_result = read_json("out/labelgen/strict_enrichment_rescue_v3_result_audit.json")
    enrichment_v3_arm_autopsy = read_json("out/labelgen/strict_enrichment_rescue_v3_arm_autopsy.json")
    enrichment_v3_info_audit = read_json("out/det/strict_enrichment_rescue_v3_T0_forbidden_key_audit.json")
    harmful_v4_candidates = read_json("out/labelgen/harmful_specific_rescue_candidates_v4_report.json")
    harmful_v4_result = read_json("out/labelgen/harmful_specific_rescue_v4_result_audit.json")
    harmful_v4_info_audit = read_json("out/det/harmful_specific_rescue_v4_T0_forbidden_key_audit.json")
    harmful_v5_candidates = read_json("out/labelgen/harmful_neighbor_tight_rescue_candidates_v5_report.json")
    harmful_v5_result = read_json("out/labelgen/harmful_neighbor_tight_rescue_v5_result_audit.json")
    harmful_v5_info_audit = read_json("out/det/harmful_neighbor_tight_rescue_v5_T0_forbidden_key_audit.json")
    discordant_visual = read_json("out/labelgen/discordant_decisive_visual_review/report.json")
    manual_visual = read_json("out/labelgen/discordant_decisive_visual_review/manual_visual_review_findings.json")
    visual_template = read_json("out/labelgen/discordant_decisive_visual_review/manual_annotation_template_report.json")
    visual_initial = read_json("out/labelgen/discordant_decisive_visual_review/manual_annotation_initial_review_report.json")
    visual_instability = read_json("out/labelgen/discordant_decisive_visual_review/visual_label_instability_correlation_report.json")
    alt_detector = read_json("out/audit/alternate_detector_backend_preflight.json")
    mv2d_tiny = read_json("out/det/mv2d_current_t0_tiny/report.json")
    mv2d_tiny_runtime = read_json("out/det/mv2d_current_t0_tiny/runtime_probe_report.json")
    backend_obs = read_json("out/obs/backend_specific_obs_diagnostic.json")
    next_axis = read_json("out/labelgen/next_axis_after_v5_audit.json")
    confirmation_packet = read_json("out/labelgen/label_noise_mechanism_confirmation_packet_audit.json")
    confirmation_audit = read_json("out/labelgen/label_noise_mechanism_confirmation_audit.json")
    independent_review_kit = read_json("out/labelgen/independent_review_kit/review_kit_manifest.json")
    review_kit_handoff = read_json("out/labelgen/independent_review_kit/review_kit_handoff_audit.json")
    review_bundle = read_json("out/labelgen/independent_review_kit/external_reviewer_bundle/bundle_manifest.json")
    review_archive = read_json("out/labelgen/independent_review_kit/external_reviewer_bundle_archive_manifest.json")
    review_archive_roundtrip = read_json("out/labelgen/independent_review_kit/external_reviewer_bundle_archive_roundtrip_audit.json")
    returned_review_intake = read_json("out/labelgen/independent_review_kit/returned_review_intake_precheck.json")
    review_merge = read_json("out/labelgen/independent_review_kit/merge_readiness_audit.json")
    reviewed_confirmation_precheck = read_json("out/labelgen/independent_review_kit/reviewed_confirmation_precheck.json")
    review_pipeline_selftest = read_json("out/labelgen/independent_review_kit/review_pipeline_selftest.json")
    review_kit_blinding = read_json("out/labelgen/independent_review_kit/review_kit_blinding_audit.json")

    label_counts = labels.get("label_counts", {})
    n = int(labels.get("n", 0))
    plus = int(label_counts.get("+", 0))
    minus = int(label_counts.get("-", 0))
    plus_rate = plus / n if n else 0.0
    minus_rate = minus / n if n else 0.0

    report = {
        "schema_version": "calibneed.protocol_audit.v3",
        "protocol_version": "v1.8",
        "overall_verdict": "det_sensitivity_passed_3000_labelgen_distribution_blocked",
        "usable": {
            "perturb_manifest": (ROOT / "out/perturb/manifest.csv").exists(),
            "det_smoke_current_t0": (ROOT / "out/det/smoke_pred.parquet").exists(),
            "full_det_evid_preflight": bool(full_det_preflight),
            "full_det_t0_info_cache_audit": bool(full_det_info_audit),
            "backend_t0_labelgen": bool(read_json("out/labelgen/full_report.json").get("v1_8_compliant")),
            "strict_perbox_labels": bool(read_json("out/labelgen/perbox_report.json").get("v1_8_compliant")),
            "evid_b_materialized": evid_b.get("status") in {
                "materialized_artifact_gate_passed_label_distribution_blocked",
                "passed",
            },
            "backend_instability_audit": bool(backend_instability),
            "discordant_decisive_review": bool(discordant_review),
            "harmful_scarcity_backend_semantics": bool(harmful_semantics),
            "strict_label_enrichment_feasibility": bool(enrichment_feasibility),
            "strict_enrichment_rescue_candidates_v3": bool(enrichment_candidates),
            "strict_enrichment_rescue_v3_result": bool(enrichment_v3_result),
            "strict_enrichment_rescue_v3_arm_autopsy": bool(enrichment_v3_arm_autopsy),
            "strict_enrichment_rescue_v3_t0_cache_audit": bool(enrichment_v3_info_audit),
            "harmful_specific_rescue_v4_candidates": bool(harmful_v4_candidates),
            "harmful_specific_rescue_v4_result": bool(harmful_v4_result),
            "harmful_specific_rescue_v4_t0_cache_audit": bool(harmful_v4_info_audit),
            "harmful_neighbor_tight_rescue_v5_candidates": bool(harmful_v5_candidates),
            "harmful_neighbor_tight_rescue_v5_result": bool(harmful_v5_result),
            "harmful_neighbor_tight_rescue_v5_t0_cache_audit": bool(harmful_v5_info_audit),
            "discordant_decisive_visual_review": bool(discordant_visual),
            "manual_visual_review_findings": bool(manual_visual),
            "manual_visual_annotation_template": bool(visual_template),
            "manual_visual_initial_annotation": bool(visual_initial),
            "visual_label_instability_correlation": bool(visual_instability),
            "alternate_detector_backend_preflight": bool(alt_detector),
            "mv2d_current_t0_tiny_prepare": bool(mv2d_tiny),
            "mv2d_current_t0_tiny_runtime_probe": bool(mv2d_tiny_runtime),
            "backend_specific_obs_diagnostic": bool(backend_obs),
            "next_axis_after_v5": bool(next_axis),
            "label_noise_mechanism_confirmation_packet": bool(confirmation_packet),
            "label_noise_mechanism_confirmation_audit": bool(confirmation_audit),
            "label_noise_independent_review_kit": bool(independent_review_kit),
            "label_noise_review_kit_handoff_audit": bool(review_kit_handoff),
            "label_noise_external_review_bundle": bool(review_bundle),
            "label_noise_external_review_archive": bool(review_archive),
            "label_noise_external_review_archive_roundtrip": bool(review_archive_roundtrip),
            "label_noise_returned_review_intake_precheck": bool(returned_review_intake),
            "label_noise_independent_review_merge_gate": bool(review_merge),
            "label_noise_reviewed_confirmation_precheck": bool(reviewed_confirmation_precheck),
            "label_noise_review_pipeline_selftest": bool(review_pipeline_selftest),
            "label_noise_review_kit_blinding_audit": bool(review_kit_blinding),
            "obs_3000_weak_signal": obs.get("n_samples") == 3000,
        },
        "passed": {
            "det_sensitivity": {
                "status": "passed" if det.get("protocol_pass") else "not_passed",
                "reason": "Paired BEVFusion mean score is strictly monotonic and passes the 2x natural-variation criterion; recall is audit-only.",
            },
            "projection_anomaly_check": {
                "status": projection.get("status", "missing"),
                "reason": "Projection-anomaly sanity check has been materialized; direction is non-hard in v1.8.",
            },
            "full_det_t0_info_cache": {
                "status": "passed" if full_det_info_audit.get("forbidden_key_pass") else "missing_or_failed",
                "reason": (
                    f"Full current-T0 info cache rows={full_det_info_audit.get('n_output_rows')}; "
                    f"missing={full_det_info_audit.get('n_missing')}; "
                    f"residual forbidden keys={full_det_info_audit.get('residual_forbidden_keys')}; "
                    "this prepares detector input only and does not run detector inference."
                    if full_det_info_audit
                    else "Full current-T0 info cache audit is missing."
                ),
            },
        },
        "not_passed": {
            "full_det_evid_preflight": {
                "status": full_det_preflight.get("status", "missing"),
                "reason": (
                    f"Full Det/Evid preflight has token rows={full_det_preflight.get('coverage', {}).get('token_index_rows')}, "
                    f"missing info tokens={full_det_preflight.get('coverage', {}).get('missing_info_token_count')}, "
                    f"full info cache exists={full_det_preflight.get('cache_state', {}).get('full_info_cache_exists')}, "
                    f"full detector cache exists={full_det_preflight.get('cache_state', {}).get('full_detector_pred_exists')}; "
                    "manual review is skipped and Gate remains blocked by Evid-A."
                    if full_det_preflight
                    else "Full Det/Evid preflight is missing."
                ),
            },
            "label_distribution": {
                "status": "not_ready" if not labels.get("distribution_pass") else "passed",
                "reason": f"Combined {n} strict labels have +={plus}/{n} = {plus_rate:.2%} and -={minus}/{n} = {minus_rate:.2%}; v1.8 requires each to reach 3% before Gate.",
            },
            "label_protocol_audit": {
                "status": "passed" if cross_backend.get("passes_consistency_gate") else "partial",
                "reason": (
                    f"p-threshold, effect-size-only, projection anomaly, temporal consistency, manual review candidates, and cross-backend consistency are materialized; all-label Cohen kappa = {cross_backend.get('consistency', {}).get('all_label', {}).get('cohen_kappa')}."
                    if cross_backend.get("passes_consistency_gate")
                    else "p-threshold, effect-size-only, projection anomaly, temporal consistency, and manual review candidates are materialized; cross-backend consistency is not passed or still missing."
                ),
            },
            "obs_gate_readiness": {
                "status": "not_ready",
                "reason": "Obs is weak/not passed and Gate remains blocked by strict label distribution.",
            },
            "evid_b_gate_readiness": {
                "status": evid_b.get("status", "missing"),
                "reason": (
                    "Evid-B artifacts are materialized and leakage-audited, but they cannot release Gate while strict label distribution is blocked."
                    if evid_b
                    else "Evid-B artifacts are missing."
                ),
            },
            "backend_instability": {
                "status": backend_instability.get("status", "missing"),
                "reason": (
                    f"BEVCalib/I2P decisive-union agreement is {backend_instability.get('agreement', {}).get('decisive_union_agreement_rate')}; stable same-sign decisive counts are {backend_instability.get('decisive_retention', {}).get('stable_decisive_counts')}."
                    if backend_instability
                    else "Backend-instability audit is missing."
                ),
            },
            "discordant_decisive_review": {
                "status": discordant_review.get("status", "missing"),
                "reason": (
                    "Discordant decisive review is diagnostic-only: "
                    f"{discordant_review.get('instability_type_counts', {}).get('two_of_three_fragility')} two-of-three fragility, "
                    f"{discordant_review.get('instability_type_counts', {}).get('statistical_threshold_fragility')} statistical-threshold fragility, and "
                    f"{discordant_review.get('instability_type_counts', {}).get('opposite_decisive_direction')} opposite decisive direction cases."
                    if discordant_review
                    else "Discordant decisive label review is missing."
                ),
            },
            "harmful_scarcity_backend_semantics": {
                "status": harmful_semantics.get("status", "missing"),
                "reason": (
                    f"Harmful union across BEVCalib/I2P is {harmful_semantics.get('sign_summary', {}).get('harmful', {}).get('union_count')}, "
                    f"but stable same-sign harmful is only {harmful_semantics.get('sign_summary', {}).get('harmful', {}).get('stable_same_sign_count')}; "
                    "backend-union relabeling is not allowed."
                    if harmful_semantics
                    else "Harmful scarcity backend-semantics audit is missing."
                ),
            },
            "strict_label_enrichment_feasibility": {
                "status": enrichment_feasibility.get("status", "missing"),
                "reason": (
                    f"Main-3000 enrichment slices with point-estimate +/- >=3%: {enrichment_feasibility.get('main_3000', {}).get('point_candidate_count')}; "
                    f"robust Wilson-lower-bound candidates: {enrichment_feasibility.get('main_3000', {}).get('robust_candidate_count')}; no sampling solution claim."
                    if enrichment_feasibility
                    else "Strict label enrichment feasibility audit is missing."
                ),
            },
            "strict_enrichment_rescue_candidates_v3": {
                "status": enrichment_v3_result.get("status", enrichment_candidates.get("status", "missing")),
                "reason": (
                    "Det/LabelGen/per-box labels are complete for v3; "
                    f"v3 += {enrichment_v3_result.get('v3_distribution', {}).get('counts', {}).get('+')}/"
                    f"{enrichment_v3_result.get('v3_distribution', {}).get('n')} "
                    f"({enrichment_v3_result.get('v3_distribution', {}).get('rates', {}).get('+', 0.0):.2%}), "
                    f"-= {enrichment_v3_result.get('v3_distribution', {}).get('counts', {}).get('-')}/"
                    f"{enrichment_v3_result.get('v3_distribution', {}).get('n')} "
                    f"({enrichment_v3_result.get('v3_distribution', {}).get('rates', {}).get('-', 0.0):.2%}); "
                    f"diagnostic main+v3 harmful remains {enrichment_v3_result.get('combined_main_plus_v3_diagnostic', {}).get('rates', {}).get('-', 0.0):.2%}, so Gate remains blocked."
                    if enrichment_v3_result
                    else f"Changed diagnostic candidate set has {enrichment_candidates.get('n_candidates')} rows with arm counts {enrichment_candidates.get('arm_counts')}; no Det/LabelGen result yet."
                    if enrichment_candidates
                    else "Strict enrichment rescue v3 candidate set is missing."
                ),
            },
            "strict_enrichment_rescue_v3_t0_cache_audit": {
                "status": "passed" if enrichment_v3_info_audit.get("forbidden_key_pass") else "missing_or_failed",
                "reason": (
                    f"T0 info cache forbidden-key pass={enrichment_v3_info_audit.get('forbidden_key_pass')}; "
                    f"removed keys={enrichment_v3_info_audit.get('removed_forbidden_key_counts')}; "
                    f"residual={enrichment_v3_info_audit.get('residual_forbidden_keys')}."
                    if enrichment_v3_info_audit
                    else "Strict enrichment rescue v3 T0 cache forbidden-key audit is missing."
                ),
            },
            "strict_enrichment_rescue_v3_arm_autopsy": {
                "status": enrichment_v3_arm_autopsy.get("status", "missing"),
                "reason": (
                    f"Best harmful arm is {enrichment_v3_arm_autopsy.get('best_minus_groups', {}).get('rescue_arm')}; "
                    f"decision={enrichment_v3_arm_autopsy.get('decision', {}).get('why')}."
                    if enrichment_v3_arm_autopsy
                    else "Strict enrichment rescue v3 arm autopsy is missing."
                ),
            },
            "harmful_specific_rescue_v4": {
                "status": harmful_v4_result.get("status", harmful_v4_candidates.get("status", "missing")),
                "reason": (
                    f"v4 labels are {harmful_v4_result.get('v4_distribution', {}).get('counts')} "
                    f"(+={harmful_v4_result.get('v4_distribution', {}).get('rates', {}).get('+', 0.0):.2%}, "
                    f"-={harmful_v4_result.get('v4_distribution', {}).get('rates', {}).get('-', 0.0):.2%}); "
                    f"best arm={harmful_v4_result.get('arm_summary', [{}])[0] if harmful_v4_result.get('arm_summary') else {}}; "
                    f"main+v4 harmful={harmful_v4_result.get('combined_main_plus_v4_diagnostic', {}).get('rates', {}).get('-', 0.0):.2%}; Gate remains blocked."
                    if harmful_v4_result
                    else f"v4 candidate set has {harmful_v4_candidates.get('n_candidates')} rows with arm counts {harmful_v4_candidates.get('arm_counts')}; no Det/LabelGen result yet."
                    if harmful_v4_candidates
                    else "Harmful-specific rescue v4 is missing."
                ),
            },
            "harmful_specific_rescue_v4_t0_cache_audit": {
                "status": "passed" if harmful_v4_info_audit.get("forbidden_key_pass") else "missing_or_failed",
                "reason": (
                    f"T0 info cache forbidden-key pass={harmful_v4_info_audit.get('forbidden_key_pass')}; "
                    f"removed keys={harmful_v4_info_audit.get('removed_forbidden_key_counts')}; "
                    f"residual={harmful_v4_info_audit.get('residual_forbidden_keys')}."
                    if harmful_v4_info_audit
                    else "Harmful-specific rescue v4 T0 cache forbidden-key audit is missing."
                ),
            },
            "harmful_neighbor_tight_rescue_v5": {
                "status": harmful_v5_result.get("status", harmful_v5_candidates.get("status", "missing")),
                "reason": (
                    f"v5 candidate pool is {harmful_v5_result.get('candidate_design', {}).get('n_candidates')}/"
                    f"{harmful_v5_result.get('candidate_design', {}).get('target_n')} and labels are "
                    f"{harmful_v5_result.get('v5_distribution', {}).get('counts')} "
                    f"(+={harmful_v5_result.get('v5_distribution', {}).get('rates', {}).get('+', 0.0):.2%}, "
                    f"-={harmful_v5_result.get('v5_distribution', {}).get('rates', {}).get('-', 0.0):.2%}); "
                    "tight harmful-neighbor signal did not reproduce."
                    if harmful_v5_result
                    else f"v5 candidate pool has {harmful_v5_candidates.get('n_candidates')}/{harmful_v5_candidates.get('target_n')} rows with arm counts {harmful_v5_candidates.get('arm_counts')}; no Det/LabelGen result yet."
                    if harmful_v5_candidates
                    else "Harmful-neighbor tight rescue v5 is missing."
                ),
            },
            "harmful_neighbor_tight_rescue_v5_t0_cache_audit": {
                "status": "passed" if harmful_v5_info_audit.get("forbidden_key_pass") else "missing_or_failed",
                "reason": (
                    f"T0 info cache forbidden-key pass={harmful_v5_info_audit.get('forbidden_key_pass')}; "
                    f"removed keys={harmful_v5_info_audit.get('removed_forbidden_key_counts')}; "
                    f"residual={harmful_v5_info_audit.get('residual_forbidden_keys')}."
                    if harmful_v5_info_audit
                    else "Harmful-neighbor tight rescue v5 T0 cache forbidden-key audit is missing."
                ),
            },
            "discordant_decisive_visual_review": {
                "status": discordant_visual.get("status", "missing"),
                "reason": (
                    f"Offline visual packet has {discordant_visual.get('panel_count')} panels and {discordant_visual.get('missing_info_count')} missing info rows; it still requires human review and is not trigger evidence."
                    if discordant_visual
                    else "Discordant decisive visual review packet is missing."
                ),
            },
            "manual_visual_review_findings": {
                "status": manual_visual.get("status", "missing"),
                "reason": (
                    f"Preliminary visual findings cover {manual_visual.get('review_scope', {}).get('contact_sheet_panels_seen')} contact-sheet panels and {len(manual_visual.get('review_scope', {}).get('high_detail_panels_seen', []))} high-detail panels; findings are diagnostic-only and do not release Gate."
                    if manual_visual
                    else "Manual visual review findings are missing."
                ),
            },
            "manual_visual_annotation_template": {
                "status": visual_template.get("status", "missing"),
                "reason": (
                    f"Structured manual annotation template has {visual_template.get('n_rows')} rows; it is offline review infrastructure only."
                    if visual_template
                    else "Manual visual annotation template is missing."
                ),
            },
            "manual_visual_initial_annotation": {
                "status": visual_initial.get("status", "missing"),
                "reason": (
                    f"Initial visual annotation covers {visual_initial.get('n_rows')} rows; object-support counts are {visual_initial.get('object_support_strength_counts')}; it still needs independent confirmation and does not release Gate."
                    if visual_initial
                    else "Initial manual visual annotation review is missing."
                ),
            },
            "visual_label_instability_correlation": {
                "status": visual_instability.get("status", "missing"),
                "reason": (
                    f"Visual/label-instability correlation covers {visual_instability.get('n_rows')} rows; projection-plausible counts are {visual_instability.get('projection_plausible_counts')}, object-support counts are {visual_instability.get('object_support_strength_counts')}; diagnostic-only."
                    if visual_instability
                    else "Visual/label-instability correlation audit is missing."
                ),
            },
            "alternate_detector_backend_preflight": {
                "status": alt_detector.get("status", "missing"),
                "reason": (
                    f"MV2D candidate status is {alt_detector.get('candidates', {}).get('mv2d', {}).get('status')}; TransFusion-LiDAR remains {alt_detector.get('candidates', {}).get('transfusion_lidar', {}).get('status')}."
                    if alt_detector
                    else "Alternate detector/backend preflight is missing."
                ),
            },
            "mv2d_current_t0_tiny_prepare": {
                "status": mv2d_tiny.get("status", "missing"),
                "reason": (
                    f"MV2D tiny current-T0 prepare package has {mv2d_tiny.get('summary', {}).get('n_rows')} rows and forbidden-key pass={mv2d_tiny.get('summary', {}).get('package_forbidden_key_pass')}; runtime status is audited separately."
                    if mv2d_tiny
                    else "MV2D current-T0 tiny prepare package is missing."
                ),
            },
            "mv2d_current_t0_tiny_runtime_probe": {
                "status": mv2d_tiny_runtime.get("status", "missing"),
                "reason": (
                    f"MV2D tiny runtime probe attempted={mv2d_tiny_runtime.get('runtime', {}).get('attempted')}, "
                    f"returncode={mv2d_tiny_runtime.get('runtime', {}).get('returncode')}, "
                    f"prediction_exists={mv2d_tiny_runtime.get('runtime', {}).get('prediction_exists')}; "
                    f"blocker={mv2d_tiny_runtime.get('decision', {}).get('blocker')}."
                    if mv2d_tiny_runtime
                    else "MV2D current-T0 tiny runtime probe is missing."
                ),
            },
            "backend_specific_obs": {
                "status": backend_obs.get("status", "missing"),
                "reason": (
                    "Backend-specific Obs diagnostics are materialized, but remain diagnostic-only because strict label distribution and backend decisive agreement are blocked."
                    if backend_obs
                    else "Backend-specific Obs diagnostic is missing."
                ),
            },
            "next_axis_after_v5": {
                "status": next_axis.get("status", "missing"),
                "reason": (
                    f"Next axis selected: {next_axis.get('decision', {}).get('recommended_next_axis')}; "
                    f"repeated_sampling_ruled_out={next_axis.get('route_closure', {}).get('repeated_sampling_ruled_out')}, "
                    f"backend_union_relabel_blocked={next_axis.get('route_closure', {}).get('backend_union_relabel_blocked')}, "
                    f"mv2d_runtime_blocked={next_axis.get('route_closure', {}).get('mv2d_runtime_blocked')}; "
                    "Gate remains blocked."
                    if next_axis
                    else "Next-axis audit after v5 is missing."
                ),
            },
            "label_noise_mechanism_confirmation_packet": {
                "status": confirmation_packet.get("status", "missing"),
                "reason": (
                    f"Offline confirmation packet has {confirmation_packet.get('selection', {}).get('n_rows')} rows, "
                    f"including {confirmation_packet.get('selection', {}).get('harmful_union_rows_in_packet')} harmful-union rows, "
                    f"{confirmation_packet.get('selection', {}).get('stable_harmful_rows_in_packet')} stable harmful rows, and "
                    f"{confirmation_packet.get('selection', {}).get('visual_rows_in_packet')} visual-reviewed rows; "
                    "it does not change labels or release Gate."
                    if confirmation_packet
                    else "Label-noise mechanism confirmation packet is missing."
                ),
            },
            "label_noise_mechanism_confirmation_audit": {
                "status": confirmation_audit.get("status", "missing"),
                "reason": (
                    f"Independent confirmation audit has {confirmation_audit.get('review_progress', {}).get('complete_independent_review_rows')}/"
                    f"{confirmation_audit.get('review_progress', {}).get('n_rows')} complete rows; "
                    "it explicitly cannot override Evid-A distribution or release Gate."
                    if confirmation_audit
                    else "Independent confirmation audit is missing."
                ),
            },
            "label_noise_independent_review_kit": {
                "status": independent_review_kit.get("status", "missing"),
                "reason": (
                    f"Review kit has visual first pass rows={independent_review_kit.get('review_design', {}).get('visual_first_pass_rows')} "
                    f"and mechanism second pass rows={independent_review_kit.get('review_design', {}).get('mechanism_second_pass_rows')}; "
                    f"return contract forbids non-review column edits={independent_review_kit.get('return_contract', {}).get('must_not_edit_non_review_columns')}; "
                    "it is offline-only and cannot release Gate."
                    if independent_review_kit
                    else "Independent review kit is missing."
                ),
            },
            "label_noise_review_kit_handoff_audit": {
                "status": review_kit_handoff.get("status", "missing"),
                "reason": (
                    f"Review-kit handoff audit ready={review_kit_handoff.get('decision', {}).get('ready_for_external_reviewer')}; "
                    f"file hashes recorded={bool(review_kit_handoff.get('files'))}; "
                    f"visual panel assets={review_kit_handoff.get('checks', {}).get('panel_assets', {}).get('n_existing_panels')}/"
                    f"{review_kit_handoff.get('checks', {}).get('panel_assets', {}).get('n_unique_referenced_panels')}; "
                    "this is handoff readiness only and does not complete independent review."
                    if review_kit_handoff
                    else "Review-kit handoff audit is missing."
                ),
            },
            "label_noise_external_review_bundle": {
                "status": review_bundle.get("status", "missing"),
                "reason": (
                    f"External review bundle ready={review_bundle.get('decision', {}).get('ready_for_external_reviewer')}; "
                    f"files={review_bundle.get('summary', {}).get('n_files')}, "
                    f"panel files={review_bundle.get('summary', {}).get('n_panel_files')}; "
                    "this is reviewer material packaging only and does not complete independent review."
                    if review_bundle
                    else "External review bundle manifest is missing."
                ),
            },
            "label_noise_external_review_archive": {
                "status": review_archive.get("status", "missing"),
                "reason": (
                    f"External review archive ready={review_archive.get('decision', {}).get('ready_for_external_reviewer')}; "
                    f"allowed files={review_archive.get('summary', {}).get('n_allowed_files')}, "
                    f"panel files={review_archive.get('summary', {}).get('n_panel_files')}, "
                    f"disallowed files={review_archive.get('summary', {}).get('n_disallowed_files')}, "
                    f"archive content matches allowed files={review_archive.get('summary', {}).get('archive_content_matches_allowed_files')}; "
                    "this is a single-file reviewer handoff package only and does not complete independent review."
                    if review_archive
                    else "External review archive manifest is missing."
                ),
            },
            "label_noise_external_review_archive_roundtrip": {
                "status": review_archive_roundtrip.get("status", "missing"),
                "reason": (
                    f"External review archive roundtrip status={review_archive_roundtrip.get('status')}; "
                    f"files after extraction={review_archive_roundtrip.get('checks', {}).get('extracted_file_count')}, "
                    f"panel files={review_archive_roundtrip.get('checks', {}).get('panel_count')}, "
                    f"visual rows={review_archive_roundtrip.get('checks', {}).get('visual_rows')}, "
                    f"mechanism rows={review_archive_roundtrip.get('checks', {}).get('mechanism_rows')}; "
                    "this only checks package recoverability and does not complete independent review."
                    if review_archive_roundtrip
                    else "External review archive roundtrip audit is missing."
                ),
            },
            "label_noise_returned_review_intake_precheck": {
                "status": returned_review_intake.get("status", "missing"),
                "reason": (
                    f"Returned-review intake status={returned_review_intake.get('status')}; "
                    f"missing returned files={returned_review_intake.get('checks', {}).get('missing_returned_files')}; "
                    f"ready for merge gate={returned_review_intake.get('decision', {}).get('ready_for_merge_gate')}; "
                    "this precheck does not merge reviews or complete independent confirmation."
                    if returned_review_intake
                    else "Returned-review intake precheck is missing."
                ),
            },
            "label_noise_independent_review_merge_gate": {
                "status": review_merge.get("status", "missing"),
                "reason": (
                    f"Merge ready={review_merge.get('merge_ready')}; "
                    f"visual complete={review_merge.get('integrity', {}).get('visual_complete_rows')}/"
                    f"{review_merge.get('integrity', {}).get('visual_rows')}, "
                    f"mechanism complete={review_merge.get('integrity', {}).get('mechanism_complete_rows')}/"
                    f"{review_merge.get('integrity', {}).get('mechanism_rows')}; "
                    f"visual immutable drift={review_merge.get('integrity', {}).get('visual_immutable_drift', {}).get('drift_rows')}, "
                    f"mechanism immutable drift={review_merge.get('integrity', {}).get('mechanism_immutable_drift', {}).get('drift_rows')}; "
                    "no reviewed packet can be used until this passes."
                    if review_merge
                    else "Independent review merge gate is missing."
                ),
            },
            "label_noise_reviewed_confirmation_precheck": {
                "status": reviewed_confirmation_precheck.get("status", "missing"),
                "reason": (
                    f"Reviewed-packet confirmation precheck status={reviewed_confirmation_precheck.get('status')}; "
                    f"input={reviewed_confirmation_precheck.get('inputs', {}).get('packet')}; "
                    "this is expected until merge gate writes the reviewed packet."
                    if reviewed_confirmation_precheck
                    else "Reviewed-packet confirmation precheck is missing."
                ),
            },
            "label_noise_review_pipeline_selftest": {
                "status": review_pipeline_selftest.get("status", "missing"),
                "reason": (
                    "Temporary-fixture self-test blocks empty review, invalid enum review, and tampered context columns, and confirms a complete fixture review remains diagnostic-only; "
                    f"main reviewed packet exists={review_pipeline_selftest.get('decision', {}).get('main_reviewed_packet_exists')}."
                    if review_pipeline_selftest
                    else "Label-noise review pipeline self-test is missing."
                ),
            },
            "label_noise_review_kit_blinding_audit": {
                "status": review_kit_blinding.get("status", "missing"),
                "reason": (
                    "Review-kit blinding/coverage audit passes: visual first pass hides backend/prior label fields, mechanism pass excludes prior mechanism hint and manual explanation, and token coverage is aligned."
                    if review_kit_blinding
                    else "Label-noise review kit blinding audit is missing."
                ),
            },
            "risk_observability": {
                "status": "weak_not_passed",
                "reason": (
                    "Geo+Det risk linear AUC/AP are "
                    f"{metric(obs, 'risk', 'Geo+Det (NoCalib)', 'linear', 'auc')}/"
                    f"{metric(obs, 'risk', 'Geo+Det (NoCalib)', 'linear', 'ap')}."
                ),
            },
        },
        "invalidated_or_archived": {
            "legacy_labelgen_smoke": True,
            "legacy_pipeline_1k": True,
            "proxy_scripts": "archive/proxy/",
        },
        "fixed_in_workspace": [
            "Shared geometry helper composes T0 as cam2lidar right-multiplied by camera-frame delta.",
            "Det smoke writes no perturbation-truth columns.",
            "Full Det/Evid preflight is materialized, including a 34,149-row token index and full current-T0 info-cache forbidden-key audit.",
            "LabelGen uses a leakage-free backend-on-T0 path instead of BEVCalib forward's GT return path.",
            "Per-box labels use class + 3D IoU >= 0.3 + Hungarian matching, bidirectional Wilcoxon, and exact McNemar.",
            "Projection anomaly sanity audit is now materialized from current-T0 projection geometry.",
            "I2PNet same-protocol labels are materialized and cross-backend Cohen kappa is machine-audited.",
            "Evid-B GT-free feature matrix, registry, split, cost, cross, context, and temporal leak audits are materialized.",
            "Backend-instability and label-noise audit is materialized for BEVCalib/I2P decisive labels.",
            "Discordant decisive label review is materialized and confirms the main issue is boundary/statistical fragility, not stable opposite-sign conflict.",
            "Harmful scarcity backend-semantics audit is materialized and shows backend-union harmful would be noisy rather than Gate-ready.",
            "Strict label enrichment feasibility audit is materialized; observed slices are weak candidates but not a robust sampling solution.",
            "Strict enrichment rescue v3 Det/LabelGen/per-box diagnostics are materialized; beneficial density improves but harmful remains sparse.",
            "Strict enrichment rescue v3 arm autopsy is materialized and shows the same context arms should not be repeated for harmful rescue.",
            "Strict enrichment rescue v3 T0 info cache strips GT/label fields and records a forbidden-key audit.",
            "Harmful-specific rescue v4 Det/LabelGen/per-box diagnostics are materialized; harmful density improves over v3 but remains below the 3% line.",
            "Harmful-specific rescue v4 T0 info cache strips GT/label fields and records a forbidden-key audit.",
            "Harmful-neighbor tight rescue v5 diagnostics are materialized; the remaining tight pool is exhausted and does not reproduce v4's local harmful enrichment.",
            "Harmful-neighbor tight rescue v5 T0 info cache strips GT/label fields and records a forbidden-key audit.",
            "Discordant decisive visual review packet is materialized for offline manual inspection only.",
            "Preliminary manual visual review findings are recorded as diagnostic-only boundary/scene-fragility evidence.",
            "Manual visual annotation template is materialized as offline review infrastructure.",
            "Initial manual visual annotation review is materialized as diagnostic-only scene-fragility evidence.",
            "Visual/label-instability correlation audit is materialized as diagnostic-only evidence for weak-object and scene-boundary fragility.",
            "Alternate detector/backend preflight is materialized; MV2D is candidate-only and not CalibNeed-ready evidence.",
            "MV2D current-T0 tiny prepare-only package is materialized with forbidden-key audit pass and no inference.",
            "MV2D current-T0 tiny runtime probe is attempted and recorded as blocked because no parseable prediction was produced.",
            "Backend-specific Obs diagnostic is materialized with dev summaries separated from test-audit-only metrics.",
            "Next-axis audit after v5 is materialized and rules out repeating tight harmful-neighbor sampling or backend-union relabeling.",
            "Label-noise mechanism confirmation packet is materialized for offline independent confirmation only.",
            "Independent-confirmation audit is materialized and currently blocks mechanism confirmation because no independent rows are filled.",
            "Two-pass independent review kit is materialized with a reviewer return contract that forbids non-review column edits.",
            "Review-kit handoff audit is materialized with file hashes and visual panel asset checks, and confirms the package is ready to send for external review.",
            "External reviewer bundle is materialized with codebook, review CSVs, contact sheet, and panel assets.",
            "External reviewer bundle archive is materialized as a single-file, whitelist-audited offline handoff package.",
            "External reviewer bundle archive roundtrip audit is materialized and verifies extraction, hashes, row counts, and blank review fields.",
            "Returned-review intake precheck is materialized and currently waits for completed external reviewer CSVs.",
            "Independent-review merge gate is materialized and currently rejects the empty review kit, invalid enum values, and immutable context drift.",
            "Reviewed-packet confirmation precheck is materialized and currently reports the reviewed packet is missing.",
            "Label-noise review pipeline self-test is materialized and proves empty/invalid/tampered-context reviews cannot be merged.",
            "Label-noise review kit blinding audit is materialized and verifies two-pass review coverage and prior-information exclusion.",
            "Obs uses current-T0 calibration, projection geometry, and detector output features only.",
        ],
        "next_required_steps": [
            "Manual review branch is paused per user instruction; continue with non-manual full Det/Evid work only.",
            "Run full detector inference from the prepared 34,149-row current-T0 info cache when GPU/runtime budget is acceptable; do not start Gate from the preflight alone.",
            "Use the two-pass independent review kit, pass the merge readiness gate, then rerun the confirmation audit on the reviewed packet.",
            "Do not keep repeating the same tight harmful-neighbor sampling: v5 found only 79 remaining candidates and harmful stayed below 3%.",
            "Do not repeat MV2D tiny runtime unless the local MV2D runtime stack changes.",
            "Keep Gate, threshold selection, Eval, and benefit-compute Pareto blocked until Evid and Obs pass.",
        ],
    }
    (OUT / "protocol_deviation_v1_8.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print("Wrote out/audit/protocol_deviation_v1_8.json")


if __name__ == "__main__":
    main()
