# CN-Raw0 Raw nuScenes Asset Substrate

CN-Raw0 audits whether raw nuScenes trainval assets can support CalibNeed evidence development.

Current conclusion: raw substrate is ready for further evidence construction.

`outputs/raw_asset_report.json` records:

- 34,149 samples
- 850 scenes
- 204,894 camera rows
- 307,341 sweep rows
- lidar missing count: 0
- six-camera image missing count: 0
- sweep missing count: 0

Raw0 outputs:

```text
outputs/raw_manifest.csv
outputs/raw_sensor.csv
outputs/raw_scene.csv
outputs/raw_lidar.csv
outputs/raw_sweep.csv
outputs/raw_calib.csv
outputs/raw_pose.csv
outputs/raw_asset_report.json
outputs/raw_asset_audit.md
```

These tables are asset/index tables, not trigger feature tables. Raw0 does not train a trigger, choose a threshold, run Base/Gate or report a benefit-compute curve.

Next step from Raw0 is raw evidence materialization, starting with projection / edge evidence.
