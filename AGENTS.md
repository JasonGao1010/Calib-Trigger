# CalibNeed Workspace Instructions

## Output Style

- 默认用清晰、自然的普通话回答。
- 先给研究判断和实际意义，再给必要证据。
- 面向本科生研究汇报水平解释：不装腔，不幼稚，不堆术语。
- 不确定的结果不要说成已经成功。
- 各种材料中文字体默认华文中宋，英文字体默认 Arial。

## Workspace Truth

- 当前工作区是独立课题 `CalibNeed`。
- README 是 master narrative。
- `artifact_index.md` 负责检索当前产物。
- `worklog.md` 只记录 CalibNeed 压缩历史。
- 做研究判断、复现、review 或论文口径判断前，先看 live workspace，不要只靠记忆。
- 根目录项目文件只应保留 `README.md`、`artifact_index.md`、`worklog.md`、`AGENTS.md`。

## Research Boundary

- CalibNeed 研究 GT-free、compute-aware pre-calibration need diagnosis。
- 在线输出只能是 `trigger_calibration` 或 `defer`。
- 研究目标是判断是否值得花计算量运行在线标定，不是选择某个已经生成的外参更新。
- 当前阶段是 evidence construction / observability audit。
- 还没有 trigger training、threshold selection、CN-3 Base、CN-4 Gate 或 benefit-compute Pareto 主结果。
- Raw2 当前被 current-T0 detector prediction cache 缺失阻塞，不能写成 detector-support evidence 成功。

## Information Boundary

- Executable trigger 只能使用 calibration 执行前可见的 GT-free evidence。
- 允许：当前外参、图像、LiDAR、当前投影、当前 detector output、当前置信度/不确定性、多相机一致性、时序稳定性和在线 metadata。
- 禁止：GT、offline labels、post-calibration outcome、candidate calibration output、oracle source/rank、held-out-derived features。
- 离线 label 只能用于训练协议和最终审计，不能进入在线特征。

## Verification

- 用户说“严格 review”“确保正确无误”“修复全部问题”时，默认要做 live audit、动态验证和必要修复。
- 如果改了 claim、route、文档或 evidence boundary，要同步 README、artifact index、worklog、claim map 和相关 audit 输出。
- 不把 blocker、partial observability 或 source audit 写成方法成功。

## Environment

- 缺依赖时可以自动补依赖。
- WSL 的真实剩余空间按 E 盘剩余空间理解。
- 不要把 sudo 密码、token、私钥、数据集授权文件或代理订阅写入仓库。
