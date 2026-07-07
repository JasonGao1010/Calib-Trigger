# Strict enrichment rescue v3 result audit

- status: beneficial_enriched_harmful_blocked
- protocol pass: True
- v3 labels: {'0': 722, 'U': 36, '+': 36, '-': 6}
- v3 rates: +=4.50%, -=0.75%
- diagnostic main+v3 rates: +=3.24%, -=1.34%
- T0 cache forbidden-key pass: True

Boundary: v3 improves beneficial density but harmful remains below the 3% line. It does not change the main label table, train a trigger, select a threshold, or release Gate.
