# CalibNeed Worklog

## 阶段进度

| 阶段 | 状态 | 关键结果 |
|------|:--:|------|
| Gov | open | 文档和审计已同步到 v1.8 smoke 修复状态 |
| Perturb | usable | 850 scenes / 34,149 samples，FRONT static-offset |
| Det smoke | usable smoke | 已按 current-T0 重跑 500 samples，输出不含扰动真值列 |
| Detector sensitivity | passed | LiDAR-only、reference baseline、paired sensitivity 均已补；mean score 严格单调退化 |
| LabelGen backend | usable smoke | BEVCalib backend-on-T0 已生成 500 条 leakage-free `Tb` |
| Per-box 标签 | usable sparse | strict labels：`0=389, U=89, +=11, -=11` |
| Obs | sparse signal | NoCalib benefit smoke AUC/AP 可计算，但正例太少，不能放行 Gate |
| Protocol audit | blocked at Evid-A label distribution | 已按 v1.8 顺序落盘每阶段状态，Base/Gate/Eval/Abl/Paper 不能合法启动 |

## 核心发现

1. Perturb manifest 基本可用，但它只能用于扰动构造和离线审计，不能进入在线特征。
2. Det smoke 当前 cache 已按 T0 重跑，TransFusion-LiDAR control、reference baseline 和 paired sensitivity 已补；按 v1.8 mean detection score 判据，BEVFusion sensitivity 通过。
3. BEVCalib 普通 `forward()` 的 GT 返回路径不能用；当前 LabelGen 改为直接从 backend heads 预测 `Tb`。
4. Strict LabelGen 已跑通，说明链路不再卡在工程层；真正的问题变成 `+/-` 样本稀疏。
5. Obs 已看到 NoCalib benefit signal：linear AUC 0.6591 / AP 0.052，ExtraTrees AUC 0.7841 / AP 0.1002；但 test benefit 正例只有 4 个。
6. Risk 方向失败：NoCalib linear AUC 0.2105 / AP 0.0179，不能写成 harm 可控。
7. `pipeline_1k` 和旧 `run_labelgen_smoke.py` 已归档为 proxy，不属于主线证据。

## 启示

下一步不是开 Gate。现在 Det sensitivity 已补过，但 Gate 仍被 LabelGen 的 `+/-` 正例太少和 Evid-B 未全量物化拦住。后续应先扩大 strict labels，再决定是否进入 Gate。

## 2026-07-05 v1.8 顺序复核

已重跑轻量复核：`generate_perturb_manifest.py`、`run_det_sensitivity.py`、`run_obs_smoke.py`。初始结果是 Perturb 可复现、Det sensitivity not passed、Obs 只有 sparse benefit signal。随后已补 LiDAR-only control、reference baseline 和 paired sensitivity，把 Det sensitivity 修正为 mean-score passed。新增 `out/audit/protocol_execution_v1_8.json` 和 `.md`，把 v1.8 从 Gov 到 Paper/Bank/D2 的顺序状态写成审计产物。

## 2026-07-05 LiDAR-only control

已新增并运行 `run_lidar_control_smoke.py`，用 TransFusion-LiDAR 在同一 500-sample smoke set 上生成 `out/det/lidar_control_pred.parquet`。control 报告显示该模型不使用 camera 或 camera-LiDAR extrinsic；按 mean detection score control criterion，通过 LiDAR-only 对照。

## 2026-07-05 Reference + paired sensitivity

已新增并运行 `run_det_reference_smoke.py` 和 `run_det_paired_sensitivity_smoke.py`。reference/no-perturb cache 写入 `out/det/ref_pred.parquet`，paired sensitivity 写入 `out/det/paired_sensitivity_pred.parquet`。paired 设计为 125 个 base samples × nominal/mild/medium/severe 四等级。按协议里的 mean detection score 判据，BEVFusion score 为 `0.058288 → 0.058251 → 0.058099 → 0.057868`，严格单调退化，且 severe degradation 超过 2x natural baseline。recall 不严格单调，只保留为 audit。
