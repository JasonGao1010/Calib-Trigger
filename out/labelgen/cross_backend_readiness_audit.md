# Cross-Backend Readiness Audit

- status: ready
- split ready: True
- local existing: ['out/i2p/calibneed_i2p_split_report.json', 'out/i2p/calibneed_i2p_split_manifest.csv', 'out/labelgen/i2p_calib_results.jsonl', 'out/labelgen/i2p_calib_results_report.json', 'out/labelgen/i2p_perbox_labels.csv', 'out/labelgen/i2p_perbox_report.json']
- external I2P assets found: 40
- reuse decision: external CalibGuard I2P assets are not v1.8 CalibNeed labels.
- next: Run I2PNet with the CalibNeed T0-compensated split, parse i2p_calib_results.jsonl, then run the shared per-box label script to produce i2p_perbox_labels.csv and compute Cohen kappa.
