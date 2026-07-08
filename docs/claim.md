# CalibNeed Claim Map

## 允许 Claim

1. GT-free evidence 对 calibration need 有可观测信号（under controlled extrinsic perturbations）。
2. Need 在同预算下提高 benefit-per-trigger（proxy cost）/ compute-aware（runtime data）。
3. Need 可以降低 waste、控制 harm、减少 unknown trigger，但必须由实验支持。
4. Projection geometry、edge-depth alignment、detector-support consistency、temporal stability 是 GT-free triggering 的关键证据来源。
5. Need trigger 在同等触发预算下优于盲目标定和同预算随机触发。

## 禁止 Claim

1. Need 保证标定后一定更好。
2. Need 在线知道 beneficial。
3. Oracle 是可执行结果。
4. no-observed-effect 等于 beneficial。
5. full-data best threshold 是最终策略。
6. 任何包含 GT、post-calibration outcome 或 held-out 派生信息的策略是可执行 trigger。

## Claim 强度层级

1. 任务贡献 —— 必须成立，不依赖实验
2. 证据贡献 —— 需 Obs 支持
3. 方法贡献 —— 需 Gate + Eval 支持
4. 风险控制 —— 需 HR/WR/UR 支持
5. 机制解释 —— 需 Abl + case panel 支持

## 当前可写 Claim

- 可以写：v1.8 smoke 链路已经能在不使用 GT、delta truth、post-calibration outcome 的条件下生成 current-T0 detector cache、backend-on-T0 `Tb` 和 strict per-box labels。
- 可以写：3000-label rescue 后，NoCalib benefit 只剩 weak signal。当前 Geo+Det linear AUC/AP 为 0.5826/0.0498，ExtraTrees AUC/AP 为 0.4710/0.0370，不能支撑方法 claim。
- 必须加边界：combined 3000 labels 中 `+=87`、`-=45`，分别为 2.90% 和 1.50%，未达到 v1.8 进入 Obs/Gate 前的 3% 分布线。
- 不能写：risk 已可控。当前 Geo+Det risk linear AUC/AP 为 0.5139/0.1058，只能说明 3000 smoke 下有弱、不稳定信号。
- 可以写：按 v1.8 的 mean detection score 判据，paired BEVFusion detector sensitivity 已通过；recall 不严格单调，只能作为 audit 边界。
- 可以写：3000-label rescue 显示严格 per-box 标签下 `+/-` 仍稀疏，NoCalib signal 不足以放行 Gate。
- 可以写：全量 Det/Evid 非人工预检已物化，34,149-row token index 和 full current-T0 info cache 已准备完成，full info-cache forbidden-key audit 通过。
- 必须加边界：这不是全量 detector prediction，不是 full Evid-B，不生成标签，不训练 Gate，也不能写成全量路线完成。
- 可以写：I2P 同协议 3000 labels 已物化，cross-backend all-label Cohen kappa 为 0.517，超过 v1.8 的 0.2 线。
- 必须加边界：projection anomaly sanity check 已物化，但 top-5% anomaly 的 beneficial rate 未高于全局；cross-backend decisive-union 子集一致性很差，不能把 `+/-` 边界样本写成稳定可靠。
- 可以写：MV2D current-T0 tiny 包已经完成输入边界检查，并尝试过本机 tiny runtime probe。
- 必须加边界：MV2D tiny runtime 没有产出 prediction，只能说明替代 detector 路线仍被本机 runtime 阻断，不能写成 detector-support evidence。
- 可以写：40 行视觉/标签不稳定交叉审计支持“弱目标支持和场景边界样本较多”的诊断。
- 必须加边界：该审计来自离线初始人工标注，不能写成标签已修复、投影机制已证明，或 trigger 可执行特征。
- 可以写：两个后端的 harmful 并集达到 93，但同号稳定 harmful 只有 6，说明 harmful blocker 主要是后端语义不稳定。
- 必须加边界：不能把 BEVCalib/I2P 后端并集当成合法重标规则，也不能据此启动 Gate。
- 可以写：富集可行性审计找到少数点估计过线 slice，但没有稳健过线 slice。
- 必须加边界：不能把这些 slice 写成已解决采样方案，只能作为下一轮 diagnostic sampling 的线索。
- 可以写：strict enrichment rescue v3 已完成 800 个 diagnostic Det/LabelGen/per-box 标签，结果为 `0=722, U=36, +=36, -=6`；它支持 beneficial 富集信号。
- 必须加边界：v3 harmful 只有 `6/800 = 0.75%`；诊断性合并主 3000 + v3 后 harmful 仍只有 `51/3800 = 1.34%`。主标签表不改，不能写成 distribution blocker 已缓解、采样方案成功或 Gate 可启动。
- 可以写：v3 arm autopsy 显示现有 context arm 没有解决 harmful scarcity，后续需要转向 harmful-specific backend semantics、label noise 或替代 detector/backend 诊断。
- 必须加边界：arm autopsy 是离线标签归因，不能作为在线 trigger 特征或阈值选择依据。
- 可以写：harmful-specific rescue v4 将 harmful 密度从 v3 的 `0.75%` 提高到 `2.25%`，说明任一后端 harmful 邻域比普通 context arm 更接近目标。
- 必须加边界：v4 整体仍低于 3%，主表仍是 `+=87/3000`、`-=45/3000`；`any_harmful_neighbor_tight` 的 `8/247 = 3.24%` 只是局部诊断线索，不能写成 Gate-ready 或采样方案成功。
- 可以写：harmful-neighbor tight rescue v5 只找到 79 个剩余候选，且结果为 `0=74, +=3, U=1, -=1`；这说明 v4 的局部 harmful 信号没有在剩余紧邻池里复现。
- 必须加边界：v5 的 `+=3/79` 不能转成 beneficial sampling 成功，`-=1/79` 更不能解除 harmful blocker；它只能支持“该采样轴线耗尽，需要换诊断轴”。
- 可以写：v5 后下一证据轴审计已把后续方向收紧到 label-noise mechanism / independent confirmation，并明确重复 tight harmful-neighbor、backend union 重标和重复 MV2D tiny runtime 都不能释放 Gate。
- 必须加边界：该审计只是路线选择和偏离防护，不是协议通过、标签修复或方法贡献。
- 可以写：label-noise mechanism confirmation packet 已覆盖 131 行，其中包括 93 个 harmful-union、6 个 stable harmful、14 个 stable beneficial 和 40 个已有视觉复核样本。
- 必须加边界：该 packet 是 offline independent confirmation 材料，不能作为在线 trigger 特征、主标签表、阈值选择或 Gate 训练依据。
- 可以写：independent-confirmation audit 已物化，当前显示 `0/131` 行完成独立复核。
- 必须加边界：不能写成 label-noise mechanism 已被独立确认；只有独立字段完整、合法并重跑审计后，才可写成 diagnostic-only 机制解释。
- 可以写：two-pass independent review kit 已物化，视觉盲审表隐藏后端标签，机制判读表不带 prior mechanism hint；codebook/manifest 已写明 reviewer 只能填写独立复核字段，不能改上下文/证据列。
- 必须加边界：review kit 是复核入口，不是复核结果；不能据此写成机制解释、标签修复或 Gate-ready。
- 可以写：review kit blinding/coverage audit 已物化，确认视觉盲审表没有后端标签/先验解释，机制判读表排除了 prior mechanism hint 和旧人工解释，并且 token 覆盖对齐。
- 必须加边界：blinding/coverage audit 只验证复核材料结构，不代表独立 reviewer 已完成，也不能确认 label-noise mechanism。
- 可以写：review kit handoff audit 已物化，记录 reviewer codebook、两张 review CSV、40 张视觉 panel assets 和相关审计文件的哈希，并显示交付包可发送给外部独立 reviewer。
- 必须加边界：handoff audit 只证明交付包版本一致、视觉材料齐全且可交付，不代表 reviewer 已填写或机制已确认。
- 可以写：external reviewer bundle 已物化，包含 codebook、两张 review CSV、contact sheet 和 40 张视觉 panel assets。
- 必须加边界：bundle 只是离线交付材料，不能当作 reviewer 结果、机制确认、标签修复或 Gate-ready 证据。
- 可以写：external reviewer bundle archive 已物化，单文件归档只包含 reviewer-facing 白名单材料、bundle manifest、README 和 40 张 panel assets。
- 必须加边界：archive 只是便于发送和复核内容完整性的交付形式，不能当作 reviewer 已完成、机制确认、标签修复或 Gate-ready 证据。
- 可以写：external reviewer archive roundtrip audit 已物化，归档可解包，成员列表、文件哈希、40 张 panel、两张复核 CSV 行数和空白复核字段均通过。
- 必须加边界：roundtrip audit 只证明交付包可恢复且内容一致，不能当作 reviewer 已完成、机制确认、标签修复或 Gate-ready 证据。
- 可以写：returned-review intake precheck 已物化，用于在 merge 前检查外部 reviewer 返回的两张 CSV 是否来自当前 handoff、是否只改了允许字段、枚举和值是否完整。
- 必须加边界：intake precheck 不生成 reviewed packet，不代表 reviewer 已返回，也不能确认机制、修复标签或释放 Gate。
- 可以写：independent-review merge gate 已物化，当前因视觉盲审 `0/40`、机制判读 `0/131` 完成而拒收；该门也会拒收非法枚举、token 覆盖错误和非填写上下文列漂移。
- 必须加边界：没有通过 merge gate 前，不能生成或使用 reviewed packet，也不能重跑确认审计得出机制结论。
- 可以写：confirmation audit 已支持用 `--packet` 审计 reviewed packet；当前 reviewed packet 不存在，提前审计会返回 missing。
- 必须加边界：支持 reviewed packet 入口不等于 reviewed packet 已存在，也不等于 independent confirmation ready。
- 可以写：review pipeline self-test 已物化，临时样本证明空复核、非法枚举和上下文列漂移会被 merge gate 拒收，完整临时复核也只进入 diagnostic-only confirmation。
- 必须加边界：self-test 只验证复核管线，不是独立 reviewer 结果；不能据此写成真实复核完成、机制已确认、标签分布已修复或 Gate-ready。
