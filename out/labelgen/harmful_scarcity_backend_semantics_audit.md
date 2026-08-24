# Harmful Scarcity Backend-Semantics Audit

- status: `diagnostic_only_backend_semantics_audit`
- samples: `3000`
- 3% target count: `90`
- BEVCalib harmful: `45`
- I2P harmful: `54`
- harmful union: `93`
- stable same-sign harmful: `6`

Boundary: diagnostic-only. This audit does not relabel samples, train a trigger, select a threshold, create online features, change the main label table, or release Gate.

Diagnosis:
- BEVCalib alone remains below the 3% harmful line.
- The harmful union across BEVCalib and I2P crosses the count line, but most of those samples are backend-specific rather than stable same-sign labels.
- Therefore the blocker is not simply lack of candidate samples; it is harmful-label semantics and backend instability under the strict per-box protocol.
- No trigger training, threshold selection, relabeling, or Gate release is justified by this diagnostic.
