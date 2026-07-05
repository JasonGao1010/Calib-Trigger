# CalibNeed Worklog

| 阶段 | 状态 | 说明 |
|------|:--:|------|
| Gov | ✅ | 治理文档 |
| Perturb | ✅ | 850 scenes, FRONT单相机 |
| Det smoke | ✅ | BEVFusion 500 sample T^0, 敏感性PASS |
| LabelGen smoke | ✅ | 管线验证 |
| Obs smoke | ✅ | 方法论确认 |
| LabelGen 全量 | ✅ | 5000 sample BEVCalib T^b预测完成 |
| Per-box 标签 | ⏳ | 需要用T^b跑BEVFusion + 配对检验 |
| Det 全量 | ⏳ | 待调度 |
| Gate | ⏳ | 待前序 |

## LabelGen 结果

5000 samples, BEVCalib T^b predictions at out/labelgen/calib_results.jsonl.
BEVCalib 使用 dummy SwinT backbone（pretrained 不可用）。
