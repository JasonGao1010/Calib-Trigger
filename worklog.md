# CalibNeed Worklog

## 2026-07-05 Gov 阶段完成
- 工作区从零重建。docs/{task,bound,claim,plan}.md + out/gov/{rep.json,audit.md}。通过。

## 2026-07-05 Perturb 阶段完成
- 850 scenes × 34149 samples。FRONT 单相机，static-offset，4 等级等比例。通过。

## 2026-07-05 Det smoke 完成
- DET_A = BEVFusion (OpenPCDet)。500 sample T^0 推理完成。
- 敏感性校验通过：recall degradation nominal→severe = 1.37%。

## 2026-07-05 LabelGen smoke 执行中
- 100 sample T^b BEVFusion 推理 + per-box 标签生成（后台 bxpsp063e）。
- 使用 BEVCalib pre-computed candidates。
