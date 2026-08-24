# CalibNeed Artifact Index

## Canonical Docs

- `README.md`: master narrative and current status.
- `docs/task.md`: task definition and online action boundary.
- `docs/bound.md`: allowed/forbidden information boundary.
- `docs/claim.md`: allowed and forbidden claim map.
- `docs/plan.md`: execution route and current blockers.
- `docs/protocol/CalibNeed_route_protocol_v1.8.tex`: protocol source.

## Current Evidence Status

| Area | Artifact | Status | Use |
|------|----------|--------|-----|
| Gov | `out/gov/rep.json`, `out/gov/audit.md` | repaired with open research blockers | governance only |
| Perturb | `out/perturb/manifest.csv`, `out/perturb/report.json` | usable | FRONT static-offset perturbation construction |
| Det | `out/det/smoke_pred.parquet`, `out/det/smoke_manifest.json` | usable smoke cache | current-T0 detector predictions, no perturbation-truth columns |
| Det | `out/det/lidar_control_pred.parquet`, `out/det/lidar_control_report.json` | usable control | TransFusion-LiDAR control on the same 500 current-T0 smoke samples |
| Det | `out/det/ref_pred.parquet`, `out/det/ref_report.json` | usable baseline | reference/no-perturb BEVFusion cache for natural-variation baseline |
| Det | `out/det/paired_sensitivity_pred.parquet`, `out/det/paired_sensitivity_report.json` | usable paired audit | 125 base samples x 4 perturbation levels |
| Det | `out/det/sensitivity_report.json` | passed | paired mean-score detector sensitivity |
| Det | `out/det/t0_1500_pred.parquet`, `out/det/t0_1500_manifest.json` | usable expanded cache | 1500 current-T0 BEVFusion predictions for LabelGen expansion |
| Det | `out/det/targeted_harmful_pred.parquet`, `out/det/targeted_harmful_manifest.json` | usable rescue cache | targeted harmful-evidence expansion detector cache |
| Det | `out/det/t0_3000_pred.parquet`, `out/det/t0_3000_manifest.json` | combined rescue cache | 3000 combined detector cache for Obs |
| Det | `out/det/full_det_token_index.csv`, `out/det/full_det_evid_preflight_v1_8.json`, `out/det/full_det_T0_forbidden_key_audit.json` | full Det preflight ready / detector pending | 34,149-row token index and current-T0 info cache are ready; full BEVFusion inference has not been run |
| Det | `out/det/mv2d_current_t0_tiny/report.json`, `out/det/mv2d_current_t0_tiny/input_contract_audit.csv` | prepare-only diagnostic | 8-row MV2D current-T0 package; no inference; forbidden-key audit passes |
| Det | `out/det/mv2d_current_t0_tiny/runtime_probe_report.json`, `out/det/mv2d_current_t0_tiny/runtime/mv2d_current_t0_tiny_inference.log` | runtime diagnostic blocked | MV2D tiny runtime was attempted in `calibguard-mv2d`; no prediction was produced before timeout |
| LabelGen | `out/labelgen/full_report.json`, `out/labelgen/calib_results.jsonl` | backend T0 cache ready | leakage-free `Tb` generated from BEVCalib backend |
| LabelGen | `out/labelgen/perbox_report.json`, `out/labelgen/perbox_labels.csv` | strict labels ready | combined 3000: `0=2302, U=566, +=87, -=45`; `+/-` sparse for Gate |
| LabelGen | `out/labelgen/label_audit.json`, `out/labelgen/label_audit.md` | distribution audit | v1.8 label distribution, level/reason/n_paired diagnostics |
| LabelGen | `out/labelgen/label_protocol_audit.json`, `out/labelgen/label_protocol_audit.md` | protocol audit | p-threshold sensitivity, effect-only ablation, temporal consistency, cross-backend consistency, manual review packet |
| LabelGen | `out/labelgen/projection_anomaly_audit.json`, `out/labelgen/projection_anomaly_scores.csv` | sanity audit | projection anomaly top-5% label sanity check |
| LabelGen | `out/labelgen/cross_backend_readiness_audit.json`, `out/labelgen/cross_backend_readiness_audit.md` | consistency audit | I2P same-protocol labels exist; all-label Cohen kappa `0.517 > 0.2` |
| LabelGen | `out/labelgen/label_distribution_autopsy.json`, `out/labelgen/label_distribution_autopsy.md` | diagnostic audit | harmful shortage autopsy; diagnostic-only, no trigger training or threshold selection |
| LabelGen | `out/labelgen/harmful_rescue_candidates_v2.csv`, `out/labelgen/harmful_rescue_candidates_v2_report.json` | diagnostic candidate set | harmful-neighbor / backend-instability / mid-density rescue design |
| Det | `out/det/harmful_rescue_v2_pred.parquet`, `out/det/harmful_rescue_v2_manifest.json` | diagnostic rescue cache | 1500 current-T0 BEVFusion predictions for harmful-scarce rescue v2 |
| LabelGen | `out/labelgen/harmful_rescue_v2_full_report.json`, `out/labelgen/harmful_rescue_v2_calib_results.jsonl` | diagnostic backend cache | leakage-free BEVCalib `Tb` for rescue v2 |
| LabelGen | `out/labelgen/harmful_rescue_v2_perbox_labels.csv`, `out/labelgen/harmful_rescue_v2_perbox_report.json` | diagnostic labels | rescue v2: `0=1349, U=63, +=61, -=27`; harmful still below 3% |
| LabelGen | `out/labelgen/backend_instability_label_noise_audit.json`, `out/labelgen/backend_instability_label_noise_audit.md` | diagnostic audit | BEVCalib/I2P decisive labels are unstable; stable same-sign decisive `+14/-6` |
| LabelGen | `out/labelgen/backend_instability_discordant_review.csv` | review packet | discordant decisive samples for manual label-noise/backend-instability review |
| LabelGen | `out/labelgen/discordant_decisive_label_review.json`, `out/labelgen/discordant_decisive_label_review.md` | diagnostic audit | discordant decisive breakdown: 2-of-3 fragility dominates, opposite sign is rare |
| LabelGen | `out/labelgen/discordant_decisive_label_review_classified.csv`, `out/labelgen/discordant_decisive_label_review_packet.csv` | review packet | classified discordant decisive rows and representative samples |
| LabelGen | `out/labelgen/harmful_scarcity_backend_semantics_audit.json`, `out/labelgen/harmful_scarcity_backend_semantics_rows.csv` | diagnostic audit | harmful union reaches 93 but stable same-sign harmful is only 6; no relabel/Gate release |
| LabelGen | `out/labelgen/strict_label_enrichment_feasibility_audit.json`, `out/labelgen/strict_label_enrichment_feasibility_slices.csv` | diagnostic audit | 6 weak point-estimate enrichment slices, 0 robust candidates; no sampling-solution claim |
| LabelGen | `out/labelgen/strict_enrichment_rescue_candidates_v3.csv`, `out/labelgen/strict_enrichment_rescue_candidates_v3_report.json` | diagnostic candidate set | 800 diagnostic candidates from weak enrichment slices; later Det/LabelGen result did not solve harmful scarcity |
| Det | `out/det/strict_enrichment_rescue_v3_T0_forbidden_key_audit.json` | passed cache audit | v3 current-T0 info cache stripped GT/label fields before detector use |
| Det | `out/det/strict_enrichment_rescue_v3_pred.parquet`, `out/det/strict_enrichment_rescue_v3_manifest.json` | diagnostic detector cache | 800 current-T0 BEVFusion predictions for strict enrichment rescue v3 |
| LabelGen | `out/labelgen/strict_enrichment_rescue_v3_full_report.json`, `out/labelgen/strict_enrichment_rescue_v3_calib_results.jsonl` | diagnostic backend cache | leakage-free BEVCalib `Tb` for rescue v3 |
| LabelGen | `out/labelgen/strict_enrichment_rescue_v3_perbox_labels.csv`, `out/labelgen/strict_enrichment_rescue_v3_perbox_report.json`, `out/labelgen/strict_enrichment_rescue_v3_result_audit.json` | beneficial enriched / harmful blocked | v3: `0=722, U=36, +=36, -=6`; beneficial 4.50%, harmful 0.75%; no Gate release |
| LabelGen | `out/labelgen/strict_enrichment_rescue_v3_arm_autopsy.json`, `out/labelgen/strict_enrichment_rescue_v3_arm_autopsy.md` | diagnostic autopsy | no v3 arm reaches harmful 3%; do not repeat same context arms as harmful rescue |
| LabelGen | `out/labelgen/harmful_specific_rescue_candidates_v4.csv`, `out/labelgen/harmful_specific_rescue_candidates_v4_report.json` | diagnostic candidate set | 800 harmful-specific candidates after v3; stable anchors scarce, mild/rain-night dominates |
| Det | `out/det/harmful_specific_rescue_v4_T0_forbidden_key_audit.json` | passed cache audit | v4 current-T0 info cache stripped GT/label fields before detector use |
| Det | `out/det/harmful_specific_rescue_v4_pred.parquet`, `out/det/harmful_specific_rescue_v4_manifest.json` | diagnostic detector cache | 800 current-T0 BEVFusion predictions for harmful-specific rescue v4 |
| LabelGen | `out/labelgen/harmful_specific_rescue_v4_full_report.json`, `out/labelgen/harmful_specific_rescue_v4_calib_results.jsonl` | diagnostic backend cache | leakage-free BEVCalib `Tb` for rescue v4 |
| LabelGen | `out/labelgen/harmful_specific_rescue_v4_perbox_labels.csv`, `out/labelgen/harmful_specific_rescue_v4_perbox_report.json`, `out/labelgen/harmful_specific_rescue_v4_result_audit.json` | harmful improved / still blocked | v4: `0=701, U=59, +=22, -=18`; harmful 2.25%; best arm `any_harmful_neighbor_tight` reaches 3.24% locally |
| LabelGen | `out/labelgen/harmful_neighbor_tight_rescue_candidates_v5.csv`, `out/labelgen/harmful_neighbor_tight_rescue_candidates_v5_report.json` | exhausted diagnostic candidate set | only 79/800 tight harmful-neighbor candidates remain after prior labeled batches |
| Det | `out/det/harmful_neighbor_tight_rescue_v5_T0_forbidden_key_audit.json`, `out/det/harmful_neighbor_tight_rescue_v5_pred.parquet`, `out/det/harmful_neighbor_tight_rescue_v5_manifest.json` | diagnostic detector cache | 79 current-T0 BEVFusion predictions; forbidden-key audit passes |
| LabelGen | `out/labelgen/harmful_neighbor_tight_rescue_v5_full_report.json`, `out/labelgen/harmful_neighbor_tight_rescue_v5_calib_results.jsonl` | diagnostic backend cache | leakage-free BEVCalib `Tb` for rescue v5 |
| LabelGen | `out/labelgen/harmful_neighbor_tight_rescue_v5_perbox_labels.csv`, `out/labelgen/harmful_neighbor_tight_rescue_v5_perbox_report.json`, `out/labelgen/harmful_neighbor_tight_rescue_v5_result_audit.json` | exhausted / not reproduced | v5: `0=74, +=3, U=1, -=1`; harmful 1.27%; v4 local signal did not reproduce |
| LabelGen | `out/labelgen/next_axis_after_v5_audit.json`, `out/labelgen/next_axis_after_v5_audit.md` | route decision audit | rules out repeated tight harmful-neighbor sampling and backend-union relabeling; selects label-noise mechanism / independent confirmation |
| LabelGen | `out/labelgen/label_noise_mechanism_confirmation_packet.csv`, `out/labelgen/label_noise_mechanism_confirmation_packet_audit.json` | offline confirmation packet | 131 rows for independent mechanism review; no label changes, online features, threshold selection, or Gate release |
| LabelGen | `out/labelgen/label_noise_mechanism_confirmation_audit.json`, `out/labelgen/label_noise_mechanism_confirmation_audit.md` | independent-confirmation gate | 0/131 rows complete; blocks mechanism-confirmed wording until independent fields are filled |
| LabelGen | `out/labelgen/independent_review_kit/review_kit_manifest.json`, `out/labelgen/independent_review_kit/reviewer_codebook.md`, `out/labelgen/independent_review_kit/visual_first_pass_blinded.csv`, `out/labelgen/independent_review_kit/mechanism_second_pass_adjudication.csv` | two-pass independent review kit | 40-row visual blinded pass and 131-row mechanism adjudication pass; return contract allows only independent review fields to be edited |
| LabelGen | `out/labelgen/independent_review_kit/review_kit_blinding_audit.json`, `out/labelgen/independent_review_kit/review_kit_blinding_audit.md` | blinding and coverage audit | visual pass hides backend/prior fields; mechanism pass excludes prior mechanism hint and manual explanation |
| LabelGen | `out/labelgen/independent_review_kit/review_kit_handoff_audit.json`, `out/labelgen/independent_review_kit/review_kit_handoff_audit.md` | handoff audit | records hashes for codebook, review CSVs, audits, and 40 visual panel assets; ready to send, not review completion |
| LabelGen | `out/labelgen/independent_review_kit/external_reviewer_bundle/`, `out/labelgen/independent_review_kit/external_reviewer_bundle/bundle_manifest.json` | external review bundle | reviewer-facing copy of codebook, review CSVs, contact sheet, and 40 panel assets; not review completion |
| LabelGen | `out/labelgen/independent_review_kit/external_reviewer_bundle.tar.gz`, `out/labelgen/independent_review_kit/external_reviewer_bundle_archive_manifest.json` | external review archive | single-file reviewer handoff package with whitelist audit; not review completion |
| LabelGen | `out/labelgen/independent_review_kit/external_reviewer_bundle_archive_roundtrip_audit.json`, `out/labelgen/independent_review_kit/external_reviewer_bundle_archive_roundtrip_audit.md` | archive roundtrip audit | extracts the reviewer archive and verifies member list, hashes, row counts, panels, and blank review fields; not review completion |
| LabelGen | `out/labelgen/independent_review_kit/returned_review_intake_precheck.json`, `out/labelgen/independent_review_kit/returned_review_intake_precheck.md` | returned review intake precheck | validates returned reviewer CSVs before merge; currently awaiting returned files |
| LabelGen | `out/labelgen/independent_review_kit/merge_readiness_audit.json`, `out/labelgen/independent_review_kit/merge_readiness_audit.md` | merge gate | rejects incomplete review kit, invalid enum values, token drift, and immutable context drift; currently 0/40 visual and 0/131 mechanism rows complete |
| LabelGen | `out/labelgen/independent_review_kit/reviewed_confirmation_precheck.json`, `out/labelgen/independent_review_kit/reviewed_confirmation_precheck.md` | reviewed-packet precheck | confirmation audit now supports `--packet`; current reviewed packet is missing |
| LabelGen | `out/labelgen/independent_review_kit/review_pipeline_selftest.json`, `out/labelgen/independent_review_kit/review_pipeline_selftest.md` | review gate self-test | temporary-fixture test blocks empty/invalid reviews and keeps complete fixture confirmation diagnostic-only |
| LabelGen | `out/labelgen/discordant_decisive_visual_review/report.json`, `out/labelgen/discordant_decisive_visual_review/contact_sheet.png` | diagnostic visual packet | 40 representative discordant decisive samples with CAM_FRONT + current-T0 LiDAR projection for offline manual review |
| LabelGen | `out/labelgen/discordant_decisive_visual_review/manual_visual_review_findings.json`, `out/labelgen/discordant_decisive_visual_review/manual_visual_review_findings.md` | diagnostic visual findings | preliminary manual review: no obvious global projection failure; likely weak-object/occlusion/scene-boundary fragility |
| LabelGen | `out/labelgen/discordant_decisive_visual_review/manual_annotation_template.csv`, `out/labelgen/discordant_decisive_visual_review/manual_annotation_template_report.json` | diagnostic annotation template | structured 40-row sheet for offline human panel review |
| LabelGen | `out/labelgen/discordant_decisive_visual_review/manual_annotation_initial_review.csv`, `out/labelgen/discordant_decisive_visual_review/manual_annotation_initial_review_report.json` | diagnostic annotation pass | initial 40-row visual annotation; weak object support dominates; independent confirmation still needed |
| LabelGen | `out/labelgen/discordant_decisive_visual_review/visual_label_instability_correlation_report.json`, `out/labelgen/discordant_decisive_visual_review/visual_label_instability_correlation.csv` | diagnostic visual-label audit | 40-row cross-audit: coarse projection plausible, weak object support dominates; not online evidence |
| Evid-B | `out/evid/x.csv`, `out/evid/q.csv`, `out/evid/c.csv` | materialized label-blocked | GT-free feature matrix, quality table, and cost table for 3000 samples |
| Evid-B | `out/evid/reg.csv`, `out/evid/leak.csv`, `out/evid/leak_temporal.csv` | materialized label-blocked | feature registry and leakage audits; no label/Tb/delta/post-calibration features |
| Evid-B | `out/evid/split.csv`, `out/evid/rep.json`, `out/evid/audit.md` | materialized label-blocked | scene-disjoint split and machine audit; artifact gate passed but label distribution blocks Gate |
| Evid-B | `out/evid/tmp_drift.csv`, `out/evid/tmp_trend.csv`, `out/evid/tmp_spike.csv`, `out/evid/tmp_window_stat.csv` | materialized | past-only temporal evidence tables |
| Evid-B | `out/evid/cross_overlap.csv`, `out/evid/cross_calib.csv`, `out/evid/cross_lidar_spatial.csv`, `out/evid/ctx_scene_label.csv` | materialized | cross-source and context evidence tables |
| I2P | `out/i2p/calibneed_i2p_split_report.json`, `out/i2p/calibneed_i2p_split_manifest.csv` | ready-to-run preflight | CalibNeed T0-compensated I2PNet split for same 3000 samples |
| I2P | `out/labelgen/i2p_calib_results.jsonl`, `out/labelgen/i2p_calib_results_report.json` | ready | parsed I2PNet backend `Tb` rows for the same 3000 samples |
| I2P | `out/labelgen/i2p_perbox_labels.csv`, `out/labelgen/i2p_perbox_report.json` | strict labels ready | I2P 3000 labels: `0=2282, U=589, +=75, -=54` |
| LabelGen | `out/labelgen/manual_review_candidates.csv` | review packet | high-gain, high-loss, edge-significant, and mixed/weak label candidates |
| LabelGen | `out/labelgen/label_rescue_report.json`, `out/labelgen/label_rescue_report.md` | rescue audit | 1500 + targeted harmful expansion did not pass distribution gate |
| LabelGen | `out/labelgen/smoke_report.json` | superseded | legacy smoke report, not current evidence |
| Audit | `out/audit/alternate_detector_backend_preflight.json`, `out/audit/alternate_detector_backend_preflight.md` | diagnostic preflight | MV2D is candidate detector diagnostic but not CalibNeed-ready; LiDAR-only remains control-only |
| Obs | `out/obs/smoke_report.json` | weak / not passed | 3000-sample NoCalib weak signal, `gate_ready=false` |
| Obs | `out/obs/backend_specific_obs_diagnostic.json`, `out/obs/backend_specific_obs_diagnostic.md` | diagnostic only | backend-specific observability from Evid-B features; dev summaries separated from test audit |
| Obs | `out/obs/pipeline_1k_report.json` | archived proxy invalid | not mainline evidence |
| Audit | `out/audit/protocol_execution_v1_8.json`, `out/audit/protocol_execution_v1_8.md` | current route audit | protocol-order status from Gov through Paper/Bank/D2 |

## Archived Proxy

- `archive/proxy/run_labelgen_smoke.py`: old candidate-cache proxy; not v1.8 evidence.
- `archive/proxy/run_pipeline_1k.py`: old approximate-label pipeline; not v1.8 evidence.

## Next Required Artifacts

1. Resolve strict LabelGen distribution after 3000 labels: BEVCalib main table still has `+=87/3000 = 2.90%` and `-=45/3000 = 1.50%`; v3 does not change that main table.
1a. Manual review is paused for now; the non-manual full Det/Evid branch has advanced to a 34,149-row token index and full current-T0 info cache with forbidden-key audit pass. Full BEVFusion inference is still pending and must not be treated as full detector evidence yet.
2. v3 diagnostic rescue improved beneficial density but failed harmful density: diagnostic main+v3 gives `+=123/3800 = 3.24%`, `-=51/3800 = 1.34%`.
3. v4 harmful-specific rescue improved harmful density to `18/800 = 2.25%`, but still fails the 3% line; only the `any_harmful_neighbor_tight` sub-arm is locally promising at `8/247 = 3.24%`.
4. v5 tighter harmful-neighbor diagnostic found only 79 remaining candidates and did not reproduce the v4 local signal: `-=1/79 = 1.27%`.
5. v5 后下一证据轴审计已选择 label-noise mechanism / independent confirmation；不要继续重复 tight harmful-neighbor sampling，也不要用 backend union 重标。
6. 当前独立确认 packet 已有 131 行，但 independent-confirmation audit 显示 `0/131` 行完成；review kit codebook/manifest 已写明 return contract，blinding/coverage audit 只证明复核入口无明显先验泄漏，handoff audit、external reviewer bundle、bundle archive 和 archive roundtrip audit 只证明交付包版本一致、40 张视觉 panel assets 存在、可发送且可解包，returned-review intake precheck 只证明返回物会在 merge 前验收，review pipeline self-test 只证明空/非法/上下文漂移复核会被挡住，这些都不等于真实复核完成。下一步使用 two-pass review kit 先做 40 行视觉盲审，再做 131 行机制判读，通过 returned-review intake precheck 和 merge gate 后，用 `--packet out/labelgen/label_noise_mechanism_confirmation_packet_reviewed.csv` 重跑 confirmation audit。
7. Do not repeat MV2D tiny runtime unless the local MV2D runtime stack changes; the current attempt timed out without prediction and remains diagnostic-only.
8. Keep Gate / threshold selection / Eval blocked until Evid-A label distribution and Obs evidence are strong enough.
