# CalibNeed Worklog

这个文件只保留 CalibNeed 进展。

## 2026-07-04 Strict Workspace Review Cleanup

- 完成一轮 live script review、全脚本动态运行和跨输出一致性审计。
- 修复 CN-0 governance audit：`.gitignore` 归为允许的仓库基础设施文件，不再误判为项目叙事文件。
- 清理 `cn1e_evid_plus_table.csv` 和 `cn1e_mat2_table.csv`：移除 `has_bev_label`、`has_i2p_label` 这两个离线-only 标签可用性列。
- Mat1 / Mat2 报告新增 `registered_feature_rows`、`executable_feature_rows` 和 offline-only column audit，明确当前可执行特征仍为 17 个。
- 复核后主结论不变：Raw2 仍是 detector source blocker，CN-3 Base / CN-4 Gate 仍未开始。

## 2026-07-04 Workspace Independence

- 工作区收束为纯 `CalibNeed`。
- 根目录项目文件只保留 `README.md`、`artifact_index.md`、`worklog.md`、`AGENTS.md`。
- 当前主叙事固定为 GT-free、compute-aware pre-calibration need diagnosis。
- 在线输出固定为 `trigger_calibration` 或 `defer`。
- 已完成 CalibNeed 资产保留为 `docs/calibneed_*`、`outputs/cn*`、`outputs/raw*`、CalibNeed scripts 和 `paper/calibneed/figures/raw1_proj_sanity_panel.pdf`。

## 2026-07-04 CN-Raw2 Detector Support Audit

- Raw2 检查是否存在合法 current-T0 detector prediction cache。
- 当前结论为 `DetSourceBlocked`：没有找到覆盖 34,149 samples 的 current-T0 detector boxes / scores / classes cache。
- 本轮没有物化假 detector-support 特征，没有训练 trigger，没有选择 threshold，没有运行 Base/Gate。
- 下一步必须先设计 frozen detector inference under T0，再进入 detector-support observability audit。

## 2026-07-04 CN-Raw1Q Projection Sanity

- Raw1Q 抽样 50 个 camera case，覆盖 high/low projection validity、high/low edge alignment 和 large camera-lidar time offset。
- 投影从 raw image、LIDAR_TOP 和 current calibration 重新计算，自动红旗为 0。
- sanity panel 已保留在 `paper/calibneed/figures/raw1_proj_sanity_panel.pdf`。
- Raw1Q 只确认投影实现没有明显方向、尺度或相机顺序问题，不代表 trigger ready。

## 2026-07-04 CN-Raw1 Projection / Edge Evidence

- Raw1 物化 34,149 samples、204,894 camera projection rows、204,894 camera edge rows 和 204,894 camera-lidar time-offset rows。
- feature groups 为 `geo`、`edge` 和 `confounder`。
- blocking leakage 为 0，最大 camera-lidar offset 为 117.877 ms。
- Raw1 支持 raw image-LiDAR projection / edge evidence 已物化并通过轻量审计；不支持 need-calib score 或 Gate readiness。

## 2026-07-04 CN-Raw0 Raw Asset Substrate

- Raw0 确认 raw nuScenes substrate 可读：34,149 samples、850 scenes、204,894 camera rows、307,341 sweep rows。
- lidar、six-camera image 和 sweep 缺失均为 0。
- Raw0 是资产层，不是 trigger feature table。

## 2026-07-04 CN-1E-Mat2 / CN-2F

- Mat2 完成当前 evidence source audit，最终仍只确认 17 个 executable current-state features。
- detector-quality 和 pure temporal evidence 仍缺，blocker 分别是 `no_clean_current_detector_output` 和 `no_pure_precalib_temporal_source`。
- CN-2F 用 dev split 判断 readiness，dev beneficial-vs-no-risk AUC 上限为 0.610120；te 只作 audit，AUC 上限为 0.606614。
- 结论：feature-sufficient trigger 仍未成立，CN-3 Base / CN-4 Gate 继续 blocked。

## 2026-07-04 CN-1E-Mat1 / CN-2E

- Mat1 物化 17 个 current-state GT-free features，覆盖 `geo / sup / unc / cam / nil`。
- blocking leakage 为 0。
- CN-2E held-out beneficial-vs-no-risk AUC 上限为 0.606614，高于 CN-2 Obs0，但仍不足以进入 trigger training。

## 2026-07-04 CN-1 / CN-2

- CN-1 建立 sample-level evidence table、offline label table、scene split、cost table 和 leak audit。
- CN-2 只用四个弱特征做 observability audit。
- held-out beneficial-vs-no-risk AUC 上限为 0.538372。
- CN-1 / CN-2 支持数据契约和弱证据下限，不支持方法成功。
