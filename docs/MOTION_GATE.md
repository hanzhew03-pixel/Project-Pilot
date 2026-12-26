# 基础移动的 90% 验收门槛

版本 motion-90-v1。按 D-054 固定协议。本协议是 Codex 制定的工程口径。用户要求的下限是 90%，D-044 另要求独立评估与单侧 95% 置信。当前结论为 **未验证，禁止大规模训练**。

## 怎样判断

1. 先冻结模拟器提交、动作输入、起始状态、时间基准、采集与对齐方法、环境版本和未参与调参的场次清单。固定 46 个独立场次，每场执行下表全部十项。一个场次只贡献一次联合成败，不把同一场内的帧、重复跳或多个动作分别当作独立样本。
2. 同一动作在本地实机和模拟器使用相同起点、速度、观察区间、输入与目标几何。以运动开始而非连接时刻为零点。位置单位和秒必须一致。未观测到接触、丢失关键过渡帧、输入不同步、起始条件不明或采样不足时，报告未验证，不能拿模拟值填补。不得因为结果不好而抽换场次。待测动作应具备足以辨识动作的有效幅度。
3. 正参考量的相似度为 max(0, 1 − |模拟值 − 实测值| / 实测值)。每个动作取其最差分量。允许为零的量只有墙跑高度变化幅度和碰撞切向速度，实测为零时仅精确为零才得分。所有量都用非负幅值；方向、动作类型、接触顺序、可否触发等离散条件须在对齐时独立核实。方向错误即不通过，不能只传绝对值掩盖。缺漏或交换事件是硬失败。
4. 任一项低于 0.90，该场联合失败。各项平均相似度也必须至少 90%。对联合成败沿用既有 Clopper–Pearson 单侧 95% 下限，要求下限至少 90%。固定 46 场时，45 场通过的下限为 90.0976%，44 场为 86.9388%。任何核心事件错序、漏判或违规采样仍会阻断。不得边看结果边扩样到通过为止。
5. 不把地形、技能或未列出的机制外推为通过。上述条件仅令本套基础物理有资格交给人工审核，不能启动训练。训练许可、资源限制和实机授权分别管理。变更引擎配置、参数或筛选规则后必须重新冻结版本并使用新留出，不再复用已看结果。

## 测量字典

每一项包含按时序排列的 events。下表最后一列是必要事件。两端统一事件字典，见 tools/motion_gate.py 的 LABELS。起跳高度和着地速度分别以起跳面、首次接触前为基准。各量默认使用模拟单位、秒和角度。

|动作|成对量|必要事件|
|---|---|---|
|sprint|speed, accel_time, distance|run|
|brake|stop_time, stop_distance|stop|
|freefall|gravity, duration, impact_speed|fall|
|jump|launch_speed, apex, duration|jump|
|double_jump|second_impulse, apex, duration|double|
|air_turn|turn_degrees, lateral_distance, exit_speed|turn|
|slide|entry_speed, distance, duration|slide|
|wall_run|distance, duration, height_change|wall|
|wall_kick|outward_speed, upward_speed, range|kick|
|collision|contact_time, travel, tangential_speed|impact|

## 本机判定

仓库根目录运行 `python -B -S -m tools.motion_gate`，从 stdin 读一份 UTF-8 JSON（最多 2 MiB）。禁止把原始标记、个人身份或真实文件路径加入版本控制。

- manifest 字段为 protocol、revision、sessions、excluded、frozen、reviewed。sessions 是冻结的匿名场次列表，excluded 含已用于调参、调试的场次及数据源代号。两个标志必须经人工核查后才能填 true。
- rows 每项为 session、source_id、origin、independent、revision、pairs。来源只接受 heldout_real，独立性布尔值必须为 true。匿名代号只允许小写字母、数字、短横线及下划线。每个源代号和场次各出现一次。pairs 按动作名给出 real 和 sim 两份同构字典，严格按表提供各量及 events。
- 返回码 2 代表证据缺失或不合法，1 代表不达标，0 仅表示量化审核条件满足。程序无法鉴定数据来源，必须核对采集记录、留出登记和人工签审。禁止将返回码 0 直接接入自动训练。
- tests/test_motion_gate.py 只含人造边界用例，不是有效证据。原有单跳报告 056 的六跳来自同一场且曾参与分析。075 无正式读数。二者都不计入这 46 场。

当前统计工具不会拦截第三方直接启动的任意训练程序。按仓库 AGENTS.md，所有大规模训练计划必须先执行本协议且经负责人复核。

### 90% 数值边界

命令行按十进制解析小数，最多 32 位有效数字，十进制指数绝对值最多 64。分量、动作最小分、均值均用有理数与 9/10 精确比较。展示用的 mean_similarity 会舍入，低于门槛的动作以 below_mean_minimum 为准。不得用展示值覆盖 status。
