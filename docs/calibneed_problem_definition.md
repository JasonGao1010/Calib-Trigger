# CalibNeed Problem Definition

## Task

CalibNeed predicts whether an online perception system should run calibration now.

Given current extrinsic \(T_0\), synchronized image, point cloud, and online evidence under \(T_0\), the policy outputs:

```text
trigger_calibration
defer
```

If triggered, an external calibration module runs. If deferred, the system keeps the current extrinsic.

## Online Inputs

Allowed inputs must be available before calibration:

- current extrinsic \(T_0\)
- image and LiDAR observations
- projection evidence under \(T_0\)
- detector outputs already available under \(T_0\)
- GT-free cross-modal support evidence
- confidence, uncertainty, temporal stability and multi-camera consistency
- online metadata

## Offline Labels

Offline labels can be used for training, validation and final audit. They must never be used as execution-time features.

## Main Evaluation

The main evaluation should measure:

- trigger rate
- calibration calls
- relative compute
- beneficial count after conditional calibration
- harmful count after conditional calibration
- no-risk count after conditional calibration
- benefit rate among triggered samples
- harmful rate among triggered samples
- benefit per calibration call
- benefit-compute Pareto curve

## Baselines

Required baselines:

1. Never calibrate.
2. Calibrate all.
3. Random trigger under the same trigger budget.
4. Periodic trigger under the same trigger budget.
5. Geometry-only trigger.
6. Detector-quality-only trigger.
7. Oracle trigger as an offline upper bound only.
