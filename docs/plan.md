# CalibNeed 执行计划

## 阶段路线

| 顺序 | 短名 | 目标 | 状态 |
|------|------|------|:--:|
| 0 | Gov | 固定项目边界、命名、目录、审计和 claim 规则 | 已同步，保留研究阻断 |
| — | Perturb | 生成扰动 manifest，记录每个 scene 的 δ 参数 | 基本通过 |
| — | Det smoke | 500 sample DET_A T^0 缓存 + 敏感性校验 | cache 已修复，mean-score sensitivity 通过 |
| — | LabelGen rescue | backend-on-T0 标签生成 + 审计 | BEVCalib/I2P 同协议标签已跑通，主 `+/-` 分布仍未过 |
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
2. Label protocol audit 已补 projection anomaly sanity check 和 cross-backend consistency。I2P 同协议 3000 labels 为 `0=2282, U=589, +=75, -=54`，all-label Cohen kappa 为 0.517，超过 v1.8 的 0.2 线。
3. 仍要保留边界：projection anomaly 未支持 beneficial 富集；cross-backend decisive-union 子集一致性差，说明 `+/-` 边界样本仍不稳定。
4. Label distribution autopsy 已补：BEVCalib 主表还差 `+3` 个 beneficial 和 `+45` 个 harmful 才到 3%，harmful 稀疏是主要问题；放宽统计或 effect-only 都不能干净解除 blocker。
5. Harmful-scarce rescue v2 已跑完 1500 diagnostic samples，结果为 `0=1349, U=63, +=61, -=27`；诊断性合并 4500 后 harmful 仍只有 1.60%，所以 label distribution blocker 不变。
6. Evid-B 已物化：`out/evid/x.csv` 覆盖 3000 samples / 40 GT-free features，registry、split、cost、cross/context、past-only temporal 和 leakage audit 均已落盘；状态是 artifact gate passed 但 label distribution blocked。
7. 全量 Det/Evid 非人工预检已补：34,149-row token index 已生成，full current-T0 info cache 已准备完成，forbidden-key audit 通过；还没有运行全量 BEVFusion detector 推理，不能写成全量 detector result。
8. Backend-instability / label-noise audit 已补：BEVCalib/I2P decisive-union 同号稳定率只有 8.37%，稳定 `+/-` 只有 `+14/-6`，所以统一 Gate 训练风险更高。
9. Discordant decisive review 已补：不稳定样本主要来自 2-of-3 边界脆弱和统计阈值脆弱，opposite direction 只有 2 例。
10. Harmful scarcity backend-semantics audit 已补：harmful 后端并集为 93，但同号稳定 harmful 只有 6；不能通过后端并集重标绕过 3% 线。
11. Strict label enrichment feasibility audit 已补：有 6 个点估计弱候选 slice，但 robust 候选为 0；只能指导下一轮诊断采样。
12. Strict enrichment rescue v3 已跑完：800 个 diagnostic 样本分布为 `0=722, U=36, +=36, -=6`；beneficial 达到 4.50%，harmful 只有 0.75%，所以只证明 beneficial 富集，不解决 harmful scarcity。
13. v3 arm autopsy 已补：没有任何 arm 达到 harmful 3%，下一轮不应重复 weak-slice / parking / intersection / medium-severe 这些 context arm。
14. Harmful-specific rescue v4 已跑完：800 个 diagnostic 样本分布为 `0=701, U=59, +=22, -=18`；harmful 提升到 2.25%，仍低于 3%，所以 Gate 仍 blocked。
15. v4 子臂归因显示 `any_harmful_neighbor_tight` 达到 `8/247 = 3.24%`，但这是局部线索，不是整体分布通过；下一步只能围绕该局部方向继续诊断。
16. Harmful-neighbor tight rescue v5 已跑完：剩余紧邻候选只有 79 个，分布为 `0=74, +=3, U=1, -=1`；v4 局部 harmful 富集没有复现。
17. v5 结论是路线耗尽：不能继续重复 tight harmful-neighbor 采样，下一步必须转向后端语义、label-noise、替代 detector/backend 或新的 evidence axis。
18. v5 后下一证据轴审计已补：重复 tight harmful-neighbor、backend union 重标和重复 MV2D tiny runtime 都不能释放 Gate；当前最合适的下一轴是 label-noise mechanism / independent confirmation。
19. Label-noise mechanism confirmation packet 已补：131 行 offline review packet 覆盖 93 个 harmful-union、6 个 stable harmful、14 个 stable beneficial 和 40 个已有视觉复核样本；它只服务独立确认，不能进入在线特征或主标签表。
20. Independent-confirmation audit 已补：当前 `0/131` 行完成独立复核，状态为 `awaiting_independent_confirmation`；因此不能写成 label-noise mechanism 已确认。
21. Two-pass independent review kit 已补：40 行视觉盲审表隐藏后端标签，131 行机制判读表不带 prior mechanism hint；codebook/manifest 已写明只能填写独立复核字段，其他上下文/证据列不能改。它只是复核入口，不能释放 Gate。
22. Review kit blinding/coverage audit 已补：视觉盲审表无后端标签、prior hint 或旧人工解释；机制判读表排除 prior mechanism hint 和旧人工解释，覆盖与 131 行 packet 对齐。这只证明复核入口合规，不是真实复核完成。
23. Review kit handoff audit 已补：记录 codebook、两张复核表、40 张视觉 panel assets、blinding audit、merge audit 和 self-test 的哈希，当前状态为可交付等待外部独立复核。这只证明交付包版本一致且视觉材料齐全，不是真实复核完成。
24. External reviewer bundle 已补：将 codebook、两张复核表、contact sheet 和 40 张视觉 panel assets 复制到可发送目录，并写入 bundle manifest。它只是离线交付包，不是真实复核完成。
25. External reviewer bundle archive 已补：单文件归档只包含 reviewer-facing 白名单材料和 40 张视觉 panel assets；它只是便于交付和审计内容完整性，不是真实复核完成。
26. External reviewer archive roundtrip audit 已补：归档可解包，成员列表、文件哈希、40 张 panel、两张复核 CSV 行数和空白复核字段均通过；它只证明交付包可恢复，不是真实复核完成。
27. Returned-review intake precheck 已补：当前未收到外部 reviewer 返回的两张完成 CSV，状态为等待返回；若将来有返回物，它会先检查 token 顺序、不可改列、枚举和值完整性，不直接生成 reviewed packet。
28. Independent-review merge gate 已补：当前视觉盲审 `0/40`、机制判读 `0/131` 完成，merge 被拒收；空复核、非法枚举、token 覆盖错误或误改上下文列都不会生成 reviewed packet。
29. Reviewed-packet confirmation 入口已补：confirmation audit 支持 `--packet` 指向 reviewed packet；当前 reviewed packet 缺失，提前审计只会返回 missing，不会确认机制。
30. Review pipeline self-test 已补：临时样本证明空复核、非法枚举和误改上下文列都会被 merge gate 拒收，完整临时复核也只进入 diagnostic-only confirmation；这不是真实独立复核完成。
31. Discordant decisive visual review packet 已补：40 个代表样本已生成视觉面板，但还需要人工逐例复核，不能直接转成结论或特征。
32. Manual visual review findings 已补：初查未见明显全局投影错误，更像弱目标支持、遮挡、树影、弯道和统计边界样本导致的摇摆；仍需结构化标注或替代 detector/backend 验证。
33. Manual annotation template 已补：40 个视觉样本已转成统一人工标注表，下一步可填写 projection plausibility、视觉场景条件和 reviewer confidence。
34. Initial visual annotation review 已补：40 行均已初始标注，弱 object support 为主，仍需独立确认或替代 detector/backend 诊断。
35. Visual/label-instability correlation 已补：40 行粗看 projection plausible 全为 yes，weak object support 为 25/40；它只支持边界/场景脆弱诊断。
36. Alternate detector/backend preflight 已补：MV2D 是候选 detector 诊断，但还缺 CalibNeed current-T0 package、runtime、parser 和 leakage audit；旧 CalibGuard MV2D 不能复用为本课题证据。
37. MV2D current-T0 tiny prepare 已补：8-row package 和 input contract audit 已落盘，forbidden-key audit 通过；这仍是 prepare-only，不是 detector result。
38. MV2D current-T0 tiny runtime probe 已尝试：依赖预检通过，但 240 秒内没有 prediction；当前只能记录为 runtime diagnostic blocker，不能作为 detector result。
39. Backend-specific Obs diagnostic 已补：BEVCalib dev benefit/risk AUC 约 `0.663/0.799`，I2PNet dev benefit/risk AUC 约 `0.692/0.588`；这只能作为诊断信号，不能转成 Gate。
40. Obs 有 3000-sample weak signal，但 label distribution 未过，所以不能支持 Gate 训练、threshold selection 或 Eval 主表。

## 本轮顺序审计结论

`out/audit/protocol_execution_v1_8.json` 和 `.md` 已按协议顺序记录每个阶段的状态。当前能合法完成的是 Gov、Perturb、Det current-T0 cache、LiDAR-only control、reference baseline、paired sensitivity cache、3000 BEVCalib/I2P LabelGen、strict per-box labels、projection anomaly sanity audit、cross-backend consistency audit、Evid-B GT-free feature materialization、full Det/Evid non-manual preflight and full T0 info-cache audit、discordant decisive 诊断复核包、harmful scarcity backend-semantics audit、strict label enrichment feasibility audit、strict enrichment rescue v3 diagnostic Det/LabelGen/per-box result、v3 arm autopsy、harmful-specific rescue v4 diagnostic result、harmful-neighbor tight rescue v5 exhausted diagnostic result、v5 后下一轴审计、label-noise mechanism confirmation packet、independent-confirmation audit、two-pass independent review kit、review kit blinding/coverage audit、review kit handoff audit、external reviewer bundle、external reviewer bundle archive、external reviewer archive roundtrip audit、returned-review intake precheck、independent-review merge gate、reviewed-packet confirmation 入口、review pipeline self-test、manual visual preliminary findings、visual/label-instability correlation、MV2D prepare/runtime blocker 诊断和 Obs weak signal。第一个硬阻断仍是 Evid-A strict label distribution。该条件未过前，后续 Base / Gate / Eval / Abl / Paper 只能列为 blocked，不能写成完成。
