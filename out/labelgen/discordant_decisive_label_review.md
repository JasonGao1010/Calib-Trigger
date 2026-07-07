# Discordant Decisive Label Review

- status: diagnostic_only
- rows: 219
- instability types: {'two_of_three_fragility': 141, 'statistical_threshold_fragility': 42, 'mixed_or_weak_boundary': 19, 'low_power_boundary': 9, 'backend_effect_suppression': 4, 'effect_threshold_fragility': 2, 'opposite_decisive_direction': 2}
- classified output: `out/labelgen/discordant_decisive_label_review_classified.csv`
- review packet: `out/labelgen/discordant_decisive_label_review_packet.csv`

## Diagnosis

- Most decisive discordance is not direct opposite-sign conflict; it is one backend calling +/- while the other calls 0 or U.
- This points to backend-specific effect suppression and 2-of-3 statistical fragility around the strict label boundary.
- The right next step is manual/image-level review of representative discordant rows and alternate backend/detector diagnostics, not Gate training.
