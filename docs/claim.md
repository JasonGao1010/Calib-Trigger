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
- 可以写：500-sample Obs 中，NoCalib benefit 有 sparse GT-free signal。当前数值是 linear AUC 0.6591 / AP 0.052，ExtraTrees AUC 0.7841 / AP 0.1002。
- 必须加边界：benefit 正例只有 11 个，test split 只有 4 个，不能支撑 Gate 训练或阈值选择。
- 不能写：risk 已可控。当前 NoCalib risk 方向失败，linear AUC 0.2105 / AP 0.0179。
- 可以写：按 v1.8 的 mean detection score 判据，paired BEVFusion detector sensitivity 已通过；recall 不严格单调，只能作为 audit 边界。
- 可以写：3000-label rescue 显示严格 per-box 标签下 `+/-` 仍稀疏，NoCalib signal 不足以放行 Gate。
- 必须加边界：当前 label audit 还缺 projection anomaly check 和 cross-backend consistency，不能写成完整标签体系已通过。
