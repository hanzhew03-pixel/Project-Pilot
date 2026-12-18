# 071 · 客户端开场/离舰状态门控与 V3 汇总校验（R-004-92 指令 109）

```pilot-json
{
  "request": "R-004-92", "instruction": 109, "checkpoint": 1,
  "revision": "194c27d91eceaa686cf54486b4232cc4f3b3ae26",
  "kind": "check", "samples": 0, "independent": false,
  "tests": [58, 58], "issue": "none", "errors": {}
}
```

- **日期**：2026-12-19。
- **范围与边界**：仅 Windows 离线验证与仓库内不可加载文本草案。未启动游戏、专服或启动器，未部署，未发送输入，未训练，未安装或改系统，未读取真实日志或私密数据，未连接公共服务器。保留 D-049 控制台唯一进出、外部单调时钟与 250 ms 保护要求、全部 holds（`R-004-40`、`R-004-60`）及原阻塞 `R-004-61`/`R-004-78`/`R-004-85`；067 退出异常仍按 D-050 暂不排查。**无实测样本（samples=0）**；所有新数值来自合成测试、静态检查或源码核对。

## 1. 复测 45 项与 070 原始跨度反例

- **要求复测**：`python -B -m unittest tests.test_observation_rate tests.test_maintenance tests.test_observation_freshness tests.test_client_probe_draft tests.test_client_probe_revision` → **45/45 通过**，退出 0（内部 0.034 s，进程 0.208 s）。
- **新增 V3 专项**：`tests/test_client_probe_state_revision.py` **13/13 通过**；合并全部相关模块共 **58/58 通过**（内部 0.068 s，进程 0.318 s）。全部为离线合成/静态/参考模型检查，未编译或运行 Squirrel。
- **复核审核修正（V2）**：070 原默认成功样本有 198 个正间隔、2 个零间隔、最大原始间隔 0.1，首末 1→21 的跨度 20 超过 198×0.1=19.8，原解析器却接受完成。修正后的 `tools/client_probe_summary.py` 增加原始跨度/极值一致性 `_check_span`（按打印的百万分之一原始单位、六位小数舍入和单精度容差），默认样本改为 `time_last=20.8`。本机独立冒烟：
  - `time_last=21.0` 的旧样本 → 拒绝，`raw span incompatible with interval extrema`；
  - 修正后 `time_last=20.8` → 接受且 `complete=true`；
  - 45 项复测全部通过，确认修正有效。V3 解析器复用同一 `_check_span` 并补充新协议字段校验。

## 2. Northstar v1.31.16 经典模式开场/离舰证据与 API 适用范围

- **版本核对**：本机 `Northstar.Client`、`Northstar.CustomServers` 的 `mod.json` 均为 `1.31.16`；以下 6 个本机脚本与 GitHub tag `v1.31.16` 原始字节一致（SHA-256 前缀）：`cl_gamestate.gnut` `a711102f38bb`、`_classic_mp_dropship_intro.gnut` `854192b4f4c9`、`_classic_mp.nut` `8f87bcf43bde`、`_gamestate_mp.nut` `7c1ea7bf02d6`、`_utility_shared.nut` `58ab70867997`、`_anim.gnut` `85e9378c4caa`。
  - 上游脚本根：`https://github.com/R2Northstar/Northstar/blob/v1.31.16/mods/`（`Northstar.CustomServers/mod/scripts/vscripts/...`、`Northstar.Client/mod/scripts/vscripts/...`）；文档：`https://docs.northstar.tf/Modding/reference/respawn/entities/`、`.../squirrel/async/`。均于 2026-12-19 核对。

### 2.1 服务端经典降落舱开场与状态切换（源码事实）

| 事实 | 位置（Northstar v1.31.16） |
|---|---|
| 默认经典非 FFA 等级开场设为 `ClassicMP_DefaultDropshipIntro_Setup`，长度 `DROPSHIP_INTRO_LENGTH = 15.0` | `_classic_mp.nut:42-49`、`_classic_mp_dropship_intro.gnut:34` |
| 模式在 `GameStateEnter(Prematch)` 与客户端连接时把玩家放入运输舰；`OnPrematchStart` 等实体加载后记录开场开始并生成/放入运输舰 | `_classic_mp_dropship_intro.gnut:44-48,50-72,125-136,147-183` |
| 出生入舰调用 `FirstPersonSequence`，其通用序列实现只在 `player.GetParent() != ent` 时调用 `player.SetParent(ent, tag, ...)`；因此开场阶段玩家父实体为运输舰（源码推断） | `_classic_mp_dropship_intro.gnut:185-248`、`_anim.gnut:1162-1180` |
| `EndIntroWhenFinished` 等待 15 秒后调用 `ClassicMP_OnIntroFinished`；后者打印 `intro finished!` 并 `SetGameState(eGameState.Playing)` | `_classic_mp_dropship_intro.gnut:138-145`、`_classic_mp.nut:97-101` |
| `GameStateEnter_Prematch` 在非 classic 且未强制尝试时直接 `thread StartGameWithoutClassicMP`，后者可 `SetGameState(Playing)` 而**没有 Prematch 开场流程**；故“只见 Playing”不能证明经典开场结束 | `_gamestate_mp.nut:360-370,381-402` |
| 换边/回合结束等路径可再次 `SetGameState(Prematch)`/返回 PickLoadout；同一客户端运行中再次进入开场并非不可能 | `_gamestate_mp.nut:576-581,685-688` |
| 玩家离舰：`PlayerJumpsFromDropship` 在着陆前调用 `player.ClearParent()`，随后等待接地的循环（`!IsOnGround && !IsWallRunning && !IsWallHanging`） | `_classic_mp_dropship_intro.gnut:250-277`（`ClearParent` 在 270，等待在 276-277） |
| 服务端 `SetGameState` 写入服务器变量 `gameState` 并触发 `GameStateChanged` 信号 | `_gamestate_mp.nut:147-155` |

- **客户端状态读取上下文**：`cl_gamestate.gnut:85` 在客户端注册 `RegisterServerVarChangeCallback("gameState", ClGameState_Changed)`；`205-235` 的 `ClGameState_Think` 对 `GetGameState()` 分支包含 `WaitingForPlayers`、`PickLoadout`、`Prematch`、`Playing`、`SwitchingSides`、`Postmatch`；`614-624` 的 `ClGameState_Changed` 依当前状态分派进入回调；`345` 也在客户端用 `Prematch`/`Playing`。因此 `GetGameState()` 与 `eGameState.*` 比较在客户端脚本有直接上游调用依据；但客户端收到 `gameState` 更新的同步时延【未知】。
- **父实体与 `IsDropship` 客户端上下文**：`cl_gamestate.gnut:491-503` 在客户端脚本用 `teamPlayer.GetParent()` 取得 `playerParent`，`playerParent != null && IsDropship(playerParent)` 判定在运输舰内（原脚本未先 `IsValid(parent)`；本草案补上）。`GetParent()` 是文档 Entities Shared 的共享实体方法（`cl_player.gnut:143`、`cl_gamestate.gnut:500` 客户端调用）。`IsDropship(entity)` 定义在 `_utility_shared.nut:3561-3571`：SERVER 分支看 `GetClassName()=="npc_dropship"`；CLIENT 分支先 `!ent.IsNPC()` 返回 false，否则看 `GetClassName()` 或 `GetSignifierName()=="npc_dropship"`。因此客户端调用 `IsDropship` 有定义及 `cl_gamestate.gnut:501` 调用依据；但实际经典对局中客户端父实体何时变为运输舰/何时清空【未知，未实测】。
- **经典模式限定**：`GetClassicMPMode()` 定义在服务端脚本 `_classic_mp.nut:129-132`（读取 playlist var `classic_mp` 默认 1），未发现本项目所核对客户端脚本对该函数的调用，故**不**在草案中调用它或编造客户端模式 API。草案以客户端可见的 `Prematch → 运输舰父实体 → Playing → 脱离运输舰` 证据链限定经典降落舱路径；若其他模式碰巧产生同状态/父实体轨迹，客户端无法仅凭这些 API 区分，列为限制。
- **语义边界**：上述均为源码/文档核对与【源码推断】，不能证明客户端状态同步时延、普通铁驭任意阶段可读性、服务器运动状态更新率或 20 Hz 新状态；`gameState` 切换只是状态门控证据，**不是运动/源状态更新标记**。

## 3. 修订草案 0.1.2（V3）与离线解析器

- **版本保留**：`northstar/drafts/client_probe_0.1.0/` 与 `0.1.1/` 原样保留；新增仅 `northstar/drafts/client_probe_0.1.2/mod.json.txt`、`northstar/drafts/client_probe_0.1.2/pp_client_probe.gnut.txt`（仅 `.txt`、不在 mods、无可加载 `mod.json`/`mod/`）。清单 Version `0.1.2`、`RunOn: "CLIENT && MP && !LOBBY"`、`ClientCallback.After: PP_ClientProbe_Init`、`Destroy: PP_ClientProbe_Destroy`，无命令/ConVars/写操作；未部署。
- **API 范围**：复用 069 已核实 API，并新增已在上游客户端有调用/定义依据的 `GetGameState`、`eGameState` 比较、`player.GetParent()`、`IsDropship(entity)`（调用前检查 `IsValid(parent)` 与角色条件）；`IsDropship` 只对非空且 `IsValid` 的父实体调用；未调用 `GetClassicMPMode` 等无客户端依据接口，未虚构调用。
- **等待阶段状态机与离舰门控**：
  1. 每轮 `WaitFrame` 后 `wait_wakes += 1`，超过 `4096` → `wait_budget`。先查地图必须 `mp_angel_city`（否则 `map_mismatch`）。
  2. `GetGameState()`：`Prematch` 时若本轮已见 `Playing` → `reentered_prematch`，否则置 `saw_prematch`；`Playing` 时若未置 `saw_playing`，必须已有 `saw_prematch`（否则 `prematch_missing`）和 `saw_dropship`（否则 `dropship_not_seen`），再置 `saw_playing`；`WaitingForPlayers`/`PickLoadout` 仅允许在尚未见 `Prematch`/`Playing` 的初始准备期，否则 `state_regressed`；其他值（含 `-1`/未知/Postmatch 等）→ `unknown_state`。
  3. 只有 `IsValid(player)`、`IsPlayer`、非泰坦、`GetPlayerClass()=="pilot"`、`IsAlive` 且等于 `GetLocalViewPlayer()` 才进入角色/父实体检查；否则清稳定计数/锚点（计 `wait_resets`）继续等待，不累计稳定读数。
  4. 在 `Prematch` 阶段检查玩家父实体：非空则先 `IsValid(parent)`（失败 `parent_invalid`），有效且 `IsDropship(parent)` 才置 `saw_dropship = true`；无论是否运输舰，**Prematch 阶段的静止读数不计入 32 次稳定**，清空稳定计数/锚点并继续等待。
  5. 在 `Playing` 阶段：父实体非空且无效 → `parent_invalid`；有效且 `IsDropship(parent)`：若此前已确认脱离（`saw_detached`）→ `reboarded`，否则仍视为延迟离舰，清稳定计数/锚点继续等待；父实体为空或有效非运输舰才置 `saw_detached=true`。
  6. 只有 `saw_detached` 后，对同一 `GetLocalClientPlayer()` 实体、连续满足 `IsOnGround()`、`Length(GetVelocity()) < 1.0`、`Length(GetOrigin() - anchorPos) <= 0.2` 的等待读数才累加 `wait_stable`；任一轮失效/运动/父实体变化/失败条件即清零，达到 32 次才进入正式段。因此开场静止、仅见 Playing、延迟离舰前静止或跨实体片段都不能凑满 32/201。
- **正式段（不变的安全结构）**：独立 `formal_wakes` 上限 512、目标 `formal_reads=201`；每轮先检查地图变化（`map_changed`）、状态必须 `Playing`（`Prematch` → `reentered_prematch`，其他 → `left_playing`）、实体有效/同一锚点/存活普通铁驭/本地视角一致（`entity_invalid`/`identity_changed`/`context_changed`）、父实体有效且非运输舰（`parent_invalid`/`reboarded`）、接地静止与位移（`movement`）、`Time()` 回退（`clock_rollback`，在接受该次读取前停止）；接受后更新 201 次读取计数、四字段读取计数、接地真值、间隔正/零分类与 `zero_run_max`、原始 `dt_min/dt_max`；连续 8 个零间隔立即 `clock_stalled`（在接受后停止，优先于完成）；达到 201 次→`complete`。任何终止均 `Stop` 一次、不再重入/拼接。
- **唯一脱敏汇总**：前缀 `PP_CLIENT_PROBE_V3 __ROUND__ `（占位仅一处，未来另行授权替换本轮 32 位标记）；字段为 `source=client`、`reason`、四项证据标志 `saw_prematch`/`saw_dropship`/`saw_playing`/`saw_detached`、`wait_wakes`/`wait_resets`/`wait_stable`、`formal_wakes`/`formal_reads`/`intervals`/`positive_intervals`/`zero_intervals`、四字段读取计数与 `grounded_true`、`zero_run_max`、原始 `time_first`/`time_last`/`dt_min`/`dt_max`。`Destroy` 在尚未发射时以 `destroyed` 输出一次。无 `source_update`/速度/位置/玩家标识/频率；不换算 `Time()` 单位。
- **新解析器 `tools/client_probe_state_summary.py`**：仅离线读取单行 `PP_CLIENT_PROBE_V3 <round>`；拒绝旧 V2 行、旧/错误/占位轮次、截断、多行/重复、额外/缺失/重复字段、非 client、未知原因及所有计数冲突。重点校验：
  - 证据链 `saw_dropship <= saw_prematch`、`saw_playing <= saw_dropship`、`saw_detached <= saw_playing`，等待稳定计数 >0 必须有 `saw_detached=1`；正式阶段/完成必须有 `wait_stable=32` 及四标志为 1；`prematch_missing` 必须四标志为 0，`dropship_not_seen` 必须见 Prematch 但未见 dropship/Playing；`state_regressed` 必须已见 Prematch；`reentered_prematch` 必须已见 Prematch+Playing；`reboarded` 必须四标志全 1；`parent_invalid` 必须已见 Prematch。
  - 等待/正式独立预算（`wait_budget` 必须 4097、`formal_budget` 必须 513，其余不超上限）；等待失败消耗的最后一唤醒不得虚增稳定/重置；`destroyed` 不要求额外最后唤醒。
  - 正式阶段原因与唤醒：`complete` 必须 `formal_wakes=formal_reads=201`、`intervals=200`；`clock_stalled` 必须 `formal_wakes=formal_reads`、`zero_run_max=8`、零间隔≥8、读取≥9；`map_changed`/`left_playing`/实体/身份/上下文/父实体/重登舰/运动/回退等在拒绝该唤醒前停止，必须 `formal_wakes=formal_reads+1` 且失败不得声称 201 读；`formal_budget` 必须 513；`destroyed` 必须 `formal_wakes=formal_reads`；非完成不得超过目标。
  - 201 次读取恰好 200 间隔：`intervals=max(formal_reads-1,0)`、`positive+zero=intervals`，四字段/接地真值计数均等于 `formal_reads`；零间隔最大连续值、零分布与提前停止约束、六位小数跨度/极值一致性复用 V2 修正后的 `_check_span`。
  - 原始时间字段只返回 `_raw` 后缀；无 `rate`/`hz`/`source_update` 输出；CLI 合法汇总退出 0（失败摘要合法时 `complete=false`），拒绝退出 2。V2/V3 解析器互相拒绝对方前缀；实测 CLI 冒烟：V3 合法退出 0，错误轮次/截断/V2 当作 V3/V3 当作 V2 均退出 2。

## 4. 合成序列与静态测试覆盖

- **新增 `tests/test_client_probe_state_revision.py` 13 项**（另复用此前 45 项）：
  1. 保留 0.1.0/0.1.1 原样；0.1.2 仅 `.txt`、不在 mods、无可加载目录，清单字段严格匹配。
  2. 静态检查：仅允许已核对客户端 API；等待/正式两阶段门控顺序、四项证据标志、`IsValid(player)`/父实体 `IsValid` 先于 `IsDropship`、角色检查先于父检查、独立预算、正式 201/失败即停/不重入、无墙钟阈值/Hz/写操作；17 类脚本篡改（改前缀/上限/门控/删重登船/删状态/写来源更新等）均拒绝。
  3. 脚本真实格式串与解析器匹配；V3 模板占位符拒绝；输出仅 `_raw` 字段、无 rate/Hz/source_update；LF/CRLF 均可。
  4. V2/V3 互不认可；旧轮次、占位符、截断、重复、额外/缺失/重复字段、非 client、未知原因、非法数值/编码拒绝。
  5. 标志链、等待/正式预算、伪完成、字段计数冲突、提前持续零停滞、失败声称 201/等待失败含正式读等拒绝。
  6. 原始跨度/极值反例（含 070 复核样本）：`time_last=21.0`、`dt_max=0`、极值不可达、停滞零间隔等拒绝；1/60 舍入边界与 25 正+175 零/最大连续零 7 的边界接受。
  7. 合法失败汇总覆盖全部 19 种非完成原因（含等待预算、开场缺失、仅 Playing、状态回退、重登舰、父实体无效、正式离开/回退/运动/停滞/销毁等），均 `complete=false` 且间隔/零间隔一致；完成摘要 201 读/200 间隔、零间隔单列。
  8. 离线参考模型（仅测试内 Python，不是 Squirrel 实测）覆盖场景：开场运输舰内静止 20 次 + Playing 内延迟离舰 20 次 + 脱离后 32 次稳定 → 正常段完成（`wait_wakes=72`，`wait_stable=32`，201 读/200 正间隔）；只见 Playing（`prematch_missing`）；Prematch 无运输舰父实体（`dropship_not_seen`）；开场静止 4097 唤醒耗尽（`wait_budget`，稳定 0）；重新进入 Prematch/状态回退/未知状态；非普通铁驭角色不建立 dropship 证据；正式段离开 Playing、重新登舰、父实体无效、持续零间隔停滞等均失败且不能恢复。
  9. CLI 与清单/脚本篡改拒绝。
- **结论边界**：参考模型只验证离线协议/门控期望与解析器一致；静态检查不能替代 Squirrel 编译、加载或实机运行；未部署、未读取真实数据。

## 5. 4096 次等待预算评估（不把帧数当墙钟）

- 等待阶段现在覆盖初始 `WaitingForPlayers`/`PickLoadout`（若有）、`Prematch` 开场（源码默认 15 s）、运输舰内延迟、`Playing` 内等待离舰、下落到接地及 32 次稳定读数。若假设每次 `WaitFrame()` 约对应一次客户端渲染帧（**未验证**；官方只称等待一帧，无固定时长/帧率，实际挂起、加载、暂停、调度均未知），4096 次唤醒的覆盖时长：

| 客户端帧率假设（次/秒） | 4096 次唤醒近似时长 | 对 15 s 开场的余量（近似） |
|---:|---:|---:|
| 30 | 136.5 s | 121.5 s |
| 60 | 68.3 s | 53.3 s |
| 120 | 34.1 s | 19.1 s |
| 144 | 28.4 s | 13.4 s |
| 200 | 20.5 s | 5.5 s |
| 240 | 17.1 s | 2.1 s |
| 273 | 15.0 s | 0 s（仅够开场） |
| 300 | 13.7 s | 不足 15 s |
| 360 | 11.4 s | 不足 |
| 500 | 8.2 s | 不足 |
| 1000 | 4.1 s | 不足 |

- **评估**：仅覆盖 15 s 开场就要求平均 `WaitFrame` 周期 ≤3.66 ms（≤约 273 Hz）；若还需开场前准备/延迟离舰/下落等数秒余量，实际要求更低（约 200–240 fps 已很紧，300 fps 以上开场未完成即可能耗尽）。因此 **4096 次等待不能在不同/未知客户端帧率下保证覆盖开场及准备时间**；它只能作为有限本地防御上限，超限会以 `wait_budget` 安全失败而非错误完成。反过来若 `WaitFrame` 实际约 9–10 Hz 或更慢，4096 次可能远超外部墙钟期限，仍必须由外部主机单调时钟时限先停止。**不能拿 4096 次或帧数当墙钟，也不能据此推断墙钟秒数或源更新频率**；保留外部单调时钟与 250 ms 保护要求。若未来实测客户端节拍，可另行授权按实测分布调整预算，本批不改。
- 外部开场结束证据限制：V3 现在要求客户端本轮观察到 `Prematch → Playing` 且运输舰父实体有效/已脱离，优于固定延时/日志到达顺序，但仍是**客户端同步后的状态值**，受客户端状态同步时延、父实体更新时序、是否真正经典模式/唯一玩家环境等未验证；仍需未来实机时以外部主机单调时钟及同局服务器日志/0.1.3 状态证据交叉核对，且不能用本汇总单独证明开场后的墙钟窗口或 20 Hz 新状态。

## 6. 最小实机诊断可回答的问题与未满足条件

- **若未来另行获授权的最小实机诊断（未执行）可回答**：
  1. 0.1.2 客户端脚本是否能在真实 `CLIENT && MP && !LOBBY` 客户端 VM 编译/加载并触发回调；
  2. 本地客户端是否实际观察到 `Prematch`、有效 `npc_dropship` 父实体、`Playing` 过渡和 `GetParent()` 变空/非运输舰，各阶段消耗多少 `WaitFrame` 唤醒；
  3. `GetGameState`/`GetParent`/`IsDropship`/`IsValid` 在真实客户端的状态与调用顺序，是否出现 `prematch_missing`、`dropship_not_seen`、`parent_invalid`、`reboarded`、`wait_budget` 等；
  4. `printt` 单行 V3 汇总是否进入客户端日志及完整可见，`ClientCallback.Destroy` 是否按预期输出；
  5. 正常一段能否达到 201 读/200 间隔及字段计数一致，以及 `Time()` 原始值范围和客户端 `WaitFrame` 节拍。
- **仍不满足/未验证条件**：
  - 无新增实机授权；未部署、未编译/运行 Squirrel，未读取真实客户端日志；所有 45+13 测试与模型都是离线。
  - 普通铁驭客户端任意阶段 API 实际可用性/单位阈值（1.0/0.2）仍未校准；客户端状态同步时延、运输舰父实体时序未知。
  - 无独立源状态更新标记；`gameState` 切换和父实体变化只是开场门控，**不是运动/源状态更新标记**；无法证明约 20 Hz 新状态，无法区分本地预测/插值/服务器快照。
  - `Time()` 原始单位/精度/重置未校准；外部单调时钟、250 ms 保护及墙钟时限不在脚本内实现；4096 唤醒预算不能替代墙钟且在高帧率不足。
  - 客户端无法直接确认经典模式 playlist 标志或服务器唯一玩家环境，仅能通过状态/父实体证据链间接限定；同轨迹的其他模式/异常情况无法完全排除。
- **状态**：本批仅离线验证并新增不可加载文本草案/解析器/测试；保留全部暂停、holds、原阻塞与退出低优先级。完成后停止等待审核。
