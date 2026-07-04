# CN-1E-Mat2 Final Evidence Materialization

CN-1E-Mat2 is the final Evid+ source audit for the current CalibNeed asset set. It does not start trigger training, choose a threshold or report a benefit-compute result.

Mat2 keeps the 17 executable current-state features from Mat1 and audits whether detector-quality or pure temporal evidence can be added without violating the information boundary.

The Mat2 registry records both executable features and blocked target features. The executable feature count remains 17, and the feature table excludes offline-only label availability columns.

Final blockers:

- `det_blocker = no_clean_current_detector_output`
- `tmp_blocker = no_pure_precalib_temporal_source`

CN-2F reruns observability after Mat2. Readiness is judged on the development split; held-out remains audit-only.

Key result:

- dev beneficial-vs-no-risk AUC upper bound: 0.610120
- held-out audit AUC upper bound: 0.606614
- `feature_sufficient_ready=false`
- `gate_ready=false`

Current research judgment: CalibNeed has partial GT-free observability, but the current evidence set is not sufficient for CN-3 Base or CN-4 Gate.
