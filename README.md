# Camera–LiDAR Calib v1

Camera–LiDAR Calib v1 is a research implementation of **CalibNeed**, a
compute-aware decision framework that asks a question before running an
extrinsic calibration method:

> Can an autonomous system determine whether recalibration is likely to help,
> using only information available before calibration?

The framework produces one of two actions for each observation:

- `trigger_calibration`
- `defer`

It does not estimate the calibration itself. Instead, it models whether calling
an existing calibration backend is justified by the expected downstream benefit,
risk, and computational cost.

## Method overview

The implementation separates offline supervision from online decision evidence.

1. **Controlled perturbation** constructs scene-level current extrinsics
   \(T^0 = T^{ref}\delta\) with signed six-degree-of-freedom offsets.
2. **Current-extrinsic perception** runs the detector using \(T^0\), producing
   the same information that would be available before recalibration.
3. **Calibration backends** independently predict candidate updated extrinsics
   \(T^b\) from the current image, point cloud, and \(T^0\).
4. **Downstream label generation** compares detections under \(T^0\) and
   \(T^b\). Class-aware Hungarian matching with 3D IoU, localization error,
   overlap, and missed-object statistics assigns offline labels for beneficial,
   harmful, neutral, or uncertain outcomes.
5. **GT-free evidence construction** extracts image, LiDAR, projection geometry,
   detector-confidence, ego-motion, cross-source, and past-only temporal
   features available before calibration.
6. **Observability analysis** evaluates whether calibration need is predictable
   under deterministic scene-disjoint splits before any trigger policy is
   trained.

Ground truth, perturbation parameters, candidate calibration outputs, and
post-calibration detector outcomes are restricted to offline label construction
and never enter the online feature vector.

## Repository layout

```text
scripts/
  calibneed_geometry.py       Coordinate transforms and perturbation composition
  calibneed_paths.py          Portable dataset, checkpoint, and backend paths
  generate_perturb_manifest.py
                              Scene-disjoint signed perturbation generation
  run_det_*.py                Current-extrinsic detector inference and controls
  run_labelgen_full.py        Leakage-free calibration-backend inference
  run_perbox_labels.py        Per-object matching and offline outcome labels
  materialize_evid_b.py       GT-free online evidence construction
  run_obs_smoke.py            Scene-disjoint observability analysis
  prepare_i2p_*.py            I2PNet backend preparation and parsing
  prepare_mv2d_*.py           Alternate-detector input preparation
  audit_*.py                  Scientific boundary and consistency checks
docs/
  task.md                     Research question and action space
  bound.md                    Online-information boundary
  claim.md                    Permitted interpretation of future evidence
  plan.md                     Experimental workflow
tests/
  test_protocol.py            Core semantic regression tests
```

Generated datasets, predictions, labels, figures, and experiment reports belong
under `out/` and are intentionally excluded from version control. This repository
currently presents the corrected method implementation rather than unpublished
or superseded experimental results.

## Configuration

The code uses environment variables instead of machine-specific paths:

```bash
export CALIBNEED_DATA_ROOT=/path/to/project-data
export CALIBNEED_NUSCENES_ROOT=/path/to/nuscenes
export CALIBNEED_BACKEND_ROOT=/path/to/external-repositories
export CALIBNEED_OPENPCDET_ROOT=/path/to/OpenPCDet
export CALIBNEED_BEVCALIB_ROOT=/path/to/BEVCalib
export CALIBNEED_I2PNET_ROOT=/path/to/I2PNet
export CALIBNEED_MV2D_ROOT=/path/to/MV2D
```

Only variables needed by the selected backend must be set. See
`scripts/calibneed_paths.py` for defaults and precedence.

## Core workflow

Run commands from the repository root:

```bash
python scripts/generate_perturb_manifest.py
python scripts/run_det_smoke.py
python scripts/run_labelgen_full.py
python scripts/run_perbox_labels.py
python scripts/materialize_evid_b.py
python scripts/run_obs_smoke.py
```

Detector and calibration stages require their corresponding external repository,
checkpoint, and nuScenes assets. Output paths and sample counts can be overridden
with the `CALIBNEED_*` variables defined in each entry point.

## Validation

The lightweight checks exercise scientific invariants that do not require the
full dataset or model checkpoints:

```bash
ruff check scripts tests
python -m pytest -q tests
python -m compileall -q scripts tests
```

They currently cover label-independent scene splitting, bidirectional
perturbation sampling, perturbation bounds, and nuScenes timestamp conversion for
ego-motion features.

## Status

This is an active research codebase. The implementation supports the complete
method-building pipeline, while corrected full-scale experiments and validated
results remain to be regenerated. No performance claim should be inferred from
the repository in its present state.
