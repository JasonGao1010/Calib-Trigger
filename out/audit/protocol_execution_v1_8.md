# CalibNeed v1.8 Protocol Execution Audit

Verdict: cannot legally complete the full v1.8 route yet.

First hard blocker: 2 Det sensitivity

| Stage | Verdict | Evidence | Blockers |
|---|---|---|---|
| 0 Gov | usable_with_open_blockers | docs/task.md<br>docs/bound.md<br>docs/claim.md<br>docs/plan.md<br>out/gov/rep.json | - |
| Perturb | usable | out/perturb/manifest.csv<br>out/perturb/report.json<br>out/perturb/audit.md | - |
| 2 Det current-T0 cache | usable_smoke | out/det/smoke_pred.parquet<br>out/det/smoke_manifest.json | - |
| 2 Det sensitivity | not_passed | out/det/sensitivity_report.json | No natural-variation baseline is available, so the 2x-natural-variation criterion cannot be evaluated.<br>No LiDAR-only detector control is available.<br>Monotonic degradation is required by the protocol and must be true for a pass. |
| 1 Evid-A LabelGen backend | usable_smoke | out/labelgen/full_report.json<br>out/labelgen/calib_results.jsonl | - |
| 1 Evid-A strict per-box labels | usable_sparse | out/labelgen/perbox_report.json<br>out/labelgen/perbox_labels.csv | beneficial/harmful rates are below the v1.8 pre-Obs target: +=11/500 (2.20%), -=11/500 (2.20%) |
| 1 Evid-B online evidence | partial_smoke | out/obs/smoke_report.json | full feature universe, feature registry, split table, cost table, and temporal leak audit are not materialized in this workspace |
| 3 Obs | sparse_benefit_signal | out/obs/smoke_report.json | Benefit positives are sparse, so this is not enough for Gate training or threshold selection. |
| 4 Base | blocked | - | Base requires Det sensitivity and stronger/full evidence to pass first |
| 5 Gate | blocked | - | Gate training is not legal while gate_ready=false and +/- labels are sparse |
| 6 Eval | blocked | - | Eval requires trained trigger, dev-only thresholds, baselines, and cost table |
| 7 Abl | blocked | - | Abl requires a trained/evaluated trigger |
| 8 Paper | blocked | - | Paper method claims require Gate + Eval + Abl evidence |
| Bank | blocked | - | Bank is explicitly allowed only after Eval mainline succeeds |
| D2 | blocked | - | D2 is explicitly allowed only after Eval or Bank has strong results |
