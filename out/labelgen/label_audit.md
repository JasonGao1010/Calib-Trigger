# Label Audit

- n: 1500
- label counts: {'0': 993, 'U': 439, '+': 45, '-': 23}
- label rates: {'0': 0.662, 'U': 0.2927, '+': 0.03, '-': 0.0153}
- distribution pass: False
- blockers: ['beneficial rate 3.00% is below 3%', 'harmful rate 1.53% is below 3%']

## By Level

- medium: {'+': 13, '-': 4, '0': 222, 'U': 141}
- mild: {'+': 10, '-': 5, '0': 262, 'U': 123}
- nominal: {'+': 6, '-': 8, '0': 252, 'U': 100}
- severe: {'+': 16, '-': 6, '0': 257, 'U': 75}

## By Reason

- beneficial_2of3: {'+': 45, '-': 0, '0': 0, 'U': 0}
- equivalent_effect: {'+': 0, '-': 0, '0': 993, 'U': 0}
- harmful_2of3: {'+': 0, '-': 23, '0': 0, 'U': 0}
- mixed_or_weak_signal: {'+': 0, '-': 0, '0': 0, 'U': 177}
- too_few_paired_gt: {'+': 0, '-': 0, '0': 0, 'U': 262}
