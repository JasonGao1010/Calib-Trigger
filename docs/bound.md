# CalibNeed 信息边界

## 允许进入在线证据 x_i 的字段

必须同时满足五个条件：
1. 标定前可见
2. GT-free
3. 不依赖后端运行结果
4. 不依赖 test/held-out 审计
5. 成本可解释且低于盲目标定成本

具体允许：
- 当前外参 T_i^0
- 当前图像 I_i
- 当前点云 P_i
- 当前 detector output D_i^0
- 当前 detector confidence / uncertainty
- 当前投影几何
- 当前跨模态支持
- 当前多相机一致性
- 标定前时序稳定性
- 在线可见 metadata

## 禁止字段 F_ban

- GT boxes / depth / segmentation
- offline downstream labels（beneficial / harmful / no-observed-effect / unknown）
- GT-based downstream metric
- 标定后 detector output
- candidate calibration output
- T_ref / 参考外参真值
- delta / perturbation 真值
- perturb_level / perturb_seed
- roll_deg / pitch_deg / yaw_deg
- tx_cm / ty_cm / tz_cm
- oracle source / rank
- 旧 policy action / probability
- held-out 派生特征
- label 派生特征

## 实现要求

每条在线数据路径都必须在使用位置执行信息边界检查。发现真值、离线标签或标定后信息进入在线路径时，必须先修复，不能继续使用受污染的结果。
