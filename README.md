# Camera–LiDAR Calib v1

This repository defines a pre-calibration decision problem: given only the current camera–LiDAR extrinsic and observations available before calibration, decide whether running a calibration backend is worthwhile. The decision is `trigger_calibration` or `defer`; it does not select among candidate extrinsics.

The implementation separates deployment-visible evidence from offline supervision. Reference extrinsics, synthetic perturbation parameters, annotations, candidate calibration outputs, and post-calibration detections are excluded from detector inputs and evidence features. They are used only to construct controlled experiments and offline outcome labels.

## Method

1. `perturb.py` applies a signed, scene-level six-degree-of-freedom offset in the camera frame. With column vectors, the current camera-to-LiDAR transform is `T0 = Tref @ delta`.
2. `detect.py` runs BEVFusion at `T0`. It removes annotation fields before inference, samples deterministic scene-disjoint split/condition strata, and associates outputs by sample token rather than loader order.
3. `calibrate.py` runs the BEVCalib prediction heads from the current image, point cloud, intrinsics, and `T0`. `i2p_data.py` and `i2p_result.py` provide the corresponding I2PNet adapter.
4. `label.py` reruns BEVFusion at the candidate transform, matches same-class 3D boxes with Hungarian assignment, and constructs offline outcome labels from paired localization, overlap, and miss changes.
5. `evidence.py` extracts pre-calibration geometric, detection, and past-only temporal evidence. `observe.py` measures signal on train/development scenes while reserving test scenes.

The current repository contains the corrected method implementation, not validated performance claims. End-to-end results require the licensed nuScenes data, backend source trees, and model checkpoints listed below.

## Repository layout

```text
scripts/
  paths.py             External path configuration
  splits.py            Shared label-independent scene partition
  geometry.py          Coordinate transforms and perturbation composition
  detection.py         Online-field and sample-identity safeguards
  perturb.py           Controlled perturbation manifest
  detect.py            Current-extrinsic BEVFusion inference
  reference.py         Reference-extrinsic control
  paired.py            Paired perturbation-sensitivity control
  lidar.py             LiDAR-only control
  calibrate.py         BEVCalib candidate-extrinsic inference
  i2p_data.py          I2PNet input preparation
  i2p_result.py        I2PNet output conversion
  label.py             Offline outcome-label construction
  evidence.py          Pre-calibration evidence extraction
  observe.py           Development-set observability analysis
  agreement.py         Cross-backend label agreement
  sensitivity.py       Detector sensitivity analysis
  validate.py          Label semantics validation
tests/test_protocol.py  Local invariants and repaired regressions
docs/                   Task, information, plan, and claim boundaries
```

Generated artifacts are written below `out/` and are intentionally ignored by Git.

## External paths

Defaults are resolved relative to the repository, not the shell launch directory. Override them when needed:

```bash
export CALIBNEED_DATA_ROOT=/path/to/data
export CALIBNEED_NUSCENES_ROOT=/path/to/nuscenes
export CALIBNEED_OPENPCDET_ROOT=/path/to/OpenPCDet
export CALIBNEED_BEVCALIB_ROOT=/path/to/BEVCalib
export CALIBNEED_I2PNET_ROOT=/path/to/I2PNet
```

Required model files are referenced from `CALIBNEED_DATA_ROOT/checkpoints`. They are not distributed here.

## Main workflow

```bash
python scripts/perturb.py
python scripts/detect.py
python scripts/reference.py
python scripts/paired.py
python scripts/lidar.py
python scripts/sensitivity.py
python scripts/calibrate.py
python scripts/label.py
python scripts/validate.py
python scripts/evidence.py
python scripts/observe.py
```

Run the local checks with:

```bash
pytest -q
ruff check scripts tests
```

Passing these checks establishes only the covered implementation invariants. It does not establish backend correctness, data validity, observability, generalization, or a successful calibration-trigger policy without real end-to-end execution and independent result review.

## Scientific boundary

Online evidence may use the current image, point cloud, extrinsic, current detector output, projection geometry, confidence statistics, ego motion, and current-or-past temporal context. It may not use annotations, offline labels, the reference extrinsic, perturbation truth, calibration output, post-calibration detections, or any feature selected from held-out outcomes. See [docs/bound.md](docs/bound.md) and [docs/claim.md](docs/claim.md).
