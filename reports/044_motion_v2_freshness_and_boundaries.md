# 044 · 动作观测 v2 批次新鲜度、回调边界与离线合成复核（R-004-70 指令 83）

- **日期**：2026-12-17
- **任务**：独立离线任务 R-004-70 指令 83（已领取，来源 `3a4197a`，回执 `2a219f4`）；沿用 82 的离线范围，仅仓库草稿文本、测试及文档；普通权限已有 Python，单进程，每条命令限 60 秒；未编译加载、未部署、未触碰游戏/现有模组/进程/安装/系统，未启动游戏/专服/采集/控制/宏/训练，未重放 A/B；保留 `holds=["R-004-40","R-004-60"]`；原始记录仅在本机。
- **上游并行更新**：任务中合并 `10727f0`（离线 `check_motion` 新增 `slide_hints` 高速按蹲线索）；草稿仍只提供 `crouched`（对应 `pose_only` 弱线索），`crouch_down` 保持 `null`，不声明滑铲事件。`tools/check_motion.py` 与 Codex 修复后的 `tools/extract_motion.py` 校验规则保持原样。

## 1. 修订实现

### 1.1 批次新鲜度与离线生成器
- 草稿 `northstar/drafts/motion_v2_0.1.0/pp_motion_v2.gnut.txt` 改用一次性 token 占位符 `__PP_MV2_BATCH_TOKEN_PLACEHOLDER__`；`PP_MV2_TokenIsValid()` 严格检查 32 位小写十六进制，占位符/其他值使启动命令直接返回。`batch = m2b_<token>`、`run_id = m2r_<token>` 绑定同一 token；`file.used` 使一份已加载副本只接受一次启动，重复启停在同一副本内被拒绝。
- 新增 `tools/build_motion_v2_draft.py`：每次生成 32 位小写十六进制随机 token（CSPRNG），校验源草稿/清单、占位符恰为 1 处，向固定已忽略暂存根 `logs/motion_v2_draft_staging/<token>/` 写临时文本副本 `pp_motion_v2.gnut.txt`（`.txt`）与独立的 `expected.json`（含 `batch`/`run_id`/`token`/`source`）；不生成 `mod.json`、`mod/scripts/vscripts` 或任何可加载安装目录。`.issued/<token>` 台账即使临时副本被删也拒绝复用；已存在输出目录/符号链接/重解析点拒绝覆盖；非法 token、占位符、路径转义在写盘前拒绝。
- 预期批次只来自本轮生成器保留的 `expected.json`/输出，不从待测原始日志反取；两份 token 的两次“冷启动”模拟中，旧批日志用新预期批次校验被拒绝。

### 1.2 回调生命周期与停止/边界语义
- 逐项跟踪 6 个回调：`callbackOwner` 实体 + `jumpHooked`/`doubleJumpHooked`/`landHooked`/`wallStartHooked`/`wallEndHooked`/`jumpPressHooked` 布尔；全部回调入口先经 `PP_MV2_EventAllowed(player)` 检查 `active && acceptingEvents && !stopRequested && !eventOverflow && player == hookPlayer`，失活后安全失效。
- `PP_MV2_AttachCallbacks` 对每个注册分别 `try/catch`，失败不声明对应通道；`PP_MV2_DetachCallbacks` 逐个调用公开接口 `RemovePlayerMovementEventCallback` / `RemoveButtonPressedPlayerInputCallback`，仅在该项移除成功后才把布尔置 false，全部成功才清 `callbackOwner`；清理失败保持注册记录并返回 false。
- 停止/重生/换人/死亡/换图/销毁：停止收事件时点明确记录（`stopRequested`、`stopTime`、`acceptingEvents=false`）。`StopCommand` 与 `timeout` 只在精确停止时刻且 `stopTime > lastSampleTime`、玩家有效且存活时，把已入队未结事件补入该时刻的唯一末帧；否则有未结事件即 `event_loss`，无未结事件不额外补帧；`respawn`、`map_changed`、`player_changed`（含失效/死亡玩家）、`event_overflow` 走 `FinalizeStopped`，不采样补帧，有未结事件记 `event_loss`；`EndRun` 若回调解绑失败且原因本来正常则降为 `event_loss`（不假定清理成功）。`Destroy` 先失活并尝试解绑，失败保持安全失效状态；重生/销毁不自动启动新线程；`StartCommand` 启动前若存在未清理 `callbackOwner` 先尝试解绑，失败则拒绝启动，不重挂同一回调。
- 正常 rollover：在共用边界时刻 `now`，旧段在该时刻采样一次并把待发事件只计入旧段；关闭旧段 `rollover`，新段在相同 `now` 写无事件首帧；仅 rollover 开启下一段，段 session 唯一，末段与批次结束原因一致。
- 视角/输入/角度：`yaw_deg`、`pitch_deg` 在方向未验证前按协议固定写 `null`；移除 `EyeAngles` 依赖与角度归一化循环，保留独立校准说明。`jump_down`/`jump_press` 明确为游戏输入命令信号，不声称等价于物理键盘/手柄边沿；`crouch_down`、`sliding` 继续 `null`，不声明滑铲通道；不按速度或状态差分生成事件。
- 队列上限 32：超限置 `eventOverflow` 并停收，结束原因为 `event_overflow`（段与批一致），不静默报零事件；长事件行由提取器严格 JSON/前缀校验拒绝截断。

## 2. 真实 Python 测试（可执行代码，非游戏运行）

| 命令 | 结果 | 测试内部耗时 / 进程耗时 |
|---|---|---|
| `python -m unittest discover -s tests -p "test_motion.py" -v` | **11/11 通过** | 0.007 s / 约 1.112 s（含冷启动） |
| `python -m unittest discover -s tests -p "test_motion_v2_extract.py" -v` | **12/12 通过** | 0.014 s / 约 0.208 s |
| `python -m unittest discover -s tests -p "test_motion_v2_draft.py" -v` | **10/10 通过** | 0.066 s / 约 1.244 s（含冷启动） |
| `python -m unittest discover -s tests -p "test_motion*.py" -v` | **33/33 通过** | 0.084 s / 约 0.285 s |

- 均为普通权限现有 Python、单进程，退出码 0，远低于 60 秒；未启动游戏/专服/采集/控制/宏/训练。
- `tests/test_motion_v2_draft.py` 新增真实 Python 测试覆盖：
  - 生成器：临时文本布局（仅 `.txt`/`.json`、无 mod 目录）、源草稿哈希不变、token 32 位小写十六进制与 `batch/run_id` 绑定、`expected.json` 独立保留、非法 token/占位符/路径转义拒绝、重复 token 及删除副本后复用拒绝、已有输出不覆盖、CLI 输出；
  - 两次模拟冷启动：第一轮 token 的旧原始日志在第二轮新预期批次下被提取器拒绝，新批通过；
  - 停止与事件同帧：末帧事件时刻等于采样/停止时刻、只计一次、首帧无事件；停止后追加“补采空帧”被提取器拒绝；
  - 跨段边界：rollover 旧段末帧与新段首帧共用时刻、同一事件只在旧段计一次；
  - 失效玩家/失败终止：`player_changed` 正常结束可通过，`event_overflow`/`event_loss` 及段/批结束原因不一致被拒绝；
  - 未验证角度与滑铲线索：`yaw_deg`/`pitch_deg`均为 `null` 时摘要缺失计数正确、候选偏航均值 `null`；`crouched` 产生 `slide_hints.pose_only` 聚类，`held` 为 `observed_samples=0, runs=null`，不生成滑铲事件；
  - 长行截断：32 事件长帧完整通过，截断末字符被固定错误拒绝且不回显批次/事件内容。
- 另运行 `python -m py_compile tools/build_motion_v2_draft.py` 成功；这是 Python 语法检查，不是草稿可运行证据。

## 3. 静态检查（仅文本/结构断言，不证明 Squirrel 可运行或已加载）

- 对草稿文本做结构断言（`test_draft_static_lifecycle_freshness_and_boundaries` 等）：占位符恰 1 处；`PP_MV2_TokenIsValid` 与 `file.used` 存在；无 `file.generation`/`startCount`；`PP_MV2_EventAllowed` 包含活动/收事件/停止/溢出/玩家匹配检查；6 个 `*Hooked` 布尔、`RemovePlayerMovementEventCallback`、`RemoveButtonPressedPlayerInputCallback` 与至少 12 处注册/解绑 `catch ( ex )`；`StopCommand` 不直接调用 `EmitFrame`；`FinalizeStopped` 不调用 `EmitFrame` 且含 `event_loss`；重生/销毁无 `thread` 启动；`Destroy` 调用解绑；行模板含 `yaw_deg`/`pitch_deg`/`crouch_down`/`sliding` 的 `null`，无 `EyeAngles`、无 `while ( yaw` 归一化循环、无滑铲通道/`IsSliding`/控制写入方法。
- 这些断言仅为静态文本检查；未运行 Squirrel 编译器或 Northstar 服务器，不能据此判定草稿语法、类型或运行时行为正确；报告不把静态检查声称为真实测试。

## 4. 未实测项与缺口

- 草稿未编译、未加载、未在游戏中执行；所有 Squirrel 语法/类型、`slice`、`format`、`printl`、数组/结构操作在目标 VM 的兼容性未实测。
- 回调注册/解绑的真实返回值与断言行为（重复注册断言、移除不存在回调、实体失效后移除）、普通铁驭同一实体在重生时是否复用、`IsAlive`/`IsValid` 在服务器 VM 的可用性均未实测；安全失效分支只经代码设计/静态检查，未触发验证。
- 停止/重生/换人/死亡/换图/销毁的精确时序、`StopCommand` 与控制台调用线程时序、停止同帧事件入队与 `Time()` 精度、超时/rollover 边界事件归属只经过合成原始日志与静态代码检查，未在引擎内运行。
- `PP_MV2_BATCH_TOKEN` 的外部生成/填入流程只验证了离线文本副本与 `expected.json`；真正如何把文本副本送入本地服务器及游戏重启后旧副本风险仍需在独立授权环境中验证；生成器目标暂存根不生成可加载安装目录，因此尚未验证实际加载路径。
- 视角 yaw/pitch、方向/符号与校准仍完全未实测；当前固定 `null` 是协议遵守，不是“视角不可用”的结论。`jump_down`/`jump_press` 仍只是游戏输入命令，物理键边沿未验证；`crouch_down`、`sliding`、滑铲起止事件仍无依据；长行在真实服务器日志中的截断上限、队列溢出与实际失败终止场景未实测；真实日志落盘/轮转尚未接入。

## 5. 下次最小验证建议

1. 另行取得授权后，在独立本地暂存副本中做最小编译/加载检查：先验证占位符副本拒绝启动、生成副本仅接受一次启动、`expected.json` 批次独立保留；确认不触碰现有部署。
2. 做一次短时真实输入序列（左右看/抬头低头、蹲下站起、单跳、二段跳、落地、墙跑、停/启尝试），核对生成副本的 `batch/run_id`、停止与事件同帧、重复启停/同实体重生拒绝重挂、失效玩家与回调解绑是否符合预期；用 `tools/extract_motion` 和独立预期批次检查真实原始行，保留原始记录在本机。
3. 单独进行视角方向校准（独立于标准字段）：用已知方向输入记录 `EyeAngles` 原始值，确认 yaw/pitch 轴与正负号/范围后再讨论是否允许有限、有界的标准字段输出；继续保持 `crouch_down`/`sliding` 未知，只有新公开依据或实测证据才增量接入滑铲或蹲键信号，不改默认物理、不进入训练或控制。
