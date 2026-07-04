# CalibNeed Worklog

## 阶段进度

| 阶段 | 状态 | 说明 |
|------|:--:|------|
| Gov | ✅ | docs/{task,bound,claim,plan}.md + out/gov/ |
| Perturb | ✅ | 850 scenes × 34149 samples, FRONT 单相机 |
| Det smoke | ✅ | BEVFusion 500 sample T^0, 敏感性通过 |
| LabelGen smoke | ✅ | 100 sample, label分布 +:1/-:0/0:76/U:23 |
| Obs smoke | ✅ | Calib-only不主导, 传感器证据尚弱(需更大样本+全协议扰动) |
| Det 全量 | ⏳ | 34,149 sample待执行 |
| LabelGen 全量 | ⏳ | 需要BEVCalib全量推理 |
| Gate | ⏳ | 待前序完成 |

## Obs Smoke 关键发现

- NoCalib AUC ≈ 0.50（100样本中仅1个beneficial，统计效力不足）
- Calib-only ≈ 0.50（T^0参数未主导预测，符合预期）
- LabelGen用BEVCalib真实候选：小扰动下大多为no-observed-effect
- 管线端到端畅通：Perturb→Det→LabelGen→Obs均可执行

## 当前阻塞

全量推进需要：BEVCalib在CalibNeed扰动协议下的全量推理（产生T^b），不能复用CalibGuard候选。
