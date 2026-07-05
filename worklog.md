# CalibNeed Worklog

## 阶段进度

| 阶段 | 状态 | 关键结果 |
|------|:--:|------|
| Gov | ⚠️ | 基本文档存在，但 audit 已补强为阻断感知 |
| Perturb | ✅ | 850 scenes / 34,149 samples，FRONT static-offset |
| Det smoke | ❌ | 已跑 500 sample，但旧 T0 坐标实现需修复后重跑 |
| Detector sensitivity | ❌ | 不单调，无 LiDAR-only 对照，无 2x 自然波动判据 |
| LabelGen | ❌ | BEVCalib forward 返回路径使用 gt_T，Tb 不是无泄漏 backend-on-T0 证据 |
| Per-box 标签 | ❌ | 旧规则不是 3D IoU/Hungarian/McNemar，只有 0/U，不能进入 Obs |
| Obs | ❌ | 旧结果不可判定；legacy run 曾用 δ 真值特征 |

## 核心发现

1. Perturb manifest 基本可用，但它只能用于扰动构造和离线审计，不能进入在线特征。
2. Det smoke 输出已清除 δ 真值列，但旧 detector cache 仍需按修正后的 T0 坐标重跑。
3. BEVCalib 当前接法不能产生合法 Tb，LabelGen 主线被阻断。
4. `pipeline_1k` 和旧 `run_labelgen_smoke.py` 已归档为 proxy，不再属于主线证据。

## 启示

下一步不是开 Gate，而是先修 backend-on-T0 与严格 LabelGen。没有合格标签前，Obs、Gate、Eval 都不能写成完成。
