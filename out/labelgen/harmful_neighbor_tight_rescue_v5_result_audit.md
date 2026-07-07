# Harmful-neighbor tight rescue v5 result audit

- status: tight_harmful_neighbor_exhausted_not_reproduced
- protocol pass: True
- v5 labels: {'0': 74, '+': 3, 'U': 1, '-': 1}
- v5 rates: +=3.80%, -=1.27%
- candidate rows: 79 / target 800
- best arm by harmful rate: {'group': 'any_harmful_neighbor_d5_8', 'n': 38, 'counts': {'0': 35, '+': 2, '-': 1}, 'rates': {'0': 0.9210526315789473, '+': 0.05263157894736842, '-': 0.02631578947368421}, 'beneficial_pass_3pct': True, 'harmful_pass_3pct': False}

Boundary: diagnostic-only. The tight harmful-neighbor pool is exhausted and does not reproduce v4's local harmful enrichment.
