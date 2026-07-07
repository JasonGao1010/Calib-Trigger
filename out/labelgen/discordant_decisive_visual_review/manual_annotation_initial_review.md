# Initial Visual Annotation Review

- status: `diagnostic_only_initial_visual_annotation`
- rows: `40`
- projection plausible counts: `{'yes': 40}`
- dominant visual condition counts: `{'empty_road': 19, 'parked_or_construction': 12, 'curve_or_intersection': 5, 'occlusion_or_shadow': 2, 'small_or_far_objects': 2}`
- object support counts: `{'weak': 25, 'medium': 15}`

Boundary: diagnostic-only initial visual annotation. It does not train a trigger, select a threshold, change the main label table, create online features, or release Gate.

Interpretation: weak object support and difficult scene conditions recur across the packet. This supports the boundary/scene-fragility diagnosis only and still needs independent human confirmation or alternate detector/backend diagnostics.
