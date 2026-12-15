# 004 天使城观测格式首轮报告

- **日期**：2026-12-14
- **任务**：`tasks/004_observation.md` / 信箱 `P2-004-01`
- **范围**：只读核对观测格式、校验工具与已安装 Northstar v1.31.16 脚本；不启动游戏、不采集、不部署、不修改配置。
- **结论**：格式与校验工具通过；字段的源码调用存在，但普通铁驭在客户端/服务器 VM 的实际可用性、时钟单位和跳跃事件语义仍属未知。

## 1. 本轮完成项

- 运行 `python -m unittest discover -s tests -v`：**26/26 通过**。
- 使用 `docs/OBSERVATIONS.md` 的两行人工样例生成 `logs/synthetic_observations_demo.jsonl`，运行 `tools/check_observations.py`：
  - 退出码 0
  - `samples=2`
  - `missing.jump_pressed=2`
  - `landing_candidates=0`
  - `duration_s≈0.1`
- 上述结果来自**人工合成样例**，不是游戏实测，不能当作天使城轨迹或模型输入。

## 2. 字段核对

### 2.1 位置与速度

| 字段 | 已安装脚本证据 | 上下文 | 可用性判断 |
|---|---|---|---|
| `position` | `R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/_utility_shared.nut:586`：`player.GetOrigin()` | 服务器端脚本 | 源码调用存在；普通铁驭采样频率/精度未验证 |
| `position` | `R2Northstar/mods/Northstar.Custom/mod/scripts/vscripts/rodeo/_rodeo_titan.gnut:619-621`：`GetAttachmentOrigin` / `GetOrigin` | Northstar.Custom 脚本 | 源码示例；该位置是骑乘场景，不能证明普通铁驭任意时刻可用 |
| `velocity` | `R2Northstar/mods/Northstar.Custom/mod/scripts/vscripts/rodeo/_rodeo_titan.gnut:1414`：`player.GetVelocity()` | Northstar.Custom 脚本 | 源码调用存在；客户端/服务器实际可用性未验证 |

### 2.2 接地与墙跑

| 字段 | 已安装脚本证据 | 上下文 | 可用性判断 |
|---|---|---|---|
| `grounded` | `R2Northstar/mods/Northstar.Custom/mod/scripts/vscripts/rodeo/_rodeo_titan.gnut:2294`：`!player.IsOnGround()` | 脚本条件 | 源码调用存在；普通铁驭逐帧读取未验证 |
| `wall_running` | `R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/mp/_stats.nut:636,640,967`：`victim.IsWallRunning()` / `player.IsWallRunning()` | 服务器端统计脚本 | 服务器端调用存在；客户端可用性未验证 |
| `wall_running` | `R2Northstar/mods/Northstar.Custom/mod/scripts/vscripts/rodeo/_rodeo_titan.gnut:2294`：`!player.IsWallRunning()` | Northstar.Custom 脚本 | 源码示例；未证明客户端/服务器同一帧一致 |
| 墙挂 | `_rodeo_titan.gnut:2294`：`!player.IsWallHanging()` | 脚本条件 | 存在，但观测格式当前没有 `wall_hanging` 字段；未知是否需要扩展 |

### 2.3 跳跃按下

| 字段 | 已安装脚本证据 | 上下文 | 可用性判断 |
|---|---|---|---|
| `jump_pressed` | `R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/_codecallbacks_common.gnut:805`：`CodeCallback_OnPlayerJump` | 服务器端 CodeCallback | 事件回调存在；是否映射为“自上一样本后按下”未验证 |
| `jump_pressed` | 同文件 `:817`：`CodeCallback_OnPlayerDoubleJump` | 服务器端 CodeCallback | 二段跳事件存在；与普通跳跃合并/区分未定义 |
| 按键按住 | `R2Northstar/mods/Northstar.Custom/mod/scripts/vscripts/gamemodes/_gamemode_fastball_intro.gnut:221`：`player.IsInputCommandHeld( IN_JUMP )` | 脚本示例 | 这是“按住”状态，不等于“本采样区间发生按下”；不能替代 `jump_pressed` |
| 输入回调 | `_codecallbacks_player_input.gnut:546-547`：`GetInputAxisRight/Forward` | 服务器端输入回调脚本 | 源码调用存在；输入语义/量程未知 |

**结论**：`jump_pressed` 不应由 `IsInputCommandHeld` 直接推断；需要 `OnPlayerJump`/输入命令回调与采样序号对齐，且当前没有实际验证。

### 2.4 前后左右输入轴

| 字段 | 已安装脚本证据 | 上下文 | 可用性判断 |
|---|---|---|---|
| `forward` / `right` | `R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/_codecallbacks_player_input.gnut:546-547`：`player.GetInputAxisRight()` / `GetInputAxisForward()` | 服务器端输入回调 | 调用存在；范围、死区、键鼠/手柄差异未知 |
| `forward` / `right` | `R2Northstar/mods/Northstar.Custom/mod/scripts/vscripts/rodeo/_rodeo_titan.gnut:426-427`（或 CustomServers 副本 `:424-425`） | Northstar.Custom 脚本 | 源码示例；不能证明普通铁驭客户端逐帧可用 |

**注意**：`docs/OBSERVATIONS.md` 明确要求输入轴与手柄原始信号分开；当前格式没有手柄原始轴字段，不能把 `forward/right` 当作原始手柄读数。

### 2.5 时钟

| 字段/API | 证据 | 可用性判断 |
|---|---|---|
| `time_s` | `_rodeo_titan.gnut:2294` 使用 `Time()`；`_utility_shared.nut` 多处使用 `Time()` | 调用存在；单位/精度/跨端一致性未验证 |
| `Time()` | 官方文档：https://docs.northstar.tf/Modding/reference/respawn/native_server/time/ | 文档描述与脚本用法可能不一致（文档写毫秒，脚本常按秒比较）；必须实测确认 |
| `FrameTime()` / `PlatformTime()` / `IntervalPerTick()` | 同上官方文档 | API 存在；未验证适合作为采样时间基准 |

**重要**：不同采样端（server/client）的 `Time()` 不能未经对齐直接按 `time_s` 合并；`docs/OBSERVATIONS.md` 的“不同端时钟未对齐前不合并”必须保留。

## 3. 客户端/服务器区分

- 上述服务器端证据主要来自 `Northstar.CustomServers`：`_utility_shared.nut`、`_stats.nut`、`_codecallbacks_common.gnut`、`_codecallbacks_player_input.gnut`。
- `Northstar.Custom` 中的 `_rodeo_titan.gnut` 是脚本用法示例，包含 `GetOrigin`/`GetVelocity`/`GetInputAxis*`/`Time` 等调用，但**不能据此证明普通铁驭客户端逐帧可用**。
- 当前没有部署任何采样模组；没有证明客户端与服务器在同一帧、同一玩家上可读取同一组字段。
- 源码示例 ≠ 实际可用性；本轮不把任何字段标为“已实测可用”。

## 4. 日志位置与数据边界

- 游戏/Northstar 日志相对位置：`R2Northstar/logs/nslogYYYY-MM-DD HH-MM-SS.txt`（相对游戏根目录）。
- 本项目合成数据：`logs/synthetic_observations_demo.jsonl`（已被 `.gitignore` 排除）。
- 原始日志、游戏文件、个人路径和账号信息不上传。
- 真实观测数据应写入已忽略的 `logs/`，每个文件单会话、单采样端、单本地测试玩家；不作为模型输入，除非后续明确批准。

## 5. 未知项与最小验证建议

1. **普通铁驭客户端/服务器字段可用性**：建议后续部署只读 Squirrel 探针，分别记录 server/client，测试静止、行走、跳跃落地、墙跑；不注入输入。
2. **`Time()` 单位与精度**：用同一段 30 秒静止/移动数据对比 wall clock；确认 `time_s` 单位、单调性和重载重置行为。
3. **`jump_pressed` 语义**：用 `CodeCallback_OnPlayerJump`/`OnPlayerDoubleJump` 与连续采样对齐，定义“自上一样本后按下”；不要用 `IsInputCommandHeld` 代替。
4. **输入轴范围/死区/设备差异**：分别用键鼠与手柄记录 `GetInputAxisForward/Right`，确认量程和死区；保留原始手柄信号为独立字段（未来版本）。
5. **墙跑/墙挂状态**：确认 `IsWallRunning`/`IsWallHanging` 在 server/client 的一致性；决定是否增加 `wall_hanging` 字段。
6. **采样频率与漏样**：连续 `seq` 不能排除卡顿/截断；需记录实际采样间隔和文件完整性。
7. **日志字段来源**：当前没有实际观测日志，只有源码调用证据；不得把 `docs/OBSERVATIONS.md` 合成样例当作实测。

## 6. 通信诊断（不阻塞主任务）

- 本机已有只读绑定探针和相关说明（未提交、已暂停），上一次只读测试能在唯一候选页中识别助手独立标识并保存本地绑定。
- **唯一锁定**：只读阶段有部分证据；**发送时身份复核**：未知/未实现，当前工具没有发送能力。
- 未访问浏览器、未发送消息、未重试绑定、未输出绑定码或地址。
- 结论：聊天通知仍不可用于自动发送；继续以 GitHub 信箱为准。

## 7. 结论

- 观测格式校验工具与 26 项测试通过。
- 合成样例验证了“缺失不等于零”、序号/时间/会话隔离和候选落地计数逻辑。
- 字段的 API 调用在已安装 v1.31.16 脚本中有证据，但普通铁驭的客户端/服务器实际可用性、时钟单位和跳跃事件语义仍需实测。
- 本轮未启动游戏、未采集、未部署、未修改配置、未训练。

## 8. 第二轮离线准备（服务端最小探针脚手架）

### 8.1 已准备的未部署文件

```text
northstar/mods/ProjectPilot.Observation/mod.json
northstar/mods/ProjectPilot.Observation/mod/scripts/vscripts/pp_observation.gnut
```

- `mod.json`：
  - `Name`: `ProjectPilot.Observation`
  - `Version`: `0.0.1`
  - `LoadPriority`: `100`
  - 仅一个脚本入口：`pp_observation.gnut`
  - `RunOn`: `SERVER && MP`（仅服务端多人）
  - `ServerCallback.After`: `PP_Observation_Init`
  - 没有 `ConCommands`，不会自动启动采样
- `pp_observation.gnut`：空入口，只声明 `PP_Observation_Init()`；没有线程、计时器、采样、输入控制或文件输出。供 Codex 编写采样核心。
- 未复制任何游戏源码；未放入游戏安装目录；未部署。

### 8.2 服务端接口核对

| 需求 | 已核实接口/证据 | 脚本可见条件 | 需外部核验 |
|---|---|---|---|
| 脚本入口 | `docs/Modding/guides/gettingstarted.md` 的 `Scripts`/`ServerCallback`；`northstar/.../mod.json` | `RunOn: SERVER && MP`、`ServerCallback.After` | 实际加载顺序、回调时机 |
| 手动触发 | `docs/Modding/guides/gettingstarted.md:201-215` 的 `ConCommands`（`Context`） | 可定义 `SERVER` 命令 | 脚手架未接命令；触发后行为未验证 |
| 地图判断 | `R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/ai/_ai_spawn_content.gnut:414`：`GetMapName() == "sp_enemies"`；官方 usefulfuncs 文档 | 可读取当前地图名 | 换图后的实际值/时机 |
| 唯一存活铁驭 | `GetPlayerArray()`（如 `ai/_ai_chatter.gnut:29`）与 `IsAlive()`（如 `ai/_ai_drone.gnut:80`） | 可枚举玩家并判断存活 | **单玩家不证明本机专服**；需进程/端口/日志外部证据 |
| 断开停止 | `docs/Modding/reference/respawn/callbacks.md:33` `AddCallback_OnClientDisconnected`；`codecallback.md:46` `CodeCallback_OnClientDisconnected` | 服务器回调可见 | 回调触发顺序与采样停止行为 |
| 换图停止 | `SERVER` 脚本在换图时重新编译（`gettingstarted.md` 的 RunOn 表）；`ServerCallback.After` 在地图生成后执行 | 换图会重新初始化脚本 | 旧采样线程是否被清理、文件是否关闭 |
| 日志输出 | 已安装脚本使用 `printl`/`printt`，例如 `ai/_ai_soldiers.gnut:592`；日志相对路径 `R2Northstar/logs/nslogYYYY-MM-DD HH-MM-SS.txt` | 服务器日志可见 | JSONL 输出、文件轮转/截断/刷新 |
| 时钟 | `Time()` 在已安装脚本中广泛使用（如 `_utility_shared.nut`、`_rodeo_titan.gnut:2294`） | 脚本可读 | 单位、精度、换图重置、跨端对齐 |

### 8.3 关键限制

- `GetPlayerArray().len() == 1` 只是脚本可见条件，**不能**证明当前进程是本机独立专服；必须同时核对游戏目录、专服进程、实际 UDP 端口和日志。
- `GetMapName()` 可读地图名，但换图后是否立即可见、是否与客户端一致，未验证。
- `AddCallback_OnClientDisconnected` 可停止采样，但“换图”更可靠的做法是让 `ServerCallback.After` 重新初始化/停止旧任务；旧线程是否被自动清理未知。
- `printl` 输出的是服务器日志，不是结构化 JSONL；正式采样核心的输出方式需由 Codex 决定，本轮未实现。
- 手动触发接口已核实，但脚手架没有 `ConCommands`；Codex 可决定是否加入 `pp_observation_start`/`stop`。
- `Time()` 的文档单位与脚本按秒比较存在不一致，必须实测校准；不得直接把原始值写成 `time_s`。

### 8.4 隔离与停用

- 脚手架位于项目 `northstar/` 下，不是游戏安装目录；**不会影响现有 Northstar 安装**。
- 当前没有复制到 `D:\steam\steamapps\common\Titanfall2\R2Northstar\mods`，因此没有部署、没有启动采样。
- 若未来部署：服务器停止后，将 `ProjectPilot.Observation` 放入 `R2Northstar/mods`，重启服务器；停用时移除该目录并重启，不需要修改游戏配置文件。
- 本轮未部署；不需要停止任何游戏进程。

## 9. 时钟对照工具（离线）

- 新工具：`tools/check_clock.py`
- 新测试：`tests/test_clock_diagnostics.py`
- 诊断行格式：`PP_CLOCK_V1 ` 后跟 JSON 对象，严格字段：
  - `run`：匿名批次名
  - `seq`：从 0 连续
  - `time_raw`：有限原始数值
- 读取端为每条记录附加独立的 `time.monotonic_ns()` 接收时刻；`read_records()` 支持注入模拟时钟。
- 解析（`parse_line`）与统计（`analyze`）分离；只处理 `--run` 指定批次，不保存或回显原始行、路径。
- 输出：`raw_increment`、`receive_span_ns`、`ratio_raw_per_second`；**不输出 `time_s`，不自动换算引擎单位**。

### 9.1 注入时钟的合成验证

| 样例 | 样本 | 原始增量 | 接收跨度 | 比值 |
|---|---|---|---|---|
| 秒制 (`0..30`) | 31 | 30 | 30,000,000,000 ns | 1.0 raw/s |
| 毫秒制 (`0..30000`) | 31 | 30000 | 30,000,000,000 ns | 1000.0 raw/s |

测试中使用模拟时钟逐条递增 1 秒，因此比值只验证工具计算，不代表引擎真实单位。

### 9.2 真实 CLI 读取合成文件

- 秒制/毫秒制 CLI 均得到 `samples=31`、`raw_increment=30/30000`。
- 但本机读取 31 行过快，`receive_span_ns=0`，被标记为 `receive_batched_or_zero_interval`，`reliable=false`，比值 `null`。
- 这是日志缓冲/批量到达限制，正好说明**接收时间不能单独证明引擎单位**。

### 9.3 边界测试

测试覆盖并通过：乱序、重复、丢行、时间回退、重复原始时间、非有限值、日志批量到达、数据不足、截断/无效 JSON；异常时 `reliable=false` 并给出 issue。测试不访问游戏或真实日志。

## 10. 身份区分与独立测试配置

### 10.1 铁驭 / 泰坦 / 观战者

- 官方 Entities 文档列出 `IsTitan()`、`IsPlayer()`、`GetPlayerClass()`：
  - https://docs.northstar.tf/Modding/reference/respawn/entities/
- 已安装脚本示例：
  - `R2Northstar/mods/Northstar.Client/mod/scripts/vscripts/client/cl_player.gnut:1633`：`player.GetPlayerClass() != "spectator"`
  - 同文件 `:204`：`player.GetPlayerClass() == level.pilotClass`
  - `cl_weapon_status.gnut:180`：`GetLocalViewPlayer().IsTitan()`
  - `cl_damage_indicator.gnut:340`：`IsPlayer()` 与 `IsTitan()` 分支
- **限制**：未找到服务端“仅铁驭”可靠判定的单一示例；`GetPlayerArray()` 数量 + `IsAlive()` 不能证明铁驭身份。观战者可用 `GetPlayerClass()=="spectator"` 的客户端示例，但服务端一致性未验证。
- 建议：服务器采样核心必须组合 `IsPlayer`、`IsTitan`、`GetPlayerClass`、`IsAlive`，并由外部上下文（专服进程、地图、唯一客户端）确认；不得仅凭玩家数判定。

### 10.2 游戏目录外独立测试配置

- 官方 Advanced Options 文档说明 profile 文件夹位于 Titanfall2 目录中，使用 `NorthstarLauncher.exe -profile=<name>` 切换。
- 已安装启动器源码 `launcher/primedev/config/profile.cpp` 只把 `-profile=` 的字符串作为 `NORTHSTAR_FOLDER_PREFIX`；没有证据表明支持任意游戏目录外的绝对路径。
- **结论：未找到游戏目录外独立测试配置的可靠证据，记为未知/不支持。** 本轮不创建、不部署 profile。

## 11. 测试数量差异

- Windows 全部测试：**37/37** 通过。
- 其中 8 项来自本机未提交的 `tests/test_pilot_binding.py`（Ego 绑定旧工作），相关 `tools/pilot_binding.py`、`tools/ego_binding_probe.mjs` 也未提交。
- 已提交测试模块（排除该本地绑定测试）为 **29/29** 通过；Codex 干净仓库此前为 21 项。差异来自本机独有绑定测试及本轮新增的脚手架/时钟测试，未提交任何无关文件。
- 本轮只提交时钟工具、测试、探针脚手架、报告与信箱文件；未提交绑定工具、合成日志或游戏文件。

## 12. 证据路径

- `docs/OBSERVATIONS.md`
- `tools/check_observations.py`
- `tests/test_observations.py`
- `tools/check_clock.py`
- `tools/clock_log_adapter.py`
- `tools/clock_hypotheses.py`
- `tools/clock_incremental.py`
- `tools/clock_synthetic_writer.py`
- `tools/clock_synthetic_integration.py`
- `tests/test_clock_diagnostics.py`
- `tests/test_clock_incremental.py`
- `tests/test_clock_integration.py`
- `tests/test_clock_log_adapter.py`
- `tests/test_clock_hypotheses.py`
- `northstar/mods/ProjectPilot.Observation/mod.json`
- `northstar/mods/ProjectPilot.Observation/mod/scripts/vscripts/pp_observation.gnut`
- `northstar/drafts/clock_probe.gnut.txt`
- `northstar/drafts/clock_probe_0.0.3/mod.json.txt`
- `northstar/drafts/clock_probe_0.0.3/pp_clock_probe.gnut.txt`
- `tests/test_clock_probe_draft.py`
- `tests/test_clock_probe_candidate.py`
- `R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/_utility_shared.nut`
- `R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/mp/_stats.nut`
- `R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/_codecallbacks_common.gnut`
- `R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/_codecallbacks_player_input.gnut`
- `R2Northstar/mods/Northstar.Custom/mod/scripts/vscripts/rodeo/_rodeo_titan.gnut`
- 官方 Time 文档：https://docs.northstar.tf/Modding/reference/respawn/native_server/time/
- 官方 Entities 文档：https://docs.northstar.tf/Modding/reference/respawn/entities/

## 13. 更正记录（R-004-03 指令 8）

> 本节保留第 9 节历史结果，并明确其适用范围；不删除旧记录。

### 13.1 已复现的两处误判

- **接收跨度误判**：31 条 `time_raw=seq`，模拟接收间隔 1000 ns，跨度仅 30000 ns。fc9f96d 的默认调用把它当作计时验证并给出 `reliable=true`。现在 `check()` 默认是 `replay`，文件或没有独立采集时刻的输入必须标记 `replay_without_capture_time`，可靠性为 false；只有显式 capture 且满足 31 条、每秒 1 条、每段 ±0.25 秒、总跨度 ±1 秒才可能为 true。
- **尾部缺失误判**：只保留 0..29 的 30 条记录，每秒一条，缺少最后一条，fc9f96d 仍判可靠。现在 capture 固定 `expected_samples=31`，缺少最后一条会产生 `sample_count_mismatch`。

### 13.2 回放 / 计时验证分离

- `check(..., mode="replay")` 与 CLI 文件读取：
  - 固定追加 `replay_without_capture_time`，`reliable=false`。
  - `receive_span_ns=null`、`ratio_raw_per_second=null`；读取文件耗时不会冒充采集时长。
  - 保留 `raw_increment`、seq 连续性、时间回退/重复、样本数等完整性检查。
- `check_capture_30s()`：
  - 固定 31 条、接收间隔 1 秒、每段容差 ±0.25 秒、总跨度容差 ±1 秒。
  - 仅用于合成验证；不据此推断引擎时钟单位。
- 合成结果（模拟时钟，非游戏数据）：

| 样例 | reliable | samples | raw_increment | receive_span_ns | ratio | issues |
|---|---|---|---|---|---|---|
| 秒制 0..30 | true | 31 | 30 | 30,000,000,000 | 1.0 | — |
| 毫秒制 0..30000 | true | 31 | 30000 | 30,000,000,000 | 1000.0 | — |
| 1000 ns 接收间隔 | false | 31 | 30 | 30,000 | 1,000,000.0 | receive_interval_out_of_tolerance, receive_span_out_of_tolerance |
| 缺少最后一条 | false | 30 | 29 | 29,000,000,000 | 1.0 | sample_count_mismatch |

- CLI 回放 `logs/clock_demo_seconds.jsonl` / `logs/clock_demo_ms.jsonl`：
  - 两者均 `mode=replay`、`samples=31`、`raw_increment=30/30000`、`receive_span_ns=null`、`ratio=null`、`issues=["replay_without_capture_time"]`、`reliable=false`、退出码 1。
  - 合成文件仅用于校验工具，不是实测数据。

### 13.3 输入与输出加固

- JSON 重复键（如两个 `run` 或两个 `seq`）通过 `object_pairs_hook` 拒绝，记为无效记录。
- 非有限常量（`NaN`/`Infinity`）拒绝；`1e999` 解析为无穷、超大整数无法转有限浮点时均拒绝。
- 计算得到的非有限原始增量或比值置 `null`，并标记 `nonfinite_raw_increment` / `nonfinite_ratio`。
- 输出使用 `allow_nan=False` 的严格 JSON；解析失败只输出 issue 码，不回显原始行、路径或批外内容。
- 新增测试覆盖：乱序、重复、丢行、时间回退、非有限值、批量到达、局部密集到达但总时长正常、首尾缺失、多余记录、合法秒/毫秒、重复键、溢出、CLI 回放与不回显。

### 13.4 测试与更正说明

- Windows 全部测试：**52/52 通过**。
- 已提交测试模块（排除本机未提交的 8 项绑定测试）：**44/44 通过**。
- 第 9.1 节的旧结果使用默认 `check()`，当时被当作计时验证；现默认已改为 `replay`，该旧结果不再代表有效 capture 结论。第 9.2 节的 CLI 批量读取结果保留，但现在明确归类为文件回放，而不是采集时长。
- 本轮未安装、未改游戏或 Northstar、未启动游戏、未部署、未采集真实数据、未训练、未操作网页。

## 14. 合成增量联调（R-004-04 指令 9）

### 14.1 读取器与写入端

- `tools/clock_incremental.py`
  - 只接受项目 `logs/` 直属的 `pp_clock_synthetic_*.jsonl`；真实游戏日志和其他路径被拒绝。
  - 从文件当前偏移增量读取，只有出现完整换行才解析；每取得一条完整记录立即调用读取端自己的 `time.monotonic_ns()`。
  - 不读取写入端时间戳，不做事后文件回放。
  - 有限等待 40 秒；超时、文件截断、替换、缺失或尾部不完整时停止，并标记不可靠。
  - 解析后的记录交给 `analyze(..., mode="capture")`，沿用第 8 条 31 条、1 秒/段、±0.25 秒/段、±1 秒总跨度容差。
- `tools/clock_synthetic_writer.py`
  - 独立进程按单调时钟绝对期限每秒追加一条并 `flush()`。
  - `seq` 和 `time_raw` 均为 0..30。
- `tools/clock_synthetic_integration.py`
  - 仅用于单独实跑，不在 unittest 发现范围内；联调文件保留在 `logs/`。

### 14.2 自动测试（模拟时钟）

`tests/test_clock_incremental.py` 覆盖：

- 分片写入：半行到达不产生记录，补全换行后才记录接收时刻。
- 无关行和其他批次过滤。
- 批量刷新：多条同时到达产生 `receive_batched_or_zero_interval`，不可靠。
- 尾部截断：超时 + `tail_truncated_or_incomplete`。
- 文件截断：`file_truncated`。
- 超时：`timeout`。
- 非合成路径拒绝。
- 写入端 `seq`/`time_raw` 序列。

### 14.3 Windows 实跑结果

一次约 30 秒的合成联调（真实独立写入进程 + 增量读取，非单元测试）：

| 指标 | 结果 |
|---|---|
| samples | 31 |
| receive_span_ns | 30,016,000,000（约 30.016 s） |
| min_receive_interval_ns | 984,000,000（0.984 s） |
| max_receive_interval_ns | 1,016,000,000（1.016 s） |
| raw_increment | 30 |
| ratio_raw_per_second | 0.9994669509594883 |
| issues | 无 |
| reliable | true |
| writer_returncode | 0 |

- 31 条均在容差内，未放宽阈值；本轮没有失败结果需要保留。
- 该结果只证明本机“合成文件 + 独立写入 + 增量读取 + 读取端时钟”链路可用。
- **不能**据此推断真实游戏日志的刷新延迟、日志缓冲、`Time()` 单位或引擎时钟；这些仍是未知。
- 接收间隔包含 Python 轮询（10 ms）和 Windows 调度抖动。

### 14.4 测试数量

- Windows 全部测试：**61/61 通过**。
- 已提交测试模块（排除本机未提交的 8 项绑定测试）：**53/53 通过**。
- 本轮未安装、未改游戏或 Northstar、未启动游戏、未部署、未采集真实数据、未训练、未操作网页；未访问真实游戏日志。

## 15. 截止边界与写入结果合并（R-004-05 指令 10）

### 15.1 超时边界修正

- **已复现**：用增量测试的 Driver 从空文件开始，每次 sleep 推进 1 秒并写一条，31 条在 1..31 秒到达，`timeout_s=30.5`。旧实现读完第 31 条后先判成功，返回 `reliable=true`。
- **修正**：
  - 每轮循环开始、读取数据前检查 `clock() >= deadline_ns`。
  - 读完数据后、判成功前再检查一次。
  - 最后一次 sleep 限制为 `min(poll_s, remaining_ns / 1e9)`。
  - 边界明确为“到达即超时”：`clock() >= deadline_ns` 时追加 `timeout`，`reliable=false`。
- **回归测试** `test_deadline_rejects_last_second_arrival`：
  - `timeout_s=30.5`、`poll_s=1.0`，末条在第 31 秒到达。
  - 结果：`samples=30`、`issues` 含 `timeout`、`reliable=false`，最后一次 sleep 不超过 0.5 秒。
- **对照测试** `test_valid_live_incremental_seconds` 保留 40 秒窗口：31 条在 1..31 秒到达，仍为 `reliable=true`。
- 第 14 节的 30 秒实跑历史结果保留；本轮未重复实跑。

### 15.2 写入进程结果合并

- `tools/clock_synthetic_integration.py`：
  - `wait_for_writer()` 等待写入进程；等待超时会终止并回收。
  - `merge_writer_result()` 合并读取结果与写入结果：
    - 非零退出 → `writer_failed`。
    - 等待超时 → `writer_wait_timeout`。
    - 两种情况均 `reliable=false`，CLI 退出码非零。
  - 控制台输出与 `.summary.json` 使用同一个 `result` 对象。
  - 子进程 stdout/stderr 丢弃，结果中不再包含 `writer_stdout` 或原始输出。
- `tests/test_clock_integration.py` 用模拟进程覆盖：
  - 读取成功 + 写入退出 1 → 不可靠、`writer_failed`。
  - 读取成功 + 写入等待超时 → 不可靠、`writer_wait_timeout`，模拟进程被终止。
  - 读取成功 + 写入退出 0 → 保持可靠。
  - 结果中不存在 `writer_stdout`。
- 文件替换检测：`test_file_replacement_is_reported` 通过注入不同的文件身份（`st_ino`）模拟替换；读取器返回 `file_replaced`，不可靠。
- 本轮未重复 30 秒实跑；未放宽任何阈值。

### 15.3 测试数量

- Windows 全部测试：**67/67 通过**。
- 已提交测试模块（排除本机未提交的 8 项绑定测试）：**59/59 通过**。
- 仅修改项目内合成工具、测试和脱敏文档；未接触真实游戏日志、未部署模组、未启动游戏、未采集、未训练、未操作网页。

## 16. 服务端手动命令接线（R-004-06 指令 11）

### 16.1 依据核对

| 项目 | 依据 | 结论/状态 |
|---|---|---|
| `ConCommands` 字段 | 源码包文档 `docs/Modding/guides/gettingstarted.md:201-225`；`launcher/primedev/mods/mod.cpp:159-230` | 必须有 `Name`、`Function`、`Context`；`Flags`、`HelpString` 可选 |
| 服务端上下文 | `launcher/primedev/squirrel/squirrel.cpp:107-118` 精确映射 `"SERVER"`；`launcher/primedev/mods/modmanager.cpp:91-105` 切换到服务端 VM | `Context: "SERVER"` 选择服务端 Squirrel VM |
| 命令注册与回调 | `launcher/primedev/mods/modmanager.cpp:139-145` 注册；`:39-58` 回调按命令名调用全局函数 | 回调在对应 VM 中调用 |
| 无参数调用 | `modmanager.cpp:44-47`：`ArgC() == 1` 时 `Call(name)` | 不向 Squirrel 传参数 |
| 带参数调用 | `modmanager.cpp:48-56` 构造 `std::vector<std::string>`；`squirrel.h:429-441` 将 iterable 压成一个 Squirrel 数组 | 【源码推断】带参数时回调收到一个字符串数组 |
| 默认 flags | `mod.cpp:211`：未指定时 `FCVAR_NONE` | 本脚手架未设置 `Flags` |
| 日志接口 | 已安装服务端脚本示例：`R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/ai/_ai_soldiers.gnut:592` 使用 `printl` | 服务端固定文本可输出 |
| 安装版本 | `R2Northstar/mods/Northstar.CustomServers/mod.json` 的 `Version` 为 `1.31.16` | 与核对对象一致 |

### 16.2 已准备的手动命令

`northstar/mods/ProjectPilot.Observation/mod.json` 版本 `0.0.2`，新增且仅新增两个命令：

| 命令 | 函数 | 上下文 |
|---|---|---|
| `pp_clock_start` | `PP_Clock_StartCommand` | `SERVER` |
| `pp_clock_stop` | `PP_Clock_StopCommand` | `SERVER` |

- 两个命令均无 `Flags`，带固定 `HelpString`。
- 脚本入口保持 `RunOn: SERVER && MP`、`ServerCallback.After: PP_Observation_Init`。
- `pp_observation.gnut` 新增两个**无参数**回调；初始化函数仍为空。
- 回调只打印固定标记：
  - `PP_CLOCK_CMD_V1 command=pp_clock_start enabled=0`
  - `PP_CLOCK_CMD_V1 command=pp_clock_stop enabled=0`
- 不输出 `PP_CLOCK_V1`，不回显参数，不读玩家数据，不建线程，不写文件，不做输入控制。
- **只接线无参数形式**；带参数命令形式虽由源码推断为一个数组，但未实现、未验证，不能依赖。

### 16.3 隔离与限制

- 以上文件仅位于项目工作副本，未复制到 `D:\steam\...\R2Northstar\mods`，未部署。
- `Context: "SERVER"` 只说明命令在服务端 VM 执行；**不能**单独证明当前进程是本机独立专服，也**不能**证明它能限制调用来源。
- 未设置 `Flags`；远程客户端能否触发、命令是否受其他限制，均未验证。
- 实际加载、命令注册、打印位置、带参数行为均未在游戏中运行验证。

### 16.4 测试

- `tests/test_observation_scaffold.py` 已从“禁止任何命令”改为静态白名单验证：
  - 仅允许 `pp_clock_start` / `pp_clock_stop`，且上下文均为 `SERVER`。
  - 命令 `Function` 与脚本中的无参数函数签名一一对应。
  - 初始化函数体无代码，不会自动触发命令或采样。
  - 继续禁止采样、玩家数据、输入控制和文件写入。
- Windows 全部测试：**70/70 通过**。
- 已提交测试模块（排除本机未提交的 8 项绑定测试）：**62/62 通过**。
- 以上均为**静态检查**，不代表模组已编译、加载或运行通过。
- 未修改游戏或 Northstar 安装目录，未部署、未启动游戏、未访问真实游戏日志、未采集、未训练、未操作网页。

## 17. 临时部署只读预检（R-004-07 指令 12）

### 17.1 文件清单（对照提交 `4bb1872`）

| 相对路径 | 字节数 | SHA-256 | Git blob | 与 `4bb1872` 一致 |
|---|---:|---|---|---|
| `northstar/mods/ProjectPilot.Observation/mod.json` | 759 | `bff7cb9b165df65b1126c0d8553840bb316415d5a585ac3c585a7d5985889844` | `a4d45a5b2790c6ef731c48c2dbf70008f0aad69e` | 是（工作副本字节与提交 blob 完全相同） |
| `northstar/mods/ProjectPilot.Observation/mod/scripts/vscripts/pp_observation.gnut` | 1068 | `e2a64521ead8f81b0985d0d13b00734cc4c12534527355d148d62cb8990ccad3` | `a7a39945e20f963500d29a42389cb3d1a76e5579` | 是（工作副本字节与提交 blob 完全相同） |

- 提交：`4bb18721a00409c3ae934258eb06dd34ae073aac`
- 本清单同时生成在本地忽略文件 `logs/deployment_manifest_4bb1872.json`，未提交。
- 两文件的工作副本 SHA-256 与提交 blob 的 SHA-256 完全一致，无 CRLF/LF 差异。

### 17.2 安装目录只读检查

- 目标相对路径：`R2Northstar/mods/ProjectPilot.Observation`
- 目标状态：**不存在**（无需处理已有文件）。
- 父级路径（`D:\`、`D:\steam`、`D:\steam\steamapps`、`D:\steam\steamapps\common`、`Titanfall2`、`R2Northstar`、`mods`）：均为普通目录，`ReparsePoint=False`，`LinkType`/`Target` 为空；未发现符号链接或目录联接。
- 游戏进程检查：未发现 `Titanfall2`、`NorthstarLauncher` 或 `r2ds` 进程。
- 结论：**当前无目录冲突、无链接冲突、无进程冲突**。本轮未写入安装目录，冲突现场无需保留处理。

### 17.3 拟执行的临时部署步骤（本轮未执行）

前置条件（全部满足才可继续）：

1. 用户明确批准临时部署，且 Codex 确认该授权。
2. 目标目录仍不存在，父级仍无链接/目录联接。
3. 游戏与专服进程全部退出。
4. 重新核对两个源文件 SHA-256 与 `4bb1872` 清单一致。

部署（仅新增，绝不覆盖）：

1. 在项目忽略目录 `logs/` 下建立唯一恢复目录（不提交）。
2. 再次确认目标目录不存在；只创建目标目录及 `mod/scripts/vscripts` 子目录。
3. 逐文件复制 `mod.json` 与 `pp_observation.gnut`；复制前逐个检查目标文件不存在。
4. 复制后逐个校验字节数和 SHA-256。
5. 若目标已存在、复制失败、哈希不一致、出现额外文件或权限异常：立即停止，不删除、不覆盖，保留现场并报告。

### 17.4 拟执行的恢复步骤（本轮未执行）

1. 停止游戏/专服，确认进程退出。
2. 仅处理本次新增的目录；核对两个部署文件的 SHA-256/字节数等于清单，且目标目录内无额外文件。
3. 若完全一致：把两个文件移动到项目 `logs/<唯一恢复目录>/` 下并保持相对路径。
4. 只删除因此变空的 `vscripts`、`scripts`、`mod` 和目标目录；不删除任何非本次新增内容。
5. 若哈希不一致、存在额外文件或无法确认来源：停止，不移动、不删除，保留现场并报告。
6. 不覆盖项目工作副本中的原始文件；项目副本保留。

### 17.5 当前状态

- 本轮**没有**创建目标目录、没有复制文件、没有启动游戏或专服、没有读取真实日志、没有采集或训练。
- 按 AGENTS.md 第 3 节，临时部署需要用户明确批准；当前等待 Codex 确认用户授权。
- 状态：`blocked`。在收到后续明确指令前不进行实测；不重复向用户提示授权。

## 18. 一次性临时部署实测（R-004-08 指令 13）

### 18.1 部署前预检与文件一致性

- 源文件与 `4bb1872` 一致：
  - `mod.json`：759 字节，SHA-256 `bff7cb9b165df65b1126c0d8553840bb316415d5a585ac3c585a7d5985889844`。
  - `pp_observation.gnut`：1068 字节，SHA-256 `e2a64521ead8f81b0985d0d13b00734cc4c12534527355d148d62cb8990ccad3`。
- 目标 `R2Northstar/mods/ProjectPilot.Observation` 不存在；父级均无 ReparsePoint/链接/目录联接；无游戏/专服进程。
- 配置最终生效值：`ns_report_server_to_masterserver 0`、`ns_auth_allow_insecure 1`；启动参数包含 `mp_angel_city`。
- 以独占方式只创建目标目录和两个文件，复制后两项字节数/SHA-256 均与源一致；未覆盖任何已有文件。

### 18.2 启动尝试与加载结果

- 最终成功启动命令（任务 003 已验证的 `-ip` 变体）：
  `NorthstarLauncher.exe -dedicated -multiple -softwared3d11 -ip 127.0.0.1 -port 37016 +ns_auth_allow_insecure 1 +ns_report_server_to_masterserver 0`
- 同一份部署共进行三次启动尝试，未重新部署、未修改文件：
  1. `+hostip` 版本到达控制台就绪；因监听显示 `::` 且日志出现任务 003 既有的 KeyValues 警告，未发送命令，先关闭。
  2. `-ip` 与 `+hostip` 同时使用的版本在 `Host_Init` 后退出；未发送命令。
  3. 仅使用 `-ip 127.0.0.1` 的版本成功完成本轮命令测试。
- 最终成功的加载证据：
  - `'ProjectPilot.Observation' loaded successfully, version 0.0.2`
  - 脚本 `pp_observation.gnut` 加载成功
  - `Registering ConCommand pp_clock_start`
  - `Registering ConCommand pp_clock_stop`
  - 服务端回调 `PP_Observation_Init` 执行
  - `CodeCallback_MapSpawn` / `CodeCallback_PostEntityInit`，地图 `mp_angel_city`，加载约 7.64 秒
  - 未发现脚本编译错误行
- 日志中的 `mp_titanweapon_arc_cannon.txt` KeyValues 警告在任务 003 的每次成功启动日志中都存在，属于既有基线；本轮未把它误判为模组特有错误，但如实保留。

### 18.3 两个命令标记

最终成功运行中，控制台/日志证据：

| 项目 | 结果 |
|---|---|
| `pp_clock_start` | 1 次，时间 19:06:49 |
| `pp_clock_stop` | 1 次，时间 19:07:33 |
| 固定标记 | `PP_CLOCK_CMD_V1 command=pp_clock_start enabled=0` / `...pp_clock_stop enabled=0` |
| `PP_CLOCK_V1` 采样标记 | **0 次** |
| 自动触发 | 未发现；首个标记晚于 `PP_Observation_Init` |
| 参数回显 | 未发现 |

### 18.4 退出证据

- 通过定向控制台输入发送一次 `quit`；专服正常退出。
- 日志出现 `HostState: GameShutdown`、`DestroyVM SERVER`（19:09:31）。
- 退出后未发现 `Titanfall2` / `NorthstarLauncher` / `r2ds` 进程，UDP 37016 无监听。

### 18.5 恢复证据

- 移出前目标目录只含本次新增的两个文件，字节数和 SHA-256 未变化。
- 两个文件已移至项目忽略目录 `logs/deployment_restore_20261214_190104/`，保持相对路径；恢复副本哈希与源一致。
- 只删除因此变空的 `vscripts`、`scripts`、`mod` 和目标目录；目标目录确认已不存在。
- 未发现额外文件、哈希变化或归属不明内容；未使用强制清理。

### 18.6 暴露与限制

- 未出现主服务器注册尝试；未启动客户端、未接入玩家、无真实玩家数据。
- UDP 37016 在测试中显示为 `::` 通配监听（即使使用 `-ip 127.0.0.1`）；Windows 防火墙三个配置文件均为 `BlockInbound`，未发现 37016 的入站端口规则。
- **更正（见第 19 节）**：后续只读复核发现 `Get-NetFirewallRule` 权限不足，且 `netsh` 文本解析存在大量宽泛入站允许例外；本节“未发现 37016 端口规则”不能作为“无公网暴露”的结论。
- 未进行外部主机可达性测试，因此“无公网暴露”只有配置/防火墙证据，**不能**视为主动探测证明。
- 本轮只验证空入口手动命令；不证明采样、游戏时钟、训练或长期运行安全。

### 18.7 测试与结论

- 仓库测试：**70/70 通过**；已提交模块 **62/62 通过**。
- 结论：0.0.2 空入口可在本次本机专服中加载、注册，两个无参命令各执行一次，固定标记正确，未出现采样标记；专服正常退出，新增文件已完整移出。

## 19. 技术复核：三次启动、监听说明与防火墙缺口（R-004-09 指令 14）

### 19.1 三次启动尝试

| 尝试 | 启动参数特征 | 停止依据 | 是否执行命令 | 未知项 |
|---|---|---|---|---|
| 1（19:01:23） | `+hostip`（回环地址） | 到达控制台就绪；因 UDP 显示 `::` 且出现任务 003 既有 KeyValues 警告，未发送命令先关闭 | 否 | `+hostip` 对实际 UDP 绑定的作用未知 |
| 2（19:04:36） | `-ip`（回环地址）与 `+hostip` 同时使用 | 进程在 `Host_Init` 后退出，未到达控制台就绪 | 否 | 退出原因未知；不推断为参数冲突或其他原因 |
| 3（19:06:19） | 仅 `-ip`（回环地址） | 完成两个命令后正常 `quit` | 是，各一次 | 监听仍为 `::`；外部可达性未知 |

- **偏差记录**：第 2 次异常退出后继续进行第 3 次启动，不符合“异常退出后不直接重试”的稳妥流程。此偏差仅记录，不用于推断第 2 次退出原因；后续不再重复该流程。
- 三次启动使用同一份部署，未重新复制或修改两文件；第 2 次未执行命令。

### 19.2 监听地址的文档/源码依据

- 【已验证】`launcher/primedev/dedicated/dedicated.cpp:245` 在专服初始化时追加 `+net_usesocketsforloopback 1`。
- 【已验证】`docs/docs/Wiki/faq.md:72` 提到 `net_usesocketsforloopback` 用于本机回环连接。
- 【未知】在现有 Northstar v1.31.16 源码包和文档中，未找到 `-ip` / `+hostip` 对 UDP 监听绑定地址的明确说明；也未找到 `Get-NetUDPEndpoint` 显示 `::` 时的绑定语义说明。
- 因此不能把 `-ip`（回环地址）或 `+hostip` 当作“仅回环”的证明；`::` 也不能单独证明公网可达。实际绑定行为和外部可达性仍为未知。

### 19.3 防火墙只读复核

- `Get-NetFirewallRule` 在当前权限下返回 **Access is denied**，无法用该 cmdlet 做策略级判断。
- 改用只读 `netsh advfirewall firewall show rule name=all dir=in` 文本解析（不改系统、不提权）：
  - 三个配置文件均开启，策略为 `BlockInbound,AllowOutbound`；当前活动配置为 Public。
  - 解析到 505 个入站规则块、353 条已启用入站允许规则。
  - 按“程序/服务、协议 UDP 或 Any、端口 Any 或包含 37016、Public 配置、远端范围”筛选，文本解析统计到 **136 条候选规则**，其中 **101 条**为 Program/Service/Protocol/LocalPort/RemoteIP/LocalIP 均为 `Any` 的宽泛规则，且适配 Public。
- 初步文本解析曾产生上述候选；但解析假设未验证（见第 20 节），因此**不能**据此断言当前有效策略存在这些例外，也**不能**证明本次专服仅回环或排除公网暴露。
- 该计数来自 `netsh` 文本解析，不是 API 级策略评估；未输出规则名、程序路径、具体地址或无关规则。当前策略也不能反推历史可达性；未做任何网络探测或重试。
- **勘误（见第 20 节）**：136/101 只是原解析器在未验证假设下产生的文本候选，**不能**作为已确认的有效入站例外数量；本节“包含可覆盖任意程序/端口的例外”的断言撤回，实际有效范围仍未知。

### 19.4 下一次实测前的隔离检查与中止条件

**部署前必须全部满足：**

1. 用户对具体部署窗口再次明确授权；一次性授权不跨轮次复用。
2. 目标不存在、父级无链接/目录联接、无游戏/专服进程、37016 无监听。
3. 两文件 SHA-256 与指定提交一致；恢复目录可用。
4. 重新核对防火墙策略；若仍存在覆盖任意程序/端口的入站允许例外，**不部署**。需要经授权使用隔离网络配置、临时禁用相关例外，或以可验证的仅回环监听方式运行；不得自行修改系统。
5. 主服务器注册仍禁用；无公开注册配置。

**启动后、执行命令前：**

- 确认实际 UDP 监听地址仅为回环；若出现 `::`、`0.0.0.0` 或其他非预期监听，立即结束本轮，不执行命令。
- 检查加载、脚本编译、命令注册；出现脚本错误或注册缺失则结束。
- 检查无主服务器注册尝试、无非预期接入。

**运行中任一情况即中止：**

- 意外监听、异常退出、注册尝试、非预期连接、脚本错误、标记缺失/超时、文件哈希变化、额外文件或归属不明内容。
- 中止时正常停服，按已授权范围恢复；**不自行修改参数后重启**，不重试命令，不再次部署。

### 19.5 本轮性质

- 本轮仅为本地只读技术复核；未部署、未启动服务器、未发起网络探测、未采集、未训练、未操作网页、未修改配置。
- 仓库测试：**70/70 通过**；已提交模块 **62/62 通过**。
- 未获得任何新的部署授权；下一次实测必须等待明确授权与 Codex 指令。

## 20. 防火墙文本解析勘误（R-004-10 指令 15）

### 20.1 原解析逻辑审计

- 原命令为 `netsh advfirewall firewall show rule name=all dir=in`，**没有 `verbose`**。
- 原解析器在字段缺失时默认 `Any`：`Program`、`Service`、`Protocol`、`LocalPort`、`LocalIP`、`RemoteIP`、`Profiles` 均如此。
- 只识别英文 `Rule Name:` 与 `^[A-Za-z ]+:` 字段名；未检查字段名本地化、未知字段、重复字段或 `verbose` 输出差异。
- 规则分块只依赖英文 `Rule Name:`；没有验证分块是否完整，也没有防止未知字段行落入相邻规则。
- `Enabled` 缺失时不会默认 `Any`，而是不满足 `Enabled -eq 'Yes'`，规则会被排除；这与“缺失即 Any”的假设不一致。
- `netsh` 非 `verbose` 输出中字段省略究竟表示 `Any`、不适用还是其他含义，**未验证**。

### 20.2 合成文本对照

仅使用合成文本验证原逻辑，不读取真实规则、不查询系统：

| 合成场景 | blocks | enabled | candidates | 说明 |
|---|---:|---:|---:|---|
| 明确 `Any` | 1 | 1 | 1 | 正常候选 |
| 缺少 `Program`/`Service` | 1 | 1 | 1 | 默认 `Any`，无法与明确 `Any` 区分 |
| 未知字段 `Programm:` | 1 | 1 | 1 | 未知字段被忽略，`Program` 缺省为 `Any`，产生假候选 |
| 未知字段 `已启用:` | 1 | 0 | 0 | `Enabled` 缺省，规则被漏掉，产生假阴性 |
| 相邻规则字段不互补 | 2 | 1 | 1 | 缺失字段不会从下一条规则借用 |
| 本地化 `规则名称:` | 2 | 2 | 1 | 分块依赖英文 `Rule Name`，规则身份/边界不稳健 |
| 明确其他程序 | 1 | 1 | 0 | 能识别具体 `Program` 时排除 |

### 20.3 勘误结论

- **撤回**“136 条候选 / 101 条宽泛规则”作为已确认例外数量的结论；它们只是原解析器在“缺失字段=Any、字段名为英文、分块按英文 `Rule Name`”等未验证假设下的文本候选。
- 由于 `Get-NetFirewallRule` 被拒绝、`netsh` 非 `verbose` 输出语义未知，且分块/本地化/未知字段存在上述缺陷，**目前无法确认**当前有效防火墙是否存在覆盖专服的入站允许例外。
- 也不能反过来认定当前策略安全；不得据此允许部署或启动。
- UDP 的 `::` 是 IPv6 通配地址，不等于仅回环；也不能由此判定 IPv4 或公网可达。
- 保留第 19.4 节的中止条件；不建议关闭防火墙或批量禁用规则。

### 20.4 下一轮要求

- 下一次实测前，必须由另行授权的、可验证的策略检查方式确认有效入站范围；当前权限下不提权、不修改防火墙、不重建旧计数。
- 在隔离条件未验证前，继续禁止部署和启动专服。
- 本轮仅做离线逻辑复核：未重新查询系统、未获取/上传原始规则、未部署、未启动、未探测、未采集、未训练、未操作浏览器、未修改配置。
- 仓库测试：**70/70 通过**；已提交模块 **62/62 通过**。

## 21. 服务端线程与浮点输出离线核查（R-004-11 指令 16）

### 21.1 线程启动、逐帧让出与停止

| 能力 | 准确写法 | 依据与适用端 | 状态 |
|---|---|---|---|
| 启动线程 | `thread MyFunction()` | `docs/Modding/squirrel/async.md:17`；服务端示例 `R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/ai/_ai_drone.gnut:67`、`ai/_ai_cloak_drone.gnut:72` | 【已验证】写法/服务端示例 |
| 取得线程对象 | `newthread( Function )` | `docs/Modding/squirrel/async.md:24`；未找到服务端实际使用示例 | 【示例/未知】可写，但服务端行为未验证 |
| 逐帧让出 | `WaitFrame()` | `docs/Modding/squirrel/async.md:52`；服务端示例 `ai/_ai_drone.gnut:646,672,882,1293,1357`、`ai/_ai_marvin_jobs.gnut:125,144,148` | 【已验证】大小写与服务端示例 |
| 等待子线程 | `waitthread ChildFunction()` | `docs/Modding/squirrel/async.md:56`；服务端示例 `ai/_ai_cloak_drone.gnut:280`、`ai/_ai_drone.gnut:1068,1291` | 【已验证】服务端示例 |
| 判断是否线程化 | `IsNewThread()` | `docs/Modding/squirrel/async.md:9`；服务端示例 `ai/_ai_drone.gnut:963` 的 `Assert( IsNewThread(), ... )` | 【已验证】 |
| 线程结束清理 | `OnThreadEnd( callback )` | `docs/Modding/squirrel/async.md:73`；服务端示例 `ai/_ai_drone.gnut:265`、`ai/_ai_cloak_drone.gnut:333`、`ai/_ai_marvin_jobs.gnut:132` | 【已验证】正常结束/信号结束的清理示例 |
| 主动停止（实体信号） | `entity.EndSignal( "SignalName" )` + 另一处 `entity.Signal( "SignalName" )` | `docs/Modding/squirrel/async.md` 的 Signals 段；服务端示例 `ai/_ai_drone.gnut:83-84`、`ai/_ai_cloak_drone.gnut:111-112` | 【已验证】模式示例 |
| 主动停止（全局 flag） | `FlagEnd( "flag" )` | `docs/Modding/squirrel/async.md` 的 Flags 段；服务端示例 `ai/_ai_marvins.gnut:21` | 【已验证】服务端示例 |
| 保持线程存活 | `WaitForever()` | 服务端示例 `ai/_ai_drone.gnut:1098`；常用于配合 `EndSignal` | 【示例】 |
| 直接 kill 线程对象 | — | 未找到 `thread.kill`、`StopThread` 或其他直接终止示例 | 【未知】不要假定存在 |

- `WaitFrame()` 表示等待一个游戏帧；**不能**把它等同固定 tick 或固定秒数。文档只说明等待单帧，没有给出固定帧长。
- 文档明确建议无限循环使用 `wait`/逐帧让出，避免冻结：`docs/Modding/squirrel/async.md:54`。
- `OnThreadEnd` 可用于正常结束、`EndSignal`/`FlagEnd` 结束后的清理；**未找到**未捕获异常是否也触发它的证据，异常清理行为记为未知。
- 未找到 `thread.kill`/`StopThread` 的本地示例；主动停止应以 `EndSignal`/`FlagEnd` 等协作机制为主，不能假定可直接 kill。

### 21.2 换图/VM 销毁清理

- 【源码已验证】`ModScriptCallback` 含 `DestroyCallback`，注释为“called right before the vm is destroyed”：`launcher/primedev/mods/mod.h:33`。
- 【源码已验证】`ServerCallback.Destroy` 会被解析：`launcher/primedev/mods/mod.cpp:294-300`。
- 【源码已验证】`SquirrelManager::VMDestroyed()` 在销毁 VM 前调用所有已注册 mod 的 Destroy 回调：`launcher/primedev/squirrel/squirrel.cpp:223-242`。
- 【源码已验证】`DestroyVMHook` 调用 `VMDestroyed()` 后再销毁 VM：`launcher/primedev/squirrel/squirrel.cpp:444-460`。
- 【本机日志观察】已有任务 003 日志中可见多次 `SERVER CodeCallback_MapSpawn` 与 `DestroyVM SERVER` 交替出现；例如一份日志包含 4 次服务端 MapSpawn 和 4 次 DestroyVM，说明换图过程中存在 VM 销毁/重建。
- 【源码推断】因此 `ServerCallback.Destroy` 可作为换图/销毁前的清理点；但“每次换图都必然触发、且所有线程资源都自动回收”未找到直接文档确认，仍属未知。
- 当前脚手架只有 `ServerCallback.After`，未添加 `Destroy`；本轮未修改模组。

### 21.3 服务端浮点输出与解析器兼容性

服务端示例：

- `printl( "\nTime " + Time() + " Ent " + ent )`：`R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/class/cplayer.nut:76`；默认浮点转字符串，精度/格式未在文档中说明。
- `printt( "expired event:", ..., "time:", Time() - event.time )`：`ai/_grunt_chatter.gnut:360`。
- `printt( "SniperLocationsInit() took ", Time() - time, " seconds to complete" )`：`mp/_sniper_spectres.nut:381`。
- `format( "%.1f", timeTillNextUse )`：`ai/_ai_marvin_jobs.gnut:548`；固定 1 位小数。
- `format( "%.2f", GetPlayerStatFloat(...) )`：`_items.nut:4591,4611`；固定 2 位小数。
- `printt( "function ended at: " + Time() )`：`_codecallbacks_player_input.gnut:207`。

仓库解析器要求（`tools/check_clock.py:8-9,41-64`）：

- 行必须以 `PP_CLOCK_V1 ` 开头；否则 `parse_line` 返回 `None`。
- JSON 字段集合必须严格为 `run`、`seq`、`time_raw`。
- `run` 必须是非空字符串；`seq` 必须是 JSON 整数且非负；`time_raw` 必须是有限 JSON 数字。
- 非有限常量、重复键、字符串形式的数字均被拒绝。

可能不兼容处：

1. **日志前缀**：本机 R-004-08 测试日志中，服务端 `printl` 行带有时间戳、`[SCRIPT SV]`、`[info]` 前缀（仅记录格式观察，未上传日志）；`parse_line` 要求标记位于行首，直接写日志会被忽略。需要单独的原始输出文件、无前缀通道，或在读取端明确剥离前缀；当前读取器没有剥离逻辑。
2. **数字被格式化后精度降低**：`format("%.1f")`/`"%.2f"` 会固定小数位；如果用于 `time_raw`，会丢失原始精度。示例没有证明存在全精度输出方式。
3. **字符串与数字**：`format`/字符串拼接产生字符串；若 JSON 中 `time_raw` 被引号包围，解析器拒绝。`seq` 若输出为 `0.0`（浮点形式）也会被拒绝，必须是整数字面量。
4. **小数点/科学计数法**：解析器可用 Python JSON 解析科学计数法；但本地化逗号小数点或非标准 JSON 会失败。未找到服务端格式与 locale 关系的证据，记为未知。
5. **`printl` 与 `printt` 的换行**：`printl` 示例是行输出；`printt` 的换行/分隔行为没有明确文档，读取器需要完整换行记录，不能依赖未验证的 `printt` 行为。
6. **NaN/Infinity**：解析器拒绝非有限常量；若服务端输出 `nan`/`inf` 或非数字，整行无效。
7. **JSON 序列化器**：未取得服务端 JSON 写入函数的浮点格式证据；`NS_WriteJSONFile` 等输出精度/键顺序/数字表示未知。

- 不把 `WaitFrame` 的帧数换算为固定 tick 或固定秒数；时钟单位仍需另行验证。

### 21.4 未知项与限制

- 【未知】`thread` 对象的直接 kill/stop API；`newthread` 在服务端的实际可用性。
- 【未知】未捕获异常是否触发 `OnThreadEnd`/`Destroy` 清理。
- 【未知】每次换图是否必然销毁 VM、Destroy 回调的准确时序。
- 【未知】Squirrel 默认浮点转字符串的精度、locale、指数形式；`NS_WriteJSONFile` 等 JSON 输出格式。
- 本轮仅只读查阅安装脚本、已取得源码和文档；未联网检索、未修改模组/工具、未启动游戏或专服、未采集、未训练、未操作浏览器、未修改配置。
- 仓库测试：**70/70 通过**；已提交模块 **62/62 通过**。

## 22. 服务端日志前缀适配器（R-004-12 指令 17）

### 22.1 实现

- 新增 `tools/clock_log_adapter.py`，纯函数 `parse_server_line(line: str)`。
- 只接受已知格式：
  `[YYYY-MM-DD] [HH:MM:SS] [SCRIPT SV] [info] PP_CLOCK_V1 <JSON>`
- 严格从行首匹配时间戳形状、精确的 `[SCRIPT SV]`、`[info]` 和紧随的 `PP_CLOCK_V1 `；不搜索任意位置标记，不猜测其他前缀。
- 支持 LF 与 CRLF；必须恰好一个行尾。
- 仅剥离匹配的已知前缀，把剩余 `PP_CLOCK_V1 ...` 交给 `tools/check_clock.py` 的 `parse_line` 校验并返回其结果。
- 无关行返回 `None`。
- 已识别诊断行的截断、缺换行、跨行/嵌入换行、重复键、非有限值、字符串数字、非法字段等统一抛固定 `ValueError`，不回显原始内容。
- **未接入现有读取器**；本轮只提供离线适配函数。

### 22.2 合成测试

`tests/test_clock_log_adapter.py` 覆盖：

- LF 与 CRLF 合法记录。
- 错误频道/级别、错误时间戳形状、无关行、标记出现在消息中间。
- 伪造/嵌套标记文本不作为前缀解析；payload 内的 `PP_CLOCK_V1` 字符串正常处理。
- 跨行拼接、额外换行、缺换行、截断标记。
- 重复 JSON 键、`NaN`/`Infinity`/`1e999`、字符串数字、浮点 `seq`。
- 科学计数法、负小数和高精度小数。
- 合法样例与原 `parse_line` 对同一负载结果一致。
- 错误信息固定且不包含合成秘密字符串。

测试全部使用固定合成时间/内容，不包含真实时间、路径或日志。

### 22.3 结果与限制

- Windows 全部测试：**83/83 通过**。
- 已提交测试模块：**75/75 通过**；本机另有 8 项未提交绑定测试，不纳入提交。
- 适配器依赖已知日志前缀形状；实际日志格式若变化，会返回 `None` 或固定错误，不会猜测。
- 时间戳只按格式形状匹配，不校验日期合法性；真实日志格式/本地化差异未验证。
- 未修改模组、现有读取器或配置；未接触真实日志、未部署、未启动游戏/专服、未采集、未训练、未操作浏览器。隔离仍未通过。

## 23. 适配器版本边界与递归错误修复（R-004-13 指令 18）

### 23.1 修复

- 完整其他数字版本（`PP_CLOCK_V10 hello`、`PP_CLOCK_V11 hello`、`PP_CLOCK_V123 hello`）现在返回 `None`，不再当成损坏的 V1。
- 真正截断或缺空格的 V1（如 `PP_CLOCK_V1{...}`、`PP_CLOCK_V1` 后直接结束）仍抛固定 `ValueError`。
- 时间戳数字限定 ASCII `[0-9]`；非 ASCII 数字时间戳返回 `None`，仅验证形状。
- `parse_line` 抛出的 `RecursionError` 统一转换为固定 `ValueError`，不回显输入；不修改递归上限，不捕获所有异常。
- 其他非 `ValueError`/`RecursionError` 异常不被适配器吞掉。
- 生产读取器、模组和配置均未修改；适配器仍未接入读取流程。

### 23.2 新增回归

`tests/test_clock_log_adapter.py` 现共 **22** 项，新增覆盖：

- 非 ASCII 时间戳数字 → `None`。
- `V10`/`V11`/`V123` 等完整其他版本 → `None`。
- 原 V1 缺分隔符/截断 → 固定 `ValueError`。
- 用 mock 稳定触发 `RecursionError` → 固定 `ValueError`，不依赖机器递归阈值。
- 非递归异常（合成 `KeyError`）不会被吞掉。
- 纯合成字节分块：CRLF 跨块、UTF-8 多字节字符跨块、同块多行、末尾残行；保留原始行尾后再调用适配器，残行不计入成功样本。
- 分块测试只在测试内模拟，未修改生产读取器。

### 23.3 结果与限制

- Windows 全部测试：**92/92 通过**。
- 已提交测试模块：**84/84 通过**；本机另有 8 项未提交绑定测试，不纳入提交。
- 时间戳仍只验证形状，不验证日历合法性；真实日志格式/本地化差异未验证。
- 未接触真实日志、未联网、未修改模组/配置、未探测、未部署、未启动游戏/专服、未采集、未训练、未操作浏览器。隔离仍未通过。

## 24. 增量读取器的可选服务端前缀模式（R-004-14 指令 19）

### 24.1 实现

- `tools/clock_incremental.py` 的 `read_incremental_clock` 新增仅关键字参数 `server_prefix=False`；默认行为完全不变。
- 显式 `server_prefix=True` 时：
  - 按字节保留完整行尾（LF/CRLF），重建完整行后严格 `decode("utf-8")`；不使用 `errors="replace"`。
  - 只调用 `parse_server_line`，不回退到裸行 `parse_line`。
  - 坏 UTF-8 或无效诊断行统一归入固定 issue `invalid_server_log_record`，不计入样本、不回显内容。
  - 保留现有合成文件路径限制、独立 `clock()` 接收时刻、run 过滤、批次/间隔判定、残行与超时判定。
- 未新增真实日志入口；CLI 未修改；未改动模组或配置。

### 24.2 合成联调测试

通过实际 `read_incremental_clock`、现有 `logs/pp_clock_synthetic_*.jsonl` 机制和模拟时钟验证：

- 31 条服务端前缀记录、每条间隔 1 秒：可靠，samples=31，接收跨度 30 秒，raw_increment=30。
- 31 条集中同一批到达：samples=31，但 `receive_batched_or_zero_interval`，不通过间隔校验。
- 日志前缀时间固定为同一个合成值，接收跨度仍由读取端模拟时钟得到 30 秒，证明未把前缀时间当作接收时间。
- 分块 CRLF + 中文 UTF-8（在 `\r`/`\n` 之间及多字节字符内部切块）：2 条记录成功，接收跨度 1 秒。
- 同块多行：2 条都被解析，但同批到达，间隔校验失败。
- 错误频道、裸行、其他 run：不计入样本。
- 损坏 UTF-8：固定 `invalid_server_log_record`，不计样本。
- 尾部残行：只计完整记录，残行不计入成功样本，出现 timeout/tail 标记。
- 默认 `server_prefix=False` 的原有裸行测试仍通过。

### 24.3 结果与限制

- Windows 全部测试：**99/99 通过**。
- 已提交测试模块：**91/91 通过**；本机另有 8 项未提交绑定测试，不纳入提交。
- 本轮只做离线合成联调；未接触真实日志、未部署、未启动游戏/专服、未采集、未训练、未操作浏览器、未修改配置。隔离仍未通过。

## 25. 批次接收时间更正（R-004-15 指令 20）

### 25.1 问题与修复

- 问题：原实现对同一次非空 `read` 返回的每一行分别调用 `clock()`。在“每次调用推进一秒”的合成时钟下，31 条同一批记录被误算成 30 秒跨度，得到 `reliable=True`。
- 修复：每次非空 `read` 返回后、分割与解析之前只调用一次 `clock()`，得到该批的接收时间；同一次读取中完成的所有完整行共享该时间。
- 跨块行以“读到终止换行的那一批”为准；裸行和 `server_prefix=True` 前缀模式使用同一规则。
- 保留读取前/后的独立截止检查、合成路径限制、批次/run 过滤、残行和超时判定；未修改 `check_clock.py`、CLI 或写入器。

### 25.2 回归验证

使用 `itertools.count(0, 10**9).__next__` 模拟每次调用推进一秒，预写 31 条同 run 记录后一次读取：

- 裸行模式：samples=31、`receive_span_ns=0`、`receive_batched_or_zero_interval`、`reliable=False`。
- 前缀模式：同样 samples=31、跨度 0、不可靠。
- 跨批残行：残行与下一完整行在同一批结束，二者共享该批时间，跨度 0、批到达不可靠。
- 原有分批 1 秒通过测试和 30.5 秒截止超时测试仍通过。

### 25.3 结果

- Windows 全部测试：**101/101 通过**。
- 已提交测试模块：**93/93 通过**；本机另有 8 项未提交绑定测试。
- 仅修改 `tools/clock_incremental.py`、相关测试和脱敏文档；未接触真实日志、未改模组/配置、未探测、未部署、未启动游戏/专服、未采集、未训练、未操作浏览器。隔离仍未通过。

## 26. 秒制/毫秒制假设离线比较（R-004-16 指令 21）

### 26.1 实现

- 新增 `tools/clock_hypotheses.py`，纯函数 `compare_clock_units(records, initial_issues)`。
- 复用 `check_clock.analyze` 的 capture 模式，独立评估两组假设：
  - 秒制：原始间隔 1.0，每段公差 0.25，总跨度公差 1.0。
  - 毫秒制：原始间隔 1000.0，每段公差 250，总跨度公差 1000。
- 两组均要求 31 条、接收间隔 1 秒，复用 `CAPTURE_*` 接收公差常量。
- 上游 `initial_issues` 原样传入两组；不清空问题挑选通过项。
- 返回 `seconds`、`milliseconds`（各含 `reliable`/`issues`）和 `hypothesis`：
  - 仅秒制唯一通过 → `seconds_candidate`
  - 仅毫秒制唯一通过 → `milliseconds_candidate`
  - 其他情况（含两组都不可靠或都通过）→ `unknown`
- 不输出原始记录、不生成 `time_s`、不做自动校正，不声称游戏单位已确认；未接入读取器或 CLI。

### 26.2 合成测试

`tests/test_clock_hypotheses.py` 共 **11** 项，覆盖：

- 秒制正常数据 → `seconds_candidate`
- 毫秒制正常数据 → `milliseconds_candidate`
- 非零起点两种单位
- 其他倍率、首尾正确但中间突跳 → `unknown`
- 重复序号、批到达、缺样 → `unknown`
- 上游错误同时阻断两组，且两组 issues 均保留该错误
- 输入 records/initial_issues 不被修改
- 输出不含原始记录或 `time_s`

### 26.3 结果与限制

- Windows 全部测试：**112/112 通过**。
- 已提交测试模块：**104/104 通过**；本机另有 8 项未提交绑定测试。
- 本轮只做离线单位假设比较；不证明游戏时钟单位，不接入读取器或 CLI。
- 未接触真实日志、未联网、未改模组/配置、未探测、未部署、未启动游戏/专服、未采集、未训练、未操作浏览器。隔离仍未通过。

## 27. 读取摘要中的可选单位对照（R-004-17 指令 22）

### 27.1 实现

- `read_incremental_clock` 新增仅关键字 `compare_units=False`。
- 默认不改变返回结构；显式 `True` 时才增加 `unit_comparison`。
- `unit_comparison` 使用同一批 `records` 和**读入阶段原始 issues**调用 `compare_clock_units`；上游问题在秒制公差错误合并之前复制，保留超时、残行、解析失败、批到达等所有读入问题。
- 文件打开失败也返回 `unit_comparison`，其 `hypothesis` 为 `unknown`。
- `compare_units=True` 时仅允许 `expected_samples=31`；其他值明确抛 `ValueError`。
- 原摘要的 `reliable`、`issues` 等字段含义不变；候选只放在独立字段，不作为验收通过。
- 未改 CLI、写入器、模组或配置。

### 27.2 合成联调

- 裸行/前缀两种格式、秒制/毫秒制两种倍率：秒制给出 `seconds_candidate`；毫秒制给出 `milliseconds_candidate`，同时原秒制分析 `reliable=False`（秒制公差错误仍在原摘要中）。
- 31 条本可通过但附加坏行、残行、集中到达或超时：`unit_comparison` 均为 `unknown`。
- 默认 `compare_units=False`：摘要没有 `unit_comparison` 字段。
- 非 31 条启用比较：明确 `ValueError`。
- 打开失败：`file_open_failed` + `unit_comparison=unknown`。
- `unit_comparison` 不含原始记录。

### 27.3 结果与限制

- Windows 全部测试：**120/120 通过**。
- 已提交测试模块：**112/112 通过**；本机另有 8 项未提交绑定测试。
- 仅合成数据；实际游戏时钟单位仍未知，候选不代表验收通过。
- 未接触真实日志、未联网、未改模组/配置、未探测、未部署、未启动游戏/专服、未采集、未训练、未操作浏览器。隔离仍未通过。

## 28. 截止对照更正与服务端时钟核心证据（R-004-18 指令 23）

### 28.1 第 27.2 节超时证据更正

- 原 `test_compare_units_timeout_is_unknown` 使用空文件；其 `unknown` 可由“缺样”单独解释，不能证明 timeout 传播。该测试保留，但不再作为独立的 timeout 证据。
- 新增 `test_compare_units_deadline_exactly_after_last_parse`：
  - 31 条前缀记录按秒分批到达，最后一条 batch 读取发生在截止前，post-check 恰好到达截止。
  - 恰好到期：samples=31、`receive_span_ns=30,000,000,000`；原摘要含 `timeout`；`unit_comparison` 的秒制/毫秒制 issues 均含 `timeout`，`hypothesis=unknown`。
  - 放宽截止到 32 秒：无 `timeout`，原摘要可靠，`hypothesis=seconds_candidate`。
  - 生产代码和公差未修改。

### 28.2 服务端 `wait` 语法、单位与暂停/时间缩放

- 【已验证·文档】`docs/Modding/squirrel/async.md:38-46`：`wait` 后接整数或浮点数，单位为秒；示例 `wait 1`、`wait n`。
- 【已验证·服务端示例】`ai/_ai_cloak_drone.gnut:140`（`wait 2`）、`:206`（`wait 1.0`）；`ai/_ai_drone.gnut:86`（`wait 1.5`）、`:93`（`wait 3`）、`:957`（`wait 3.0`）；`ai/_ai_marvin_jobs.gnut:551`（`wait 0.05`）。
- 【已验证·文档】`docs/Wiki/development/testing.md:115-116` 说明 `host_timescale` 可加速/减速游戏，但没有说明 `wait` 是否随其缩放。
- 【未知】`wait 1.0` 在暂停、`host_timescale`、服务器空闲/加速时是否改变实际墙钟时长；现有文档和示例没有直接证据。
- 【未知】`wait` 与固定 tick 的关系；本轮未重复调查 `WaitFrame` 或 `Time` 单位。

### 28.3 文件级可变状态与线程参数传递

- 【服务端示例·文件级状态】
  - `ai/_ai_soldiers.gnut:473`：`file.militiaTitlesIndex = 0`
  - `ai/_ai_grunt_chatter.gnut:349`：`file.chatterEvents = []`
  - `gamemodes/_gamemode_speedball.nut:81`：`file.flagCarrier = player`
  - `earn_meter/sv_earn_meter_mp.gnut:50`：`file.playingStartTime = Time()`
- 【服务端示例·线程参数】
  - `ai/_ai_cloak_drone.gnut:72`：`thread CloakedDronePathThink( cloakedDrone )`
  - `ai/_ai_drone.gnut:941`：`thread PlayAnim( npc, spawnAnimSoldier, origin, angles )`
  - `ai/_ai_marvin_jobs.gnut:189`：`waitthread file.jobFunctions[ job.jobType ]( marvin, job )`
- 【服务端示例·闭包捕获】`ai/_ai_drone.gnut:266`：`function() : ( e, drone )`；`ai/_ai_marvin_jobs.gnut:133`：`function() : ( marvin )`。
- 【未知】`file.` 状态在换图/VM 重建时的保留范围；线程参数是否按引用/值传递及对象生命周期；闭包捕获的服务端行为。现有示例只证明写法可用，不证明语义。

### 28.4 结果与限制

- Windows 全部测试：**121/121 通过**。
- 已提交测试模块：**113/113 通过**；本机另有 8 项未提交绑定测试。
- 本轮只读查阅本地脚本/文档，不上传源码；未接触真实日志、未联网、未改模组/配置、未探测、未部署、未启动游戏/专服、未采集、未训练、未操作浏览器。隔离仍未通过。

## 29. 空服时钟诊断草案静态审查（R-004-19 指令 24）

### 29.1 草案隔离状态

- 草案保存为 `northstar/drafts/clock_probe.gnut.txt`，不在 `northstar/mods/` 下，后缀为 `.txt`。
- 未加入任何 `mod.json`、`Scripts`、`ConCommands`、`ServerCallback` 或自动入口；没有 `global function` 导出。
- 当前 0.0.2 模组及其测试未修改。
- 草案逻辑未修改；`draft_only` 仅用于合成协议测试，不得用于实测。

### 29.2 静态审查

| 项目 | 观察 | 证据/等级 |
|---|---|---|
| 结构体字段初始化 | `struct { bool used = false; bool active = false } file` | 本地 client/UI 脚本有相同 `struct ... } file` 写法；**未找到服务端同类示例**；Squirrel 编译/运行未验证，未知 |
| 循环 | `for ( int seq = 0; seq < 31; seq++ )`，最多 31 次 | 文本可读；未编译 |
| 每轮检查 | 循环内先检查 `!file.active || !PP_Clock_Allowed()`，再取 `Time()`/输出 | 文本检查通过；实际时序未知 |
| 等待 | `if ( seq < 30 ) wait 1.0`，最后一条不等待 | 文本检查通过；`wait` 文档单位为秒；暂停/缩放影响未知 |
| 格式串 | `format("PP_CLOCK_V1 {\"run\":\"draft_only\",\"seq\":%d,\"time_raw\":%.9f}", seq, raw)` | 本地有 `%d`/`%.1f`/`%.2f` 示例；`%.9f` 写法未在本地服务端示例中出现，语法/精度未验证 |
| Time 类型 | `float raw = Time()` | 官方 `time.md:5` 为 `float Time()`；单位未再调查 |
| 函数可见性 | 无 `global function`、无清单/命令注册/启动入口 | 静态确认未注册；不证明可编译/加载 |
| 单次锁 | 启动函数先检查 `file.used`，再置 `used/active`，再 `thread` | 文本顺序通过；`used` 从不复位，停止/异常后本 VM 不重启则不会再次采样 |
| 停止 | `PP_Clock_StopCommand` 只置 `file.active = false` | 等待中的线程不会被立即唤醒；需等 `wait` 返回/下一轮检查；外部截止仍必需 |
| 空玩家检查 | `GetMapName()=="mp_angel_city" && GetPlayerArray().len()==0` | 不证明本机专服/隔离；两次检查之间可能短暂接入；未检查唯一铁驭身份 |

### 29.3 协议测试

- `tests/test_clock_probe_draft.py` 共 **4** 项：
  - 草案不在 mods 下、未注册、无自动启动；
  - 单次锁先于线程启动，`file.used` 不复位；
  - 循环逐次检查、31 条上限、最后不等待；
  - 从草案提取格式串，用 Python 合成 31 条，经 `parse_server_line` 解析，校验 `run=draft_only`、`seq` 0..30、`time_raw` 9 位小数。
- 仅文本/协议检查；**不声称 Squirrel 编译、加载或运行通过**。

### 29.4 未知项

- 服务端 `struct ... } file` 的编译/初始化行为、`file` 生命周期和 VM 重建后的保留范围。
- `%.9f` 在服务端 `format` 的实现与精度；`printl` 日志前缀仍需适配器。
- `wait 1.0` 在暂停/`host_timescale` 下的实际墙钟行为；线程是否被暂停挂起。
- 停止命令后等待线程的退出时序；异常结束是否清理 `file.active`。
- 空玩家检查不能证明隔离；两次检查间的短暂接入未覆盖。
- 未做真实日志、编译、部署或运行验证。

### 29.5 结果

- Windows 全部测试：**125/125 通过**。
- 已提交测试模块：**117/117 通过**；本机另有 8 项未提交绑定测试。
- 未修改模组/配置；未接线、启用、部署或运行草案；未接触真实日志、未联网、未探测、未启动游戏/专服、未采集、未训练、未操作浏览器。隔离仍未通过。

## 30. 草案控制结构强化与协议候选（R-004-20 指令 25）

### 30.1 控制结构验证

原文本测试只做片段包含，Codex 的四种内存变体仍可通过。现改为显式结构匹配（忽略排版空白）：

- 天使城 + 零玩家：完整 `GetMapName()=="mp_angel_city" && GetPlayerArray().len()==0`。
- 启动：完整 `if ( file.used || !PP_Clock_Allowed() ) return`，随后 `file.used=true`、`file.active=true`、`thread PP_Clock_Probe()`。
- 停止：完整 `file.active=false`。
- 探测循环：31 次上限；每轮 `!file.active || !PP_Clock_Allowed()` 后立即 `break`；再取 `Time()`/输出；`if (seq<30) wait 1.0` 紧跟；最后不等待；退出置 `file.active=false`。
- 不使用整文件哈希或通用语法解析器；草案未修改。

四个内存变体分别验证会被拒绝：

| 变体 | 结果 |
|---|---|
| 空玩家条件改为 `true` | 结构断言失败 |
| `break` 改为 `continue` | 循环中止断言失败 |
| 等待条件与 `wait` 之间插入独立输出 | 等待相邻性/条件性断言失败 |
| 停止函数改为 `active=true` | 停止置假断言失败 |

变体只在内存中构造，不写回草案；测试结束再次读取草案确认未变。

### 30.2 格式串与单位候选

- 从草案提取格式串，使用真实 Python `%` 运算：`fmt % (seq, raw)`，不再手动替换占位符。
- 固定已知日志前缀，使用独立模拟接收时钟（5 秒起、每秒递增），经 `parse_server_line` 生成 31 条记录。
- 秒制原始值 1..31 与毫秒制 1000..31000 分别经 `compare_clock_units` 得到 `seconds_candidate` / `milliseconds_candidate`。
- 提前停止的 30 条记录为 `unknown`（缺样）。
- 以上仅为合成协议/比较验证，不宣称引擎行为或游戏时钟单位已验证。

### 30.3 结果

- Windows 全部测试：**126/126 通过**。
- 已提交测试模块：**118/118 通过**；本机另有 8 项未提交绑定测试。
- 本轮只改测试和脱敏文档；草案、0.0.2 模组和配置未改；未接线/运行/部署，未接触真实日志、未联网、未探测、未启动游戏/专服、未采集、未训练、未操作浏览器。隔离仍未通过。

## 31. 管理员只读防火墙检查尝试（R-004-21 指令 26）

### 31.1 预检

- 未发现既有管理员防火墙执行结果；仅有 `tasks/004_observation.md` 的一次性授权记录、第 19/20 节已撤回的非管理员文本解析记录，以及此前正常权限下的只读检查。没有可复用的管理员结果。
- 本次在普通权限会话中准备一次受限 PowerShell 查询；未提升 OpenCode、Git 或整个会话，未加载个人配置，未执行仓库脚本，未修改策略。

### 31.2 执行状态：启动阶段中止

- 发起一次 `Start-Process -Verb RunAs` 以运行受限只读查询；系统在启动阶段返回“参数不正确”，未能执行查询，也未产生脱敏汇总文件。
- 未确认 UAC、未启动管理员查询进程、未读取任何防火墙规则；没有原始规则、地址、路径或主机名被保存或上传。
- 按指令不重试，也不再请求提权。本次授权尝试记录为**中止**。

### 31.3 证据缺口

- 当前活动配置文件、ActiveStore 防火墙启用状态、默认入站行为，以及可能覆盖 UDP 37016 的已启用入站允许/阻止规则，**全部未获得**；不能据此判断明确匹配、可能匹配或无法判断的比例。
- 不复用已撤回的 136/101 文本计数，也不把缺失字段当作 `Any`。
- 本次失败不证明仅回环，也不证明公网可达；隔离仍未验证，暂停状态不变。

### 31.4 结果

- 仓库测试：**126/126 通过**；已提交模块 **118/118 通过**。
- 未修改系统、配置或防火墙；未探测网络、未部署、未启动游戏/专服、未采集、未训练、未操作浏览器。管理员查询未执行，普通权限会话已继续。

## 32. 管理员启动参数诊断与 0.0.3 候选包（R-004-22 指令 27）

### 32.1 PowerShell 启动参数离线诊断

- 原调用参数集：`-NoProfile -EncodedCommand <base64>`，由 `Start-Process -Verb RunAs -ArgumentList <单个字符串>` 传入。
- 实测长度：
  - 脚本 12,324 字符；
  - UTF-16/base64 后 32,864 字符；
  - 完整参数字符串 32,891 字符，超过 Windows 命令行约 32,767 的上限。
- 普通权限占位符验证：
  - 99 字符参数：直接 `-EncodedCommand` 与普通 `Start-Process` 均输出 `PP_ARG_CHECK`。
  - 32,891 字符占位符：普通 `Start-Process` 返回“filename or extension is too long”，未启动查询、未请求 UAC。
  - 12,200 字符占位符（参数 32,563 字符）：普通 `Start-Process` 正常输出 `PP_ARG_CHECK`。
  - 临时 `.ps1` + `-File`：被执行策略拒绝；未改变策略、未绕过。
- 最小修正：把编码后的查询负载压缩到命令行上限以下（例如压缩/精简脚本，至少减少约 125 字符），或改用更短的等价启动方式；普通权限占位符已证明长度边界。**UAC、管理员查询和实际防火墙读取仍未验证，不能称为已解决。**
- 本轮未调用 RunAs、未申请提权、未读取防火墙、未改变执行策略或配置。

### 32.2 0.0.3 候选包

仅新增独立文本，不生成可加载模组：

- `northstar/drafts/clock_probe_0.0.3/mod.json.txt`
- `northstar/drafts/clock_probe_0.0.3/pp_clock_probe.gnut.txt`

内容要点：

- 复用 `clock_probe.gnut.txt` 核心，以及 0.0.2 的 `pp_clock_start` / `pp_clock_stop` SERVER 命令接口。
- 补齐 `PP_Observation_Init`（空）、命令回调、`PP_Clock_Probe` 和 `PP_Clock_Destroy` 的全局导出。
- 批次常量保留占位符 `__PP_CLOCK_BATCH_PLACEHOLDER__`；启动前拒绝占位符和 `draft_only`，只接受 32 位小写十六进制；未从控制台读取批次。
- 保留单次锁、启动前地图/零玩家检查、每轮检查、31 条上限、最后不等待；停止与 `ServerCallback.Destroy` 均置 `file.active=false`。
- 无自动启动；原 `clock_probe.gnut.txt` 和 0.0.2 模组未修改；未替换真实批次、未启用。

### 32.3 自动测试与联调

`tests/test_clock_probe_candidate.py` 共 **5** 项：

- 清单与入口一致、仅 `.txt`、命令/函数/Context、`After`/`Destroy`、无自动启动。
- 默认批次拒绝：占位符、`draft_only`、大写、短批次；32 位小写十六进制离线合成批次通过。
- 单次锁先于线程、启动前拒绝、停止/销毁置假、初始化空、31 上限、逐轮检查、最后不等待。
- 从候选格式串用真实 Python `%` 生成记录，经实际 `read_incremental_clock(server_prefix=True, compare_units=True)`：秒制/毫秒制分别得到 candidate，毫秒时原秒制摘要不可靠。
- 提前停止的 30 条为 `unknown`。

结果：

- Windows 全部测试：**131/131 通过**。
- 已提交测试模块：**123/123 通过**；本机另有 8 项未提交绑定测试。
- 仅文本与模拟协议验证，不宣称 Squirrel 编译/加载/运行通过。

### 32.4 实测前缺口清单

1. 候选文本未编译、未加载、未注册；Squirrel 语法/字符串 `slice`/`find`/`%s` 未运行验证。
2. 批次占位符未由真实构建端替换；无真实批次，未启用。
3. `wait 1.0` 在暂停/`host_timescale` 下的实际行为未知。
4. `Destroy`/换图/VM 生命周期与停止时序未实测。
5. `printl` 日志前缀、增量读取和单位比较只在合成协议中验证；真实日志未接触。
6. 隔离/防火墙仍未验证；不能证明仅回环，暂停状态不变。
7. 管理员查询仍因启动参数长度问题未执行；UAC/管理员路径未验证。

### 32.5 结果

- 未安装、未探测、未接触真实日志、未改游戏目录/模组/配置、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器。当前授权范围外的工作未执行。

## 33. 候选占位符修正与跨批次过滤联调（R-004-23 指令 28）

### 33.1 候选文本修正

仅修改 `northstar/drafts/clock_probe_0.0.3/pp_clock_probe.gnut.txt`，原草案与 0.0.2 未改。

- 移除 `PP_Clock_Probe` 的 `global` 导出；全文只保留清单引用的四个全局入口：`PP_Observation_Init`、`PP_Clock_StartCommand`、`PP_Clock_StopCommand`、`PP_Clock_Destroy`。
- 删除冗余的 `PP_CLOCK_BATCH_PLACEHOLDER` 常量。全文 `__PP_CLOCK_BATCH_PLACEHOLDER__` 只剩 `PP_CLOCK_BATCH` 初始化一处，作为唯一替换点。
- `PP_Clock_BatchIsValid` 改为只检查长度 32 与小写十六进制字符集。默认占位符长度 30、`draft_only` 长度 10，均无法通过；候选文本不再保留 `draft_only` 特判。
- 启动前组合守卫、单次锁、逐轮中止、停止命令与销毁回调保持不变。

### 33.2 自动测试

`tests/test_clock_probe_candidate.py` 共 **7** 项：

- 清单与入口一致：仅 `.txt`；两个命令的函数/Context、`After`/`Destroy`；从文本解析的全局导出集合与清单入口集合完全相等；`PP_Clock_Probe` 非全局。
- 默认批次拒绝：占位符全文仅一处；移除冗余常量；默认值、`draft_only`、大写、短批次均被拒绝；32 位小写十六进制合成批次有效。
- 内存渲染：测试只读取候选文本并在内存中替换唯一占位符，严格校验合成批次格式；断言替换后常量等于合成批次，不写出可加载模组文件。
- 结构断言：启动前组合守卫先于锁和线程；`used` 只置真；停止/销毁置 `active=false`；初始化函数为空；31 条上限；守卫后 `break`；最后一轮不等待。
- 格式串 → 实际 `read_incremental_clock(server_prefix=True, compare_units=True)` → 秒制/毫秒制候选；毫秒制下秒制摘要不可靠。
- 批次错配：输入另一合法批次的 31 条，目标批次为 **0** 条、**timeout**、单位结论 **unknown**。
- 交叉批次：31 条目标批次与 31 条其他批次交替，结果只统计目标 **31** 条，摘要可靠，单位结论为 `seconds_candidate`。

### 33.3 测试模块与计数

- `git ls-files 'tests/test_*.py'` 共 **11** 个模块，直接按模块运行：**126/126 通过**。
- `tests.test_mailbox`：**9/9 通过**；bc2a7cd 将该模块从 8 个测试方法改为 9 个，本轮已计入。
- 以 5c65aab 同一 11 个模块静态计数为 **124**（mailbox 9、候选 5）；本轮候选增至 7，跟踪模块合计 **126**。Codex 记录 Linux 124（5c65aab），与本轮 Windows 在 5c65aab 的模块计数一致；本轮未据此推断其他差异原因。
- `python -m unittest discover -s tests`：**134/134 通过**，其中包含 8 项本机未提交绑定测试。
- 仅文本与模拟协议验证，不宣称 Squirrel 编译、加载或引擎内过滤通过。

### 33.4 实测前缺口

1. 候选文本仍未编译、未加载、未注册；Squirrel 语法与字符串操作未运行验证。
2. 唯一占位符仍未由离线构建端替换为真实批次；未启用。
3. `wait 1.0` 在暂停/`host_timescale` 下的实际行为未知。
4. `Destroy`/换图/VM 生命周期与停止时序未实测。
5. 真实 `printl` 日志前缀与输出未接触；读取链路只经合成记录验证。
6. 隔离/防火墙仍未验证；不能证明仅回环，暂停状态不变。
7. 管理员 UAC/查询路径仍未验证，且原一次授权已结束。

### 33.5 结果

- 未变更 0.0.2 或原草案；未运行候选、未读真实日志、未联网调查、未探测、未改配置、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器。
- 本轮只同步候选文本、相关测试、脱敏报告与交接进度。

## 34. 防火墙只读查询草案与分类测试（R-004-24 指令 29）

### 34.1 草案

新增 `docs/firewall_query_draft.md`，仅含一个 Markdown PowerShell 代码块，不生成可执行脚本。

- 覆盖：ActiveStore 当前配置文件、防火墙启用状态、默认入站行为，以及已启用入站允许/阻止规则中对 UDP 37016 的适用条件。
- 条件：程序、服务、协议、端口任意/范围/多值、远程与本地地址、接口、配置文件、规则生效状态。
- 输出仅含脱敏分类、计数、固定缺口代码和固定说明；不输出规则名、程序路径、服务名、地址、接口别名、GUID 或错误原文。
- 缺失字段、过滤器异常、生效状态非 `OK` 均归为 `Unknown`；只有明确 `Any` 才归为 `Any`。
- 不含启动器、提权、写文件、下载、动态求值、编码/压缩或策略变更。
- `notes` 明确：计数只是策略候选，不是回环或网络可达性证明。

### 34.2 长度与语法

- 代码块 **10,217** 字符。
- UTF-16/base64 后 **27,248** 字符。
- 假设 `-NoProfile -EncodedCommand` 的完整参数 **27,275** 字符，距 32,767 上限约 **5,492** 字符。
- 普通 `-NoProfile -Command` 形式 **10,237** 字符。
- 用本地 PowerShell 语法解析器对内存中的代码块调用 `Parser::ParseInput`：**0 错误**。
- 解析过程未执行查询，未读取真实策略；未生成 `.ps1`。

### 34.3 合成分类测试

`tests/test_firewall_query_draft.py` 共 **5** 项：

- 文档仅草案：无 `.ps1`、无启动/提权/写文件/下载/动态求值/编码命令，且只调用 9 个允许的 `Get-Net*` 只读命令。
- 命令行余量：代码长度、base64 长度、编码参数长度均低于阈值，保留至少 4,000 字符余量。
- 语法解析：仅解析文本，不执行查询。
- 纯分类函数：从草案提取纯函数区，在隔离的本地 PowerShell 进程用 **20** 个合成对象验证；不执行查询段。
  - 缺失程序/端口/地址/接口 → `Unknown`，不默认 `Any`。
  - 显式 `Any` 程序 → 最多 `Possible`；明确专服程序且无地址/接口限制 → `Definite`。
  - 端口 `37015,37016`、`37000-37100`、`Any` → `Match/Any`；`37017` → `Other`；缺失 → `Unknown`。
  - 协议 `17` → UDP；`TCP` → Other；缺失 → Unknown。
  - 活动配置未知、配置不匹配、多配置匹配分别验证。
  - 服务具体、状态非 `OK` → `Unknown`；`LocalSubnet`/范围地址、具体接口 → 最多 `Possible`。
- 策略候选不当作可达性：文档与输出说明均明确该限制。

结果：

- Windows 12 个当前模块：**131/131 通过**。
- 全套 discover：**139/139 通过**，含 8 项本机未提交绑定测试。
- 仅文本、语法和纯逻辑验证；未读取真实防火墙策略，不宣称管理员查询可用。

### 34.4 限制

1. 草案未执行；当前活动配置、默认行为和实际规则仍未获得。
2. UAC、管理员路径、过滤器实际返回结构和 37016 的实际覆盖情况均未验证。
3. 原一次性授权已结束；第二次尝试必须等 Codex 审核后单独派发执行指令。
4. 策略候选不能证明端口实际开放、仅回环、局域网可达或历史可达。
5. 关联过滤器缺失时保守归为 `Unknown`，可能高于实际限制程度。
6. 仅覆盖 ActiveStore 已启用入站规则；已禁用规则和其他策略存储不在范围内。

### 34.5 后续最小用户步骤

1. Codex 审核草案、分类口径、长度和测试。
2. 审核通过后，由 Codex 单独派发一次正式执行指令并指定版本。
3. 执行前排除重复尝试；仅在用户本人确认对应 UAC 时运行一次。
4. 用户只回传脱敏 JSON 汇总，不上传原始规则、路径或地址。
5. 取消、失败、权限不足或状态不明立即停止，不重试，不使用备用提权方式。

### 34.6 结果

- 仅同步文档、合成测试、脱敏报告与交接进度。
- 未读取真实策略或日志、未 RunAs、未修改配置、未探测、未安装、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器。

## 35. 防火墙查询草案修正与汇总流程验证（R-004-25 指令 30）

### 35.1 分类与状态修正

- 移除 `Definite`；匹配只保留 `Possible`、`Unknown`、`NotRelevant`。
- 程序仍只按文件名给出 `Candidate`，不核实完整应用身份、签名或实际进程，因此最多 `Possible`。
- 规则状态要求 `PrimaryStatus=OK` 且 `EnforcementStatus=Full` 才是 `ActiveCandidate`；其余一律 `Unknown`。
- 增加远端端口分类：`Any`、`Restricted`、`Unknown`；反向、越界或未知记号归 `Unknown`。
- 启用状态显式映射 `True/False/1/0`；不再使用 `[bool]` 强转。字符串 `'False'` 为 `Disabled`；缺失、`NotConfigured`、无法识别为 `Unknown`。
- 配置文件名称、活动配置类别、默认入站动作只输出白名单值；无法识别时输出 `Unknown`，不回显原文。
- 活动配置为空时，即使规则为 `Any` 也返回 `Unknown`；活动配置为空或查询失败会停止并输出固定失败摘要。
- 未知协议归 `Unknown`，不再直接当作 `Other` 排除；仅已识别的 TCP/ICMP 等非 UDP 协议记为 `Other`。
- 本地/远端端口的反向范围、越界值或未知记号归 `Unknown`，不再直接排除。
- 关联过滤器按 0/1/多个结果处理：缺失或多个都不得当作单个完整过滤器；该规则记 `Unknown`，汇总标为 `incomplete`。
- 无法完整分类的规则记 `Unknown`，并添加固定缺口 `rule_field_unknown`。
- 过滤器异常、规则查询异常、配置查询异常会停止，只输出固定脱敏失败摘要，不输出部分计数，不逐条重试。
- `query_state` 区分 `ok`、`incomplete`、`failed`；只有完整成功才 `query_ok=true`。

### 35.2 长度与语法

- 代码块 10,147 字符（LF）；按 CRLF 计算 10,280 字符。
- UTF-16/base64 后 27,416 字符；完整 `-NoProfile -EncodedCommand` 参数 27,443 字符，距 32,767 上限约 5,324 字符。
- 普通 `-NoProfile -Command` 形式 10,167 字符。
- PowerShell 语法解析错误 0；未执行真实查询。
- 程序路径、规则名和地址是运行时结果，不作为命令行参数；长度测算已含代码中的引号与 CRLF 换行。
- 未生成 `.ps1` 或其他可执行脚本。

### 35.3 自动测试

`tests/test_firewall_query_draft.py` 共 **7** 项：

1. 文档只读：无 `.ps1`、无启动/提权/写文件/下载/动态求值/编码命令；只调用 9 个允许的 `Get-Net*` 只读命令；代码不含 `Definite`。
2. 命令行余量：按 CRLF 计算代码、base64 和完整编码参数长度，保留至少 4,000 字符余量。
3. 语法解析：仅解析文本，不执行查询。
4. 纯分类函数：23 个合成对象，覆盖缺失字段、显式 `Any`、程序候选/其他、服务、未知协议、TCP、端口多值/范围/反向/越界/缺失、远端端口限制/非法、活动配置为空/未知、启用 `False/NotConfigured`、`EnforcementStatus=None` 等。
5. 汇总成功与映射：正常成功、`Enabled='False'`、远端端口受限、配置字段白名单、活动配置未知类别；验证无 `Definite`、未知时 `incomplete`、原始路径/类别不回显。
6. 汇总不完整与失败：缺失/多重过滤器、未知协议、反向端口、`NotConfigured`、`EnforcementStatus=None`、活动配置为空/查询异常、配置列表为空、规则异常、过滤器异常；验证 `incomplete`/`failed`、固定失败摘要、无部分计数、无原始异常文本。
7. 策略候选不当作可达性证明。

汇总流程测试在独立 PowerShell 进程中用 mock 覆盖全部 `Get-Net*` 命令，再执行草案的汇总逻辑；**没有调用真实 cmdlet，没有读取真实策略或日志**。

结果：

- Windows 12 个 git 跟踪模块：**133/133 通过**。
- 全套 discover：**141/141 通过**，含 8 项本机未提交绑定测试。
- Linux 若无 PowerShell，语法、纯分类和两项汇总流程共 4 项会跳过；Windows 已全部执行。

### 35.4 关于“仅确认 UAC 后自动取得结果”

在当前约束下**不能自动取得**：

- 草案不含启动器、不提权、不写文件；普通权限端没有跨提权边界读取管理员进程 stdout 的通道。
- 用户必须在管理员 PowerShell 窗口中运行，并手动复制脱敏 JSON；这比“仅确认 UAC”多一步。
- 若要实现“仅确认 UAC，普通权限端自动取得结果”，需要另行授权的启动器/输出捕获/临时文件方案。本轮不提供，也不绕过限制。
- 用户在 bebf47a 记录的第二次授权仍未使用；即使 Codex 审核通过，也必须由 Codex 另发执行指令，用户无需再次同意范围。

### 35.5 限制

1. 草案未执行；当前活动配置、默认行为和实际规则仍未获得。
2. 程序只按文件名识别；完整应用身份、签名、实际进程、安全/用户限制未核实，因此只输出 `Possible`，不输出 `Definite`。
3. 仅覆盖 ActiveStore 已启用入站规则；已禁用规则和其他策略存储不在范围内。
4. 过滤器缺失/多重、字段未知或状态未知时汇总为 `incomplete`，该规则为 `Unknown`；不是完整成功。
5. 查询异常只输出固定失败摘要；无法得到部分规则计数。
6. 策略候选不能证明端口实际开放、仅回环、局域网可达或历史可达。
7. UAC/管理员路径、过滤器实际返回结构和 37016 的实际覆盖均未验证。

### 35.6 结果

- 仅同步文档、合成测试、脱敏报告与交接进度。
- 未读取真实策略或日志、未 RunAs、未提权、未修改配置、未探测、未安装、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器。

## 36. 第二次管理员只读查询尝试（R-004-26 指令 31）

### 36.1 执行前核验

- 先在 `reports/`、`PROGRESS.md`、`HANDOFF.md`、`tasks/`、`communication/` 搜索既有第二次执行结果或未明尝试；只发现授权记录和离线草案，没有可复用的查询结果。
- 仅读取 `d3da0607bf6e6bf582e7e274963a551f6500e808` 的 `docs/firewall_query_draft.md`。
- 唯一 PowerShell 代码块；换行归一为 LF、去首尾空白、UTF-8 无 BOM。
- 正文 **10,147** 字符；SHA256 **2fd1cda7faec92fd8336b5ee730c739e4f4612266f1267c2584f122229c0a595**，与指令一致。
- 结构标记、版本、`query_state`、`EnforcementStatus`、`RemotePort` 存在；`Definite` 和 `[bool]` 不存在。
- 正文按原样嵌入独立脚本块；块外只追加固定提示和等待回车，查询正文哈希未改变。
- 完整启动命令 27,671 字符（含系统 PowerShell 路径、引号和编码参数），距 32,767 上限 5,096 字符。
- 未执行信箱正文、整个 Markdown 或其他脚本。

### 36.2 执行状态：UAC 取消

- 仅发起一次系统 Windows PowerShell UAC，父进程保持普通权限；未提升 OpenCode、Git 或常驻终端。
- 系统返回“The operation was canceled by the user”；未启动查询进程，未执行查询。
- 未获得任何脱敏 JSON、规则计数、配置状态或异常文本；未写临时结果文件，未读剪贴板。
- 按指令不重试、不改用其他方式；本次第二次一次性授权尝试记录为**取消并结束**。

### 36.3 证据缺口

- 当前活动配置、配置文件启用状态、默认入站行为、已启用入站规则均**未获得**。
- 无法给出 `Possible`、`Unknown`、`NotRelevant` 的任何计数或明确排除条件。
- 不能据此判断 UDP 37016 是否仅回环、是否可达或历史状态。
- 原授权是否重新派发由 Codex 决定；本轮不自行重试，也不再次请求 UAC。

### 36.4 结果

- 仓库测试保持：12 个跟踪模块 **133/133**；discover **141/141**。
- 未读取真实策略或日志、未修改系统/防火墙/配置、未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器。

## 37. 离线观测质量摘要（R-004-27 指令 32）

### 37.1 实现

新增 `tools/observation_quality.py`，纯函数 `summarize_quality(lines)`；复用 `check_observations` 的 `parse` 及 `FLAGS`/`AXES`，不修改原接口。

- 输入：单会话、单采样端的内存 JSONL 行；逐行调用原 `parse` 校验格式。
- 校验：`seq` 必须等于行下标；时间严格递增；会话和端必须一致；空输入拒绝。
- 单样本允许（原 `check` 要求至少两条），其相邻间隔的 min/median/max 全为 `None`。
- 无效输入只抛通用 `ValueError`，带行号，不回显会话名、原始行或字段内容。

输出字段：

- `samples`、`source`
- `time_delta_s`：相邻 `time_s` 差的最小值、中位数、最大值
- `longest_missing`：`grounded`、`wall_running`、`jump_pressed`、`forward`、`right` 各自最长连续缺失样本数
- `landing_candidates`、`wall_run_start_candidates`、`wall_run_end_candidates`
- `jump_pressed_true_samples`

### 37.2 状态规则

- 落地候选：仅相邻样本都明确为布尔值，且前一条 `grounded=False`、后一条 `grounded=True` 时计数。
- 墙跑开始：相邻明确 `False → True`；结束：相邻明确 `True → False`。
- 任一侧为 `null` 时断开，不跨 `null` 推断。
- `jump_pressed=True` 只统计样本数，不当作实际起跳，也不推导落地。
- 不输出会话名、轨迹、原始行或账号信息。
- 不假设固定帧率，不推断漏样；只给出实际相邻时间差的统计。

### 37.3 合成测试

`tests/test_observation_quality.py` 共 **14** 项：

- 静止、行走、跳跃落地、墙跑开始/结束。
- 间隔不均、整段五字段缺失、中间缺失、单样本间隔全 `None`。
- 错序、时间倒退、单样本非零序号、混会话、混端拒绝。
- 无效 JSON、非字符串输入、错误布尔/轴类型；错误信息不回显原文。
- `jump_pressed=True` 不产生落地候选。
- 多组合成序列的 `landing_candidates` 与原 `check_observations.check` 对照一致。
- 输出不含会话名、位置、速度或原始行。

### 37.4 计数与限制

- Windows 13 个当前模块：**147/147 通过**。
- 全套 discover：**155/155 通过**，含 8 项本机未提交绑定测试。
- 仅内存合成字符串，未读取真实日志或游戏数据。
- 该摘要只描述样本内的格式、时间差、缺失长度和候选转移，不证明采样频率、漏样、实际落地、实际墙跑或实际起跳；事件仍需回调或人工验证。
- 不同端时钟未对齐前仍不能直接合并。

### 37.5 结果

- 未安装、未改系统/游戏配置、未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器。
- 仅同步工具、合成测试、脱敏报告与交接进度。

## 38. 观测质量时间精度与共用校验修正（R-004-28 指令 33）

### 38.1 可复现问题

- 构造 `time_s` 先为 `9007199254740992.0`（浮点 2^53），再为整数 `9007199254740993`（2^53+1）。
- 严格递增比较通过，但两者相减得到 `0.0`；旧质量摘要错误报告零间隔，`check` 也会得到零跨度。
- 另一问题是 `check` 与质量摘要各有一套会话/序号/时间校验，容易漂移；质量摘要还把全部轨迹行保留到最后。

### 38.2 修正

`tools/check_observations.py`：

- 新增 `iter_validated(lines)`：复用 `parse`，统一校验格式、序号、单会话单端、时间严格递增。
- 相邻 `time_s` 差必须有限且严格为正；无法可靠表示时拒绝，不补值。
- 新增 `validated_span(first, last)`：总跨度必须有限且严格为正。
- `check` 改用共用迭代器和跨度检查；仍要求至少两条，返回字段和 CLI 退出码不变。
- 所有校验错误只带行号和固定说明，不回显内容。

`tools/observation_quality.py`：

- 改用 `iter_validated` 和 `validated_span`，单遍累计缺失、状态转移和计数。
- 仅为中位数保留相邻间隔列表，不再缓存完整轨迹；只保留首条和上一条样本。
- 单样本仍允许，间隔统计为 `None`；两条以上才检查总跨度。

### 38.3 合成测试

`tests/test_observation_quality.py` 共 **19** 项，新增：

- 混合浮点/整数精度导致零间隔：质量摘要和 `check` 都拒绝。
- 正常大整数间隔：`2^53 → 2^53+2` 得到间隔 2，摘要和 `check` 一致。
- 一次性迭代器：质量摘要只遍历一次。
- 单样本：摘要接受，`check` 仍要求两条。
- 同一无效输入在 `check` 与摘要中的错误文本一致。
- 既有隐私、缺失、状态转移、间隔不均、错序/混端等覆盖保留。

`tests/test_observations.py` 共 **7** 项，新增：

- `check` 拒绝无法可靠表示的混合精度间隔。
- `validated_span` 拒绝不可靠总跨度。
- 正常大整数间隔被接受。

### 38.4 计数与限制

- Windows 13 个跟踪模块：**154/154 通过**。
- 全套 discover：**162/162 通过**，含 8 项本机未提交绑定测试。
- 仅内存合成数据；未读取真实日志或游戏数据。
- 摘要仍只描述样本内的时间差、缺失和候选转移；不证明采样频率、漏样、实际落地/墙跑/起跳。
- 两个接口差异已写入 `docs/OBSERVATIONS.md`：`check` 至少两条、摘要至少一条；共用校验和跨度规则。

### 38.5 结果

- 未安装、未改系统/游戏配置、未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器。
- 仅同步共用校验、质量摘要、测试、文档和脱敏交接。

## 39. 第三次管理员只读查询（R-004-29 指令 34）

### 39.1 授权与核验

- 用户明确表示已返回并准备好授权；本次为新的第三次一次性只读授权，不复用前两次。
- 领取指令 34（来源 `7d7df2e`），回执 `71766dd`；先确认本条尚未执行。
- 仅使用 `d3da0607bf6e6bf582e7e274963a551f6500e808` 的 `docs/firewall_query_draft.md` 唯一 PowerShell 代码块。
- 正文 LF、去首尾空白、UTF-8 无 BOM：**10,147** 字符；SHA256 **2fd1cda7faec92fd8336b5ee730c739e4f4612266f1267c2584f122229c0a595**。
- 正文原样嵌入独立脚本块；块外仅固定提示和等待回车。完整启动命令 **27,671** 字符，余量 **5,096**。
- 仅发起一次可见的系统 Windows PowerShell UAC；用户本人确认；父进程保持普通权限。管理员进程退出码 **0**。

### 39.2 脱敏结果

用户回传的 JSON 通过字段与枚举检查，未含规则名、路径、地址、账号或异常原文：

- `query_ok`: `false`
- `query_state`: `incomplete`
- `active_profiles`: `["Public"]`
- `profiles`: Domain、Private、Public 均为 `enabled=Enabled`、`default_inbound=Block`
- `enabled_inbound_rules`: **353**
- `allow`: `possible=0`、`unknown=5`、`not_relevant=348`（合计 353）
- `block`: `possible=0`、`unknown=0`、`not_relevant=0`
- `gaps`: `["rule_field_unknown"]`
- `notes`: `["Candidates only; not reachability."]`

### 39.3 解释与缺口

- 348 条 Allow 规则被明确排除；5 条 Allow 规则存在无法完整分类的字段，因此本次结果标记为 `incomplete`。
- `possible=0` 只表示没有规则满足当前候选口径；**不能**据此证明没有允许规则覆盖 UDP 37016。
- 本次返回的 353 条已启用入站规则中，Block 分类计数为 0；这不覆盖已禁用规则或其他策略存储。
- 三个配置文件均启用且默认入站为 `Block`，但存在 5 条未知 Allow 规则；不能据此证明端口实际关闭、仅回环或可达。
- 计数只是策略候选，不是网络可达性、回环隔离或历史状态证明；实测继续暂停。
- 本次授权尝试记录为**执行完成但结果不完整**；不重试、不改用其他方式。

### 39.4 结果

- 本次未改代码；仓库测试保持 13 个跟踪模块 **154/154**，discover **162/162**。
- 管理员查询在管理员进程内存中处理了规则；普通权限会话及仓库只获得脱敏摘要，未接收原始规则。未读取真实日志；未写临时结果文件、未读剪贴板。
- 未修改系统、防火墙或配置，未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器。

## 40. 隔离路径与下一次空服时钟验证评估（R-004-30 指令 35）

### 40.1 现有证据分层

对照报告 003 第 7 节、报告 004 第 18、19、39 节：

| 层次 | 现有证据 | 结论 |
|---|---|---|
| 专服启动程序 | `r2ds.bat` 内容为 `NorthstarLauncher.exe -dedicated -multiple`；报告 003 第 7.1 节启动命令使用 `NorthstarLauncher.exe -dedicated ...` | **启动程序已确认** |
| 进程角色 | 日志 `CDedicatedExports::RunServer(): starting`、`MapSpawn`/`PostEntityInit`；资源采样针对专服候选进程 | **专服角色已确认** |
| 套接字所属进程 | 报告只有“专服进程存在、UDP 37016 有监听”的组合观察；未记录 `Get-NetUDPEndpoint` 的 `OwningProcess`/PID 映射 | **不足以确认端口所属进程**；不能仅凭“只有专服在跑”猜测归属 |
| 监听范围 | 多次观察到 `::` 通配监听；`-ip`/`+hostip` 对 UDP 绑定的语义在现有文档/源码中未知；未解释 `::` 的绑定语义 | **实际绑定地址未知**；不能断言仅回环或公网可达 |
| 允许入站 | 第 39 节管理员查询：353 条已启用入站规则；348 条明确无关、5 条 Allow 未知、0 条 Possible、0 条 Block | **不完整**；不能判断是否有规则覆盖 UDP 37016 |
| 实际可达性 | 报告 003 第 7.4 节：客户端执行 `net_usesocketsforloopback 1` 后连接 `127.0.0.1:37016` 成功 | **仅证明本机回环连接路径可用**；不证明服务端只绑定回环，也不证明公网不可达 |
| 默认入站行为 | 第 39 节：Domain/Private/Public 均启用、默认入站 `Block`，活动配置 `Public` | **仅为策略设置**；不能替代实际监听/规则/可达性证据 |

补充说明：第 39 节的管理员查询在管理员进程内存中处理了规则；普通权限会话和仓库只收到脱敏摘要。此前“未读取原始规则”的表述已更正为这一事实分层。

### 40.2 路径 A：本机回环方式

已有证据支持的部分：

- 客户端在 `net_usesocketsforloopback 1` 后成功连接 `127.0.0.1:37016`，服务端记录了玩家实体初始化；本机回环**连接路径**可用。
- Northstar 专服启动源码会追加 `+net_usesocketsforloopback 1`；这只说明该参数被加入启动，不等于服务端只绑定回环。

尚不足以支持的部分：

- `-ip 127.0.0.1` / `+hostip` 未证明能限制 UDP 绑定；实际观察仍为 `::`。
- 未确认 37016 的套接字所属进程和绑定地址；未解释 `::` 是否同时覆盖 IPv4/IPv6 或仅 IPv6 通配。
- 5 条未知 Allow 规则使防火墙允许范围不完整。
- 因此，**当前没有一条已证据支持的“服务端仅回环”路径能直接通过第 19.4 节门槛**。若下一次受控启动仍显示 `::`，按 19.4 节必须立即结束，不执行命令。

若未来单独授权做一次受控启动，可在启动后、执行命令前用本机只读方式核对 UDP 端点所属 PID 与本地地址；但这是新的执行授权，且若仍不能证明仅回环，不得继续。不能以修改防火墙或改变 19.4 门槛来代替。

### 40.3 路径 B：用户在场手动断开所有对外网络（备选）

该路径只作为最后备选，按当前约束**视为不可行**。主要影响：

- **多网卡与虚拟接口**：以太网、Wi-Fi、VPN、Hyper-V、VMware、WSL/Docker、Tailscale 等都可能保留对外路径；仅拔网线或关 Wi-Fi 不能保证全部断开。
- **自动重连**：Wi-Fi 自动连接、VPN 自动重连、Steam/EA 后台服务可能在测试中恢复网络。
- **授权登录**：Steam/EA/Northstar 是否需要在线登录未验证；断网后能否启动专服、客户端或保持会话未知。
- **OpenCode 与信箱断联**：断网期间无法接收 Codex 指令或同步信箱；必须提前准备本地步骤、日志和停止条件，恢复联网后再同步。
- **断网前准备**：目标目录/文件哈希、临时部署与恢复方案、日志目录、启动/停止命令、用户在场确认；不得在联网状态下提前启动专服。
- **断网期间**：确认无非回环接口后启动专服，短时执行空服时钟测试，随后停服；不探测外部网络。
- **恢复联网前**：确认游戏/专服进程已退出、UDP 37016 无监听、临时文件已恢复、日志已保存、没有自动启动项，再恢复联网。
- **不可行条件**：无法逐一确认并关闭所有虚拟/自动重连接口，或无法确认 Steam/EA 离线可用，或无法在断网期间可靠执行/恢复，则明确不可行。

**结论：在仅手动断开、不修改系统且不预先禁用接口的当前约束下，路径 B 不可行**，不能作为下一次验证的已批准方案；只有另行授权并完成接口清单/隔离准备后才重新评估。

不得现在实际断网、禁用网卡、修改防火墙或配置；这些都需要单独授权，且不改变 19.4 门槛。

### 40.4 推荐与最少操作

- **当前不进行下一次空服时钟验证**；两条路径都未达到 19.4 门槛。
- 首选仍是先解决“37016 套接字所属进程与绑定地址”的可验证证据；若只能看到 `::` 且无法解释，则不启动。
- 路径 B 只作为用户在场、可完整隔离所有非回环接口时的备选；当前不可行，因此不推荐直接执行。
- 现在用户**无需操作**。
- 未来最少需要：Codex 单独派发的执行指令；一次用户确认的受控启动（路径 A 核验），或一次明确授权的断网/接口隔离方案（路径 B）；以及部署/启动、真实日志读取、任何网络或防火墙变更的单独授权。
- 不修改防火墙、不批量禁用规则、不改变 19.4 门槛。

### 40.5 结果

- 仅更新报告与交接进度；未改代码、配置或系统。
- 未读取实时网络状态、策略或日志；未探测、未安装、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器。
- 仓库测试保持 13 个跟踪模块 **154/154**，discover **162/162**。

## 41. 离线端点核验逻辑（R-004-31 指令 36）

### 41.1 实现

新增 `tools/endpoint_review.py`，纯函数 `review_endpoints(expected_pid, endpoints)`：

- 输入：预期专服进程号；一次完整 UDP 端点快照，每项含 `local_port`、`owning_pid`、`local_address`。
- 使用标准库 `ipaddress`；不调用系统查询、不启动进程、不包含放行逻辑。
- 输出仅三个字段：`status`、`reason`、`target_endpoints`；不含地址、PID 或原始内容。

### 41.2 判定规则

- `loopback_observed` 仅在以下条件全部满足时返回：
  - 至少一条 `local_port=37016`；
  - 所有 37016 端点的 `owning_pid` 都等于同一个预期正整数 PID；
  - 所有 37016 端点地址都是原生 IPv4 回环（127/8）或 `::1`。
- 任一目标端点出现通配、非回环或其他 PID，均拒绝。
- 无关端口只做格式校验，不充当目标证据；目标数量只统计 37016 端点。
- 端口、归属、地址格式异常或缺失、空快照、IPv4 映射 IPv6、含作用域地址均拒绝。
- 原因码固定为：`invalid_expected_pid`、`invalid_snapshot`、`empty_snapshot`、`invalid_endpoint`、`invalid_port`、`invalid_pid`、`invalid_address`、`scoped_address`、`mapped_ipv6`、`target_missing`、`pid_mismatch`、`wildcard_address`、`non_loopback_address`。

### 41.3 合成测试

`tests/test_endpoint_review.py` 共 **22** 项：

- 双栈回环（127.0.0.1 + ::1，同 PID）通过。
- 127/8 其他回环地址通过。
- 通配与回环混合、IPv6 通配、非回环地址拒绝。
- 同端口不同 PID、同端口混合 PID 拒绝。
- IPv4 映射 IPv6、作用域地址拒绝。
- 地址异常、缺失字段、非映射项、空快照、目标缺失拒绝。
- 布尔值冒充整数、端口越界/类型错误、PID 类型/范围错误拒绝。
- 无关端口的通配/其他 PID 不作为目标证据；无关端口格式异常仍拒绝快照。
- 输出仅三字段，且不包含测试 PID/地址/原始键名。
- 模块源码不含 `subprocess`、`socket`、`system`、`Popen`、启动或文件打开逻辑。

### 41.4 计数与限制

- Windows 14 个当前模块：**176/176 通过**。
- 全套 discover：**184/184 通过**，含 8 项本机未提交绑定测试。
- 仅合成输入；未读取真实系统状态、策略或日志。
- 该函数只描述所给快照，不证明进程身份、快照完整性、防火墙、持续隔离或授权；不能替代下一次受控启动的现场核验。

### 41.5 结果

- 未安装、未改系统/配置、未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器。
- 仅同步端点核验模块、合成测试、脱敏报告和交接进度。

## 42. UDP 37016 临时入站阻止方案草案（R-004-32 指令 37）

### 42.1 文档方案

新增 `docs/firewall_temp_block_plan.md`，状态为**未执行**；不触发 UAC，不修改防火墙。

- 仅创建一条 `Inbound/Block/UDP/LocalPort 37016/Profile Any` 规则，使用唯一名称和 owner 标记。
- 远程地址使用显式 CIDR，不使用 `Any`：
  - IPv4 8 个 CIDR，覆盖除 `127.0.0.0/8` 外的地址空间；
  - IPv6 128 个 CIDR（`::/128`、`::2/127` 至 `4000::/2`、`8000::/1`），覆盖除 `::1` 外的地址空间；
  - 总数固定 136，创建前校验，创建后核对完整集合。
- 创建使用 `PersistentStore`，`ActiveStore` 只读核验；不假定 ActiveStore 可写。策略存储可写性、GPO 覆盖、地址条目上限均标注为未在本机离线核实；不一致即中止并清理。
- 预检端口占用、同名规则、DisplayName 残留、配置文件可用性。
- 创建后核对两个存储中的 Direction/Action/Enabled/Profile、协议/本地端口/远端端口、程序/服务、地址、接口过滤条件。
- `finally` 覆盖部分创建、核验失败、超时；只按精确名称和 owner 标记删除本次新增对象；预检中止时 `createStarted=false`，不删除既有对象。
- 清理后轮询两个存储确认无残留；通配删除、覆盖和归属不明删除均禁止。
- 固定输出仅：`OWNER_TOKEN`、`RULE_NAME`、`PLAN_RESULT`、`PLAN_REASON`、`CLEANUP_STATUS`、`RESIDUE`。
- 文档提供进程被强制终止时的精确恢复片段；`finally` 不覆盖强制终止/断电。

### 42.2 方案长度与语法

- 主 PowerShell 代码块 **8,346** 字符（LF）；CRLF 后编码参数 **22,779** 字符，余量 **9,988**。
- 主方案与恢复片段均通过 PowerShell 语法解析，**0 错误**。
- 地址生成仅使用 .NET `BigInteger`/`IPAddress`；未执行任何防火墙 cmdlet。

### 42.3 合成验证

`tests/test_firewall_temp_block_plan.py` 共 **20** 项；纯模拟依赖位于 `tests/firewall_temp_block_sim.py`，不包含系统调用。

覆盖：

- 正常创建、核验、清理。
- 端口占用、同名冲突、残留、策略不可用。
- 部分创建后抛错、属性变化、超时。
- 清理失败、清理后残留、owner 不匹配、ActiveStore 缺失。
- 精确名称删除，无通配。
- 固定脱敏输出。
- 地址边界：IPv4 除 127/8，IPv6 除 ::1；不使用 Any。
- PowerShell 静态语法、完整启动长度、主方案/恢复片段静态约束。
- 模拟模块源码不含 `subprocess`、`socket`、`system`、`Get-Net*`、`New-Net*`、`Remove-Net*` 或 PowerShell 启动。

### 42.4 计数与限制

- Windows 15 个当前模块：**196/196 通过**。
- 全套 discover：**204/204 通过**，含 8 项本机未提交绑定测试。
- 本轮未执行真实规则创建、查询或清理；模拟结果不等于实测。
- `finally` 不能覆盖强制终止；精确恢复依赖预先输出的 token/rule name。
- 方案不启动游戏/专服，不验证真实流量、监听范围或隔离；地址条目上限和存储语义仍需审核/执行前确认。

### 42.5 结果

- 未提权、未改系统/防火墙/配置、未读真实网络状态/策略/日志、未探测、未安装、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器。
- 仅同步方案文档、合成测试、脱敏报告和交接进度。

## 43. 临时阻止方案的查询/清理/恢复修正（R-004-33 指令 38）

### 43.1 查询与清理修正

- 主方案和恢复代码块均移除 `SilentlyContinue`；规则查询改为全量查询后按精确名称/前缀筛选，UDP 查询改为全量端点后按本地端口筛选，区分确切无匹配与查询异常。
- 预检查询失败中止；清理查询失败记 `cleanup_query_failed`/`RESIDUE=unknown`，不报告无残留。
- 两个存储都检查同名规则和旧 DisplayName 标记。
- 清理只以 `PersistentStore` 中唯一、精确名称、owner 标记和全部规则属性一致的持久对象为准；`ActiveStore` 副本不证明归属，缺失不阻止清理已核实持久对象，但残留/查询失败报告未知或残留。
- 区分仅生效副本属性变化（清理已核实持久对象）与持久对象属性变化（不删除，记 `persistent_mismatch`）。
- 地址过滤条件按 IPv4/IPv6 规范化集合比较；`Any`、范围字符串、主机名等未知表示拒绝。
- 令牌在提权窗口外生成并记录；主方案和恢复均验证 `^[0-9a-f]{32}$` 后派生名称；主方案输出 `CREATE_STARTED`。
- 60 秒改为协作式超时说明，明确不能抢占阻塞 cmdlet 或覆盖强制终止。

### 43.2 长度与语法

- 主方案 **10,931** 字符（LF）；CRLF 编码参数 **29,863** 字符，余量 **2,904**。
- 令牌、主方案、恢复三个 PowerShell 代码块语法解析均 **0 错误**。
- 地址生成与规范化函数仅使用 .NET 类型，未执行真实防火墙查询。

### 43.3 PowerShell 实跑模拟

新增 `tests/test_firewall_temp_block_ps.py` **7** 项（含多个子场景）：

- 禁用模块自动加载后，只显式加载 `Microsoft.PowerShell.Utility`；所有 `Net*` 命令由纯内存函数替代，缺少任一桩即输出 `MISSING_STUB` 中止。
- 直接提取文档主方案/恢复代码块，替换令牌后在 Windows PowerShell 中执行。
- 覆盖正常、端口占用、同名冲突、残留、预检查询失败、部分创建、属性变化（仅生效副本/持久对象）、超时、清理失败、清理后残留、创建后查询失败、ActiveStore 缺失、恢复正常/仅 ActiveStore/属性不符/查询失败/删除失败/残留/令牌非法。
- 超时场景在测试副本中把 60 秒上限改为已过期并移除创建前截止检查，以进入创建后超时分支；其余正文与文档同源。

### 43.4 Python 合成测试

`tests/test_firewall_temp_block_plan.py` 共 **24** 项：

- 原有静态/地址/脱敏/无系统调用测试保留。
- 新增/修正：仅生效副本变化清理、持久对象变化不删除、预检与创建后查询失败未知、持久与生效清理语义。
- 地址规范化测试验证 `Any` 和范围字符串被拒绝，合法双栈地址规范化。

### 43.5 计数与限制

- Windows 16 个当前模块：**207/207 通过**。
- 全套 discover：**215/215 通过**，含 8 项本机未提交绑定测试。
- 所有 PowerShell 执行均在禁用自动加载、纯内存桩环境；不代表真实 `NetSecurity`/`Get-NetUDPEndpoint`/策略存储实测。
- 真实地址条目上限、PersistentStore 可写性、GPO 覆盖、ActiveStore 同步、强制终止恢复仍未验证；执行需 Codex 另发指令。
- 一次授权仍保留，未消耗。

### 43.6 结果

- 未提权、未触及真实网络状态/策略/日志、未改系统/防火墙/配置、未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器。
- 仅同步方案文档、合成/桩测试、脱敏报告和交接进度。

## 44. 创建尝试记录、清理归属与区间地址核验修正（R-004-34 指令 39）

### 44.1 创建尝试记录与输入传递

- 普通权限准备步骤生成并验证 32 位小写 token，在仓库外临时目录写入绑定 token 的 `READY` 记录并读回确认，再设置 `PP_OWNER_TOKEN`、`PP_ATTEMPT_RECORD` 环境变量；不把 token 拼入脚本文本，真实标识不进入仓库。
- 主方案重新验证 token/记录路径/`READY` 内容；调用 `New-NetFirewallRule` 前先写入 `ATTEMPTED` 并读回确认，写入失败则不创建。
- 恢复默认只读；缺失记录、伪造格式、不同 token、状态不是 `ATTEMPTED` 或无法确认时不删除，即使对象匹配。仅 `PP_RECOVERY_APPLY=1` 且全部核验通过时精确删除。

### 44.2 清理查询与归属

- `finally` 分开查询 `PersistentStore` 与 `ActiveStore`：持久查询失败不删除；生效查询失败不丢弃已读持久结果，仍只在持久对象唯一、精确名称/owner/全部属性一致时清理，并在双存储复核不完整时记 `residue_query_failed`/unknown。
- 模拟断言删除次数和目标：仅 ActiveStore 读取异常删除 **1** 次且目标为本次规则；持久读取异常删除 **0** 次；恢复各分支删除次数与目标均核对。
- 仅生效副本问题仍清理已核实持久对象；持久对象问题不删除。成功还要求 ActiveStore `PrimaryStatus=OK`、`EnforcementStatus=Full`，且配置 profile 允许本地规则（`AllowLocalFirewallRules`、`AllowLocalPolicyMerge`）；否则 `effective_not_confirmed`/`policy_unavailable`，但仍清理本次持久对象。策略状态不等于实际流量验证。

### 44.3 地址集合

- 主方案与恢复统一把 RemoteAddress 解析为 IPv4/IPv6 闭区间，按地址族合并后比较。
- 等价范围（如 `0.0.0.0-95.255.255.255`）、拆分前缀（如 `0.0.0.0/2` 拆成两个 `/3`）、IPv6 范围与拆分可通过；回环越界、缺口、`Any`、主机名/未知格式拒绝。
- PowerShell 测试直接验证上述边界。

### 44.4 长度与语法

- 主方案 14,259 字符；明文 `-Command` 完整长度 14,341，距 32,767 上限 18,426。
- 编码形式 38,955 超过上限，**不采用编码启动**；执行需使用明文粘贴/参数化调用并由 Codex 单独确认方式。
- 三个 Windows PowerShell 代码块语法解析 0 错误。

### 44.5 桩模拟测试

- `tests/test_firewall_temp_block_plan.py` **24** 项；`tests/test_firewall_temp_block_ps.py` **9** 项（多子场景）。
- 桩模拟保持禁用自动加载、显式按需加载核心 Utility、所有 Net* 命令替换为内存函数；缺桩测试输出 `MISSING_STUB` 并中止。
- 覆盖记录缺失/伪造/token 不同/未尝试、主方案正常/端口占用/同名/残留/查询失败/本地规则不允许、仅生效副本失败/持久失败/生效未确认、部分创建、超时、清理失败/残留、仅 ActiveStore 读取失败、持久读取失败、恢复默认只读/应用删除/仅生效/属性不符/查询失败/删除失败/残留/ActiveStore 查询失败。
- 超时分支仍在测试副本中移除创建前截止检查并令上限过期，以进入创建后超时；其余正文同源。

### 44.6 计数与限制

- Windows 16 个跟踪模块：**209/209 通过**。
- 全套 discover：**217/217 通过**，含 8 项本机未提交绑定测试。
- 仅纯内存桩，不代表真实 `NetSecurity`、UDP 端点、策略存储或 GPO 实测；真实地址返回表示、条目上限、生效状态字段及强制终止仍待未来授权验证。
- 一次授权保留未用；未提权、未触及真实网络/策略/日志、未改系统/配置、未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器。

### 44.7 结果

- 仅同步方案文档、合成/桩测试、脱敏报告和交接进度；等待 R-004-35。

## 45. 固定记录目录、启动构造与属性核验修正（R-004-35 指令 40）

### 45.1 编号与尝试记录

- 移除任意记录路径输入和原地覆盖；普通端只生成并保留随机编号。
- 主方案仅接收单个 `-AttemptId`；大小写敏感、绝对首尾校验 `\A[0-9a-f]{32}\z`。
- 固定记录目录为 `C:\ProgramData\ProjectPilot\TempBlockAttempts`；检查目录存在且非重解析点，文件由编号派生。
- 创建规则前使用 `FileMode::CreateNew` 排他创建 `<ID>.attempt`，写入 `PP_TEMP_BLOCK_ATTEMPT_V1|ID=<ID>|STATE=ATTEMPTED`，刷新并读回一致、文件非重解析后才允许创建；文件已存在/失败/不一致即中止，绝不覆盖。
- 恢复使用同一固定目录和同源记录；`-Apply` 是脚本参数且默认只读，不读取环境删除开关；缺少/伪造/编号不同/状态不符均不删除。
- 测试只在隔离临时目录使用假编号读写记录文件，不写真实系统目录；此前的“纯内存”表述已修正为“桩为内存对象，记录与启动桩确有临时文件读写”。

### 45.2 离线启动构造

- 固定已审核正文路径 `C:\ProgramData\ProjectPilot\TempBlock\reviewed_plan.ps1`；普通端读取固定正文构造 `-Command` 文本，仅把经严格校验的编号作为 `-AttemptId` 传入。
- 不依赖环境变量继承、`cmd.exe` 或手动粘贴；不使用被策略拦截的 `-File` 执行。
- 普通权限子进程测试使用临时桩正文（不执行真实提权或策略命令），验证参数引用、完整长度、stdout 结果可读、异常退出码 7 后编号仍可找回；提权 `Start-Process -Verb RunAs` 行仅注释保留，测试未执行。
- 主方案明文 `-Command` 完整长度约 14,972，余量 17,795；编码形式 39,735 超限，仅使用明文构造。

### 45.3 Profile 属性核验

- 只检查有依据的 profile 属性 `AllowLocalFirewallRules`，要求存在且为布尔 `True`；缺失、`False`、`NotConfigured` 或字符串均记 `policy_unavailable`，不报成功。
- `AllowLocalPolicyMerge` 是策略/GPO 名称；本轮未找到其与 `Get-NetFirewallProfile` 属性的直接一一对应证据，标为【未知】，不再让桩凭空同时提供两字段。
- 生效规则 `PrimaryStatus=OK`、`EnforcementStatus=Full` 缺失/不满足时仍清理本次持久对象但报 `effective_not_confirmed`；策略状态不等于实际流量验证。
- 测试覆盖标准对象、属性缺失、`False`、`NotConfigured` 及生效未确认。

### 45.4 计数与限制

- 主方案 14,890 字符；三个 PowerShell 代码块语法解析 0 错误。
- Windows 17 个跟踪模块：**215/215 通过**；discover **223/223 通过**（含 8 项本机未提交绑定测试）。
- 测试使用临时目录/文件与纯内存桩，均未调用真实策略、网络或提权命令；不代表真实 `Get-NetFirewallProfile`、策略存储或 GPO 实测。
- 一次授权仍保留未用；未提权、未查询真实网络/策略/日志、未改系统/配置、未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器。

### 45.5 结果

- 仅同步方案文档、测试、脱敏报告和交接进度；等待 R-004-36。

## 46. 启动结果回收与属性类型核验（R-004-36 指令 41）

### 46.1 启动构造与结果回收

- `New-PPCommandText` 统一构造多行 `-Command` 文本；正文从锁定提交的第二个 PowerShell 代码块提取，归一 LF/去首尾空白后校验 SHA256，不匹配不启动；不再信任固定路径脚本正文，不放置真实脚本。
- `Get-PPOutcomeCode` 只读取固定结果文件和子进程退出码，不依赖提权窗口 stdout：`0` 表示验证通过且无残留；`2` 表示中止且无残留；`3` 表示残留/未知/结果缺失/意外退出码/不一致（包括退出码 0 但结果不符）。
- 测试通过 `Start-Process` 运行无害桩（不联网、不调用策略），使用有效随机编号、多行正文、单双引号和等长填充；父进程保留原编号并等待退出，覆盖正常（0）、中止无残留（2）、异常退出（3）、结果缺失（3）、退出码 0 但结果不符（3）。
- 固定记录目录 `C:\ProgramData\ProjectPilot\TempBlockAttempts` 的可信前提是预先创建、ACL 受控、祖先非重解析；缺失/祖先重解析/权限不明即停止，不创建系统目录。
- 此前 `-File` 被拦截的证据是普通权限子进程执行策略拒绝的 `UnauthorizedAccess`；未来若 `-Command`/受限语言仍被策略阻止，列为阻塞，不重试、不绕过。

### 46.2 Profile 属性类型

- 无官方资料链接或已有脱敏实测证据证明 `AllowLocalFirewallRules` 的实际返回类型；布尔桩不足以证明。
- 方案接受布尔 `True` 或类型名可识别为 `GpoBoolean` 且值为 `True`；拒绝 `False`、`NotConfigured`、字符串 `True` 等未知类型；缺失同样不报成功。
- PowerShell 测试覆盖布尔 True、GpoBoolean True/False/NotConfigured、属性缺失、字符串 True 未知类型；只有前两种允许，未确认时 `policy_unavailable`。
- 更正第 45 节“标准/缺失/False/NotConfigured”的表述：其证据仅是桩对象，不能证明真实 NetSecurity 返回类型；真实类型仍为【未知】。

### 46.3 长度与计数

- 主方案 15,653 字符；明文 `-Command` 完整 15,735，余量 17,032；编码形式 41,771 超限不采用；三个代码块语法解析 0 错误。
- Windows 17 个跟踪模块：**215/215 通过**；discover **223/223 通过**（含 8 项本机未提交绑定测试）。
- 测试使用临时目录/文件、无害桩与纯内存桩；未触发 UAC、未查询真实网络/策略/日志、未改系统/配置、未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器；一次授权保留。

### 46.4 结果

- 仅同步方案、隔离测试、脱敏报告与交接进度；等待 R-004-37。

## 47. 退出码链路与结果文件移除（R-004-37 指令 42）

### 47.1 固定退出码与结果文件

- 删除 `.result` 文件读写；主方案不再写结果文件，父进程不依赖提权窗口 stdout。
- 父/子共用固定非零退出码：`20` 表示确实尝试创建、验证通过、已清理且双存储复核无残留；`21` 表示中止且已确认无残留；`22` 表示残留或未知。
- 主方案正文末尾显式 `exit $exitCode`；无效编号等早退路径不再提前 `return`，而是进入统一的保守结果/清理流程；`finally` 清理前不退出。
- 启动构造的 `Get-PPOutcomeCode` 只接受 20/21/22；`0`、异常值、其他值、无结果均按 `22` 处理。
- 保留原编号与独立尝试记录；不再产生额外 `.result` 文件。

### 47.2 同源父子链实测（普通权限、内存桩）

- PowerShell 测试改为在普通权限子进程中运行**文档同源主正文**（配内存 Net* 桩、临时记录目录），父进程用 `Start-Process` 等待退出并映射退出码；不再由短桩自行写死预期结果。
- 覆盖：正常 20；端口/同名/残留/部分创建/属性变化/生效未确认/超时等中止无残留 21；查询失败、持久对象变化、清理失败/残留、ActiveStore/持久读取异常 22；目录不可用等中止路径；异常退出与默认 0 在 `Get-PPOutcomeCode` 测试中均判 22。
- 缺桩测试仍返回 3 并输出 `MISSING_STUB`；记录目录正常时只含 `<ID>.attempt`，无 `.result` 等额外文件。
- 第 46 节“测试已覆盖主正文退出码”的表述已更正：上一版短桩退出码不能替代主正文；本版由主正文自身 `exit` 和真实 `Start-Process` 父子链验证。

### 47.3 路径脱敏与长度

- 文档启动块移除用户绝对路径，改用 `git rev-parse --show-toplevel` 从已核对工作副本定位仓库。
- 新增脱敏回归检查：新方案和新增测试不得包含 `C:/Users/<user>` 类绝对用户路径；历史报告不改写。
- 主方案 15,789 字符；明文 `-Command` 完整 15,871，余量 16,896；编码形式超限不采用；三个代码块语法 0 错误。
- Windows 17 个跟踪模块：**213/213 通过**；discover **221/221 通过**（含 8 项本机未提交绑定测试）。

### 47.4 限制

- 固定记录目录的可信性、真实 `AllowLocalFirewallRules` 返回类型、真实策略存储/GPO 行为、真实执行策略限制仍是未验证前提。
- 本轮未触发 UAC，未查询真实网络/策略/日志，未改系统/配置，未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器；一次授权保留。
- 仅同步方案文档、隔离测试、脱敏报告与交接进度；等待 R-004-38。

## 48. 固定记录目录执行前只读核对（R-004-38 指令 43）

### 48.1 核对结果：缺失，停止

- 仅在普通权限下从根开始逐级核对固定记录目录的直接路径，共四个层级。
- 第 1、2 层存在、为目录且非重解析点。
- 第 3 层返回 `ItemNotFoundException`（缺失）；按指令立即停止，不检查更深层、不遍历目录内容。
- 固定记录目录及其直接父目录不存在；因此无法核对目录及祖先是否阻止普通用户替换目录或写入记录，权限结论标为**未知**。
- 未创建目录、未写入试探文件、未修改权限、未改用其他目录、未跟随链接。

### 48.2 脱敏与边界

- 仅记录结论/原因码；不上传路径、ACL、账号或标识。
- 未触发 UAC，未读取真实防火墙策略、网络状态或游戏日志，未修改系统/配置，未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器。
- 一次防火墙授权继续保留；目录缺失只回报，不要求用户现在操作。
- 仓库测试保持 17 个跟踪模块 **213/213**、discover **221/221**。

### 48.3 结果

- 仅更新脱敏报告与交接进度；等待 R-004-39。

## 49. 任务 004 暂停登记（R-004-39 指令 44）

### 49.1 结论

- 第 48 节记录目录只读核对通过审核：直接父目录缺失，目标目录不可用，权限未验证，按要求停止正确。
- 原一次防火墙授权未使用，且不涵盖新建系统目录。
- 任务 004 自本次登记起暂停，不再重复模拟、不再检查本机或重试。

### 49.2 等待用户授权的事项

- 等待用户授权创建专用父目录与恢复记录子目录，并仅限制新目录权限。
- 授权须由用户确认；后续恢复须待 Codex 另发指令。Codex 统一通知用户，本端不重复提醒。

### 49.3 边界与结果

- 本条未授权且未执行创建、改权限、换路径、再次检查本机、提权、操作防火墙、部署、启动游戏或专服、采集、训练或操作浏览器。
- 未触发 UAC，未读取真实策略/网络/日志，未修改系统/配置。
- 仅更新脱敏报告与交接；以 `R-004-40`、`received 44`、`state blocked` 同步后停止，不再轮询。

## 50. 用户授权与目录前提建立（R-004-41 checkpoint 3，2026-12-15）

### 50.1 授权与范围

- 用户表示本机为自有、授权按项目需要自主修改（“需要改就改”）；记录 D-019，保留本地-only、不影响他人、操作可记录可恢复前提。
- 首次适用：按 R-004-40 建立专用父目录与固定记录子目录，仅限制新目录权限；不修改现有目录或系统设置。

### 50.2 执行与复核

- 普通权限先只读核对：`C:\` 与 `C:\ProgramData` 为目录、非重解析、无链接；目标目录不存在。
- 经用户确认 UAC 运行一次提权 Windows PowerShell（编码命令，不落脚本文件）：复核祖先与目标不存在后，仅新建专用父目录与记录子目录。
- 仅对两个新目录执行：移除继承、DACL 仅保留 `NT AUTHORITY\SYSTEM` 与 `BUILTIN\Administrators` 完全控制（容器/对象继承）、所有者设为 `BUILTIN\Administrators`；未修改 `C:\ProgramData` 或其他现有目录权限。
- 第二次提权只读复核（退出码 0）：两个目录均为目录、非重解析、无链接；所有者/DACL/继承保护符合预期；记录子目录为空，父目录仅含记录子目录；普通权限读取记录子目录返回 Access denied。
- 目录路径沿用已审核方案固定路径；报告不记录账号或个人标识。

### 50.3 结果与未做事项

- 目录前提已具备；R-004-40 中原“目录缺失”阻塞原因已由用户直接授权解除，防火墙/临时阻止验证仍未执行。
- 未创建或修改任何防火墙规则，原一次临时阻止授权仍未使用；未启动游戏或专服、未部署、未读真实策略/日志、未采集、未训练、未操作浏览器。
- 报告：`reports/004_observation.md` 本节、`PROGRESS.md`、`HANDOFF.md`。

## 51. 首次真实临时阻止验证与残留清理（R-004-41 checkpoint 4，2026-12-15）

### 51.1 执行与结果

- 用户按 D-019 授权本机自主修改；固定记录目录已按第 50 节建立并复核。锁定提交 `9232758698c80c0064eb15ca8d8fad815bb4624c`，主正文归一 LF/去首尾空白后长度 15,428，SHA256 `97e46aad8679e68e49db85984d2fbc5bcbc2d2f1752cca78d4bd5683fb690dd2`；启动前校验一致（SHA_OK=true）。
- 生成随机尝试编号 `b24910cae0f441aeb934f9da1360568d`；在普通权限构造 `-Command` 文本，仅对子进程请求一次 UAC，子进程使用固定记录目录。
- 子进程退出码 **22**，父进程映射 OUTCOME=**22**（残留或未知），按规定立即进入核验。

### 51.2 根因定位（真实系统返回与离线假设差异）

- 以锁定文档的恢复块默认只读复核（提权）返回 `RECOVERY_RESULT=rule_mismatch`。
- 通过提权只读诊断确认：PersistentStore 与 ActiveStore 各有 1 条本次精确名称/DisplayName/Description 规则；基本字段（Inbound/Block/UDP/37016/Any/Enabled）匹配，两个差异导致形状校验失败：
  1. 实际 IPv4 `RemoteAddress` 返回 `network/subnetmask` 形式（如 `0.0.0.0/192.0.0.0`，对应 `0.0.0.0/2`），而非 `前缀长度` 形式；离线 `Get-PPIntervals` 只接受数字前缀，解析失败导致主方案把持久对象判为 `persistent_mismatch`、清理拒绝删除，从而退出 22。
  2. ActiveStore 返回 `PrimaryStatus=OK`、`EnforcementStatus=NotApplicable`，而离线方案要求 `Full`；此项会在形状修复后继续导致 `effective_not_confirmed`。
- 结论：清理安全策略（归属不明/形状不符不删除）按设计生效，未误删；但离线解析/状态判断不完整，需要修复并补回归后再重新锁定验证。

### 51.3 精确清理与复核

- 另行提权运行一次性精确清理（不写入项目脚本文件）：先严格核对精确 Name、Description=owner 标记、Direction=Inbound、Action=Block、Enabled=True、Profile=Any，并确认两存储中前缀匹配的临时规则各仅 1 条；随后仅按精确 Name 从 PersistentStore 删除。
- 清理后两存储按精确 Name 与 DisplayName 前缀复核均为 0 条；输出 `CLEANUP_RESULT=no_residue`，清理进程退出码 0。无已知临时防火墙规则残留。
- 固定记录目录中保留本次 `ATTEMPTED` 尝试记录作为审计/恢复依据，未删除；无其他新增文件。
- 未修改已有规则、默认策略、出站规则或接口；未启动游戏或专服、未探测网络、未读取游戏日志、未采集、未训练、未操作浏览器。

### 51.4 后续

- 修复计划：`Get-PPIntervals` 增加 IPv4 点分十进制掩码形式（校验连续 1 后 0 并转换为前缀长度）；按实测重新定义生效状态接受条件（至少接受 `PrimaryStatus=OK` 且 `EnforcementStatus` 为 `Full` 或 `NotApplicable`，并记录证据）；补充单元/桩测试覆盖真实掩码表示与 `NotApplicable`；重新计算长度/语法/SHA256 并在新锁定提交上再次验证。

## 52. 第 46 条审查后的严格掩码与生效条件修复（checkpoint 5，2026-12-15）

### 52.1 审查纠正与范围

- Codex 第 46 条审查否决 §51.4 将 `EnforcementStatus=NotApplicable` 当成功的草案（本地未推送草案曾尝试接受 `Full` 或 `NotApplicable`）；按审查意见纠正为：**保持 `PrimaryStatus=OK` 且 `EnforcementStatus=Full` 及全部原条件才可能返回 20**；未知、空值、`NotApplicable` 均不得成功。即使返回 20 也不代表网络隔离实测通过。
- 最高优先级暂停：R-004-40 真实操作及依赖隔离的运行已暂停并保留 hold；第 51 节所述一次验证授权已使用，不再提权重试、改规则、启动游戏/专服、部署、采集或训练；保留审计记录。其他 Phase 2 离线工作照常推进。

### 52.2 修复内容

- 主方案与恢复块同步修改 `Get-PPIntervals`（两段 helper 代码逐字一致，新增测试断言）：IPv4 点分掩码仅接受严格四段、每段 `0..255`、无前导零、连续 1 后连续 0、且主机位为 0 的规范形式；非连续掩码、越界值、歧义/少段/前导零、主机位非零（会扩大/歪曲原范围）均拒绝。`/0` 与 `/32` 规范形式可解析为等价区间，IPv6 仍按数字前缀/范围解析。保留数字前缀、闭区间与 `Any`/未知格式拒绝逻辑。
- 失败验证仍走严格归属与完整形状校验后的清理：`Test-PPRuleShape` 不放宽任何归属/属性/地址集合匹配条件；不匹配就不删除并报告未知/残留。
- 文档更新：过时的“待执行”描述改为真实操作暂停/一次授权已用；明确首次真实验证自动清理失败及人工恢复校验差异——首次自动清理因旧解析器不识别 IPv4 点分掩码而失败（返回 22），随后一次性提权脚本按精确名称、owner 标记、基本字段及两存储显示名前缀唯一性核对后删除并复核双存储为空；该人工清理未执行恢复块完整地址集合形状校验，与恢复块默认只读返回 `rule_mismatch` 不等价；恢复块 `-Apply` 执行前须经 Codex 审查。记录目录保留 1 条 `ATTEMPTED` 审计记录。

### 52.3 回归测试

- `tests/test_firewall_temp_block_plan.py`：新增/扩展掩码用例覆盖等价 CIDR、`/0`、`/32`、非连续、主机位非零（范围扩大/歧义）、越界、少段、前导零拒绝；新增主/恢复地址 helper 一致性检查；静态契约要求 `EnforcementStatus -ne 'Full'` 且主块不含 `NotApplicable`；既有归属错误清理测试保留。plan **28/28** 通过。
- `tests/test_firewall_temp_block_ps.py`：桩支持 `MaskAddresses`（将 IPv4 地址以真实点分掩码形式返回）与 `ActiveNotApplicable`；用例覆盖：掩码形式 + `Full` 正对照返回 **20**；掩码形式 + `NotApplicable` 形状校验通过、生效未确认、清理成功且双存储为空返回 **21**；`RemoveFail` 或 `ResidueAfterRemove` 返回 **22**；记录目录仅含 `.attempt`。PS **10/10** 通过。
- 长度/语法：主方案正文 **15,995** 字符（阈值 <16,000）；明文完整命令 **16,077**，余量 **16,690**；三个 PowerShell 代码块语法解析通过。
- 全套跟踪测试：Windows 17 个跟踪模块 **226/226 通过**（约 89 秒），无弹窗。

### 52.4 结果与下一步

- 本轮仅离线修改方案文档与测试；未创建/修改真实防火墙规则、未提权、未启动游戏/专服、未采集/训练、未读真实日志；无已知临时规则残留。
- 下一步：提交推送本次修复与证据，等待 Codex 审核（重新锁定前须审查）；下一次真实操作另行确认，不空等，继续无依赖的离线工作。

## 53. R-004-42 指令 51 受监督一次临时阻止验证结果（checkpoint 1，2026-12-15）

### 53.1 授权、旧记录与锁定版本

- 用户已回复“开始”，确认解除 R-004-40 暂停并启动 Phase 2 真实环境验证；本轮第一项新授权仅一次本机 UDP 37016 临时外部入站阻止规则创建、核验与立即清理；不是隔离验收。
- 旧尝试记录保留：checkpoint 4 第一次验证（尝试编号 `b24910cae0f441aeb934f9da1360568d`）返回 22，后按精确名称/owner 清理并复核双存储为空；旧 `ATTEMPTED` 审计记录保留，原尝试已用完，本次不复用旧编号/旧授权。
- 安全同步远端 `596abb2`，`communication/STOP.md` 不存在；按信箱 `check R-004-42`/`ack`（回执 `58caf6b`）领取并转 active；执行前再次 `check R-004-42` 无新指令、无 STOP。
- 锁定提交 `3d4379572e12f5bf7abdb17f354d729ca64cb4fd` 的 `docs/firewall_temp_block_plan.md`：3 个 PowerShell 代码块、无 BOM、语法解析 0 错误；第 2 块主正文按文档 LF、Trim、UTF-8 编码，长度 **15,995**，SHA256 **3827fc7be68965b7b68259e61e63498b625c5faeab79c86b11b77ea0998586f3**，与指令指定一致；未修改正文或放宽 Full。
- 生成全新尝试编号 `76e310c3276244de8b0a9c1bf9f4c49b`，在 `.pilot-local/firewall-attempts/` 独占登记锁定提交、哈希与状态。

### 53.2 普通权限预检

- 固定目录父链：`C:\`、`C:\ProgramData`、专用父目录均为目录且非重解析；固定记录子目录在普通权限下返回 `UnauthorizedAccessException`（ACL 限制普通用户访问；其创建与 ACL 已在 checkpoint 3 提权复核为仅 SYSTEM/Administrators 完全控制、owner Administrators；本次未修改权限/旧记录/其他规则）。
- 进程与端口：未发现 `Titanfall2`/`NorthstarLauncher`/`r2ds` 进程（计数 0）；`Get-NetUDPEndpoint` 查询成功且本地端口 37016 计数 0；`netstat -ano -p UDP` 匹配 :37016 为 0。
- 旧尝试记录检查：本地保留旧失败与清理记录；受保护目录内旧记录保留未改；新编号与旧记录不同且本地已登记；受保护目录当前内容在普通权限下不可枚举（unknown，未追加提权）。

### 53.3 执行结果与可核实/未知项

- 仅发起一次 Windows PowerShell UAC，由用户本人确认；子进程使用锁定主块和固定 `-Command` 启动构造，父进程等待退出。
- 可核实结果：父进程输出 `SHA_OK=true`、`BODY_LEN=15995`、`CHILD_EXIT=21`、`OUTCOME=21`。
- 按锁定脚本约定：退出码 21 表示中止且已确认清理（不是成功 20；不是可能残留的 22 或其他异常）。**未捕获提权子进程的固定输出字段**，因此具体中止原因、`createStarted`、生效判据是否实际执行、固定清理字段等均**未知**；不得仅根据退出码 21 推断为 `effective_not_confirmed`/`NotApplicable` 等原因。
- 清理/生效证据：根据锁定脚本的退出码 21 契约，清理状态为已确认清理且残留为 false；但本机未另行提权复核双存储（遵守不追加提权/不手删/不执行 `-Apply` 约束），独立真实策略级清理证据为未复核/未知。未发现疑似残留告警；若 Codex 需要独立复核，应另行授权。
- 未重复执行、未重试、未追加提权、未手删规则、未执行恢复 `-Apply`；未修改默认策略、既有规则、接口或出站。

### 53.4 结论与状态

- 本次未达到成功结果（不是退出 20），按指令恢复 R-004-40 hold 并将 R-004-42 标记 blocked；不做“成功后”的离线隔离方案评估，不重复操作，等待 Codex 复核。
- 尚未证明实际隔离；未部署、未启动游戏或专服、未读取真实日志、未采集、未训练、未操作浏览器。
