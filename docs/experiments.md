# Experiment protocol

[Overview](../README.md) · [Coordinates and labels](../theory.md) · [Population](../results.md)

## Inputs

The scene generator uses the two official metadata tables. Detector and backend experiments also need the matching nuScenes images, scans, calibration metadata, OpenPCDet information files, source trees and checkpoints.

[paths.py](../scripts/paths.py) resolves relative overrides from the repository root. The `CALIBNEED_` prefix is shared by the original launch scripts.

| Variable | Default |
| --- | --- |
| `CALIBNEED_DATA_ROOT` | `data` |
| `CALIBNEED_NUSCENES_ROOT` | `data/nuscenes` |
| `CALIBNEED_BACKEND_ROOT` | `external` |
| `CALIBNEED_OPENPCDET_ROOT` | `external/OpenPCDet` |
| `CALIBNEED_BEVCALIB_ROOT` | `external/BEVCalib` |
| `CALIBNEED_I2PNET_ROOT` | `external/I2PNet` |

Install each backend with its own compiled extensions. Place `nuscenes_infos_10sweeps_{train,val}.pkl` in the nuScenes root. [BEVFusion](../scripts/detect.py) reads the detector and Swin weights under `data/checkpoints/openpcdet_bevfusion/`. [BEVCalib](../scripts/calibrate.py) reads `data/BEVCalib/ckpts/`.

## Current observations

```bash
python scripts/perturb.py
python scripts/detect.py
python scripts/evidence.py
```

The detector samples up to three frames per scene, stratified by partition and perturbation level. The default request is 500 frames. The feature table and the separate scene strata are saved under `out/evidence/`.

## Paired replays

```bash
python scripts/reference.py
python scripts/paired.py
python scripts/lidar.py
python scripts/sensitivity.py
python scripts/calibrate.py
python scripts/label.py
python scripts/validate.py
python scripts/observe.py
```

Use unperturbed detections and a LiDAR-only run to distinguish sensitivity to the camera transform from other changes in inference. For the alternate backend, [i2p_data.py](../scripts/i2p_data.py) prepares I2PNet inputs, [i2p_result.py](../scripts/i2p_result.py) converts its outputs and [agreement.py](../scripts/agreement.py) compares outcomes by sample identity.

## Evaluation plan

Compare calibration-only, projection-only, detection-only and combined evidence on development scenes. Fit and select thresholds before examining held-out performance. Compare always-on, periodic and random triggering at matched budgets where applicable. Report benefit per call, harmful and inconclusive calls, wasted computation and latency.

To check transfer, vary one of scene conditions, offset magnitude, detector or backend. Remove projection, detection, cross-modal and temporal signals separately to identify which information drives the result.
