# 010 · P2-06/P2-08 离线收尾与通知正文 ASCII 化（R-004-41 checkpoint 9）

- **日期**：2026-12-15
- **任务**：Codex 指令 49（R-004-41）
- **范围**：仅离线文档、测试与通知规范修改；不操作真实防火墙、不部署、不启动游戏或专服、不读真实日志、不采集、不训练。

## 1. 通知正文与限定范围（指令 49 第 1 项）

- checkpoint 8 中文完工提醒已按指令 48 唯一一次发送到已绑定唯一会话并确认消息出现；按指令 49 不重发、不试发。
- 自 checkpoint 9 起通知正文固定为纯 ASCII 一行：`[DeepSeek] R-004-41 checkpoint N pushed (shortsha). Please review.`（替换实际批次与 7 位短提交号）；提交前逐字比对，不匹配不发。
- `docs/NOTIFICATIONS.md` 已同步更新（当前限定范围与通用示例均改纯 ASCII），保留绑定/核验/去重/空闲与草稿保护约束；绑定码、地址、对话 ID、会话内容不写入报告或提交。`TASKS.md` 增加 COMM-003 通知例外记录。

## 2. 字段—校验项—证据—待实测总表（指令 49 第 2 项）

- 在 `docs/OBSERVATIONS.md` 新增“字段—校验项—证据—待实测总表”，覆盖：
  - 顶层字段集合/version/map；
  - session/source 与跨会话/跨端混入；
  - seq 连续性与 time_s 严格递增、混合精度不可靠差值拒绝；
  - position/velocity 三元有限数值与布尔拒绝；
  - grounded/wall_running/jump_pressed 缺失与状态转移/候选事件；
  - forward/right 输入轴有限数值/null 与不推断原始手柄；
  - 质量摘要接口与 CLI 退出码/固定错误/不回显约束。
- 表中区分【已验证】离线工具/合成测试/源码调用存在，与仍待真实游戏实测的字段可用性、时钟单位/精度、跳跃语义、输入量程/死区、墙跑/墙挂一致性、单玩家/文件轮换等。明确声明不以合成结果替代真实验证。
- 修正 `docs/README.md`：移除指向不存在的 `docs/data_schema.md` 的失效建议，新增“现有长期文档”索引（`OBSERVATIONS.md`、`NOTIFICATIONS.md`、`SESSION_003.md`、`firewall_temp_block_plan.md`），并注明当前字段定义以 `OBSERVATIONS.md` 为准。
- 更新 `TASKS.md` 过期阻塞/下一步（checkpoint 5–8 已审查；R-004-40 仍暂停/hold）与通知例外。

## 3. 针对未覆盖约束的合成验证

新增/扩展 `tests/test_observations.py` 与 `tests/test_observation_quality.py`：

- 负整数/浮点 seq、负值/布尔/字符串 time_s、version=2/1.0/字符串、空/空白/非字符串 session、非法 map/source、position/velocity 非列表/长度不符/含布尔或 null、forward/right 类型错误。
- 重复 JSON 键分别出现在首行与后续行；错误含行号且统一固定文案，不回显原值。
- CLI 传入目录路径返回退出码 2 与固定错误。
- `check` 与 `summarize_quality` 对上述扩展非法输入的错误文本一致性。
- 未发现新的可复现实现缺陷；沿用现有字段语义、状态转移算法、精度校验与验收阈值，未新增工具。

结果：

- 观测相关模块 `tests.test_observations` + `tests.test_observation_quality` 共 **36 项通过**。
- Windows 全套跟踪测试：18 个跟踪模块 **241/241 通过**（约 102 秒，无弹窗）。

## 4. 离线可验收范围与剩余阻塞

- **可离线验收**：观测格式/字段/序号/时间/混合精度/缺失与零/跨端混入/重复键/CLI 退出码与脱敏输出；质量摘要统计与错误一致性；时钟探针固定暂存构建的边界/编码/异常处理（checkpoint 6–8 已审）。
- **剩余阻塞**：R-004-40 真实操作暂停并保留 hold；UDP 37016 绑定/防火墙/隔离未验证；真实 `Time()` 单位/精度、普通铁驭各字段 API 可用性、`jump_pressed` 回调语义、输入轴量程/死区、墙跑/墙挂一致性均待真实游戏实测；部署/启动游戏或专服/真实日志/采集/重置/时间加速/训练均未获当前执行授权。
- **未做事项**：本批未操作真实防火墙、未部署、未启动游戏或专服、未读真实日志、未采集、未训练。checkpoint 9 推送核实后按纯 ASCII 格式发送通知，结果下批信箱说明。
