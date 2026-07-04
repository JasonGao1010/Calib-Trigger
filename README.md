# CalibNeed

CalibNeed 研究一个很直接的问题：在线系统在花计算量做外参标定之前，能不能先判断“现在是否需要标定”。

当前任务不是选择某个已经生成的外参更新，也不是证明某个更新一定安全。CalibNeed 的在线输出只有两种：

- `trigger_calibration`
- `defer`

如果触发，外部标定模块再运行；如果延迟，系统继续使用当前外参。离线标签只用于训练和审计，不能进入在线特征。

## Current Judgment

CalibNeed 现在已经完成数据契约、弱证据审计、第一轮证据补全、raw nuScenes 投影/边缘证据和 detector-support source audit。结论是：严格 GT-free 的 pre-calibration evidence 已经有部分可观测信号，但还不足以训练可执行 trigger。

最重要的当前边界：

- CN-1 建立了 34,149 个 sample 的 evidence table、68,298 行离线 label table 和 scene-level split。
- CN-2 的弱特征审计显示 held-out beneficial-vs-no-risk AUC 上限只有 0.538372。
- CN-1E-Mat1 物化 17 个 current-state GT-free 特征，CN-2E held-out AUC 上限提升到 0.606614。
- CN-1E-Mat2 后，dev beneficial-vs-no-risk AUC 上限为 0.610120，但 `det` 和 `tmp` 证据仍缺。
- CN-Raw0 确认 raw nuScenes substrate 可用：34,149 samples、850 scenes、204,894 camera rows、307,341 sweep rows。
- CN-Raw1 已物化 raw projection / edge evidence，blocking leakage 为 0。
- CN-Raw1Q 完成 50 个 camera case 的投影 sanity panel，自动红旗为 0。
- CN-Raw2 发现 detector-support consistency 当前被 current-T0 detector prediction cache 缺失阻塞。

所以当前不能写成 trigger 成功、threshold 已选、Base/Gate 已跑或 benefit-compute Pareto 成立。

## Information Boundary

Executable trigger 只能使用标定执行前可见的信息：

- 当前外参 `T0`
- 当前图像和 LiDAR
- 当前外参下的 projection / edge / support evidence
- 当前 detector output under `T0`
- 当前置信度、不确定性、多相机一致性、时序稳定性
- 在线可得 metadata

严禁作为在线输入：

- GT boxes / depth / segmentation
- 离线 beneficial / harmful / no-risk labels
- post-calibration outcome 或 metric
- candidate calibration output
- oracle source / rank
- 任何由 held-out audit 派生的特征

## Main Assets

- `docs/calibneed_problem_definition.md`
- `docs/calibneed_information_boundary.md`
- `docs/calibneed_claim_evidence_map.md`
- `docs/calibneed_cn1e_evid_plus_protocol.md`
- `docs/calibneed_cn1e_mat1_feature_materialization.md`
- `docs/calibneed_cn1e_mat2_final_evidence_materialization.md`
- `docs/calibneed_cnraw0_raw_asset.md`
- `docs/calibneed_cnraw1_projection_edge.md`
- `docs/calibneed_cnraw2_detector_support.md`

核心输出在 `outputs/`：`cn1*`、`cn1e*`、`cn2*`、`cn2e*`、`cn2f*`、`raw_*`、`raw1_*`、`raw2_*`。

Raw1 sanity panel 位于 `paper/calibneed/figures/raw1_proj_sanity_panel.pdf`。

## Next Step

下一步不是训练 trigger，而是先补 current-T0 detector prediction cache。只有合法 detector cache 物化后，才能继续 detector-support observability audit，再讨论 CN-3 Base 和 CN-4 Gate。
