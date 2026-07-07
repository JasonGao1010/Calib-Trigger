# Next Axis After v5 Audit

- status: next_axis_selected_label_noise_mechanism
- first hard blocker: 1 Evid-A strict per-box labels
- main labels: +=87/3000 (2.90%), -=45/3000 (1.50%)
- repeated tight harmful-neighbor sampling ruled out: True
- MV2D runtime blocked: True

## Decision

The next protocol-safe axis is label-noise mechanism and independent confirmation. This does not change labels, does not train Gate, and does not release the protocol blocker.

## Axis Rank

- label_noise_mechanism_and_independent_confirmation: next
- new_gt_free_evidence_source_design: secondary
- alternate_detector_or_backend: blocked_until_runtime_changes
- repeat_tight_harmful_neighbor_sampling: do_not_repeat
- backend_union_relabel: forbidden
