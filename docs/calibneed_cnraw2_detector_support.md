# CN-Raw2 Detector-Support Consistency

CN-Raw2 checks whether CalibNeed currently has a legal detector prediction cache under current calibration.

Current conclusion: detector-support evidence is source-blocked.

`outputs/raw2_det_report.json` records:

- `ready=false`
- `result_level=DetSourceBlocked`
- `det_blocker=no_current_detector_prediction_cache`
- `current_t0_detector_prediction_cache_found=false`
- `covered_samples=0`
- `covers_34149_samples=false`
- blocking leakage: 0

Raw2 outputs:

```text
outputs/raw2_det_source_scan.csv
outputs/raw2_det_source_schema.csv
outputs/raw2_det_pred_manifest.csv
outputs/raw2_det_sample.csv
outputs/raw2_det_support.csv
outputs/raw2_det_registry.csv
outputs/raw2_det_leak.csv
outputs/raw2_det_cost.csv
outputs/raw2_det_report.json
outputs/raw2_det_audit.md
```

Raw2 does not train a trigger, choose a threshold, run Base/Gate, use GT, use post-calibration detector output or fabricate detector-support features.

Correct wording: detector-support consistency is blocked because no legal current-T0 detector prediction cache is materialized.

Next step: design frozen detector inference under \(T_0\), record model, checkpoint, input modalities, runtime proxy and prediction cache path, then rerun detector-support observability.
