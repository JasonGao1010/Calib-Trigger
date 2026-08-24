# CalibNeed Worklog

## 阶段进度

| 阶段 | 状态 | 关键结果 |
|------|:--:|------|
| Gov | open | 文档和审计已同步到 v1.8 smoke 修复状态 |
| Perturb | usable | 850 scenes / 34,149 samples，FRONT static-offset |
| Det smoke | usable smoke | 已按 current-T0 重跑 500 samples，输出不含扰动真值列 |
| Detector sensitivity | passed | LiDAR-only、reference baseline、paired sensitivity 均已补；mean score 严格单调退化 |
| LabelGen backend | usable smoke | BEVCalib backend-on-T0 已生成两个 1500-sample leakage-free `Tb` batch，并合并为 3000 strict labels |
| Per-box 标签 | usable sparse | BEVCalib combined 3000 strict labels：`0=2302, U=566, +=87, -=45`；I2P 同协议 labels 已补；`+/-` 主分布仍未达 3% |
| Obs | weak / not passed | 3000 NoCalib signal weak，label distribution blocker 未解除，不能放行 Gate |
| Protocol audit | blocked at Evid-A label distribution | 已按 v1.8 顺序落盘每阶段状态，Base/Gate/Eval/Abl/Paper 不能合法启动 |

## 核心发现

1. Perturb manifest 基本可用，但它只能用于扰动构造和离线审计，不能进入在线特征。
2. Det smoke 当前 cache 已按 T0 重跑，TransFusion-LiDAR control、reference baseline 和 paired sensitivity 已补；按 v1.8 mean detection score 判据，BEVFusion sensitivity 通过。
3. BEVCalib 普通 `forward()` 的 GT 返回路径不能用；当前 LabelGen 改为直接从 backend heads 预测 `Tb`。
4. Strict LabelGen 已扩到 3000，说明链路不再卡在工程层；真正的问题变成严格标签定义下 `+/-` 都稀疏。
5. 3000 Obs 的 NoCalib benefit signal 变弱：linear AUC 0.5826 / AP 0.0498；risk linear AUC 0.5139 / AP 0.1058。
6. 不能写 Gate ready：`+=87/3000 = 2.90%`、`-=45/3000 = 1.50%`，未达到 v1.8 的 3% 线。
7. Label protocol audit 已补 p-threshold sensitivity、effect-only ablation、projection anomaly sanity check、时序一致性、人工抽查候选和 cross-backend consistency。I2P 同协议 3000 labels 为 `0=2282, U=589, +=75, -=54`，all-label Cohen kappa 为 0.517，超过 v1.8 的 0.2 线。
8. Label distribution autopsy 已补，结论是当前硬阻断不是缺 I2P，也不是单纯 paired GT 不足；BEVCalib 主表还差 3 个 beneficial 和 45 个 harmful 才到 3%，harmful 稀疏是主要问题。
9. Harmful-scarce rescue v2 已按 diagnostic-only 路线跑完 1500 samples；beneficial 富集但 harmful 仍只有 1.80%，诊断性合并 4500 后 harmful 仍只有 1.60%，不能放行 Gate。
10. Evid-B 3000-sample GT-free feature matrix、registry、split、cost、cross/context 和 temporal leak audit 已物化；artifact gate 通过，但仍受 Evid-A label distribution 阻断，不能进入 Gate。
11. Backend-instability / label-noise audit 已物化：BEVCalib/I2P all-label agreement 高，但 decisive-union agreement 只有 8.37%，同号稳定 decisive 只有 `+14/-6`，说明统一 Gate 训练前必须先处理后端边界不稳定。
12. Discordant decisive label review 已物化：219 个 discordant decisive 样本中，141 个是 2-of-3 边界脆弱、42 个是统计阈值脆弱，真正 opposite decisive 只有 2 个；这更像严格标签规则和后端边界样本脆弱，不是简单缺样本。
13. Harmful scarcity backend-semantics audit 已物化：BEVCalib/I2P harmful 并集为 93，但同号稳定 harmful 只有 6，说明不能用 backend union 重标放行。
14. Strict label enrichment feasibility audit 已物化：主 3000 里有 6 个 slice 点估计同时过 `+/- >=3%`，但稳健下界候选为 0，不能写成采样方案成功。
15. Strict enrichment rescue v3 已跑完：800 个 diagnostic 样本完成 Det/LabelGen/per-box，分布为 `0=722, U=36, +=36, -=6`；beneficial 富集成立，但 harmful 只有 0.75%，不能写成采样成功或 Gate ready。
16. v3 arm autopsy 已补：weak-slice neighbor 的 harmful rate 最高也只有 1.54%，mild 为 2.40%，rain/night 为 2.29%；没有 arm 达到 3%，不应重复同类 context arm。
17. Harmful-specific rescue v4 已跑完：800 个 diagnostic 样本完成 Det/LabelGen/per-box，分布为 `0=701, U=59, +=22, -=18`；harmful 提升到 2.25%，但仍低于 3%，不能放行 Gate。
18. v4 子臂归因显示 `any_harmful_neighbor_tight` 达到 `8/247 = 3.24%`，是目前唯一过 3% 的局部线索；但它只是小子集，不能替代主分布或整体采样成功。
19. Harmful-neighbor tight rescue v5 已跑完：排除全部已标注样本后只剩 79 个紧邻候选，分布为 `0=74, +=3, U=1, -=1`；v4 局部 harmful 富集没有复现。
20. v5 结论：tight harmful-neighbor 采样池已基本耗尽，不应继续重复同一路线；下一步必须换到 backend semantics、label-noise mechanism、替代 detector/backend 或新的 evidence axis。
21. Discordant decisive visual review packet 已物化：40 个代表样本已生成 CAM_FRONT + current-T0 LiDAR 投影面板，供人工复核边界样本；它不训练 trigger、不选阈值、不改主标签。
22. Manual visual review findings 已补：高细节抽看的代表面板没有明显全局投影错误，更像弱目标支持、遮挡、树影、弯道和统计边界样本导致的摇摆；该结论仍是 diagnostic-only。
23. Manual annotation template 已补：40 个 visual review 样本都有结构化标注行，可逐例填写 projection plausibility、视觉场景条件、object support 和 reviewer confidence。
24. Initial visual annotation review 已补：40 行均已填写；粗看投影均合理，弱 object support 为 25/40，场景主要是空路面、停车/施工、弯道/路口，仍只支持 diagnostic-only 边界/场景脆弱解释。
25. Visual/label-instability correlation audit 已补：40 行粗看 projection plausible 全为 yes，弱 object support 为 25/40，进一步支持弱目标/场景边界脆弱诊断。
26. Alternate detector/backend preflight 已补：MV2D repo/checkpoint/config 存在，是唯一额外 camera-LiDAR detector 候选；TransFusion-LiDAR 只能做 control；CalibGuard 旧 MV2D smoke 未 ready，不能作为 CalibNeed v1.8 evidence。
27. MV2D current-T0 tiny prepare 已补：8 个代表样本生成 MV2D info/config/COCO stub；输入 pkl 递归检查无 GT/label/delta/post 字段，COCO annotations 为空；还未跑 MV2D 推理。
28. MV2D current-T0 tiny runtime probe 已尝试：`calibguard-mv2d` 依赖预检通过，但旧 torch-cu113 栈对 RTX 5080 有兼容警告；240 秒内没有生成 prediction，仍是 runtime diagnostic blocker。
29. Backend-specific Obs diagnostic 已物化：BEVCalib dev benefit/risk AUC 约 `0.663/0.799`，I2PNet dev benefit/risk AUC 约 `0.692/0.588`，但 label distribution 和 decisive agreement 仍阻断 Gate。
30. `pipeline_1k` 和旧 `run_labelgen_smoke.py` 已归档为 proxy，不属于主线证据。

## 启示

下一步不是开 Gate。现在 Det sensitivity 已补过，3000 LabelGen rescue 和 Evid-B 物化也跑通，但 Gate 仍被 strict label distribution 和 backend decisive instability 拦住。后续应按 v1.8 Evid rescue 检查 backend instability、label noise、替代 detector/backend，而不是继续盲扩同类样本。

## 2026-07-05 1500-sample LabelGen expansion

已新增并运行 `run_det_from_info_cache.py`，从 `/home/jasongao/Data/CalibGuard/nuscenes/calibneed_det_2k_T0.pkl` 生成 `out/det/t0_1500_pred.parquet`。随后用同一 cache 重跑 BEVCalib backend 和 strict per-box labels。结果为 `0=993, U=439, +=45, -=23`。Benefit 达到 3.00%，harmful 仍只有 1.53%，所以 first hard blocker 仍在 Evid-A label distribution。

## 2026-07-05 targeted harmful rescue

已根据已有 harmful scene 和高 GT 数样本生成 `out/labelgen/targeted_harmful_candidates.csv`，并跑完 targeted Det / BEVCalib backend / strict per-box labels。targeted batch 为 `0=1309, U=127, +=42, -=22`，合并 3000 后为 `0=2302, U=566, +=87, -=45`。结果没有通过 v1.8 label distribution gate，说明 harmful 稀疏不是简单补同类高 GT 样本就能解决。

## 2026-07-05 label protocol audit

已新增 `out/labelgen/label_protocol_audit.json` / `.md` 和 `manual_review_candidates.csv`。p 阈值敏感性显示即使放宽到 0.07，harmful 也只有 2.8%；effect-size-only ablation 下 `+/-` 更少；时序 LAR 为 0.786，`+↔-` 直接翻转率为 0.00076。当时标签审计的硬缺口是 projection anomaly check 和 cross-backend consistency 尚未物化；其中 projection anomaly 已在 2026-07-07 补审计。

## 2026-07-07 protocol v1.8 drift repair

已修复 docs/claim、gov audit 和 deviation audit 里残留的 500/1500 smoke 旧口径，统一到当前 3000-label rescue 事实：`0=2302, U=566, +=87, -=45`，Obs weak/not passed，Gate blocked。已新增 projection anomaly label sanity check；该审计已经物化，但不能解除 `+/-` distribution blocker。cross-backend consistency 当时仍需 I2P labels，不能伪造为通过。

## 2026-07-07 cross-backend readiness audit

已新增 `out/labelgen/cross_backend_readiness_audit.json` / `.md`。初始审计结论是 CalibNeed 本地没有 v1.8 同协议 I2P per-box labels；CalibGuard 里虽然有 I2PNet 历史资产，但 sample 语义、T0、detector 和 label schema 不等同，不能拿来补 CalibNeed 的 cross-backend consistency。随后已在 2026-07-07 生成 CalibNeed 同协议 I2P labels，并把该审计升级为 Cohen kappa 检查。

## 2026-07-07 I2P v1.8 split preflight

已新增 `prepare_i2p_calibneed_split.py` 和 `parse_i2p_prediction_for_calibneed.py`。前者按 I2PNet loader 的内部 `Pr` 生成补偿 split，使 `init_extrinsic = T0`，不把 `T_ref`、delta truth 或标签放进后端输入；后者把 I2PNet `prediction.txt` 解析成 CalibNeed 需要的 `i2p_calib_results.jsonl`。随后已运行 I2PNet 并生成 I2P strict labels，分布为 `0=2282, U=589, +=75, -=54`。

## 2026-07-07 I2P same-protocol labels and cross-backend audit

已按 v1.8 路线运行 I2PNet：split 补偿使 I2PNet loader 看到的 `init_extrinsic` 等于 CalibNeed 的 `T0`，解析报告 `max_init_abs_error=1.754e-06`。随后用同一 `run_perbox_labels.py` 和同一个 `out/det/t0_3000_pred.parquet` 生成 I2P 3000 strict labels。cross-backend all-label Cohen kappa 为 0.517，超过 v1.8 的 0.2 线；但 decisive-union 子集 kappa 为 -0.341，说明 `+/-` 边界样本仍不稳定，只能作为风险边界。第一硬阻断仍是 BEVCalib 主标签分布：`+=2.90%`、`-=1.50%`。

## 2026-07-07 label distribution autopsy

已新增 `out/labelgen/label_distribution_autopsy.json` / `.md`。诊断结论：BEVCalib 主表需要再增加 `+3` 个 beneficial 和 `+45` 个 harmful 才能达到 3%；I2P 同协议表也仍未达到 3%。p-threshold sensitivity 到 0.07 时 harmful 仍只有 2.8%，effect-size-only 反而更少，projection anomaly 也不支持 beneficial 富集。下一步只能做 harmful-scarce condition-specific Evid rescue 或 full Evid-B 物化，仍不能进入 Gate。

## 2026-07-07 harmful-scarce rescue v2

已新增 `plan_harmful_rescue_candidates.py`，生成 `out/labelgen/harmful_rescue_candidates_v2.csv`。候选设计是 diagnostic-only，使用离线 label/GT 统计做采样，不能进入在线 trigger。实际 1500 候选中 harmful-neighbor 216、backend-instability-neighbor 240、mid-density-power 1044，说明可用邻近 harmful/不稳定样本不足。

已执行完整 Det → BEVCalib backend-on-T0 → strict per-box 标签，输出 `out/det/harmful_rescue_v2_pred.parquet`、`out/labelgen/harmful_rescue_v2_calib_results.jsonl` 和 `out/labelgen/harmful_rescue_v2_perbox_labels.csv`。结果为 `0=1349, U=63, +=61, -=27`，beneficial 达到 4.07%，harmful 仍只有 1.80%。`label_rescue_report.json` 的诊断性合并 4500 行为 `0=3651, U=629, +=148, -=72`，harmful 仍只有 1.60%，所以 v1.8 第一硬阻断不变。

## 2026-07-07 Evid-B materialization

已新增并运行 `materialize_evid_b.py`，输出 `out/evid/x.csv`、`q.csv`、`c.csv`、`reg.csv`、`leak.csv`、`split.csv`、`leak_temporal.csv`、`rep.json` 和对应 temporal/cross/context tables。当前 `x.csv` 覆盖 3000 samples、40 个 GT-free features，不包含 label、`Tb`、delta truth 或 post-calibration outcome。8 个静态证据组均至少 3 个特征，temporal drift/trend/spike/window_std 各 2 个以上，scene split 无 overlap，leak audit 全通过。

该步骤只说明 Evid-B artifact gate 已物化，不改变主线阻断：`out/evid/rep.json` 状态为 `materialized_artifact_gate_passed_label_distribution_blocked`，Gate 仍被 strict label distribution 卡住。

## 2026-07-07 backend instability and label-noise audit

已新增 `out/labelgen/backend_instability_label_noise_audit.json` / `.md` 和 `backend_instability_discordant_review.csv`。3000 个 BEVCalib/I2P 同协议样本中，all-label agreement 为 0.8173，但这是 `0/U` 大量一致带来的；只看任一后端给出 `+/-` 的 239 个 decisive-union 样本，同号稳定率只有 0.0837，同号稳定 decisive 只有 `+14/-6`。这说明当前 `+/-` 标签边界高度 backend-specific，统一 backend-agnostic Gate 不应启动。

已进一步新增 `discordant_decisive_label_review.json` / `.md`。在 219 个 discordant decisive 样本里，141 个是 2-of-3 fragility，42 个是 statistical-threshold fragility，只有 2 个是 opposite decisive direction。当前问题更像 strict statistical rule 在边界样本上脆弱，而不是两个后端稳定地产生相反语义。

已新增 `harmful_scarcity_backend_semantics_audit.json` / `.md` / `.csv`。BEVCalib harmful 为 45，I2P harmful 为 54，两个后端 harmful 并集为 93，数值上超过 3% 线；但同号稳定 harmful 只有 6。结论是不能用 backend union 重标解决 blocker，否则会把后端特异性噪声写进主标签。

已新增 `strict_label_enrichment_feasibility_audit.json` / `.md` / `.csv`。它检查主 3000 的 level、context、det/geometry feature 分箱和若干 pairwise slice：6 个 slice 点估计同时达到 `+/- >= 3%`，但 Wilson 下界同时过线的 robust slice 为 0；harmful rescue v2 整体 harmful 仍只有 1.8%。该结果只能指导下一轮 diagnostic sampling，不能作为采样方案成功或 Gate 依据。

已新增 `strict_enrichment_rescue_candidates_v3.csv` / `_report.json`。候选集包含 800 个未标注样本，和主 3000 + rescue v2 1500 无重叠；四个 arm 分别为 weak-slice neighbor、parking context、intersection context、medium/severe context，各自达到配额。随后已完整执行 diagnostic Det → BEVCalib backend-on-T0 → strict per-box labels。

v3 current-T0 info cache 曾继承 nuScenes info 的 `gt_boxes` / `gt_names` 等离线字段，已修复 `build_t0_info_cache_from_tokens.py`：输出 detector cache 前剥离 forbidden keys，并写入 `out/det/strict_enrichment_rescue_v3_T0_forbidden_key_audit.json`。重建后的 800-row cache `forbidden_key_pass=true`，残留 forbidden keys 为空。

v3 结果审计为 `beneficial_enriched_harmful_blocked`：`out/labelgen/strict_enrichment_rescue_v3_perbox_labels.csv` 分布为 `0=722, U=36, +=36, -=6`，即 `+=4.50%`、`-=0.75%`。诊断性合并主 3000 + v3 后为 `0=3024, U=602, +=123, -=51`，beneficial 达到 3.24%，但 harmful 只有 1.34%。这说明 weak-slice/context 采样只改善 beneficial，不解决 harmful scarcity；主表不改，Gate 仍 blocked。

已新增 `strict_enrichment_rescue_v3_arm_autopsy.json` / `.md`。按 arm 看，weak-slice neighbor 是 harmful rate 最高的 arm，但也只有 `4/260 = 1.54%`；intersection 为 0，parking 和 medium/severe 约 0.56%。按 level 看，mild 有 `3/125 = 2.40%`；按 rain/night 看为 `4/175 = 2.29%`。这些都没到 3%，所以下一轮不能重复同类 context arm，应转向 harmful-specific backend semantics、label noise、替代 detector/backend 或新的 risk-tail evidence。

## 2026-07-08 harmful-specific rescue v4

已新增 `plan_harmful_specific_rescue_candidates_v4.py`，生成 `out/labelgen/harmful_specific_rescue_candidates_v4.csv` / `_report.json`。候选集为 800 个未标注样本，和主 3000、rescue v2、v3 均无重叠。设计上不再重复 v3 的 parking/intersection/medium-severe context arm，而是转向 stable harmful neighbor、any harmful neighbor tight、backend-boundary harmful neighbor 和 mild/rain-night tail。实际候选分布暴露出稳定 harmful anchor 极少：stable arm 只有 6 条，主体来自 mild/rain-night 和 any-harmful 邻近。

已执行 v4 diagnostic Det → BEVCalib backend-on-T0 → strict per-box labels。v4 T0 info cache 的 forbidden-key audit 通过，剥离了 `gt_boxes`、`gt_names` 等离线字段；detector manifest 为 current-T0 / gt-free。最终 per-box 分布为 `0=701, U=59, +=22, -=18`，即 `+=2.75%`、`-=2.25%`。这比 v3 的 harmful 0.75% 更接近协议线，但仍未达到 3%。

`harmful_specific_rescue_v4_result_audit.json` 记录了关键边界：v4 只能写成 harmful-specific 方向改善，不是采样成功。诊断性 main+v4 为 `0=3003, U=625, +=109, -=63`，`+=2.87%`、`-=1.66%`；所有 rescue 诊断合并为 `0=5074, U=724, +=206, -=96`，harmful 也只有 1.57%。唯一局部亮点是 `any_harmful_neighbor_tight` 子臂：`8/247 = 3.24%` harmful，说明下一步若继续，只能更紧地围绕任一后端 harmful 邻域或后端语义边界做诊断，而不能把这个子臂直接写成 Gate-ready。

## 2026-07-08 harmful-neighbor tight rescue v5

已新增 `plan_harmful_neighbor_tight_rescue_candidates_v5.py`，专门检查 v4 的 `any_harmful_neighbor_tight` 局部信号能否扩展。它排除了主 3000、I2P 同协议、rescue v2、v3、v4 的全部已标注 token，共 6100 个唯一已标注样本。结果只找到 79 个剩余紧邻候选，远低于目标 800，报告状态为 `candidate_exhausted_design_only`。这说明 tight harmful-neighbor 可采样池本身已经被前几轮诊断消耗得很薄。

已对 79 个候选执行 current-T0 cache、Det、BEVCalib backend-on-T0 和 strict per-box labels。T0 cache forbidden-key audit 通过；LabelGen 报告 `v1_8_compliant=true`。最终分布为 `0=74, +=3, U=1, -=1`，即 `+=3.80%`、`-=1.27%`。这没有复现 v4 子臂的 `8/247 = 3.24%` harmful 信号。

`harmful_neighbor_tight_rescue_v5_result_audit.json` 将该路线记为 `tight_harmful_neighbor_exhausted_not_reproduced`。结论是：不能继续机械重复 tight harmful-neighbor 采样；下一步必须改变轴线，例如后端语义不稳定、label-noise mechanism、替代 detector/backend，或新的 GT-free evidence source。

已新增 `discordant_decisive_visual_review/`。该目录包含 40 个 representative discordant decisive 样本的 CAM_FRONT + current-T0 LiDAR 投影面板和 contact sheet；状态是 diagnostic-only visual packet，只能用于人工复核，不进入在线 trigger 证据。

已新增 `manual_visual_review_findings.json` / `.md`。人工初查所有 contact-sheet 面板，并高细节打开 11 个代表面板；没有看到明显全局投影错误，更多是弱目标支持、远/小目标、树影、遮挡、弯道、停车或施工环境导致的边界不稳定。该结果只能指导后续结构化人工标注或替代 detector/backend 诊断。

已新增 `manual_annotation_template.csv` 和 `manual_annotation_template_report.json`，把 40 个视觉复核样本转成统一标注表。该表仍是 offline manual review，不进入 trigger feature，也不改变 label distribution blocker。

已新增 `manual_annotation_initial_review.csv` / `.json` / `.md`。初始结构化标注覆盖全部 40 行：粗看 current-T0 投影均合理，25 行 object support 为 weak，场景以 empty road、parked/construction、curve/intersection 为主。该结果只支持“边界/场景脆弱”诊断，仍需要独立人工确认或替代 detector/backend 诊断。

已新增 `visual_label_instability_correlation_report.json` / `.csv` / `.md`。它把 40 行视觉初标和 discordant decisive instability 类型按 sample token 合并，确认粗看 projection plausible 为 40/40，weak object support 为 25/40，instability 类型分布较均衡。这进一步支持“弱目标/场景边界脆弱”解释，但仍是 offline diagnostic，不进入在线特征、LabelGen、阈值或 Gate。

已新增 `alternate_detector_backend_preflight.json` / `.md`。预检显示 BEVFusion 是当前主 detector，不是替代诊断；TransFusion-LiDAR 不使用 camera-LiDAR extrinsic，只能 control；MV2D 有 repo/checkpoint/config，但 CalibNeed v1.8 仍需 current-T0 package、runtime、parser 和 leakage audit，不能复用 CalibGuard 旧产物直接当 evidence。

已新增 `out/det/mv2d_current_t0_tiny/`。该目录包含 8-row current-T0 MV2D prepare-only package：`mv2d_current_t0_tiny_infos.pkl`、COCO stub、config、case manifest 和 input contract audit。模型输入 pkl 已剥离 `gt_*`、label、delta truth、post-calibration outcome 等字段；case manifest 保留离线诊断列但不作为模型输入。下一步若继续，只能做 tiny runtime probe。

已新增并运行 `run_mv2d_current_t0_tiny_probe.py`。该 probe 使用 `calibguard-mv2d` 环境尝试官方 MV2D tiny 推理；环境依赖存在，但 torch 1.11/cu113 对 RTX 5080 sm_120 有兼容警告，240 秒 timeout 后没有生成 prediction pkl。结论是 MV2D 仍不能作为 CalibNeed detector evidence，除非 runtime 栈改变，否则不应重复同一路线。

## 2026-07-07 backend-specific Obs diagnostic

已新增 `out/obs/backend_specific_obs_diagnostic.json` / `.md`，用 Evid-B 的 GT-free features 分别诊断 BEVCalib 和 I2PNet 标签可观测性。报告只用 dev 摘要选择最优组，test 仅作为 audit-only，不做阈值选择。BEVCalib dev benefit/risk AUC 最高约 `0.663/0.799`，I2PNet dev benefit/risk AUC 约 `0.692/0.588`。这些数字说明有局部可观测信号，但不能覆盖 strict label distribution 和 backend decisive instability 两个 blocker。

## 2026-07-05 v1.8 顺序复核

已重跑轻量复核：`generate_perturb_manifest.py`、`run_det_sensitivity.py`、`run_obs_smoke.py`。初始结果是 Perturb 可复现、Det sensitivity not passed、Obs 只有 sparse benefit signal。随后已补 LiDAR-only control、reference baseline 和 paired sensitivity，把 Det sensitivity 修正为 mean-score passed。新增 `out/audit/protocol_execution_v1_8.json` 和 `.md`，把 v1.8 从 Gov 到 Paper/Bank/D2 的顺序状态写成审计产物。

## 2026-07-05 LiDAR-only control

已新增并运行 `run_lidar_control_smoke.py`，用 TransFusion-LiDAR 在同一 500-sample smoke set 上生成 `out/det/lidar_control_pred.parquet`。control 报告显示该模型不使用 camera 或 camera-LiDAR extrinsic；按 mean detection score control criterion，通过 LiDAR-only 对照。

## 2026-07-05 Reference + paired sensitivity

已新增并运行 `run_det_reference_smoke.py` 和 `run_det_paired_sensitivity_smoke.py`。reference/no-perturb cache 写入 `out/det/ref_pred.parquet`，paired sensitivity 写入 `out/det/paired_sensitivity_pred.parquet`。paired 设计为 125 个 base samples × nominal/mild/medium/severe 四等级。按协议里的 mean detection score 判据，BEVFusion score 为 `0.058288 → 0.058251 → 0.058099 → 0.057868`，严格单调退化，且 severe degradation 超过 2x natural baseline。recall 不严格单调，只保留为 audit。

## 2026-07-08 v5 后下一证据轴与机制确认 packet

已新增 `audit_next_axis_after_v5.py`，输出 `out/labelgen/next_axis_after_v5_audit.json` / `.md`。审计结论是：v3-v5 已足够说明继续重复 tight harmful-neighbor 采样不合理，backend union 重标会把后端特异性噪声写进主标签，MV2D tiny runtime 在当前本机环境仍 blocked；下一步最合适的协议内动作是 label-noise mechanism / independent confirmation。该审计不改标签、不训练 Gate、不选阈值。

已新增 `build_label_noise_mechanism_confirmation_packet.py`，输出 `out/labelgen/label_noise_mechanism_confirmation_packet.csv` 和 `_audit.json` / `.md`。packet 共 131 行，覆盖 93 个 harmful-union、6 个 stable harmful、14 个 stable beneficial 和 40 个已有视觉复核样本，并保留独立复核字段。它是 offline confirmation 材料，不能进入在线特征、主标签表、threshold selection 或 Gate。

已新增 `audit_label_noise_mechanism_confirmation.py`，输出 `out/labelgen/label_noise_mechanism_confirmation_audit.json` / `.md`。该审计检查 independent projection、object support、mechanism label 和 reviewer confidence 是否完整且使用固定枚举。当前结果为 `awaiting_independent_confirmation`，`0/131` 行完成独立复核，所以不能把 packet 写成机制已确认；它只是防止空 packet 被误用的验收门。

已新增 `build_label_noise_independent_review_kit.py`，输出 `out/labelgen/independent_review_kit/`。该 kit 包含 40 行 `visual_first_pass_blinded.csv` 和 131 行 `mechanism_second_pass_adjudication.csv`：第一遍隐藏后端标签，第二遍不带 prior `mechanism_hint` 和旧人工解释。它只让独立复核更可执行，仍不改变主标签表、不释放 Gate。

已新增 `merge_label_noise_independent_review_kit.py`，输出 `out/labelgen/independent_review_kit/merge_readiness_audit.json` / `.md`。该合并门要求视觉盲审 40 行、机制判读 131 行全部完成且枚举合法，才会生成 `label_noise_mechanism_confirmation_packet_reviewed.csv`。当前视觉 `0/40`、机制 `0/131` 完成，状态为 `merge_blocked_incomplete_or_invalid_review`，不会生成 reviewed packet。

已更新 `audit_label_noise_mechanism_confirmation.py`，支持 `--packet` / `--out-json` / `--out-md`。默认仍审计原始 131 行 packet；若指向尚不存在的 reviewed packet，会输出 `missing_packet_for_independent_confirmation`，不会崩溃，也不会确认机制。已生成 `out/labelgen/independent_review_kit/reviewed_confirmation_precheck.json` 记录该提前审计结果。

已新增 `test_label_noise_review_pipeline.py`，用临时 4-row fixture 自测独立复核管线。自测覆盖空复核被 merge gate 拒收、非法枚举被拒收、上下文字段篡改被拒收、完整临时复核可以生成临时 reviewed packet 但 confirmation 仍保持 diagnostic-only，且不会污染主 `label_noise_mechanism_confirmation_packet_reviewed.csv`。输出 `out/labelgen/independent_review_kit/review_pipeline_selftest.json` / `.md`；该产物只证明复核门防误用，不代表真实独立复核完成。

已新增 `audit_label_noise_review_kit_blinding.py`，输出 `out/labelgen/independent_review_kit/review_kit_blinding_audit.json` / `.md`。审计结果为 `passed_blinding_and_coverage`：40 行视觉盲审表没有后端标签、prior hint 或旧人工解释，131 行机制判读表排除了 prior mechanism hint 和旧人工解释，token 覆盖与 packet 对齐。该产物只验证复核入口结构合规，不能写成独立复核完成或机制确认。

已加严 `merge_label_noise_independent_review_kit.py`：merge gate 除了检查漏填、非法枚举、重复和 token 覆盖，现在还会对视觉表和机制表的非填写上下文字段做 immutable drift 检查。`test_label_noise_review_pipeline.py` 已新增 tampered-context 场景，证明复核者误改 `label_bev` 这类上下文字段会被拒收；完整临时复核仍可通过并保持 diagnostic-only。当前真实 review kit 仍为 `0/40`、`0/131`，没有生成 reviewed packet。

已更新 `build_label_noise_independent_review_kit.py` 生成的 `reviewer_codebook.md` 和 `review_kit_manifest.json`：return contract 明确 reviewer 只能填写 `independent_*` 和 notes 字段，不能改 token、case_id、label、backend/effect、panel 或 context 列；codebook 同步列出 blinding audit、merge gate 和 reviewed-packet confirmation 的运行顺序。该更新只修正交付说明，不代表真实复核完成。

已新增 `audit_label_noise_review_kit_handoff.py`，输出 `out/labelgen/independent_review_kit/review_kit_handoff_audit.json` / `.md`。审计记录 reviewer codebook、两张 review CSV、40 张视觉 panel assets、blinding audit、merge audit 和 self-test 的 SHA256，并确认当前 review 字段均为空、40/40 panel 图片存在、blinding audit 通过、merge gate 在复核前按预期 blocked、self-test 通过。状态为 `handoff_ready_awaiting_external_review`，只说明交付包可发给外部独立 reviewer，不代表复核完成。

已新增 `build_label_noise_review_handoff_bundle.py`，生成 `out/labelgen/independent_review_kit/external_reviewer_bundle/`。bundle 包含 reviewer codebook、视觉盲审 CSV、机制判读 CSV、contact sheet 和 40 张 panel 图片；`bundle_manifest.json` 记录 44 个源文件的 SHA256。复制策略是不覆盖内容不同的既有目标文件，避免误改交付包。状态为 `bundle_ready_for_external_review`，仍只是离线交付材料，不代表独立复核完成。

已新增 `build_label_noise_review_handoff_archive.py`，生成 `out/labelgen/independent_review_kit/external_reviewer_bundle.tar.gz` 和 `external_reviewer_bundle_archive_manifest.json` / `.md`。archive 只允许 reviewer-facing 白名单材料、bundle manifest、README 和 40 张 panel 图片进入单文件包；若既有 archive 内容不同则不会覆盖。该产物只解决外部复核交付的完整性和防夹带问题，不代表 reviewer 已填写、机制已确认或 Gate 可释放。

已新增 `audit_label_noise_returned_review_intake.py`，输出 `out/labelgen/independent_review_kit/returned_review_intake_precheck.json` / `.md`。该预检只在外部 reviewer 返回两张 CSV 后做 merge 前验收，检查 token 顺序、不可改上下文列、枚举和值完整性；当前状态是等待返回物，不生成 reviewed packet。`test_label_noise_review_pipeline.py` 已扩展 missing/invalid/tampered/complete returned-review intake fixture，自测该预检会阻断缺失、非法枚举和上下文漂移，只让完整临时返回物进入 merge gate 验证。

用户要求暂时跳过所有人工步骤后，已转向非人工全量路线。新增 `audit_full_det_evid_preflight_v1_8.py`，生成 `out/det/full_det_token_index.csv` 和 `out/det/full_det_evid_preflight_v1_8.json` / `.md`；全量 token index 覆盖 34,149 samples，无缺失 info token。随后运行 `build_t0_info_cache_from_tokens.py` 生成 `/home/jasongao/Data/CalibGuard/nuscenes/calibneed_full_det_T0.pkl`，并输出 `out/det/full_det_T0_forbidden_key_audit.json`：34,149/34,149 rows，GT/label forbidden keys 已剥离，residual forbidden keys 为空。该步骤只准备 full detector 输入，不运行全量 detector、不生成 full labels、不释放 Gate。
