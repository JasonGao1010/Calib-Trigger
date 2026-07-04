# CalibNeed Information Boundary

This document defines what information is allowed for executable CalibNeed triggers.

## Forbidden Online Inputs

The following must not be used by any executable trigger:

- GT boxes
- GT depth
- GT segmentation
- offline downstream labels
- beneficial / harmful / no-risk labels
- post-calibration outcome or metric
- downstream metric computed against GT
- detector output after calibration
- candidate calibration output
- oracle source choice
- oracle rank choice
- features derived from final audit labels
- features derived from held-out results

## Allowed Online Inputs

Allowed inputs must be visible before calibration:

- current extrinsic \(T_0\)
- image and LiDAR frame
- projection evidence under \(T_0\)
- detector outputs under \(T_0\)
- detector confidence / uncertainty under \(T_0\)
- cross-modal support under \(T_0\)
- temporal consistency before calibration
- multi-camera consistency before calibration
- metadata available online

Allowed inputs are an evidence universe, not permission to pass unlimited raw data into the trigger. Each materialized feature must record source, time boundary, cost layer, leakage risk and causal position.

## Evidence Groups

- `geo`: projection and point-geometry quality under the current extrinsic.
- `sup`: semantic or structural support strength and conflict.
- `det`: detector quality before calibration.
- `unc`: uncertainty and confidence-support gap.
- `tmp`: temporal drift and persistence before calibration.
- `cam`: multi-camera support and disagreement.
- `nil`: stable no-need evidence.

`rich` evidence such as full-resolution image statistics, dense point support or multi-frame accumulation must pass a compute gate. It should either be cheaper than blind calibration or be used only for a second-stage hard-case route.

## Offline Validation

Offline labels are allowed for:

- training labels under separated train/development/test splits
- final held-out audit
- oracle upper-bound analysis
- error analysis

Offline labels are not allowed for:

- held-out threshold selection
- feature construction
- online score computation
- post-hoc filtering of triggered samples

## Split Protocol

Use scene-level splits whenever possible.

Recommended roles:

- train: fit models
- development: choose models and thresholds
- held-out: final audit only

Held-out must not be used for feature engineering, threshold selection or repeated best-threshold reporting.
