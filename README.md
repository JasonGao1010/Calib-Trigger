# CalibNeed

在线系统能否在运行外参标定前，用低成本、无 GT 的证据判断当前是否值得标定？

CalibNeed 的在线输出只有两种：`trigger_calibration` 或 `defer`。

## 当前状态

- 协议版本：v1.8（执行版）
- 当前阶段：v1.8 顺序执行审计完成到 Det sensitivity passed / 3000-label rescue + cross-backend audit，完整路线不能合法越过 Evid-A 标签分布线
- 已确认：Perturb manifest 基本通过，覆盖 850 scenes / 34,149 samples
- 已修复：Det smoke 已按 current-T0 重跑 500 samples，detector cache 不含扰动真值列
- 已修复：BEVCalib backend-on-T0 路径已绕开普通 `forward()` 的 GT 返回路径，两个 1500 batch 已生成 leakage-free `Tb` 并合并为 3000 strict labels
- 已扩展：strict per-box LabelGen 已从 500 扩到 1500 samples，仍按 class + 3D IoU >= 0.3 + Hungarian、双向 Wilcoxon、exact McNemar
- 当前标签分布：combined 3000 labels 为 `0=2302, U=566, +=87, -=45`
- 当前 Obs 结论：3000-sample NoCalib signal weak/not passed，`gate_ready=false`
- 已补：TransFusion-LiDAR control 已在同一 500-sample smoke set 上跑通，nominal→severe recall 变化为 `0.0122`
- 已补：BEVFusion reference/no-perturb cache 和 paired sensitivity cache 已物化；按 v1.8 的 mean detection score 判据，Det sensitivity 已通过
- 仍未通过：strict per-box labels 未达到 v1.8 进入 Obs/Gate 前的分布线；`+=87/3000 = 2.90%`、`-=45/3000 = 1.50%`
- 已诊断：label distribution autopsy 显示 BEVCalib 主表还差 `+3` 个 beneficial 和 `+45` 个 harmful 才到 3%；harmful 稀疏是主要问题，不能靠直接放宽统计检验解除 blocker
- 已尝试：harmful-scarce rescue v2 已跑完 1500 diagnostic samples，分布为 `0=1349, U=63, +=61, -=27`；诊断性合并 4500 后 `+=148/4500 = 3.29%`，但 `-=72/4500 = 1.60%`，仍不能放行 Gate
- 已物化：Evid-B 3000-sample GT-free feature matrix / registry / split / cost / temporal leak audit 已落盘，artifact gate 通过，但仍受 Evid-A label distribution 阻断
- 已推进非人工全量路线：34,149-row full Det token index 已生成，full current-T0 info cache 已准备完成，forbidden-key audit 通过；还没有运行全量 detector 推理
- 已诊断：backend-instability / label-noise audit 显示两个后端 decisive 样本同号稳定的只有 `20` 个（`+14/-6`），统一 Gate 仍不成立
- 已复核：discordant decisive review 显示 219 个不稳定 decisive 样本中，`141` 个属于 2-of-3 边界脆弱，`42` 个属于统计阈值脆弱，真正相反方向只有 `2` 个
- 已补 harmful scarcity backend-semantics audit：两个后端 harmful 并集为 `93/3000`，看似过 3%，但同号稳定 harmful 只有 `6/3000`；不能用后端并集重标放行
- 已补 strict label enrichment feasibility audit：主 3000 里有 `6` 个 slice 点估计同时过 `+/- >=3%`，但稳健下界候选为 `0`；只能指导下一轮诊断采样，不能作为采样方案成功
- 已跑完 strict enrichment rescue v3：800 个诊断样本完成 Det/LabelGen/per-box；分布为 `0=722, U=36, +=36, -=6`，beneficial 达到 `4.50%`，但 harmful 只有 `0.75%`
- v3 结论：候选富集只改善 beneficial；诊断性合并主 3000 + v3 后 `+=123/3800 = 3.24%`，`-=51/3800 = 1.34%`，harmful 仍阻断 Gate
- v3 归因：四个采样 arm 都没达到 harmful 3%；不能重复同一批 context arm 当作 harmful rescue
- 已跑完 harmful-specific rescue v4：800 个样本完成 Det/LabelGen/per-box；分布为 `0=701, U=59, +=22, -=18`，harmful 提升到 `2.25%`，但仍低于 3%
- v4 结论：`any_harmful_neighbor_tight` 子臂达到 `8/247 = 3.24%`，是目前最有希望的局部方向；但 v4 整体和主表仍不能放行 Gate
- 已跑完 harmful-neighbor tight rescue v5：剩余紧邻池只有 `79/800` 个候选，最终 `0=74, +=3, U=1, -=1`；v4 局部 harmful 富集没有复现
- v5 结论：继续重复同类 tight harmful-neighbor 采样已经不合理，后续必须转向新的后端语义/label-noise/替代 detector 诊断
- 已补 v5 后下一证据轴审计：重复 tight harmful-neighbor 采样、backend union 重标和重复 MV2D tiny runtime 都不能释放 Gate；下一步应转向 label-noise mechanism / independent confirmation
- 已生成 label-noise mechanism confirmation packet：131 行 offline review packet 覆盖 93 个 harmful-union、6 个 stable harmful、14 个 stable beneficial 和 40 个已有视觉复核样本；它只用于独立确认，不改标签、不进在线特征
- 已补 independent-confirmation audit：当前 131 行 packet 中 `0/131` 行完成独立复核，状态为 `awaiting_independent_confirmation`；不能写成机制已确认
- 已生成 two-pass independent review kit：40 行视觉盲审 + 131 行机制判读，第一遍隐藏后端标签，第二遍不带 prior mechanism hint；codebook/manifest 已写明只能填独立复核字段，仍是 offline-only
- 已补 review kit blinding/coverage audit：视觉盲审表未暴露后端标签或先验解释，机制判读表排除了 prior mechanism hint 和旧人工解释；这只证明复核入口合规
- 已补 review kit handoff audit：记录 codebook、两张复核表、40 张视觉 panel assets 和相关审计文件的哈希，当前状态为可交付等待外部独立复核；这不是复核完成
- 已生成 external reviewer bundle：包含 codebook、两张复核表、contact sheet 和 40 张 panel assets，状态为可发送给外部 reviewer；这仍不是复核完成
- 已生成 external reviewer bundle archive：单文件归档只包含 reviewer-facing 白名单材料和 40 张 panel assets，状态为可发送；这仍不是复核完成
- 已补 external reviewer archive roundtrip audit：归档可解包，成员、哈希、40 张 panel、两张复核 CSV 行数和空白复核字段均通过；这仍不是复核完成
- 已补 returned-review intake precheck：当前尚未收到外部 reviewer 返回的两张完成表，状态为等待返回；该预检不会生成 reviewed packet
- 已补 independent-review merge gate：当前视觉盲审 `0/40`、机制判读 `0/131` 完成，merge 被拒收；空复核、非法枚举或误改上下文列都不会生成 reviewed packet
- 已补 reviewed-packet confirmation 入口：confirmation audit 支持 `--packet out/labelgen/label_noise_mechanism_confirmation_packet_reviewed.csv`；当前 reviewed packet 不存在，所以不能得出机制确认
- 已补 review pipeline self-test：临时样本验证空复核和非法枚举会被拒收，完整复核也只能进入 diagnostic-only confirmation；这不代表真实复核已完成
- 已补视觉复核包：40 个 representative discordant decisive 样本已渲染为 CAM_FRONT + current-T0 LiDAR 投影面板；这只是人工复核材料，还不能写成视觉解释结论
- 已初步人工复核：高细节抽看的代表面板没有显示明显全局投影错误，更像弱目标支持、遮挡、树影、弯道和统计边界样本导致的摇摆；该结论仍是 diagnostic-only
- 已生成结构化标注入口：40 行 manual annotation template 已落盘，下一步可逐例填写 projection plausibility、视觉场景条件和 reviewer confidence
- 已完成初始结构化视觉标注：40 行均已填写；粗看投影均合理，`25/40` 为弱 object support，视觉场景以空路面、停车/施工、弯道/路口为主，仍只支持边界/场景脆弱诊断
- 已补视觉/标签不稳定交叉审计：40 行均为 coarse projection plausible，弱 object support 为 `25/40`，支持“弱目标/场景边界脆弱”诊断，不支持 Gate
- 已做替代 detector/backend 预检：MV2D repo/checkpoint/config 存在，是唯一找到的额外 camera-LiDAR detector 候选；TransFusion-LiDAR 只能做 control；MV2D 还不是 CalibNeed-ready 证据
- 已准备 MV2D tiny current-T0 package：8 个代表样本已生成 MV2D info/config/COCO stub；模型输入递归检查无 GT/label/delta/post 字段，但还没有跑 MV2D 推理，不能当 detector evidence
- 已尝试 MV2D tiny runtime probe：`calibguard-mv2d` 环境依赖存在，但本机 RTX 5080 / 旧 torch-cu113 栈不兼容风险仍在；240 秒内没有生成 prediction，MV2D 仍是 runtime diagnostic blocker
- 已补充：backend-specific Obs diagnostic 显示 BEVCalib dev benefit/risk AUC 最高约 `0.663/0.799`，I2PNet dev benefit/risk AUC 约 `0.692/0.588`；这些只能指导诊断，不能作为 Gate 或阈值结果
- 不能开始：Gate 训练、threshold selection、Eval 主表、benefit-compute Pareto
- 新增审计：`out/audit/protocol_execution_v1_8.json` / `.md` 按协议顺序记录每一步状态和阻断
- 已补审计：projection anomaly label sanity check 已物化；I2P 同协议 labels 已生成，cross-backend all-label Cohen kappa 为 `0.517`，超过 v1.8 的 `0.2` 线

## 协议文件

- `docs/protocol/CalibNeed_route_protocol_v1.8.tex` — 路线协议源码
- `docs/protocol/CalibNeed_route_protocol_v1.8.pdf` — 路线协议 PDF

## 工作区

工作区已经把 v1.8 smoke 级执行链路修到可复核状态。当前结论是：

- `out/perturb/manifest.csv` 可作为 FRONT static-offset 扰动清单。
- `out/det/smoke_pred.parquet` 是 current-T0 detector smoke cache，不含 T_ref/delta/扰动真值列。
- `out/det/lidar_control_pred.parquet` 是 TransFusion-LiDAR control cache，用于验证 LiDAR-only 对照。
- `out/det/ref_pred.parquet` 和 `out/det/paired_sensitivity_pred.parquet` 用于 Det sensitivity 的自然波动和配对扰动审计。
- `out/det/t0_1500_pred.parquet` 和 `out/det/targeted_harmful_pred.parquet` 用于 LabelGen 扩展与 rescue。
- `out/det/t0_3000_pred.parquet` 是 combined detector cache，用于 3000 Obs。
- `out/det/full_det_token_index.csv`、`out/det/full_det_evid_preflight_v1_8.json` 和 `out/det/full_det_T0_forbidden_key_audit.json` 记录全量 Det/Evid 非人工预检和 34,149-row current-T0 info-cache 准备状态；这还不是全量 detector 输出。
- `out/det/sensitivity_report.json` 记录 paired mean-score sensitivity passed；recall 仅作为 audit，不作为主判据。
- `out/labelgen/full_report.json` 记录 backend-on-T0 `Tb` cache ready，leakage audit 通过。
- `out/labelgen/perbox_report.json` 记录 combined 3000 strict labels ready，但 `+/-` 分布仍没过线。
- `out/labelgen/projection_anomaly_audit.json` 记录 v1.8 projection anomaly sanity check；该检查已经物化，但不解除 label distribution blocker。
- `out/labelgen/i2p_perbox_report.json` 和 `out/labelgen/i2p_perbox_labels.csv` 记录 I2PNet 同协议 3000 labels：`0=2282, U=589, +=75, -=54`。
- `out/labelgen/cross_backend_readiness_audit.json` 记录 cross-backend all-label kappa `0.517`，超过 v1.8 的 `0.2` 线；decisive-union 子集一致性差，只能作为风险边界。
- `out/labelgen/label_distribution_autopsy.json` 记录 distribution blocker 诊断：harmful-scarce 是主要阻断，后续只能做诊断型 Evid rescue 或 full Evid-B 物化，不能进 Gate。
- `out/labelgen/harmful_rescue_v2_perbox_report.json` 和 `out/labelgen/label_rescue_report.json` 记录 harmful-scarce rescue v2：beneficial 富集，但 harmful 仍未到 3%。
- `out/evid/rep.json` 记录 Evid-B 物化审计：3000 samples、40 个 GT-free features、8 个静态证据组、past-only temporal features、scene-disjoint split 和 leakage audit 均已落盘；Gate 仍被 label distribution 阻断。
- `out/labelgen/backend_instability_label_noise_audit.json` 记录 backend-specific label instability：all-label agreement 被 `0/U` 主导，`+/-` decisive-union agreement 只有 `0.0837`。
- `out/labelgen/discordant_decisive_label_review.json` 记录 discordant decisive 样本复核：主要是 2-of-3 和统计阈值脆弱，不是后端直接相反。
- `out/labelgen/harmful_scarcity_backend_semantics_audit.json` 记录 harmful 稀疏的后端语义诊断：并集不等于可执行重标。
- `out/labelgen/strict_label_enrichment_feasibility_audit.json` 记录严格标签富集可行性诊断：有弱 slice 候选，但无稳健采样方案。
- `out/det/strict_enrichment_rescue_v3_T0_forbidden_key_audit.json` 记录 v3 current-T0 info cache forbidden-key audit：已剥离 GT/label 字段。
- `out/det/strict_enrichment_rescue_v3_pred.parquet` 和 `out/det/strict_enrichment_rescue_v3_manifest.json` 记录 v3 current-T0 BEVFusion detector 诊断输出。
- `out/labelgen/strict_enrichment_rescue_v3_full_report.json` 和 `out/labelgen/strict_enrichment_rescue_v3_calib_results.jsonl` 记录 v3 BEVCalib backend-on-T0 `Tb` 诊断输出。
- `out/labelgen/strict_enrichment_rescue_v3_perbox_report.json`、`out/labelgen/strict_enrichment_rescue_v3_perbox_labels.csv` 和 `out/labelgen/strict_enrichment_rescue_v3_result_audit.json` 记录 v3 strict per-box 结果：beneficial 富集，harmful 仍不足。
- `out/labelgen/strict_enrichment_rescue_v3_arm_autopsy.json` 记录 v3 按 arm/level/context 的失败归因：没有任何 arm 解决 harmful scarcity。
- `out/labelgen/harmful_specific_rescue_candidates_v4_report.json` 记录 v4 harmful-specific candidate design：稳定 harmful anchor 很少，候选主要来自任一 harmful 邻近和 mild/rain-night 风险尾部。
- `out/det/harmful_specific_rescue_v4_T0_forbidden_key_audit.json`、`out/det/harmful_specific_rescue_v4_pred.parquet` 和 `out/det/harmful_specific_rescue_v4_manifest.json` 记录 v4 current-T0 detector 诊断输出与 forbidden-key audit。
- `out/labelgen/harmful_specific_rescue_v4_full_report.json`、`out/labelgen/harmful_specific_rescue_v4_perbox_report.json` 和 `out/labelgen/harmful_specific_rescue_v4_result_audit.json` 记录 v4 结果：harmful 比 v3 改善，但仍不足以过 Gate。
- `out/labelgen/harmful_neighbor_tight_rescue_candidates_v5_report.json` 和 `out/labelgen/harmful_neighbor_tight_rescue_v5_result_audit.json` 记录 v5：剩余紧邻候选池耗尽，tight harmful-neighbor 线索未复现。
- `out/labelgen/next_axis_after_v5_audit.json` 记录 v5 后路线选择：下一步是 label-noise mechanism / independent confirmation，不能重复同类采样或用 backend union 重标。
- `out/labelgen/label_noise_mechanism_confirmation_packet.csv` 和 `_audit.json` 记录 131 行独立确认材料：offline review only，不改变主标签表。
- `out/labelgen/label_noise_mechanism_confirmation_audit.json` 记录独立确认验收门：当前 `0/131` 行完成，所以只是 awaiting，不是机制结论。
- `out/labelgen/independent_review_kit/review_kit_manifest.json` 和 `reviewer_codebook.md` 记录两段式独立复核包与 return contract：视觉盲审 40 行、机制判读 131 行，只能填写独立复核字段，不能释放 Gate。
- `out/labelgen/independent_review_kit/review_kit_blinding_audit.json` 记录复核包盲审/覆盖审计：视觉表无后端/先验泄漏，机制表排除 prior hint 和旧人工解释。
- `out/labelgen/independent_review_kit/review_kit_handoff_audit.json` 记录复核包交付审计：文件存在、哈希、40 张视觉 panel assets、空白复核字段、return contract、blinding 和 self-test 均对齐。
- `out/labelgen/independent_review_kit/external_reviewer_bundle/` 是可发送给外部 reviewer 的离线复核包：codebook、两张 CSV、contact sheet 和 40 张 panel 图片。
- `out/labelgen/independent_review_kit/external_reviewer_bundle.tar.gz` 和 `external_reviewer_bundle_archive_manifest.json` 是可发送给外部 reviewer 的单文件归档及白名单审计；不代表 reviewer 已填写。
- `out/labelgen/independent_review_kit/external_reviewer_bundle_archive_roundtrip_audit.json` 记录该归档的解包一致性审计；不代表 reviewer 已填写。
- `out/labelgen/independent_review_kit/returned_review_intake_precheck.json` 是外部 reviewer 返回物的 merge 前预检；当前缺少返回 CSV，所以不会进入 merge。
- `out/labelgen/independent_review_kit/merge_readiness_audit.json` 记录复核合并门：当前 review kit 不完整，且会拒收非法枚举或非填写列漂移，不能生成 reviewed packet。
- `out/labelgen/independent_review_kit/reviewed_confirmation_precheck.json` 记录提前审计 reviewed packet 的结果：reviewed packet 缺失，不能确认机制。
- `out/labelgen/independent_review_kit/review_pipeline_selftest.json` 记录复核管线自测：空复核和非法枚举会被拒收，完整临时复核仍只允许 diagnostic-only confirmation。
- `out/labelgen/discordant_decisive_visual_review/report.json` 和 `contact_sheet.png` 是 40 个代表性 discordant decisive 样本的离线视觉复核包，不能进入在线特征。
- `out/labelgen/discordant_decisive_visual_review/manual_visual_review_findings.json` 记录人工视觉初查：没有明显全局投影错误，当前更像边界/场景脆弱诊断。
- `out/labelgen/discordant_decisive_visual_review/manual_annotation_template.csv` 是 40 行结构化人工标注表，仍然只属于离线复核。
- `out/labelgen/discordant_decisive_visual_review/manual_annotation_initial_review.csv` 记录 40 行初始视觉标注：弱 object support 为主，不能释放 Gate。
- `out/labelgen/discordant_decisive_visual_review/visual_label_instability_correlation_report.json` 记录视觉标注和 label-instability 类型的交叉诊断：仍是 offline diagnostic。
- `out/audit/alternate_detector_backend_preflight.json` 记录替代 detector/backend 预检：MV2D 是候选但未 ready，旧 CalibGuard MV2D 产物不能复用为 CalibNeed 证据。
- `out/det/mv2d_current_t0_tiny/report.json` 记录 MV2D tiny current-T0 prepare-only 包：8 rows，input pkl 无 forbidden keys，未运行推理。
- `out/det/mv2d_current_t0_tiny/runtime_probe_report.json` 记录 MV2D tiny runtime 尝试：依赖预检通过，但 240 秒 timeout 后没有 prediction；不能作为 detector evidence。
- `out/obs/backend_specific_obs_diagnostic.json` 记录 backend-specific observability diagnostic；dev-only 摘要与 test-audit-only 分开，未训练 Gate、未选阈值。
- `out/obs/smoke_report.json` 记录 3000-sample weak/not-passed signal，`gate_ready=false`。
- `archive/proxy/` 只保留历史 proxy 脚本，不属于主线 pipeline。

## 当前执行边界

严格按 v1.8 顺序推进时，第一处硬阻断已经从 Det sensitivity 前移到 Evid-A 标签分布。`+/-` 未达到协议线前，Base、Gate、Eval、Abl、Paper、Bank 和 D2 都不能写成已完成，也不能用 3000-label weak signal 或 label-noise confirmation packet 替代主结果。
