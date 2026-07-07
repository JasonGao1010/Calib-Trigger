# Visual Label-Instability Correlation

- status: `diagnostic_only_visual_label_noise_audit`
- rows: `40`
- projection plausible counts: `{'yes': 40}`
- object support counts: `{'weak': 25, 'medium': 15}`
- dominant visual condition counts: `{'empty_road': 19, 'parked_or_construction': 12, 'curve_or_intersection': 5, 'occlusion_or_shadow': 2, 'small_or_far_objects': 2}`
- instability type counts: `{'low_power_boundary': 8, 'mixed_or_weak_boundary': 8, 'statistical_threshold_fragility': 8, 'two_of_three_fragility': 8, 'backend_effect_suppression': 4, 'effect_threshold_fragility': 2, 'opposite_decisive_direction': 2}`

Boundary: offline diagnostic only. This audit does not train a trigger, select a threshold, change the main label table, create online features, or release Gate.

Diagnosis:
- The visual packet does not show coarse global projection failure: all 40 rows are marked projection-plausible in the initial review.
- Weak object support is the dominant visual pattern, so the current evidence favors boundary/scene-fragility over a clean detector replacement success story.
- This remains offline diagnostic evidence only; it cannot enter online features, label generation, threshold selection, or Gate.
