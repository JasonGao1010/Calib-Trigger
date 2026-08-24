# Repository Instructions

## Scientific priority

- Treat scientific and semantic correctness as the completion criterion. A successful run or passing test is not evidence that a scientific claim is valid.
- Confirm sample identity, coordinate direction, transform composition, data split, label construction, and information availability at the point each value is consumed.
- Keep controlled perturbation truth, reference calibration, annotations, candidate calibration output, post-calibration detections, and offline labels outside every online inference or evidence path.
- Distinguish implementation readiness, real execution, verified results, and supported scientific conclusions.

## Implementation

- Keep one authoritative implementation for each function. Modify it directly and remove superseded branches, wrappers, generated patches, and versioned copies.
- Prefer short, stable names and repository-relative defaults. External datasets, source trees, and checkpoints must be configured through `scripts/paths.py` or its environment variables.
- Keep the code direct and minimal. Do not add migration scripts, compatibility layers, workflow gates, or reports unrelated to a concrete scientific risk.
- Add concise English comments only where they explain a scientific assumption, coordinate convention, invariant, or non-obvious boundary.
- Preserve sample tokens through data loaders and validate one-to-one identity before associating predictions.
- Use the single label-independent scene split in `scripts/splits.py`; do not create a second split rule.

## Workspace hygiene

- Generated outputs belong under `out/` and must not be committed.
- Do not retain caches, temporary files, obsolete results, backups, duplicate implementations, or unreferenced documents in the working tree.
- Search references before deleting or renaming a file, then update code and documentation in the same change.

## Validation and claims

- Run focused local tests after code changes. For strict scientific review, also run the relevant real-data path when its licensed data, external backends, checkpoints, and hardware are available.
- Never describe synthetic values, partial runs, static checks, or development-set analysis as final experimental evidence.
- Do not make performance, novelty, safety, or generalization claims unless current artifacts directly support them.
- For generated Chinese documents or figures, verify that Chinese text renders in SimSun and English text in Times New Roman; configuration alone is not proof of rendering.
