# Label Rescue Report

- verdict: rescue_attempt_did_not_pass_distribution_gate

- out/labelgen/combined_3000_perbox_labels.csv: n=3000, counts={'0': 2302, 'U': 566, '+': 87, '-': 45}, rates={'0': 0.7673, 'U': 0.1887, '+': 0.029, '-': 0.015}, pass=False
- out/labelgen/targeted_harmful_perbox_labels.csv: n=1500, counts={'0': 1309, 'U': 127, '+': 42, '-': 22}, rates={'0': 0.8727, 'U': 0.0847, '+': 0.028, '-': 0.0147}, pass=False
- out/labelgen/perbox_labels.csv: n=3000, counts={'0': 2302, 'U': 566, '+': 87, '-': 45}, rates={'0': 0.7673, 'U': 0.1887, '+': 0.029, '-': 0.015}, pass=False
- out/labelgen/harmful_rescue_v2_perbox_labels.csv: n=1500, counts={'0': 1349, 'U': 63, '+': 61, '-': 27}, rates={'0': 0.8993, 'U': 0.042, '+': 0.0407, '-': 0.018}, pass=False
- diagnostic combined with v2: n=4500, counts={'0': 3651, 'U': 629, '+': 148, '-': 72}, rates={'0': 0.8113, 'U': 0.1398, '+': 0.0329, '-': 0.016}, pass=False

The targeted harmful expansions increase sample count and reduce low-information labels, but harmful labels remain rare under the strict v1.8 per-box statistical rule.
