# CalibNeed Gov Audit

## 基础通过项

- [x] docs/task.md — 任务定义、在线动作、输入、标签体系、Current-T 协议
- [x] docs/bound.md — 信息边界，允许/禁止字段清单
- [x] docs/claim.md — 允许和禁止 claim，已补当前可写边界
- [x] docs/plan.md — 阶段计划，已补 smoke 修复状态和 Gate 阻断
- [x] out/gov/rep.json — 治理状态报告
- [x] out/gov/audit.md — 本文件

## 协议一致性

| 要求 | 状态 |
|------|:--:|
| 在线输出只包含 trigger 和 defer | OK |
| 禁止字段清单明确 | OK |
| 每个后续阶段都有 audit 输出要求 | OK |
| claim map 明确区分 allowed / forbidden | OK |
| 主线 scripts 不使用 delta truth 作为在线特征 | OK |
| 旧 candidate cache 不作为主线 Tb | OK |
| backend-on-T0 不使用 T_ref/GT 返回 Tb | OK |
| Strict LabelGen 使用 class + 3D IoU + Hungarian | OK |
| Per-box 统计含双向 Wilcoxon 和 exact McNemar | OK |
| Obs 不使用 GT、delta truth 或 post-calibration outcome | OK |
| Det sensitivity 满足 v1.8 通过线 | BLOCKED |
| Obs 足以放行 Gate | BLOCKED |

## 当前证据

- Det smoke：500 samples current-T0 cache 已重跑，输出不含扰动真值列。
- Detector sensitivity：not passed。nominal 到 severe recall 退化为 0.016058，且不单调；缺 LiDAR-only control 和 natural-variation baseline。
- LabelGen：两个 1500-sample backend-on-T0 `Tb` batch 已生成并合并为 3000 strict labels，leakage audit 通过。
- Per-box labels：`0=389, U=89, +=11, -=11`。
- Obs：3000-label NoCalib benefit Geo+Det linear AUC/AP 为 0.5826/0.0498，ExtraTrees AUC/AP 为 0.4710/0.0370；signal weak/not passed，`gate_ready=false`。
- Risk：3000-label NoCalib risk Geo+Det linear AUC/AP 为 0.5139/0.1058，只能写成 weak/not passed，不能写成 harm 可控。

## 结论

v1.8 smoke 执行链路已经修复。当前不能开始 Gate、threshold selection、Eval 或 benefit-compute Pareto。下一步应补 Det sensitivity control，并扩大 strict LabelGen 证据。
