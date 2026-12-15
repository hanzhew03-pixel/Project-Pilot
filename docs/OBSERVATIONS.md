# 天使城观测格式 v1（离线草案）

适用任务 004。以下两行是人工构造的数据，只用于校验工具。每个 UTF-8 JSONL 文件限一次会话、一个采样端、一名本地测试玩家。数据留在已忽略的 logs/，不上传。

```jsonl
{"version":1,"session":"demo","source":"server","map":"mp_angel_city","seq":0,"time_s":1.0,"position":[1,2,3],"velocity":[0,0,0],"grounded":true,"wall_running":false,"jump_pressed":null,"forward":0,"right":0}
{"version":1,"session":"demo","source":"server","map":"mp_angel_city","seq":1,"time_s":1.1,"position":[2,2,4],"velocity":[10,0,10],"grounded":false,"wall_running":false,"jump_pressed":null,"forward":1,"right":0}
```

| 字段 | 约定 |
|---|---|
| version、map | 固定为整数 1 和 mp_angel_city |
| session、source | 本地生成的匿名非空会话标识，禁止使用账号；采样端 server 或 client |
| seq、time_s | 从 0 开始的连续整数，每条加一；本端非负游戏秒数，严格递增。重载、重生或时钟重置后另开文件 |
| position、velocity | 三个有限数值，按引擎 x、y、z 顺序，保留原单位 |
| grounded、wall_running、jump_pressed | 布尔值或 null。分别表示接地、墙跑、自上一样本后是否发生跳跃按下。无法可靠取到按下事件时用 null |
| forward、right | 游戏前后、左右输入轴，有限数值或 null。未确认量程，禁止推断为原始手柄读数 |

在项目根目录执行 `python tools/check_observations.py logs/demo.jsonl`。退出码 0 表示格式、序号与时间顺序合格，1 表示数据无效，2 表示文件读取或命令参数问题。输出含样本数、端、时间跨度、疑似落地次数和缺失计数。相邻样本从明确离地变为接地才计一次候选落地。事件仍需回调或人工记录验证。采样频率未定，连续序号无法排除采样器卡顿或文件末尾截断。不同端时钟未对齐前，不按序号或游戏秒数直接合并。

## 质量摘要接口（离线）

`tools/observation_quality.py` 提供内存函数 `summarize_quality(lines)`，不读取文件、不提供 CLI。它与 `check` 的差异：

- `check` 仍要求至少两条样本；质量摘要允许单样本，单样本的间隔最小值/中位数/最大值均为 `None`。
- 两者共用逐行校验：格式、序号连续、单会话单端、时间严格递增；错误只带行号和固定说明，不回显内容。
- 相邻 `time_s` 差和总跨度必须有限且严格为正；混合整数/浮点等导致差值无法可靠表示时拒绝，不自动补值。整数与浮点混用时，若整数无法被浮点精确表示（如超过 `2^53` 且低位非零），差值按不可靠拒绝；同为整数或同为浮点时按原规则校验。
- 摘要单遍累计缺失、状态转移和计数，只为精确中位数保留间隔列表，不缓存完整轨迹。
- 输出含样本数、端、相邻时间差的最小/中位/最大值、五个可空字段各自最长连续缺失、落地和墙跑开始/结束候选、`jump_pressed=True` 样本数。
- 不输出会话名、轨迹、原始行或账号信息；不假设固定帧率，不推断漏样，不把按下当作实际起跳。

## 接口证据

2026-12-14 核对 Northstar v1.31.16 [官方脚本](https://github.com/R2Northstar/Northstar/blob/v1.31.16/mods/Northstar.Custom/mod/scripts/vscripts/rodeo/_rodeo_titan.gnut)。第 426–427 行调用 GetInputAxisRight 和 GetInputAxisForward，第 619、1414 行使用 GetOrigin 和 GetVelocity，第 2294 行在条件中使用 Time、IsOnGround 和 IsWallRunning。仅确认这些调用在该脚本中出现。普通铁驭在客户端与服务器的实际可用性、时间精度、跳跃事件和输入语义均待验证。当前工具不启动游戏，不验证连接安全，不改变游戏行为。
