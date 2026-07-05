# CalibNeed Artifact Index

## Canonical Docs

- `README.md`: master narrative and current status.
- `docs/task.md`: task definition and online action boundary.
- `docs/bound.md`: allowed/forbidden information boundary.
- `docs/claim.md`: allowed and forbidden claim map.
- `docs/plan.md`: execution route and current blockers.
- `CalibNeed_route_protocol_v1.8.tex`: protocol source.

## Current Evidence Status

| Area | Artifact | Status | Use |
|------|----------|--------|-----|
| Gov | `out/gov/rep.json`, `out/gov/audit.md` | needs stronger audit | governance only |
| Perturb | `out/perturb/manifest.csv`, `out/perturb/report.json` | usable | FRONT static-offset perturbation construction |
| Det | `out/det/smoke_pred.parquet` | invalidated | rerun after T0 fix before evidence use |
| Det | `out/det/sensitivity_report.json` | not passed | diagnostic only |
| LabelGen | `out/labelgen/full_report.json` | blocked | BEVCalib gt_T leakage audit blocker |
| LabelGen | `out/labelgen/smoke_report.json` | invalidated | diagnostic only |
| LabelGen | `out/labelgen/perbox_report.json` | blocked | strict matching and leakage-free Tb missing |
| Obs | `out/obs/smoke_report.json` | inconclusive | not Obs evidence |
| Obs | `out/obs/pipeline_1k_report.json` | archived proxy invalid | not mainline evidence |

## Archived Proxy

- `archive/proxy/run_labelgen_smoke.py`: old candidate-cache proxy; not v1.8 evidence.
- `archive/proxy/run_pipeline_1k.py`: old approximate-label pipeline; not v1.8 evidence.

## Next Required Artifacts

1. Rerun Det smoke with fixed `T0_cam2lidar = Tref_cam2lidar @ delta_camera`.
2. Produce a leakage-free backend `Tb` cache from `g_b(I,P,T0)->Tb`.
3. Produce strict LabelGen labels with class + 3D IoU >= 0.3 + Hungarian matching, bidirectional Wilcoxon, and McNemar.
4. Rerun Obs only after LabelGen audit passes.
