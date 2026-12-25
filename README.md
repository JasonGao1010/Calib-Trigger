# Calib-Trigger

Should a vehicle run camera–LiDAR calibration on the current frame or wait? Calib-Trigger studies this decision using the deployed extrinsic, current sensor observations and recent detection history. Paired detector replays then measure whether running a calibration backend would have helped.

**Partial implementation.** The code builds controlled camera shifts on nuScenes, extracts evidence and compares paired detector runs. The [experiment guide](docs/experiments.md) lists the external models and data.

[Decision model](theory.md) · [Scene split](results.md) · [Experiments](docs/experiments.md) · [Citation](CITATION.cff)

## Reproduce the scene manifest

Only the official nuScenes `v1.0-trainval/scene.json` and `sample.json` tables are needed for this step. Run from the repository root.

```bash
export CALIBNEED_NUSCENES_ROOT="$HOME/Data/nuScenes"
python scripts/perturb.py
```

The [scene index](scripts/scenes.py) checks the chronological links of all 34,149 samples. The generator assigns one signed six-axis perturbation to the front camera of each scene. Inspect `out/perturb/manifest.csv` for assignments and `out/perturb/report.json` for counts.

## Run the checks

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
ruff check scripts tests
```

## Experiment stages

| Stage | Main entry | Question |
| --- | --- | --- |
| Current detector | [detect.py](scripts/detect.py) | What does BEVFusion predict with the deployed transform? |
| Evidence | [evidence.py](scripts/evidence.py) | What can the vehicle observe before triggering calibration? |
| Backend | [calibrate.py](scripts/calibrate.py) | Which correction does BEVCalib propose? |
| Offline replay | [label.py](scripts/label.py) | How does the correction affect matched objects and misses? |
| Development analysis | [observe.py](scripts/observe.py) | Which pre-calibration signals predict the paired outcome? |

The [experiment guide](docs/experiments.md) covers external backends, checkpoints, controls and evaluation. [Calib-Guard](https://github.com/JasonGao1010/Calib-Guard) studies the later choice of accepting or rejecting a proposed correction.

## License and citation

[MIT](LICENSE) covers the original code in this release. The [nuScenes dataset](https://www.nuscenes.org/terms-of-use), third-party models, checkpoints and partner materials retain their own terms. See [CITATION.cff](CITATION.cff) to cite the software.
