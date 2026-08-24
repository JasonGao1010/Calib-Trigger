# Backend-Specific Obs Diagnostic

- status: diagnostic_only_label_distribution_blocked
- feature groups: {'NoCalib_Static': 29, 'NoCalib_StaticTemporal': 37, 'CalibOnly': 3, 'All_GTFree': 40}
- BEVCalib best dev benefit AUC: {'group': 'NoCalib_Static', 'model': 'extra_trees', 'split': 'dev', 'auc': 0.6627, 'ap': 0.169}
- BEVCalib best dev risk AUC: {'group': 'All_GTFree', 'model': 'extra_trees', 'split': 'dev', 'auc': 0.799, 'ap': 0.0432}
- I2PNet best dev benefit AUC: {'group': 'CalibOnly', 'model': 'linear', 'split': 'dev', 'auc': 0.6924, 'ap': 0.0835}
- I2PNet best dev risk AUC: {'group': 'CalibOnly', 'model': 'linear', 'split': 'dev', 'auc': 0.5883, 'ap': 0.0232}
- blocking context: {'label_distribution_pass': False, 'label_distribution_blockers': ['beneficial rate 2.90% is below 3%', 'harmful rate 1.50% is below 3%'], 'backend_decisive_agreement_rate': 0.08368200836820083, 'stable_decisive_counts': {'+': 14, '-': 6}}

## Diagnosis

- Backend-specific observability remains diagnostic only because strict label distribution and decisive backend agreement are not sufficient for Gate.
- Any promising AUC/AP here can guide evidence design, but it cannot define thresholds or main results.
- The next protocol-safe step is to review discordant decisive labels or test alternate detector/backend diagnostics, not to train a unified trigger.
