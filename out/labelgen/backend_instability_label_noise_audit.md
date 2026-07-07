# Backend Instability and Label Noise Audit

- status: diagnostic_only
- common samples: 3000
- all-label agreement: 0.8173
- decisive union: 239
- decisive agreement rate: 0.0837
- stable decisive counts: {'+': 14, '-': 6}
- opposite decisive count: 2
- review packet: `out/labelgen/backend_instability_discordant_review.csv`

## Diagnosis

- All-label backend agreement is dominated by the large 0/U mass, so kappa passing does not mean +/- labels are stable.
- Only a small minority of backend-decisive samples stay decisive with the same sign across BEVCalib and I2P.
- The main blocker is label semantics/backend instability around boundary samples, not missing cross-backend artifacts.
- A single backend-agnostic Gate would be premature; next work should be backend-specific diagnostics, label-noise review, or alternate detector/backend evidence.

## Allowed Next Steps

- Manually review discordant decisive samples and separate backend instability from statistical-test fragility.
- Run backend-specific Obs diagnostics without training Gate or selecting thresholds.
- Test an alternate detector/backend only as diagnostic evidence until strict distribution and observability pass.
