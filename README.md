# Camera–LiDAR Calibration v1: Triggering Calibration

This repository is a research prototype for deciding whether a camera–LiDAR
system should run extrinsic calibration. The decision is made before any
calibration backend is invoked and has two outputs: `trigger_calibration` or
`defer`.

The central distinction is between estimating an extrinsic transform and
deciding whether spending the computation to estimate one is warranted. The
prototype represents that distinction with an explicit information boundary:
only the current sensor state, current projection geometry, current detector
summary, past observations, and runtime metadata may enter the trigger. Ground
truth, future frames, calibration outputs, and post-calibration outcomes are
offline supervision or evaluation data and are rejected as trigger features.

## Method

The pipeline has four components:

1. **Controlled calibration states.** Reproducible SE(3) perturbations create
   current camera-to-LiDAR transforms under an explicit column-vector
   convention.
2. **Pre-calibration evidence.** Image, point-cloud, projection, detector, ego
   motion, and past-only temporal summaries are represented as named feature
   groups with declared provenance.
3. **Information-boundary validation.** Every feature specification records
   its source and availability time; forbidden target or post-intervention
   dependencies fail before model fitting.
4. **Trigger interface.** A decision policy consumes only validated evidence
   and returns a typed `trigger_calibration` or `defer` action.

```mermaid
flowchart LR
    A[Current camera and LiDAR] --> B[Pre-calibration evidence]
    B --> C[Boundary validation]
    C --> D[Trigger policy]
    D --> E{trigger_calibration or defer}
    F[Offline labels and post-calibration outcomes] -. forbidden at runtime .-> C
```

## Quick start

```bash
python -m pip install -e ".[dev]"
pytest -q
```

```python
from calib_v1 import Decision, FeatureSpec, ThresholdTrigger, validate_features

features = {"projection_in_image_ratio": 0.72, "detector_score_mean": 0.41}
specs = [
    FeatureSpec("projection_in_image_ratio", "current_projection"),
    FeatureSpec("detector_score_mean", "current_detector_output"),
]
validate_features(features, specs)

policy = ThresholdTrigger(feature="projection_in_image_ratio", threshold=0.5)
assert policy.decide(features) is Decision.DEFER
```

## Scope

This repository demonstrates the problem formulation, geometry, evidence
contract, and trigger interface. It does not publish benchmark results and
makes no claim that the included policy is calibrated for deployment. The
threshold policy is an inspectable reference implementation, not a learned or
safety-certified controller. Real evaluation requires licensed sensor data, a
frozen calibration backend, downstream perception outputs, scene-separated
development and confirmation sets, and a predeclared cost model.

No nuScenes files, model checkpoints, partner data, or post-calibration result
tables are included.

## Structure

```text
src/calib_v1/geometry.py   SE(3) conventions and controlled perturbations
src/calib_v1/evidence.py   feature provenance and runtime-boundary checks
src/calib_v1/decision.py   typed trigger interface and reference policy
tests/                     behavior and boundary tests
```

This project was designed and implemented by Jinze Gao in Prof. Jie Ma's group
at Huazhong University of Science and Technology.
