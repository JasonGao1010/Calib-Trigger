# Label Audit

- n: 500
- label counts: {'0': 389, 'U': 89, '+': 11, '-': 11}
- label rates: {'0': 0.778, 'U': 0.178, '+': 0.022, '-': 0.022}
- distribution pass: False
- blockers: ['beneficial rate 2.20% is below 3%', 'harmful rate 2.20% is below 3%']

## By Level

- medium: {'+': 4, '-': 2, '0': 104, 'U': 25}
- mild: {'+': 1, '-': 5, '0': 92, 'U': 15}
- nominal: {'+': 3, '-': 3, '0': 100, 'U': 32}
- severe: {'+': 3, '-': 1, '0': 93, 'U': 17}

## By Reason

- beneficial_2of3: {'+': 11, '-': 0, '0': 0, 'U': 0}
- equivalent_effect: {'+': 0, '-': 0, '0': 389, 'U': 0}
- harmful_2of3: {'+': 0, '-': 11, '0': 0, 'U': 0}
- mixed_or_weak_signal: {'+': 0, '-': 0, '0': 0, 'U': 46}
- too_few_paired_gt: {'+': 0, '-': 0, '0': 0, 'U': 43}
