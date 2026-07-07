# Harmful-specific rescue v4 result audit

- status: harmful_improved_but_still_below_gate
- protocol pass: True
- v4 labels: {'0': 701, 'U': 59, '+': 22, '-': 18}
- v4 rates: +=2.75%, -=2.25%
- best arm by harmful rate: {'group': 'any_harmful_neighbor_tight', 'n': 247, 'counts': {'0': 212, 'U': 24, '-': 8, '+': 3}, 'rates': {'0': 0.8582995951417004, 'U': 0.09716599190283401, '-': 0.032388663967611336, '+': 0.012145748987854251}, 'beneficial_pass_3pct': False, 'harmful_pass_3pct': True}
- main+v4 diagnostic harmful rate: 1.66%

Boundary: diagnostic-only. v4 improves harmful density relative to v3 but remains below the 3% line, so Gate stays blocked.
