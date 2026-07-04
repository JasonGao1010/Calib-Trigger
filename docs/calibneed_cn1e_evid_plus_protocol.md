# CN-1E Evid+ Evidence Protocol

CN-1E defines the evidence universe for CalibNeed. Its purpose is feature construction under a strict online boundary, not trigger training.

## Research Judgment

CN-2 shows that the first weak feature set is insufficient: held-out beneficial-vs-no-risk AUC upper bound is 0.538372, `feature_sufficient_ready=false`, and `gate_ready=false`.

CN-1E therefore expands evidence while keeping three constraints:

- information must be visible before calibration
- information must be GT-free
- feature cost must be lower than, or staged before, calibration cost

## Evidence Universe

CalibNeed evidence is grouped as:

```text
geo, sup, det, unc, tmp, cam, nil
```

Each feature must record:

```text
feature_name
group
source
time_boundary
pre_calib
gt_free
cost_layer
leakage_risk
causal_position
materialization_status
```

## Hard Boundaries

Allowed sources include current image, current LiDAR, current detector output, current projection support, uncertainty, temporal consistency, multi-camera consistency and online metadata.

Forbidden executable inputs include GT, offline labels, post-calibration outcome, candidate calibration output, oracle source/rank and held-out-derived features.

## Cost Layers

| layer | short | role |
| --- | --- | --- |
| lightweight | `lite` | quick screening |
| medium | `mid` | main low-cost evidence |
| rich | `rich` | hard cases only |
| temporal | `temp` | persistence and drift |
| stable-nil | `nil` | no-need evidence |

If a feature costs close to calibration, it belongs in a staged hard-case route rather than the first trigger pass.

## Evidence Priorities

- `geo`: projection validity, OOB ratio, depth support, sparsity and border density.
- `sup`: support strength, support entropy and support conflict.
- `det`: detector score, box, class and confidence statistics under current calibration.
- `unc`: score entropy, jitter and confidence-support gap.
- `tmp`: pre-calibration support drift, projection drift and temporal persistence.
- `cam`: front/non-front support, camera disagreement and single-camera anomaly.
- `nil`: stable no-need evidence for reducing no-risk calibration calls.

## Readiness Criteria

CN-1E is ready for trigger training only if:

- feature registry is complete
- blocking leakage is 0
- `geo / det / unc / tmp / nil` are no longer missing as evidence families
- `sup / cam` are support/conflict signals rather than availability flags
- development split shows feature sufficiency
- held-out remains audit-only

The current state does not satisfy these criteria.
