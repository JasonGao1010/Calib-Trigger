# CalibNeed Worklog

## 阶段进度

| 阶段 | 状态 | 说明 |
|------|:--:|------|
| Gov | ✅ | 治理文档完成 |
| Perturb | ✅ | 850 scenes, FRONT单相机, 4等级等比例 |
| Det smoke | ✅ | BEVFusion 500 sample T^0, 敏感性PASS |
| LabelGen smoke | ✅ | 100 sample端到端标签生成, 管线畅通 |
| Obs smoke | ✅ | Calib-only不主导, 方法论确认 |
| LabelGen 全量 | 🔴 | 阻塞：需BEVCalib推理入口 |
| Det 全量 | ⏳ | 需BEVCalib就绪后并行 |
| Gate | ⏳ | 待前序 |

## 当前阻塞

BEVCalib checkpoint: `/home/jasongao/Data/CalibGuard/BEVCalib/ckpts/nuscenes.pth` (存在)
BEVCalib 推理脚本: 缺失

需要用户提供：能够对 CalibNeed T^0 运行 BEVCalib 推理并输出 T^b 的 Python 脚本或模块入口。
