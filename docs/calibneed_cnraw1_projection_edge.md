# CN-Raw1 Projection / Edge Evidence

CN-Raw1 materializes low-cost, GT-free projection / edge evidence under the current nuScenes calibration.

Current conclusion: Raw1 is ready as an evidence materialization layer.

`outputs/raw_proj_report.json` records:

- `ready=true`
- `materialization_scope=full_trainval`
- 34,149 sample rows
- 204,894 camera projection rows
- 204,894 camera edge rows
- 204,894 camera-lidar time-offset rows
- blocking leakage: 0
- failed rows: 0

Feature groups:

- `geo`: projection validity, OOB ratio, point count, depth statistics, image coverage and sparsity.
- `edge`: image gradient, projected depth-boundary count and depth-boundary-to-image-edge alignment.
- `confounder`: camera-lidar timestamp offset. The maximum absolute offset is 117.877 ms.

Raw1Q samples 50 camera cases for visual sanity checking. `outputs/raw1_proj_sanity_report.json` records `ready=true` and automated projection reconstruction flags are 0.

The sanity panel is stored at:

```text
paper/calibneed/figures/raw1_proj_sanity_panel.pdf
```

Allowed wording: raw image-LiDAR projection / edge evidence is materialized and leakage-audited.

Forbidden wording: Raw1 predicts need-calib, makes Gate ready, or establishes trigger performance.
