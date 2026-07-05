# CalibNeed Worklog

| 阶段 | 状态 | 说明 |
|------|:--:|------|
| Gov | ✅ | 治理文档 |
| Perturb | ✅ | 850 scenes, FRONT单相机 |
| Det smoke | ✅ | BEVFusion 500 sample T^0, 敏感性PASS |
| LabelGen smoke | ✅ | 管线验证 |
| LabelGen 全量 | ✅ | 5000 sample BEVCalib T^b预测 |
| Per-box 标签 | ✅ | 195 sample, 管线端到端通 |
| Obs/Base/Gate | 🔴 | **阻塞: BEVCalib dummy backbone → 标签无信号** |

## 管线状态

完整管线已打通: Perturb → Det → LabelGen → Per-box labels → Obs。
但 BEVCalib 使用 dummy SwinT backbone（随机权重），导致 T^b ≈ T^0，标签全为 no-observed-effect/unknown。

## 需要

安装真正的 `microsoft/swin-tiny-patch4-window7-224` 预训练权重到 HuggingFace cache，替换 dummy backbone。
