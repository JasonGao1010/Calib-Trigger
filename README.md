# CalibNeed

在线系统能否在运行外参标定前，用低成本、无 GT 的证据判断当前是否值得标定？

CalibNeed 的在线输出只有两种：`trigger_calibration` 或 `defer`。

## 当前状态

- 协议版本：v1.8（执行版）
- 当前阶段：evidence construction / observability audit 修复
- 已确认：Perturb manifest 基本通过，覆盖 850 scenes / 34,149 samples
- 已失效：既有 Det smoke、LabelGen smoke/perbox、Obs smoke、pipeline_1k 不能作为 v1.8 通过证据
- 下一步：按修正后的 T0 坐标实现重跑 Det smoke，再建立无泄漏的 backend-on-T0 LabelGen
- 不能开始：Gate 训练、threshold selection、Eval 主表、benefit-compute Pareto

## 协议文件

- `CalibNeed_route_protocol_v1.8.tex` — 路线协议源码
- `CalibNeed_route_protocol_v1.8.pdf` — 路线协议 PDF

## 工作区

工作区正在按 v1.8 协议修正。当前仓库曾跑出 Perturb、Det、LabelGen、Obs 和 proxy pipeline 产物，但审计后结论是：

- `out/perturb/manifest.csv` 可作为 FRONT static-offset 扰动清单。
- `out/det/smoke_pred.parquet` 已清除扰动真值列，但旧预测是在 T0 坐标修复前生成，需重跑。
- `out/labelgen/*` 旧结果被标记为 invalidated/blocked，不能进入 Obs/Gate。
- `out/obs/*` 旧结果不可判定，不能支持可观测性 claim。
- `archive/proxy/` 只保留历史 proxy 脚本，不属于主线 pipeline。
