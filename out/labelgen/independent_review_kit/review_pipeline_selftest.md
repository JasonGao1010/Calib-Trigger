# Label-noise review pipeline self-test

- status: passed
- empty review blocked: true
- invalid enum review blocked: true
- tampered context review blocked: true
- returned-review intake waits for missing returned files: true
- returned-review intake blocks invalid enum values: true
- returned-review intake blocks tampered context columns: true
- returned-review intake accepts a complete fixture for merge-gate validation: true
- complete fixture review reaches diagnostic-only confirmation: true
- main reviewed packet exists after self-test: false

Boundary: this self-test uses temporary fixture files only. It does not create the main reviewed packet, change labels, train Gate, select thresholds, or release the Evid-A blocker.
