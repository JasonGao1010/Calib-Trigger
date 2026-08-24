# Alternate Detector/Backend Preflight

- status: `diagnostic_preflight_only`
- BEVFusion/OpenPCDet: current primary detector, not an alternate diagnostic.
- TransFusion-LiDAR: valid control only; not calibration-sensitive.
- MV2D: repo/checkpoint/config found, but not CalibNeed-ready until current-T0 package, runtime, parser, and leakage audit exist.
- Third calibration backend: none ready beyond BEVCalib and I2PNet.

Boundary: this preflight does not train a trigger, select a threshold, change the main label table, create online features, or release Gate.
