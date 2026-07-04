# CN-1E-Mat1 Feature Materialization

CN-1E-Mat1 is the first executable Evid+ materialization batch. It turns the CN-1E protocol into auditable feature rows; it does not train a trigger or choose a threshold.

The batch materializes 17 current-state GT-free features over 34,149 samples:

- `geo`: projection validity and projected point support
- `sup`: semantic support strength, support conflict and entropy proxy
- `unc`: current confidence and confidence-gap proxies
- `cam`: camera count, cross-camera support variance, range and anomaly
- `nil`: no-need proxies based on low anomaly and multi-camera agreement

Blocking leakage is 0.

`det` and `tmp` remain missing because no clean current detector-quality cache or pure pre-calibration temporal source is available in the current CalibNeed assets.

The registry also keeps blocked target rows for missing `det` and `tmp` families, so registry row count is larger than the 17 executable features. The executable feature table is sanitized to exclude offline-only label availability columns.

CN-2E Obs+ on this batch gives held-out beneficial-vs-no-risk AUC upper bound 0.606614. This improves over CN-2 Obs0, but remains below feature-sufficient readiness.

Correct wording: Mat1 starts executable evidence materialization.

Incorrect wording: Mat1 makes CalibNeed Gate-ready.
