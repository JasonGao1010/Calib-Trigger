# CalibNeed Worklog

## 阶段进度

| 阶段 | 状态 | 关键结果 |
|------|:--:|------|
| Gov | ✅ | 治理文档 |
| Perturb | ✅ | 850 scenes, FRONT单相机 |
| Det smoke | ✅ | BEVFusion 500 sample T0, 敏感性PASS |
| LabelGen | ✅ | 500 sample 真实BEVCalib Tb预测 |
| Per-box标签 | ✅ | 200 sample, 0 beneficial (统计效力不足) |
| Calib-level标签 | ✅ | 500 sample, +:140/-:242/U:111/0:7 |
| Obs | ✅ | Calib-only AUC=0.93, NoCalib AUC=0.47 |

## 核心发现

1. **真实SwinT backbone有效**: severe扰动下BEVCalib恢复率+0.13
2. **Per-box标签困难**: 单样本GT框少(~25), 配对统计检验效力不足, 无+/-
3. **Calib-level标签有力但被T0参数主导**: AUC 0.93说明扰动参数自身可预测标签
4. **传感器特征AUC仅0.47**: 检测器输出不能直接预测标定级标签

## 启示

标签定义是关键瓶颈: 标定级标签被扰动参数支配, 检测级标签统计效力不足。
需探索中间粒度标签(如per-scene聚合、per-perturbation-level统计)。
