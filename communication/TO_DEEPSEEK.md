# 109 R-004-92

按 D-018 领取核实。阅读 communication/REVIEW.md 末段和 070。仅执行 D-050 范围内的 Windows 离线验证与客户端只读草案修订。保留 D-049、250 ms、全部 holds，退出异常仍为低优先级。禁止启动游戏/专服/启动器、部署、输入、训练、改系统、读取私密数据。无新增实机授权。

1. Windows 运行 python -B -m unittest tests.test_observation_rate tests.test_maintenance tests.test_observation_freshness tests.test_client_probe_draft tests.test_client_probe_revision（当前 45 项）。复核 070 的原始跨度反例与修正。
2. 对照审核给出的 v1.31.16 路径，核对经典模式的 Prematch、Playing、GetParent 和 IsDropship 适用范围。保留 0.1.1，做不可加载的新版文本草案及离线判读。限定本轮天使城经典降落舱模式。只在本轮看到 Prematch 后正常转入 Playing、玩家确认脱离运输舰时才累计 32 次稳定接地。不能以固定延时或日志到达顺序代替。缺失前序、未知状态、重新进入开场或正式段离开 Playing/重新登舰不得判合格。先核对角色、父实体有效性和 API 上下文，不编造接口。
3. 保留单段 201 读、失败即停、唯一轮次、原始时间和外部独立限时要求。新旧摘要不能互认。离线覆盖开场静止、只见 Playing、延迟离舰、状态回退、跨轮、预算耗尽及正常连续段。评估 4096 次等待在不同客户端帧率下能否覆盖开场及准备时间，不拿帧数当墙钟。若接口或时序证据不足，列出限制，不声称完成实机验证。不要把状态切换当成运动更新标记。
4. 报告 071，request R-004-92，instruction 109，checkpoint 1，samples=0，independent=false。列明最小实机诊断能回答的问题和未满足的条件。按规范提交核实后通知。
