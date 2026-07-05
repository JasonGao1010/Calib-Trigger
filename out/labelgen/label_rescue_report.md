# Label Rescue Report

- verdict: rescue_attempt_did_not_pass_distribution_gate

- out/labelgen/combined_3000_perbox_labels.csv: n=3000, counts={'0': 2302, 'U': 566, '+': 87, '-': 45}, rates={'0': 0.7673, 'U': 0.1887, '+': 0.029, '-': 0.015}, pass=False
- out/labelgen/targeted_harmful_perbox_labels.csv: n=1500, counts={'0': 1309, 'U': 127, '+': 42, '-': 22}, rates={'0': 0.8727, 'U': 0.0847, '+': 0.028, '-': 0.0147}, pass=False
- out/labelgen/perbox_labels.csv: n=3000, counts={'0': 2302, 'U': 566, '+': 87, '-': 45}, rates={'0': 0.7673, 'U': 0.1887, '+': 0.029, '-': 0.015}, pass=False

The targeted harmful expansion increased sample count and paired-GT quality, but harmful labels remain rare under the strict v1.8 per-box statistical rule.
