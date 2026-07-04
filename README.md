# CalibNeed

在线系统能否在运行外参标定前，用低成本、无 GT 的证据判断当前是否值得标定？

CalibNeed 的在线输出只有两种：`trigger_calibration` 或 `defer`。

## 当前状态

- 协议版本：v1.8（执行版）
- 当前阶段：Gov（治理）
- 下一阶段：Perturb → Det smoke → LabelGen smoke → Obs 小实验
- 尚未开始：全量 Det cache、Gate 训练、Eval 主表

## 协议文件

- `CalibNeed_route_protocol_v1.8.tex` — 路线协议源码
- `CalibNeed_route_protocol_v1.8.pdf` — 路线协议 PDF

## 工作区

工作区从零开始重建，严格按 v1.8 协议执行。旧 scripts、outputs、docs 已全部移除。
