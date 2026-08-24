# Returned Independent Review Intake Precheck

- status: `awaiting_returned_independent_review`
- returned visual: `out/labelgen/independent_review_kit/returned_external_review/visual_first_pass_blinded.csv`
- returned mechanism: `out/labelgen/independent_review_kit/returned_external_review/mechanism_second_pass_adjudication.csv`
- missing returned files: `['out/labelgen/independent_review_kit/returned_external_review/visual_first_pass_blinded.csv', 'out/labelgen/independent_review_kit/returned_external_review/mechanism_second_pass_adjudication.csv']`
- blocking reasons: `['returned review CSV files are missing']`

Boundary: this precheck only validates returned reviewer files before merge. It does not generate a reviewed packet, confirm a mechanism, change labels, train Gate, select thresholds, or release the Evid-A blocker.
