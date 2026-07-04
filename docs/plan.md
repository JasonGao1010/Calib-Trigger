# CalibNeed 执行计划

## 阶段路线

| 顺序 | 短名 | 目标 | 状态 |
|------|------|------|:--:|
| 0 | Gov | 固定项目边界、命名、目录、审计和 claim 规则 | 执行中 |
| — | Perturb | 生成扰动 manifest，记录每个 scene 的 δ 参数 | 待执行 |
| — | Det smoke | 500 sample DET_A T^0 缓存 + 敏感性校验 | 待执行 |
| — | LabelGen smoke | 500 sample per-box 标签生成 + 审计 | 待执行 |
| — | Obs 小实验 | Calib-only / Geo-only / Edge-only / NoCalib | 待执行 |
| 2 | Det | 全量 34,149 sample DET_A T^0 缓存 | 待执行 |
| 1 | Evid | 全量标签生成 + 在线证据构造 | 待执行 |
| 3 | Obs | 全量可观测性审计 | 待执行 |
| 4 | Base | 公平 baseline 建立 | 待执行 |
| 5 | Gate | 四头 trigger 训练（benefit/risk/waste/unknown） | 待执行 |
| 6 | Eval | 主评价 | 待执行 |
| 7 | Abl | 消融实验 | 待执行 |
| 8 | Paper | 论文撰写 | 待执行 |

## 执行顺序说明

阶段编号仅用于命名。实际执行顺序：Gov → Perturb → Det smoke → LabelGen smoke → Obs 小实验 → Det 全量 → Evid 全量 → Obs 全量 → Base → Gate → Eval → Abl → Paper。

## 决策门

- Gov 通过：4 docs + 2 gov outputs 存在且内容完整
- Perturb 通过：perturb/manifest.csv 覆盖全量 sample，perturb audit 通过
- Obs 小实验通过：NoCalib 仍优于 Rand，Calib-only 不接近 Full Need
- Det/Evid/Obs 通过：按协议 §8 各阶段通过线
