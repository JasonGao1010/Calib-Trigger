# CalibNeed 任务定义

## 主问题

在线系统能否在运行外参标定前，用低成本、无 GT 的证据判断当前是否值得标定？

CalibNeed 不回答"哪个候选外参更好"，只判断要不要触发标定。

## 在线动作

对每个样本 i，动作空间：
- a_i = 1 → trigger_calibration（触发标定后端）
- a_i = 0 → defer（推迟，继续使用当前外参）

## 在线输入

在线证据 x_i = φ(I_i, P_i, D_i^0, T_i^0, M_i)，提取时间必须短于标定时间。

允许字段：当前外参、当前图像、当前点云、当前 detector output、置信度/不确定性、投影几何、跨模态支持、多相机一致性、时序稳定性、在线可见 metadata。

## 离线标签

y_i^b ∈ {+, -, 0, U}：通过 per-box 多指标统计检验生成（协议 §5.2）。

只能用于训练、dev 调参、test 审计、论文评价。禁止进入在线特征或在线 score。

## Current-T 协议

主实验采用人工扰动：T_i^0 = T_i^ref · δ_i（右乘，camera 坐标系扰动）。

主线方案 A：仅扰动 FRONT camera。扰动等级按 scene 等比例采样（nominal/mild/medium/severe）。

## 基本信息

- 数据集：nuScenes trainval，34,149 samples，850 scenes
- 标定后端：BEVCalib、I2PNet
- 主检测器：BEVFusion；TransFusion-LiDAR 作为外参不敏感对照，MV2D 作为备选跨检测器验证
