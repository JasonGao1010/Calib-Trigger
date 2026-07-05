# CalibNeed

在线系统能否在运行外参标定前，用低成本、无 GT 的证据判断当前是否值得标定？

CalibNeed 的在线输出只有两种：`trigger_calibration` 或 `defer`。

## 当前状态

- 协议版本：v1.8（执行版）
- 当前阶段：v1.8 顺序执行审计完成到 Det sensitivity passed / LabelGen sparse evidence，完整路线不能合法越过 Evid-A 标签分布线
- 已确认：Perturb manifest 基本通过，覆盖 850 scenes / 34,149 samples
- 已修复：Det smoke 已按 current-T0 重跑 500 samples，detector cache 不含扰动真值列
- 已修复：BEVCalib backend-on-T0 路径已绕开普通 `forward()` 的 GT 返回路径，生成 500 条 leakage-free `Tb`
- 已修复：strict per-box LabelGen 已按 class + 3D IoU >= 0.3 + Hungarian、双向 Wilcoxon、exact McNemar 重跑
- 当前标签分布：`0=389, U=89, +=11, -=11`
- 当前 Obs 结论：GT-free NoCalib benefit smoke signal 存在，但正例太少，只能作为 sparse evidence
- 已补：TransFusion-LiDAR control 已在同一 500-sample smoke set 上跑通，nominal→severe recall 变化为 `0.0122`
- 已补：BEVFusion reference/no-perturb cache 和 paired sensitivity cache 已物化；按 v1.8 的 mean detection score 判据，Det sensitivity 已通过
- 仍未通过：strict per-box labels 未达到 v1.8 进入 Obs 前的分布线，`+=11/500 (2.20%)`、`-=11/500 (2.20%)`，低于各 3%
- 不能开始：Gate 训练、threshold selection、Eval 主表、benefit-compute Pareto
- 新增审计：`out/audit/protocol_execution_v1_8.json` / `.md` 按协议顺序记录每一步状态和阻断

## 协议文件

- `CalibNeed_route_protocol_v1.8.tex` — 路线协议源码
- `CalibNeed_route_protocol_v1.8.pdf` — 路线协议 PDF

## 工作区

工作区已经把 v1.8 smoke 级执行链路修到可复核状态。当前结论是：

- `out/perturb/manifest.csv` 可作为 FRONT static-offset 扰动清单。
- `out/det/smoke_pred.parquet` 是 current-T0 detector smoke cache，不含 T_ref/delta/扰动真值列。
- `out/det/lidar_control_pred.parquet` 是 TransFusion-LiDAR control cache，用于验证 LiDAR-only 对照。
- `out/det/ref_pred.parquet` 和 `out/det/paired_sensitivity_pred.parquet` 用于 Det sensitivity 的自然波动和配对扰动审计。
- `out/det/sensitivity_report.json` 记录 paired mean-score sensitivity passed；recall 仅作为 audit，不作为主判据。
- `out/labelgen/full_report.json` 记录 backend-on-T0 `Tb` cache ready，leakage audit 通过。
- `out/labelgen/perbox_report.json` 记录 strict labels ready，但 `+/-` 样本仍少。
- `out/obs/smoke_report.json` 记录 sparse benefit signal，`gate_ready=false`。
- `archive/proxy/` 只保留历史 proxy 脚本，不属于主线 pipeline。

## 当前执行边界

严格按 v1.8 顺序推进时，第一处硬阻断已经从 Det sensitivity 前移到 Evid-A 标签分布。`+/-` 标签未达到协议线前，Base、Gate、Eval、Abl、Paper、Bank 和 D2 都不能写成已完成，也不能用 sparse smoke 结果替代主结果。
