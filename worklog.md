# CalibNeed Worklog

## 阶段进度

| 阶段 | 状态 | 产物 |
|------|:--:|------|
| Gov | ✅ | docs/{task,bound,claim,plan}.md, out/gov/ |
| Perturb | ✅ | 850 scenes, FRONT单相机, 4等级等比例 |
| Det smoke | ✅ | BEVFusion 500 sample T^0推理, 敏感性PASS |
| LabelGen smoke | ✅ | 100 sample, 端到端标签生成验证, 管线畅通 |
| Obs smoke | ✅ | Calib-only不主导, 确认方法论有效 |
| **LabelGen 全量** | 🔴 | **阻塞：需要BEVCalib推理代码** |
| Det 全量 | ⏳ | 待LabelGen全量完成后执行 |
| Gate | ⏳ | 待前序完成 |

## 阻塞详情

**BEVCalib推理不可用。** checkpoint存在于 `/home/jasongao/Data/CalibGuard/BEVCalib/ckpts/nuscenes.pth`，但推理脚本不在当前工作区。CalibGuard预计算候选使用不同扰动协议，不可复用为CalibNeed的T^b。

**需要用户提供**: BEVCalib推理入口（Python脚本/模块），能够对CalibNeed的T^0输入输出修正后的T^b。

## 已完成的基础设施

- `scripts/generate_perturb_manifest.py` — 扰动manifest生成 ✅
- `scripts/run_det_smoke.py` — BEVFusion T^0推理 ✅
- `scripts/run_labelgen_smoke.py` — per-box标签生成管线 ✅
- `scripts/run_det_sensitivity.py` — 检测器敏感性校验 ✅
- `scripts/run_obs_smoke.py` — Obs特征+基线AUC ✅
- `scripts/run_pipeline_1k.py` — 1k样本管线框架 ✅
