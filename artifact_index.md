# CalibNeed Artifact Index

这个索引只记录 CalibNeed 当前工作区资产。README 是主叙事入口，worklog 记录压缩历史，AGENTS 记录协作规则。

## Documents

- `README.md`: CalibNeed 总入口和当前研究判断。
- `docs/calibneed_problem_definition.md`: 任务、输入输出和评价指标。
- `docs/calibneed_information_boundary.md`: executable trigger 的允许和禁止信息。
- `docs/calibneed_claim_evidence_map.md`: 当前可写 claim、证据和未完成边界。
- `docs/calibneed_cn1e_evid_plus_protocol.md`: evidence universe、成本层级和泄漏边界。
- `docs/calibneed_cn1e_mat1_feature_materialization.md`: 第一批 current-state 特征物化说明。
- `docs/calibneed_cn1e_mat2_final_evidence_materialization.md`: Mat2 后 feature-insufficient 边界。
- `docs/calibneed_cnraw0_raw_asset.md`: raw nuScenes substrate 审计。
- `docs/calibneed_cnraw1_projection_edge.md`: raw projection / edge evidence 与 sanity panel。
- `docs/calibneed_cnraw2_detector_support.md`: detector-support source blocker。

## Outputs

- `outputs/calibneed_cn0_workspace_governance_audit.json`: CalibNeed-only 工作区治理状态。
- `outputs/cn1_*`: CN-1 evidence / label / split / cost / leak / report。
- `outputs/cn1e_*`: CN-1E protocol、Mat1、Mat2 feature registry、table、leak 和 source audit。
- `outputs/cn2_*`: CN-2 weak-evidence observability audit。
- `outputs/cn2e_*`: CN-2E Obs+ on Mat1 features。
- `outputs/cn2f_*`: CN-2F ObsFinal on Mat2 features。
- `outputs/raw_*`: CN-Raw0/Raw1 raw substrate、projection、edge、registry、leak 和 report。
- `outputs/raw1_*`: Raw1 projection sanity cases/report/audit。
- `outputs/raw2_*`: Raw2 detector-support source scan、registry、leak、cost 和 blocker report。

## Scripts

- `scripts/audit_calibneed_cn0_governance.py`
- `scripts/audit_cn1_evid.py`
- `scripts/audit_cn2_obs0.py`
- `scripts/audit_cn2e_obs_plus.py`
- `scripts/audit_cn2f_obs_final.py`
- `scripts/materialize_cn1e_evid_plus_mat1.py`
- `scripts/materialize_cn1e_evid_plus_mat2.py`
- `scripts/materialize_cnraw0_asset.py`
- `scripts/materialize_cnraw1_projection_edge.py`
- `scripts/materialize_cnraw2_detector_support.py`
- `scripts/audit_cnraw1_projection_sanity.py`

## Paper Assets

- `paper/calibneed/figures/raw1_proj_sanity_panel.pdf`: Raw1Q 投影 sanity panel。

## Current Boundary

CalibNeed 当前仍处于 evidence construction / observability audit 阶段。没有 trigger training，没有 threshold selection，没有 CN-3 Base / CN-4 Gate，也没有 benefit-compute Pareto 主结果。
