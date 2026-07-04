# CalibNeed Claim-Evidence Map

## Claim 1

Online calibration should not be blindly triggered because it costs compute and can be unnecessary or harmful.

Needed evidence:

- calibrate-all cost
- calibrate-all beneficial / harmful / no-risk composition
- examples where calibration produces no downstream gain
- examples where calibration harms downstream performance

Current status: not yet a complete main-table claim.

## Claim 2

GT-free pre-calibration evidence contains signal about whether calibration is needed.

Current evidence:

- CN-1 establishes the sample-level evidence contract and split protocol.
- CN-2 weak-feature audit gives held-out beneficial-vs-no-risk AUC upper bound 0.538372.
- CN-1E-Mat1 materializes 17 current-state GT-free features over 34,149 samples.
- CN-2E improves held-out beneficial-vs-no-risk AUC upper bound to 0.606614.
- CN-1E-Mat2 / CN-2F gives dev beneficial-vs-no-risk AUC upper bound 0.610120, with held-out audit upper bound 0.606614.
- CN-Raw1 materializes projection / edge evidence under current calibration with blocking leakage 0.

Allowed wording: strict GT-free evidence shows partial observability.

Forbidden wording: CalibNeed trigger works, Gate is ready, threshold is selected, or benefit-compute Pareto is established.

## Claim 3

Compute-aware triggering improves benefit per calibration call.

Needed evidence:

- random trigger baseline under equal budget
- periodic trigger baseline under equal budget
- geometry-only trigger baseline
- detector-quality-only trigger baseline
- benefit-compute Pareto curve

Current status: not established.

## Claim 4

The method does not rely on online GT or post-calibration oracle information.

Current evidence:

- CN-1 leak audit reports blocking leakage 0.
- CN-2 reports no trigger training, no threshold selection, and no held-out threshold use.
- CN-1E feature registry records time boundary, GT-free status, cost layer and leakage risk.
- CN-1E-Mat1 / Mat2 leak audits report blocking leakage 0.
- Raw1 projection / edge evidence reports blocking leakage 0.
- Raw2 records missing detector cache as a blocker rather than fabricating executable detector-support features.

Allowed wording: current evidence construction respects the information boundary.

## Claim 5

The trigger generalizes across sources and scene conditions.

Needed evidence:

- source split
- rank split if a conditional calibration backend is evaluated
- scene-level split
- day/night or condition split if available
- temporal stability audit

Current status: not established.

## Current Blocker

Detector-support consistency is source-blocked because no legal current-T0 detector prediction cache is materialized. This blocks detector-quality evidence, RawObs readiness, CN-3 Base and CN-4 Gate.
