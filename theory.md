# Deciding when to calibrate

[Overview](README.md) · [Experiment protocol](docs/experiments.md) · [Results](results.md)

## Information at decision time

An action is either `trigger_calibration` or `defer`. The system observes the current front image, point cloud, active extrinsic, current detections and ego motion. Temporal statistics include at most five observations from the same scene, ending at the query. The cost of computing these signals counts against any calibration savings.

[The feature extractor](scripts/evidence.py) uses the current detection manifest to select samples. Its input table combines calibration parameters, projection geometry, detection statistics, image and LiDAR summaries, past ego motion and cross-modal interactions. The retrospective scene description is used only to group results in `strata.csv`.

The reference transform and perturbation parameters construct a controlled sensor condition. Ground truth, candidate transforms, post-update predictions, outcome labels and held-out rankings belong to offline analysis. [The development script](scripts/observe.py) joins labels by unique sample token after feature extraction.

## Coordinate convention

For column vectors, $T_\mathrm{ref}$ maps camera points into the LiDAR frame. A scene-specific perturbation expressed in camera axes acts on the right.

$$
T_0 = T_\mathrm{ref}\,\Delta,\qquad
p_\mathrm{LiDAR}=T_0\,p_\mathrm{camera}.
$$

[Geometry](scripts/geometry.py) converts angular components from degrees and translations from centimetres. Projection uses the inverse transform. The front-camera offset stays constant within a scene. Each axis receives an independent sign.

## Paired outcome

For a fixed detector, compare the current and candidate arms against the same annotated objects. [The labeler](scripts/label.py) performs class-constrained Hungarian matching and measures three changes on paired samples.

1. Translation error on objects detected in both arms.
2. Three-dimensional intersection over union on the same objects.
3. Changes in missed ground-truth objects.

The first two tests use paired Wilcoxon statistics. A binomial test compares discordant misses. The decision rule uses a 0.05 significance level and requires at least five paired objects.

| Label | Interpretation | Rule |
| --- | --- | --- |
| `+` | Beneficial | At least two measures improve and none worsens |
| `-` | Harmful | At least two measures worsen and none improves |
| `0` | Small measured effect | Both absolute rank-biserial effects below 0.1, absolute miss-rate change below 0.05 and at most one significant test |
| `U` | Unresolved | Insufficient pairs or mixed evidence |

The score depends on the detector and calibration backend. A trigger policy should be compared at equal backend-call budgets.
