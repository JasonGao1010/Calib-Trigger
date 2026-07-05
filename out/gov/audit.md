# CalibNeed Gov Audit

## 基础通过项

- [x] docs/task.md — 任务定义、在线动作、输入、标签体系、Current-T 协议
- [x] docs/bound.md — 信息边界，允许/禁止字段清单
- [x] docs/claim.md — 5 条允许 claim + 6 条禁止 claim + 5 级 claim 强度
- [x] docs/plan.md — 13 阶段执行计划，含决策门和执行顺序
- [x] out/gov/rep.json — 治理状态报告
- [x] out/gov/audit.md — 本文件

## 协议一致性

| 要求 | 状态 |
|------|:--:|
| 在线输出只包含 trigger 和 defer | OK |
| 禁止字段清单明确 | OK |
| 每个后续阶段都有 audit 输出要求 | OK（协议 §8 已定义） |
| claim map 明确区分 allowed / forbidden | OK |
| 主线 scripts 不使用 δ 真值作为在线特征 | 已修脚本，旧 parquet 已清列 |
| 旧 candidate cache 不作为主线 Tb | 已归档 proxy |
| backend-on-T0 不使用 T_ref/GT 返回 Tb | BLOCKED |
| Det sensitivity 满足 v1.8 通过线 | BLOCKED |

## 结论

Gov 基本文档存在，但执行审计发现 Det / LabelGen / Obs 产物不能作为 v1.8 通过证据。当前允许继续的下一步只有：修正后重跑 Det smoke，并先解决 leakage-free backend-on-T0 LabelGen。
