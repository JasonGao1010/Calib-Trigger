# Label-noise Independent Review Codebook

This kit is offline review material only. It must not be used as an online feature, label rewrite, threshold-selection input, or Gate-training input.

## Pass 1: Visual Blinded Review

File: `out/labelgen/independent_review_kit/visual_first_pass_blinded.csv`

Use this pass only for rows with a rendered panel. Do not look up backend labels while filling visual fields.

Fields to fill:
- `independent_projection_plausible`: yes / no / uncertain
- `independent_object_support_strength`: none / weak / medium / strong / uncertain
- `independent_reviewer_confidence`: low / medium / high
- `independent_notes`: short reason

Do not edit any other columns. The merge gate will reject changed tokens, changed case IDs, changed panel/context/evidence values, duplicate rows, missing rows, or extra rows.

## Pass 2: Mechanism Adjudication

File: `out/labelgen/independent_review_kit/mechanism_second_pass_adjudication.csv`

Use backend/effect columns only in this second pass. The prior mechanism hint is intentionally absent.

Allowed `independent_mechanism_label` values:
- weak_object_support_boundary
- strict_statistical_boundary
- backend_effect_suppression
- possible_true_backend_conflict
- stable_harmful_anchor
- backend_specific_harmful_call
- context_control_or_beneficial_anchor
- other_uncertain

Return contract: edit only `independent_projection_plausible`, `independent_object_support_strength`, `independent_mechanism_label`, `independent_reviewer_confidence`, and `independent_notes`. Do not edit `sample_token`, `case_id`, labels, backend/effect columns, panel paths, context columns, or row order.

Completion condition: every row in the original packet must have independent projection/object-support/mechanism/confidence fields filled with valid values. Then run `python scripts/audit_label_noise_review_kit_blinding.py` and `python scripts/merge_label_noise_independent_review_kit.py`; only after merge writes the reviewed packet should you run `python scripts/audit_label_noise_mechanism_confirmation.py --packet out/labelgen/label_noise_mechanism_confirmation_packet_reviewed.csv --out-json out/labelgen/label_noise_mechanism_confirmation_reviewed_audit.json --out-md out/labelgen/label_noise_mechanism_confirmation_reviewed_audit.md`.
