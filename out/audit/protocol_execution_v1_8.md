# CalibNeed v1.8 Protocol Execution Audit

Verdict: cannot legally complete the full v1.8 route yet.

First hard blocker: 1 Evid-A strict per-box labels

| Stage | Verdict | Evidence | Blockers |
|---|---|---|---|
| 0 Gov | usable_with_open_blockers | docs/task.md<br>docs/bound.md<br>docs/claim.md<br>docs/plan.md<br>out/gov/rep.json | - |
| Perturb | usable | out/perturb/manifest.csv<br>out/perturb/report.json<br>out/perturb/audit.md | - |
| 2 Det current-T0 cache | usable_smoke | out/det/smoke_pred.parquet<br>out/det/smoke_manifest.json | - |
| 2 Det sensitivity | passed | out/det/sensitivity_report.json | - |
| 1 Evid-A LabelGen backend | usable_smoke | out/labelgen/full_report.json<br>out/labelgen/calib_results.jsonl | - |
| 1 Evid-A strict per-box labels | usable_sparse | out/labelgen/perbox_report.json<br>out/labelgen/perbox_labels.csv<br>out/labelgen/label_audit.json<br>out/labelgen/label_protocol_audit.json | beneficial rate 2.90% is below 3%<br>harmful rate 1.50% is below 3% |
| 1 Evid-B online evidence | materialized_label_blocked | out/evid/x.csv<br>out/evid/reg.csv<br>out/evid/split.csv<br>out/evid/c.csv<br>out/evid/leak.csv<br>out/evid/leak_temporal.csv<br>out/evid/rep.json<br>out/evid/audit.md | beneficial rate 2.90% is below 3%<br>harmful rate 1.50% is below 3% |
| 3 Obs | signal_weak_not_passed | out/obs/smoke_report.json | beneficial rate 2.90% is below 3%<br>harmful rate 1.50% is below 3% |
| 4 Base | blocked | - | Base requires Det sensitivity and stronger/full evidence to pass first |
| 5 Gate | blocked | - | Gate training is not legal while gate_ready=false and +/- labels are sparse |
| 6 Eval | blocked | - | Eval requires trained trigger, dev-only thresholds, baselines, and cost table |
| 7 Abl | blocked | - | Abl requires a trained/evaluated trigger |
| 8 Paper | blocked | - | Paper method claims require Gate + Eval + Abl evidence |
| Bank | blocked | - | Bank is explicitly allowed only after Eval mainline succeeds |
| D2 | blocked | - | D2 is explicitly allowed only after Eval or Bank has strong results |
