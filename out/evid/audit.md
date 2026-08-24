# Evid-B Materialization Audit

- status: materialized_artifact_gate_passed_label_distribution_blocked
- samples: 3000
- features: 40
- static group pass: {'calib': True, 'geo': True, 'det': True, 'img': True, 'lidar': True, 'ego': True, 'ctx': True, 'cross': True}
- tmp feature pass: {'drift': True, 'trend': True, 'spike': True, 'window_std': True}
- split scene overlap: False
- temporal leak pass: True
- label distribution pass: False
- blockers: ['beneficial rate 2.90% is below 3%', 'harmful rate 1.50% is below 3%']

This audit materializes GT-free evidence only. It does not train a trigger, select thresholds, or report method success.
