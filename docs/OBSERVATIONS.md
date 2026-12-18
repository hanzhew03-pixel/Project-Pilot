# 天使城观测格式 v1（离线草案）

> 2026-12-17 补充。v1 部署版本的 `jump_pressed` 实际记录 JUMP 回调标记，无法确认实体按键边沿或二段跳。原归档和解析保持不变。新观测按 [动作观测 v2](MOTION_V2.md) 独立验证。下文验证状态为初版记录。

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

## 字段—校验项—证据—待实测总表（离线收尾）

| 字段/约定 | 现有工具校验项 | 已有证据 | 仍待实测/确认 |
|---|---|---|---|
| 顶层对象、version、map、必需字段集合 | 恰好 13 个字段、无缺失/多余；version 必须整数 1；map 固定 `mp_angel_city`；重复 JSON 键拒绝；非对象/非法 JSON 拒绝 | 离线实现与合成测试【已验证】 | 真实采样器版本/地图字段一致性与文件轮换 |
| session、source | session 为非空非纯空白字符串；source 仅 `server`/`client`；相邻样本混入其他 session/source 在行号处拒绝 | 离线实现与合成测试【已验证】 | 匿名会话标识生成与不写账号；真实文件单会话单端/单玩家约束 |
| seq | 整数、非负、从 0 开始连续每条 +1；缺失/重复/乱序拒绝 | 离线实现与合成测试【已验证】 | 真实采样卡顿/漏样与截断（连续序号不能排除） |
| time_s | 非负有限数值（布尔/字符串拒绝）；严格递增；相邻间隔与总跨度有限且 >0；混合 int/float 且整数不可精确表示时拒绝 | 离线实现与合成测试【已验证】 | `Time()` 单位（秒/毫秒）、精度、单调性、重载/重生重置、跨端时钟对齐 |
| position、velocity | 长度 3 的有限数值数组；布尔/非数值/长度不符拒绝；保留原单位 | 离线实现与合成测试【已验证】 | 普通铁驭 server/client 的 `GetOrigin`/`GetVelocity` 可用性、坐标轴/单位 |
| grounded、wall_running、jump_pressed | 布尔或 null；null 与 false/0 区分；相邻 grounded 仅 false→true 计落地候选；wall_running 仅 false→true 计开始、true→false 计结束；值不变或任一侧为 null 不计；`jump_pressed` 仅统计 true 样本数，不把按下当落地或起跳 | 离线实现与合成测试【已验证】 | 普通铁驭 API/回调可用性、`OnPlayerJump` 语义与序号对齐、跳过落地/墙跑语义 |
| forward、right | 有限数值或 null；布尔/字符串拒绝；不推断为原始手柄读数 | 离线实现与合成测试【已验证】 | 输入轴量程/死区/键鼠与手柄差异；原始手柄信号独立字段（未来版本） |
| 质量摘要接口 | 与 `check` 共用逐行校验；允许单样本；时间差 min/median/max、五个可空字段最长连续缺失、落地/墙跑开始结束候选、jump_pressed True 计数；不输出会话/轨迹/原始行 | 离线实现与合成测试【已验证】 | 真实轨迹的统计合理性与性能；真实日志适配/落盘流程 |
| CLI | 退出码 0 合法、1 数据无效、2 文件读取/参数问题；BOM/CRLF 可读；固定错误不回显原始内容/路径/会话 | 离线实现与合成测试【已验证】 | 真实日志路径/编码与权限；读取真实游戏日志需另行授权 |

**边界声明**：以上“已有证据”全部来自离线工具、合成数据与源码调用证据，不代表游戏实测；真实采集、部署、启动游戏/专服、读取真实日志、重置/时间加速与训练均未执行，且受 R-004-40 暂停与其他授权约束。

## 接口证据

2026-12-14 核对 Northstar v1.31.16 [官方脚本](https://github.com/R2Northstar/Northstar/blob/v1.31.16/mods/Northstar.Custom/mod/scripts/vscripts/rodeo/_rodeo_titan.gnut)。第 426–427 行调用 GetInputAxisRight 和 GetInputAxisForward，第 619、1414 行使用 GetOrigin 和 GetVelocity，第 2294 行在条件中使用 Time、IsOnGround 和 IsWallRunning。仅确认这些调用在该脚本中出现。普通铁驭在客户端与服务器的实际可用性、时间精度、跳跃事件和输入语义均待验证。当前工具不启动游戏，不验证连接安全，不改变游戏行为。

## 逐样本运动记录（2026-12-18）

本机只读单段 v1 或 v2，生成新的本地 JSONL，不覆盖原始文件。仅在已授权的数据范围内运行。原始坐标和增强记录均留在本机。普通 v1 示例为 `python -B -m tools.record_motion logs/run.jsonl logs/run_motion.jsonl`，v2 加 `--version 2`。第 93 条批次必须加 `--jump-batch`，只导出首样本起 19.5 秒前的数据，保护第 7、8 次。此工具不触发实机或训练。

每行 schema 为 pilot.motion.1。observed 保留原坐标、速度、轴、状态、时间和已有回调，derived 根据当前与历史样本计算。未做平滑或未来帧插值。

- dt_s、interval_ok、displacement_xyz 为实际时间差、区间可用标记和三轴位移。首帧、普通间隔超过 125 ms 或单跳批次间隔超出 12–21 ms 时，差分置空并重置计时。普通模式只能计算相邻观测平均变化，不保证逐引擎帧。
- speed_xy、speed_xyz 为水平和三维速率。acceleration_xyz 为速度向量差除以秒数，含撞墙、落地等冲量。delta_speed_xy、speed_rate_xy 为水平速率变化量和变化率，负值表示减速。along_accel、lateral_accel 为水平加速度在上次运动方向及其逆时针垂线上的投影，转弯时前者与速率变化率可能不同。速度用引擎单位/秒，加速度用引擎单位/秒²。
- heading_deg 为世界 XY 运动方向，水平速率 ≤1 时未知。heading_rate_deg_s、yaw_rate_deg_s 和 pitch_rate_deg_s 分别为运动方向、视角偏航和俯仰的角速度，单位度/秒。前两项按最短圆弧差。只有已提供标准视角的 v2 才计算视角变化。
- sampled_changes 记录相邻采样的接地、墙跑、姿态、输入变化，observed_state_s 记录连续观察到当前值的秒数。采样边沿和时长不等同精确事件。z_from_last_ground 是相对上次接地样本的高度变化，不能用于判断脚下净空。

### 额外服务端通道（仅暂存，尚未实机验证）

`python -B -m tools.stage_extra_probe` 生成独立暂存目录，不部署。第 93 条原探针保持不变，不替换当次采集。依据 [043](../reports/043_motion_v2_draft_and_extract.md) 与 [044](../reports/044_motion_v2_freshness_and_boundaries.md)，新增服务器日志前缀 PP_EXTRA_1，写 EyeAngles 原三分量 eye_raw、游戏跳跃命令保持 jump_down 和蹲姿 crouched。未经方向校准不映射为标准视角，不把蹲姿当作滑铲，不把命令当物理按键。

仅取同次启动、同段服务端日志的该前缀 JSON 内容，一条一行。以 `--extra logs/extra.jsonl` 合并进 v1 的 observed，逐行严格核对 session、seq、time_s，拒绝缺失或错位。不同启动的 session 可能重名，不能跨批次拼接。尚无可靠的墙距、滑铲冷却、剩余跳跃次数或技能状态来源。
