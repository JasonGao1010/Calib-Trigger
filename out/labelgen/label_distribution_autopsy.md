# Label Distribution Autopsy

- status: diagnostic_only
- BEVCalib counts: {'0': 2302, 'U': 566, '+': 87, '-': 45}; needed to 3%: {'+': 3, '-': 45}
- I2P counts: {'0': 2282, 'U': 589, '+': 75, '-': 54}; needed to 3%: {'+': 15, '-': 36}
- all-label kappa: 0.5171107006095156
- decisive-union kappa: -0.34056449134310013
- projection anomaly direction supported: False

## Diagnosis

- The current first hard blocker is distribution, not missing I2P evidence: all-label cross-backend kappa passes v1.8.
- The harmful class is the main shortage: BEVCalib needs 45 more harmful labels to reach 3% on n=3000.
- More paired GT alone is unlikely to solve the blocker: +, -, and 0 labels already have high mean n_paired, while U is dominated by low information.
- Relaxing or removing statistical tests is not a clean rescue: p-threshold sensitivity still leaves harmful below 3%, and effect-size-only produces fewer decisive labels.
- Projection anomaly does not explain beneficial enrichment in the current table.
- Decisive labels are not stable across backend even though all-label kappa passes; treat +/- boundary samples as fragile.

## Allowed Next Steps

- Run condition-specific Evid rescue focused on harmful-scarce slices; keep it diagnostic-only until a new strict label table passes.
- Materialize full Evid-B feature registry, split table, cost table, and temporal leak audit in parallel only as evidence construction, not Gate training.
- Do not start Base/Gate/Eval/threshold selection until strict label distribution and Obs readiness pass.
