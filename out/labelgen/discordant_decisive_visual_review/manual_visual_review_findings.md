# Manual Visual Review Findings

- status: `diagnostic_only_preliminary_visual_review`
- source: `out/labelgen/discordant_decisive_visual_review/contact_sheet.png`
- scope: all 40 contact-sheet panels were viewed; 11 panels were opened at higher detail
- boundary: offline visual review only; no trigger training, no threshold selection, no main-label-table change, no online feature creation

## Preliminary Findings

1. No obvious global projection failure was visible in the inspected panels. This weakens the simple explanation that discordant decisive labels mainly come from a T0 projection implementation bug.
2. Many inspected panels show weak object support, empty road areas, far or small objects, or few visually strong per-box cues. This is consistent with statistical and 2-of-3 boundary fragility.
3. Tree shadow, roadside vegetation, parked vehicles, construction barriers, curved roads, and partial occlusion recur in representative panels. These scene conditions plausibly make backend-specific outcomes less stable, but the visual packet alone cannot quantify causality.
4. The two opposite-direction examples do not visually look like clean, high-confidence opposite effects. They should remain hard boundary review cases, not evidence for a stable beneficial-vs-harmful semantic contradiction.

## Decision

Gate remains blocked. This visual review only supports the diagnostic interpretation that current discordance is mostly boundary/scene-fragility, not a clean positive result. The next scoped step is either structured manual annotation of the 40 panels or an alternate detector/backend diagnostic.
