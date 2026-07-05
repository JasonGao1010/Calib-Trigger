# CalibNeed Worklog

## 阶段进度

| 阶段 | 状态 | 关键结果 |
|------|:--:|------|
| Gov | open | 文档和审计已同步到 v1.8 smoke 修复状态 |
| Perturb | usable | 850 scenes / 34,149 samples，FRONT static-offset |
| Det smoke | usable smoke | 已按 current-T0 重跑 500 samples，输出不含扰动真值列 |
| Detector sensitivity | passed | LiDAR-only、reference baseline、paired sensitivity 均已补；mean score 严格单调退化 |
| LabelGen backend | usable smoke | BEVCalib backend-on-T0 已生成 500 条 leakage-free `Tb` |
| Per-box 标签 | usable sparse | 1500 strict labels：`0=993, U=439, +=45, -=23`；harmful 仍不足 3% |
| Obs | label-distribution blocked signal | 1500 NoCalib benefit/risk 有弱信号，但 harmful labels 不足，不能放行 Gate |
| Protocol audit | blocked at Evid-A label distribution | 已按 v1.8 顺序落盘每阶段状态，Base/Gate/Eval/Abl/Paper 不能合法启动 |

## 核心发现

1. Perturb manifest 基本可用，但它只能用于扰动构造和离线审计，不能进入在线特征。
2. Det smoke 当前 cache 已按 T0 重跑，TransFusion-LiDAR control、reference baseline 和 paired sensitivity 已补；按 v1.8 mean detection score 判据，BEVFusion sensitivity 通过。
3. BEVCalib 普通 `forward()` 的 GT 返回路径不能用；当前 LabelGen 改为直接从 backend heads 预测 `Tb`。
4. Strict LabelGen 已扩到 1500，说明链路不再卡在工程层；真正的问题变成 harmful 标签稀疏。
5. 1500 Obs 已看到 NoCalib benefit signal：linear AUC 0.5847 / AP 0.0738；risk 方向也有弱信号：linear AUC 0.625 / AP 0.0456。
6. 不能写 Gate ready：harmful 只有 23/1500 = 1.53%，未达到 v1.8 的 3% 线。
7. `pipeline_1k` 和旧 `run_labelgen_smoke.py` 已归档为 proxy，不属于主线证据。

## 启示

下一步不是开 Gate。现在 Det sensitivity 已补过，1500 LabelGen 也跑通，但 Gate 仍被 harmful labels 太少和 Evid-B 未全量物化拦住。后续应优先补 harmful evidence，再决定是否进入 Gate。

## 2026-07-05 1500-sample LabelGen expansion

已新增并运行 `run_det_from_info_cache.py`，从 `/home/jasongao/Data/CalibGuard/nuscenes/calibneed_det_2k_T0.pkl` 生成 `out/det/t0_1500_pred.parquet`。随后用同一 cache 重跑 BEVCalib backend 和 strict per-box labels。结果为 `0=993, U=439, +=45, -=23`。Benefit 达到 3.00%，harmful 仍只有 1.53%，所以 first hard blocker 仍在 Evid-A label distribution。

## 2026-07-05 v1.8 顺序复核

已重跑轻量复核：`generate_perturb_manifest.py`、`run_det_sensitivity.py`、`run_obs_smoke.py`。初始结果是 Perturb 可复现、Det sensitivity not passed、Obs 只有 sparse benefit signal。随后已补 LiDAR-only control、reference baseline 和 paired sensitivity，把 Det sensitivity 修正为 mean-score passed。新增 `out/audit/protocol_execution_v1_8.json` 和 `.md`，把 v1.8 从 Gov 到 Paper/Bank/D2 的顺序状态写成审计产物。

## 2026-07-05 LiDAR-only control

已新增并运行 `run_lidar_control_smoke.py`，用 TransFusion-LiDAR 在同一 500-sample smoke set 上生成 `out/det/lidar_control_pred.parquet`。control 报告显示该模型不使用 camera 或 camera-LiDAR extrinsic；按 mean detection score control criterion，通过 LiDAR-only 对照。

## 2026-07-05 Reference + paired sensitivity

已新增并运行 `run_det_reference_smoke.py` 和 `run_det_paired_sensitivity_smoke.py`。reference/no-perturb cache 写入 `out/det/ref_pred.parquet`，paired sensitivity 写入 `out/det/paired_sensitivity_pred.parquet`。paired 设计为 125 个 base samples × nominal/mild/medium/severe 四等级。按协议里的 mean detection score 判据，BEVFusion score 为 `0.058288 → 0.058251 → 0.058099 → 0.057868`，严格单调退化，且 severe degradation 超过 2x natural baseline。recall 不严格单调，只保留为 audit。
