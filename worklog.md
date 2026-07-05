# CalibNeed Worklog

## 阶段进度

| 阶段 | 状态 | 关键结果 |
|------|:--:|------|
| Gov | open | 文档和审计已同步到 v1.8 smoke 修复状态 |
| Perturb | usable | 850 scenes / 34,149 samples，FRONT static-offset |
| Det smoke | usable smoke | 已按 current-T0 重跑 500 samples，输出不含扰动真值列 |
| Detector sensitivity | not passed | recall 退化不单调，缺 LiDAR-only 对照和自然波动基线 |
| LabelGen backend | usable smoke | BEVCalib backend-on-T0 已生成 500 条 leakage-free `Tb` |
| Per-box 标签 | usable sparse | strict labels：`0=389, U=89, +=11, -=11` |
| Obs | sparse signal | NoCalib benefit smoke AUC/AP 可计算，但正例太少，不能放行 Gate |

## 核心发现

1. Perturb manifest 基本可用，但它只能用于扰动构造和离线审计，不能进入在线特征。
2. Det smoke 当前 cache 已按 T0 重跑，但 sensitivity 仍没有通过 v1.8。
3. BEVCalib 普通 `forward()` 的 GT 返回路径不能用；当前 LabelGen 改为直接从 backend heads 预测 `Tb`。
4. Strict LabelGen 已跑通，说明链路不再卡在工程层；真正的问题变成 `+/-` 样本稀疏。
5. Obs 已看到 NoCalib benefit signal：linear AUC 0.6591 / AP 0.052，ExtraTrees AUC 0.7841 / AP 0.1002；但 test benefit 正例只有 4 个。
6. Risk 方向失败：NoCalib linear AUC 0.2105 / AP 0.0179，不能写成 harm 可控。
7. `pipeline_1k` 和旧 `run_labelgen_smoke.py` 已归档为 proxy，不属于主线证据。

## 启示

下一步不是开 Gate。现在 smoke 链路已经修通，但 Gate 仍被两个研究条件拦住：Det sensitivity 未通过，LabelGen 的 `+/-` 正例太少。后续应先补 LiDAR-only / natural-variation sensitivity control，并扩大 strict labels，再决定是否进入 Gate。
