# External Reviewer Archive Roundtrip Audit

- status: `archive_roundtrip_passed`
- archive: `out/labelgen/independent_review_kit/external_reviewer_bundle.tar.gz`
- archive sha256: `12081ee50e0d7728e5087041c2c738098910a8ca26b031d2b381f41400040b66`
- files after extraction: `46`
- panel files: `40`
- visual rows: `40`
- mechanism rows: `131`
- blocking reasons: `[]`

Boundary: this audit only checks that the external-review archive can be extracted and matches the allowed manifest. It does not complete independent review, merge returned files, confirm a mechanism, change labels, train Gate, select thresholds, or release the Evid-A blocker.
