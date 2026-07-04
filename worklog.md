# CalibNeed Worklog

## 2026-07-05 Gov 阶段完成
- 工作区从零重建，按 v1.8 协议执行。
- 创建 docs/{task,bound,claim,plan}.md。
- 创建 out/gov/{rep.json,audit.md}。
- Gov 通过。

## 2026-07-05 Perturb 阶段完成
- 生成 out/perturb/manifest.csv：850 scenes, 34149 samples。
- Split: tr=510, dev=170, te=170（60/20/20 scene-disjoint）。
- 扰动等级: nominal=211, mild=213, medium=213, severe=213（近似等比例）。
- Sample 分布: nominal=8485, mild=8563, medium=8548, severe=8553。
- 主线方案 A：仅 CAM_FRONT，static-offset 体制，右乘 Tref·δ。
- Perturb 通过。

## 2026-07-05 Det smoke 阶段 — BLOCKED
- 需要用户指定 DET_A（多模态融合检测器，如 BEVFusion/PointPainting）。
- 备选 DET_B 用于跨检测器泛化验证。
- 已发现 checkpoints：bevfusion、openpcdet_bevfusion、openpcdet_transfusion 等。
- 需要用户确认：选哪个作为 DET_A、推理入口代码、环境。
