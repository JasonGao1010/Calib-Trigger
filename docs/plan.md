# CalibNeed 执行计划

## 阶段路线

| 顺序 | 短名 | 目标 | 状态 |
|------|------|------|:--:|
| 0 | Gov | 固定项目边界、命名、目录、审计和 claim 规则 | 已同步，保留研究阻断 |
| — | Perturb | 生成扰动 manifest，记录每个 scene 的 δ 参数 | 基本通过 |
| — | Det smoke | 500 sample DET_A T^0 缓存 + 敏感性校验 | cache 已修复，mean-score sensitivity 通过 |
| — | LabelGen rescue | backend-on-T0 标签生成 + 审计 | 3000 跑通，`+/-` 分布仍未过 |
| — | Obs 小实验 | Calib-only / Geo-only / Det-only / NoCalib | 3000 weak/not passed，label distribution blocked |
| 2 | Det | 全量 34,149 sample DET_A T^0 缓存 | 待执行 |
| 1 | Evid | 全量标签生成 + 在线证据构造 | 待执行 |
| 3 | Obs | 全量可观测性审计 | 待执行 |
| 4 | Base | 公平 baseline 建立 | 待执行 |
| 5 | Gate | 四头 trigger 训练（benefit/risk/waste/unknown） | 待执行 |
| 6 | Eval | 主评价 | 待执行 |
| 7 | Abl | 消融实验 | 待执行 |
| 8 | Paper | 论文撰写 | 待执行 |
| — | Protocol audit | 按 v1.8 顺序审计全部阶段状态 | 已完成，硬阻断在 Evid-A 标签分布 |

## 执行顺序说明

阶段编号仅用于命名。实际执行顺序：Gov → Perturb → Det smoke → LabelGen smoke → Obs 小实验 → Det 全量 → Evid 全量 → Obs 全量 → Base → Gate → Eval → Abl → Paper。

## 决策门

- Gov 通过：4 docs + 2 gov outputs 存在且内容完整
- Perturb 通过：scene-level manifest 覆盖全量 scene，并提供 sample_map 或等价映射审计
- Det smoke 通过：T0 坐标实现与协议一致，detector cache 不含 T_ref/delta/扰动参数真值，敏感性满足单调退化 + 2x 自然波动 + LiDAR-only 对照
- LabelGen 通过：只允许 g_b(I,P,T0)->Tb，禁止旧 candidate cache；匹配必须是 class + 3D IoU >= 0.3 + Hungarian；统计检验必须含双向 Wilcoxon 和 McNemar
- Obs 小实验通过：标签至少支撑 +/0/U，最好有少量 -；NoCalib AUC/AP 可计算；不得使用 δ 真值或 post-calibration outcome。若 `+/-` 太少，只能记为 sparse signal，不能放行 Gate。
- Det/Evid/Obs 通过：按协议 §8 各阶段通过线

## 当前阻断

v1.8 smoke 执行链路已修复，但还不能进入 Gate。当前阻断是：

1. Strict LabelGen 的 `+/-` 标签仍太少：3000 samples 中 `+=87` 为 2.90%，`-=45` 为 1.50%，均未达到 v1.8 的 3% 线。
2. Label protocol audit 已补 projection anomaly sanity check，但该方向性检查未支持 beneficial 富集；cross-backend readiness audit 确认本地缺 v1.8 同协议 I2P labels，因此 consistency 仍阻塞。
3. I2P v1.8 split preflight 已有入口，但必须实际运行 I2PNet、解析 `i2p_calib_results.jsonl`、再用同一 per-box 标签脚本生成 `i2p_perbox_labels.csv`，才能计算 cross-backend consistency。
4. Evid-B 仍是 smoke/partial：full feature universe、feature registry、split table、cost table、temporal leak audit 还没全量物化。
5. Obs 有 3000-sample weak signal，但 label distribution 未过，所以不能支持 Gate 训练、threshold selection 或 Eval 主表。

## 本轮顺序审计结论

`out/audit/protocol_execution_v1_8.json` 和 `.md` 已按协议顺序记录每个阶段的状态。当前能合法完成的是 Gov、Perturb、Det current-T0 cache、LiDAR-only control、reference baseline、paired sensitivity cache、3000 LabelGen rescue、strict per-box labels、projection anomaly sanity audit 和 Obs weak signal。第一个硬阻断仍是 Evid-A strict label distribution；label protocol audit 还缺 cross-backend consistency。该条件未过前，后续 Base / Gate / Eval / Abl / Paper 只能列为 blocked，不能写成完成。
