# Label Audit

- n: 3000
- label counts: {'0': 2302, 'U': 566, '+': 87, '-': 45}
- label rates: {'0': 0.7673, 'U': 0.1887, '+': 0.029, '-': 0.015}
- distribution pass: False
- blockers: ['beneficial rate 2.90% is below 3%', 'harmful rate 1.50% is below 3%']

## By Level

- medium: {'+': 19, '-': 6, '0': 298, 'U': 166}
- mild: {'+': 27, '-': 18, '0': 908, 'U': 166}
- nominal: {'+': 16, '-': 13, '0': 671, 'U': 136}
- severe: {'+': 25, '-': 8, '0': 425, 'U': 98}

## By Reason

- beneficial_2of3: {'+': 87, '-': 0, '0': 0, 'U': 0}
- equivalent_effect: {'+': 0, '-': 0, '0': 2302, 'U': 0}
- harmful_2of3: {'+': 0, '-': 45, '0': 0, 'U': 0}
- mixed_or_weak_signal: {'+': 0, '-': 0, '0': 0, 'U': 275}
- too_few_paired_gt: {'+': 0, '-': 0, '0': 0, 'U': 291}
