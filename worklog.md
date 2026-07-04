# CalibNeed Worklog

## 2026-07-05 Gov 阶段完成
- 工作区从零重建，按 v1.8 协议执行。
- 创建 docs/{task,bound,claim,plan}.md。
- 创建 out/gov/{rep.json,audit.md}。通过。

## 2026-07-05 Perturb 阶段完成
- 850 scenes × 34149 samples 扰动 manifest。
- Split: tr=510, dev=170, te=170。Perturb 通过。

## 2026-07-05 Det smoke 执行中
- DET_A = BEVFusion (OpenPCDet)。
- CKPT: checkpoints/openpcdet_bevfusion/openpcdet-bevfusion.pth
- 正在运行 500 sample BEVFusion T^0 推理（后台任务 b3gw1bbn4）。
