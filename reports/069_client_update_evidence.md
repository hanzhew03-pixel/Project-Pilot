# 069 · 客户端状态更新证据与合成对照（R-004-90 指令 107）

```pilot-json
{
  "request": "R-004-90", "instruction": 107, "checkpoint": 1,
  "revision": "cb577023ca2e30f10131d7b873f2e6e1a0d28d06",
  "kind": "check", "samples": 0, "independent": false,
  "tests": [30, 30], "issue": "none", "errors": {}
}
```

- **日期**：2026-12-18。
- **范围与边界**：仅 Windows 离线验证。未启动游戏、专服或启动器，未部署任何模组，未发送输入，未训练，未安装或改系统，未访问私密数据或真实日志。只读检查本机 Northstar v1.31.16 安装脚本和公开上游文档/源码；未连接任何外部服务。保留 D-049 控制台唯一进出、250 ms 保护、全部 holds（`R-004-40`、`R-004-60`）及原阻塞 `R-004-61`/`R-004-78`/`R-004-85`；067 控制台退出异常按 D-050 保持低优先级。本报告全部新数值来自合成输入或静态检查，**没有实机样本（samples=0）**。

## 1. 前次 18 项与本地读取/源更新合成对照

- **复测修订后 18 项**：`python -B -m unittest tests.test_observation_rate tests.test_maintenance` → **18/18 通过**，退出 0（内部 0.015 s，进程 0.265 s）。观察判读工具已按审核修正，拒绝混段、重复 JSON 键、同序号时间/核心状态冲突和不可表示数值。
- **新增对照工具**：`tools/observation_freshness.py` 仅处理调用方提供的单段离线记录，不访问游戏或声称任何引擎接口。每条记录在原有字段外必须声明 `state_origin`（`server_snapshot`、`local_prediction`、`interpolation`、`unknown`）与 `source_update`（`server_snapshot` 必须带独立非负整数标记；其他来源可为空或整数但不计入服务器状态）。它先用 `observation_rate.summarize` 计算本地时间戳节拍，再只对 `server_snapshot` 的独立标记做单调去重：
  - 同一 `source_update` 的多次本地读取只算一次源更新（`server_update_holds` 计持有次数）。
  - 本地 `seq`/`time_s` 重编号、重复到达、插值/补帧、预测和未知来源都不增加 `server_source_updates`。
  - 不按位置/速度/接地值相等判断新鲜度；静止同值只由独立源标记决定是否新状态。
  - 同序号日期或来源/标记冲突、同一源标记对应不同状态、跨会话/运行/地图/来源混段均拒绝；`client` 与 `server` 必须分别汇总，不能合并时钟。
- **新增测试**：`tests/test_observation_freshness.py` 8/8、`tests/test_client_probe_draft.py` 4/4；合并本次相关的 `test_observation_rate`、`test_maintenance`、`test_observation_freshness`、`test_client_probe_draft` 为 **30/30 通过**（`python -B -m unittest ...` 退出 0，内部 0.019 s，进程 0.270 s）。另用临时目录的合成 JSONL 跑 `python -B -m tools.observation_freshness` 三条，退出均 0，结果与下列表一致；临时文件未提交。全部是离线合成/静态核对，不是实测。

| 合成场景（全部由测试构造） | 本地读取计数与本端节拍 | 独立源更新计数及其他结果 | 说明 |
|---|---|---|---|
| 每 50 ms 读一次，底层每 100 ms 才更新（静止同值，21 次读取，标记 0..10 各连续两次） | 输入 21 条；接受本地读取 **21**；本地 `frequency_hz=20.0`；重复/回退/零间隔 0 | `server_snapshot_reads=21`；`server_source_updates=**11**`；`server_update_holds=10`；本地读取/源更新=**1.9091** | 新本地序号和读表时间不能把 11 个源状态变成 21 个；静止同值也不被误判为重复 |
| 每 50 ms 读一次，底层每 50 ms 都更新（21 次读取，标记 0..20） | 接受本地读取 **21**；`frequency_hz=20.0` | `server_source_updates=**21**`；`holds=0`；比值 **1.0** | 相同 21 次本地读取，源更新取决于独立标记是否变化 |
| 静止同值、每次读取源标记都改变（21 次，标记 0..20） | 本地读取 21；20.0 Hz | `server_source_updates=**21**`；`holds=0` | 位置/速度/接地完全相同不影响独立标记计数；载荷相等不是新鲜度证据 |
| 预测、插值/补帧、未知来源混入服务器快照（7 条：3 服务器、2 本地预测、1 插值且伪造标记 99、1 未知） | 本地读取 **7**；`frequency_hz=20.0` | `server_snapshot_reads=3`；`server_source_updates=**3**`；`predicted_reads=2`；`interpolated_reads=1`；`unknown_origin_reads=1` | 预测值、补帧/插值和未知来源均不计入服务器新状态；非服务器记录的标记 99 被忽略 |
| 重复到达（6 条基准记录各到达两次，共 12 行） | 输入 12 条；`local_duplicates=6`；接受本地读取 **6**；20.0 Hz | `server_source_updates=**6**` | 重复到达不增加本地读取或源更新 |
| 跨会话/跨来源拒绝 | 单段内 `session`/`run_id`/`map` 改变或 `client`+`server` 混合均抛 `ValueError`；同序号改来源/标记或同标记改状态也拒绝 | 单独汇总 client/server 可得各自 `source` | 客户端与服务端必须分开汇总，不能用各自时钟直接合并 |
| 源标记回退（5→6→5→7） | 本地读取 4 | `server_source_updates=3`；`source_update_rollbacks=1` | 旧源标记不回退成新状态，单独计数 |

- **解读**：本地读取 21 次/20.0 Hz 只能描述调用/时间戳节拍；独立源更新可能是 11 次或 21 次。工具可拒绝重编号、重复读取、补帧/插值和预测值冒充服务器新状态，但 `state_origin`/`source_update` 是**调用方离线声明**，不是已实测的引擎接口。没有真实样本通过该工具验证（`samples=0`）。

## 2. Northstar v1.31.16 客户端调用上下文与更新证据核查

- **版本与来源**：本机 `R2Northstar/mods/Northstar.Client/mod.json` 的 `Version` 为 `1.31.16`。下列 4 个本机脚本与 GitHub tag `v1.31.16` 的原始字节完全一致（SHA-256 前缀）：`cl_player.gnut` `ba4a8246f455`、`cl_titan_cockpit.nut` `d29c24288dab`、`cl_damage_indicator.gnut` `debe110de1ab`、`cl_mapspawn.gnut` `b3b3414f78f4`。公开文档日期均为访问日期 **2026-12-18**。
  - 上游脚本链接：`https://github.com/R2Northstar/Northstar/blob/v1.31.16/mods/Northstar.Client/mod/scripts/vscripts/...`；启动器源码链接：`https://github.com/R2Northstar/Northstar/blob/v1.31.16/launcher/primedev/...`。
  - 官方文档：`https://docs.northstar.tf/Modding/reference/northstar/usefulfuncs/`、`.../reference/respawn/entities/`、`.../reference/respawn/native_server/time/`、`.../squirrel/async/`、`.../guides/gettingstarted/`、`.../squirrel/networking/`、`.../reference/respawn/native_server/misc/`。
  - 证据分级：脚本调用/注册、启动器源码行为、文档原文标【已验证】；由公开行为推导但未运行确认的标【源码推断】；客户端运行时频率、普通铁驭任意时刻可用性及状态来源标【未知】。

### 2.1 逐项调用上下文

| 项目 | 版本、路径、行号或链接 | 调用上下文/可用端 | 预测、插值、快照或未知 |
|---|---|---|---|
| 客户端本地普通铁驭实体 | 文档 `usefulfuncs`：`GetLocalClientPlayer()` 明言 **only exists on clients**；[cl_player.gnut](https://github.com/R2Northstar/Northstar/blob/v1.31.16/mods/Northstar.Client/mod/scripts/vscripts/client/cl_player.gnut) `164-207` 的 `ClientCodeCallback_PlayerSpawned` 比较 `player == GetLocalViewPlayer()`（182）和 `GetLocalClientPlayer()`（190），`204-206` 检查 `GetPlayerClass() == level.pilotClass` 后调用 `ClientPilotSpawned`（396-405 只注册信号，不读运动）；`386-393` 用 `GetLocalClientPlayer()` 检查 `IsAlive`/`GetPetTitan`/`IsTitan`。`cl_titan_cockpit.nut:1149` 检查 `GetPlayerClass() != "pilot"` | 客户端脚本 VM；本地客户端/视角玩家实体和铁驭职业分支存在。`cl_player` 的 `ClientPilotSpawned` 无普通步行周期读取 | 实体本身可用有源码/文档依据；普通铁驭任意时刻客户端逐帧可用性【未知】；无更新标记 |
| 位置 `GetOrigin` | 文档 `entities` Shared：`vector GetOrigin()` 返回坐标；[cl_damage_indicator.gnut](https://github.com/R2Northstar/Northstar/blob/v1.31.16/mods/Northstar.Client/mod/scripts/vscripts/client/cl_damage_indicator.gnut) `55` 注册 `titan_cockpit` 创建回调，`788-791` 取得 `GetLocalViewPlayer()`，`894-922` 的 `UpdateDamageArrows` 在 `WaitEndFrame()`（920）后每次读 `localViewPlayer.GetOrigin()`（922）；`359` 的 `GetOrigin` 仅在 `playerIsTitan` 分支 | 客户端 VM，本地视角玩家；已找到的周期读取是**泰坦驾驶舱 HUD**上下文，并非普通铁驭步行；`WaitEndFrame` 在官方 async 文档/文档索引中无说明 | 只证明该上下文可调用读取；普通铁驭位置读取与频率【未知】；返回本地预测、插值或服务器快照【未知】 |
| 速度 `GetVelocity` | 文档 `entities` Shared：`vector GetVelocity()`；[cl_titan_cockpit.nut](https://github.com/R2Northstar/Northstar/blob/v1.31.16/mods/Northstar.Client/mod/scripts/vscripts/client/cl_titan_cockpit.nut) `1140-1150` 的 `EjectAudioThink` 等待 `SettingsChanged` 并在 `player.GetPlayerClass() != "pilot"` 时返回，`1187-1222` 在 `WaitFrame()`（1221）循环中读 `player.GetVelocity()`（1193）与 `player.IsOnGround()`（1198）；调用者 `cl_damage_indicator.gnut:125,157-161` 和 `cl_titan_cockpit.nut:1131-1137` 使用 `GetLocalViewPlayer()`，输入回调 `PlayerPressed_Eject` 在 `1006-1028`；另 `cl_damage_indicator.gnut:677,717` 在 `TryAddGrenadeIndicator`（由 `311-318` 投射物创建事件回调触发）对 `GetLocalViewPlayer()` 读 `player.GetVelocity()` 作手雷去抖 | 客户端 VM；本地视角玩家在**弹射后进入 `pilot` 职业**的下降/落地声音线程，或投射物创建时的本地玩家（普通铁驭或泰坦）；不是普通铁驭任意步行循环 | 证明客户端本地铁驭（弹射后上下文）可读取速度有源码依据；普通铁驭步行/墙跑连续可用性【未知】；数值是本地预测、插值还是服务器快照【未知】 |
| 接地 `IsOnGround` | 文档 `entities` Shared：`bool IsOnGround()`；`cl_titan_cockpit.nut:1198` 与 `1193` 同一 `pilot` 职业 `WaitFrame` 循环，在 `diff > 0.5`（1196）后检测接地并退出循环；`cl_damage_indicator.gnut` 的普通玩家分支未找到连续接地读取 | 客户端 VM；仅见弹射后 `pilot` 声音线程中的接地读取；未找到普通铁驭步行/墙跑周期读取示例 | 普通铁驭任意时刻可用性【未知】；客户端接地值是本地预测、插值或服务器快照【未知】 |
| 时间 `Time` | 文档 [Time](https://docs.northstar.tf/Modding/reference/respawn/native_server/time/) 列出 `float Time()`（原文说明“Get ms since the VM has been started”）及 `FrameTime`、`PlatformTime`、`IntervalPerTick`、`FrameCount`（仅有函数名/签名）；客户端脚本按**秒**使用：`cl_titan_cockpit.nut:1172-1196`（`Time() - startTime` 与声音秒时长、`>0.5`），`cl_player.gnut:1818-1826`（`endTime = startTime + duration`，`while (Time() <= endTime)` + `WaitFrame()`），`cl_gamestate.gnut:426-428`（`floor(level.nv.gameEndTime - Time())`）；`cl_damage_indicator.gnut:205-206` 仅调试打印 `FrameCount(), PlatformTime()` | 客户端本地脚本 VM；时间用于计时/UI/调试；`WaitFrame()` 文档说等待单帧，且明确 `wait 0` 不等游戏帧（`squirrel/async`）；`WaitEndFrame` 无官方语义说明 | `Time()` 文档“毫秒”与脚本“秒”用法冲突，单位/精度/单调性/是否重置【未知】；`FrameCount`/`PlatformTime` 是本地帧/平台值而非服务器快照序号；均不能作源更新标记 |
| 初始化 | `gettingstarted` 文档：`RunOn` 中 `CLIENT` 为客户端脚本 VM 且换图重新编译，`ClientCallback` 在 map spawn 前/后调用，示例 `CLIENT && MP && !LOBBY`；启动器 [mod.cpp](https://github.com/R2Northstar/Northstar/blob/v1.31.16/launcher/primedev/mods/mod.cpp) `311-343` 解析 `ClientCallback` 的 `Before`/`After`/`Destroy`；[squirrel.cpp](https://github.com/R2Northstar/Northstar/blob/v1.31.16/launcher/primedev/squirrel/squirrel.cpp) `557-627` 的 `CallScriptInitCallbackHook` 对 CLIENT 在 `ClientCodeCallback_MapSpawn` 前后调用自定义回调；[cl_mapspawn.gnut](https://github.com/R2Northstar/Northstar/blob/v1.31.16/mods/Northstar.Client/mod/scripts/vscripts/cl_mapspawn.gnut) `3-5` 注释 MapSpawn 在实体创建/初始化前，`24-133` 初始化流程，`179-184` `ClientCodeCallback_RunClientConnectScripts` 断言 `player == GetLocalClientPlayer()`，`186-209` 等 `ClientInitComplete` 后才设 `clientScriptInitialized`，`236-289` 的 `Init_ClientScripts` 遍历 `AddCallback_OnClientScriptInit` 回调；`cl_gamestate.gnut:88`、`cl_screenfade.gnut:24`、`cl_weapon_status.gnut:26` 使用该回调。`cl_player.gnut:164-207` 为 `ClientCodeCallback_PlayerSpawned` | 客户端 VM；mod `ClientCallback.After` 在 `ClientCodeCallback_MapSpawn` 后，但 MapSpawn 时实体/本地玩家未必已创建；`AddCallback_OnClientScriptInit` 在连接脚本初始化时收到本地客户端玩家（源码断言） | 初始化钩子存在且有源码/文档依据；真实调用时机、`AddCallback_OnClientScriptInit` 在 mod 加载顺序下的可用性、本地玩家何时有效为【未知】；无更新标记 |
| 退出 | `squirrel.cpp:223-242` `VMDestroyed()` 在 VM 销毁前遍历并调用匹配上下文的 `Destroy` 回调；`444-460` `DestroyVMHook` 先调用 `VMDestroyed()` 再销毁 VM（CLIENT/UI 共用函数）；`mod.cpp:334-340` 解析 `ClientCallback.Destroy`；`cl_player.gnut:671-690` 客户端存在 `AddCallback_OnPlayerDisconnected`/`ClientCodeCallback_PlayerDisconnected`；`gettingstarted` 说明换图重编译 CLIENT 脚本 | 客户端 VM 销毁前有 mod `Destroy` 清理点（启动器源码）；玩家断开回调存在；实际触发顺序/所有换图与断线组合未实机验证 | `Destroy` 回调行为【已验证】于启动器源码，运行时触发【未知】；无游戏内更新标记 |

### 2.2 是否有独立于脚本自增序号和读表时间的更新证据

- **未找到**。公开文档索引对 `GetTick`、`TickCount`、`ServerTime`、`GetServerTime`、`Snapshot`（脚本 API 意义）、`UpdateCount`、`NetworkTime`、`SimTime` 均无对应脚本/玩家状态接口（`Snapshot` 的少量命中是服务器配置/调试说明；`ServerTime` 仅 RUI 参数说明）；本机 Northstar 客户端/服务端脚本也未发现读取服务器 tick、网络快照编号或状态更新计数器的调用。官方 `Callbacks` 文档列出的移动、输入、伤害、生成/断开等回调均为离散事件，未列出逐 tick 状态回调。
- **`InPrediction()` / `IsFirstTimePredicted()`**：文档 `native_server/misc` 仅列出签名，无说明；脚本 `Northstar.Custom/.../weapons/mp_titancore_lasercannon.nut:92,152` 使用它们区分预测调用，`cl_player.gnut:121` 注册 `predicted_first_person_proxy` 创建回调（文档 Entities 有 `GetPredictedFirstPersonProxy()`）。这些说明预测上下文/代理存在，**不证明**客户端本地铁驭的 `GetOrigin/GetVelocity/IsOnGround` 返回本地预测值，也不提供服务器快照序号。
- **`GetPlayerNet*` / `GetPlayerNetTime`**：文档 Entities `CPlayer/C_Player` Shared 列出 `GetPlayerNetInt/Float/Bool/Time` 等；客户端 `gamemodes/cl_gamemode_kr.gnut:127` 读取 `GetLocalClientPlayer().GetPlayerNetTime("killRaceTime")`，服务端 `_gamemode_kr.gnut:41-42,51,81` 设置同名值。它们是服务器设置的游戏专用网络变量（【源码推断】值来自服务器），不是通用玩家运动快照版本号，也没有更新时间戳/序号；更新频率与是否与每帧状态同步【未知】。`level.nv.gameEndTime` 等（`cl_gamestate.gnut:426-428`）同样只是服务器变量值。
- **四类语义判断**：
  - **本地预测**：存在预测用途的 API/武器脚本/预测代理证据，但没有公开脚本/文档证明客户端本地铁驭位置/速度/接地读取返回本地预测状态；对普通铁驭运动字段仍为【未知】。
  - **插值**：文档/脚本未说明这些 getter 对本地玩家做网络插值；`cl_damage_indicator.gnut:920-922` 的 `WaitEndFrame` 循环只证明调用上下文，不能证明插值；对普通铁驭【未知】。
  - **服务器快照**：没有公开快照序号/tick/更新时间接口可识别；`GetPlayerNet*` 不是快照计数器；不能把客户端读值当作服务器新状态证明。
  - **未知/本地时钟**：`Time()` 是本地 VM 启动以来的值（文档“ms”与脚本按秒冲突，未校准），`FrameCount`/`PlatformTime` 仅见调试打印，`WaitFrame` 单帧但无固定帧长；客户端与服务器 VM 不共享变量（`squirrel/networking`），不能按各自时钟合并。

**结论**：客户端接口依据足以编写**只读调用节拍与字段可用性**草案，但不足以保证普通铁驭在任意对局阶段可连续读取，也没有可靠独立更新标记。因此本报告不声称客户端达到约 20 Hz 新状态，也不把客户端读数归为预测/插值/权威快照中的任一类。

## 3. 最小只读客户端探针草案与离线测试

- **草案文件（未部署、仅 `.txt`）**：`northstar/drafts/client_probe_0.1.0/mod.json.txt`、`northstar/drafts/client_probe_0.1.0/pp_client_probe.gnut.txt`。目录下没有可加载的 `mod.json` 或 `mod/` 子目录，不在 `northstar/mods/` 或游戏安装目录。
- **清单**：版本 `0.1.0`，只有一个脚本 `pp_client_probe.gnut`，`RunOn: "CLIENT && MP && !LOBBY"`（按 `gettingstarted` 的 RunOn 示例仅客户端多人非大厅）；`ClientCallback.After: PP_ClientProbe_Init`、`ClientCallback.Destroy: PP_ClientProbe_Destroy`；无 `ConCommands`、`ConVars`、服务端或 UI 回调。
- **脚本只读范围**：只调用有上游依据的客户端可用函数/方法：`GetLocalClientPlayer`、`IsValid`、`IsAlive`、`player.IsPlayer`、`player.IsTitan`、`player.GetPlayerClass`、`player.GetOrigin`、`player.GetVelocity`、`player.IsOnGround`、`Time`、`WaitFrame`、`format`、`printt`（`format`/`printt` 在客户端脚本 `cl_damage_indicator.gnut:205-206` 等有调用）。不调用 `GetPlayerNet*`、`FrameCount`、`PlatformTime`、`WaitEndFrame`，也不调用任何 `Set*`、`ClientCommand`、输入、网络、文件写入或游戏状态修改函数。
- **行为**：`PP_ClientProbe_Init` 启动一个线程；每轮先 `WaitFrame()`，检查活动标志后取得 `GetLocalClientPlayer()`，只在 `IsValid`、为玩家、非泰坦、`GetPlayerClass() == "pilot"` 且 `IsAlive` 时读取四个字段并计数；非普通铁驭/无效玩家计入 `skips`。累计 **201 次**有效普通铁驭读取后输出唯一一条 `PP_CLIENT_PROBE_V1` 汇总（`source=client`、`calls`、`skips`、`pos_reads`、`vel_reads`、`grounded_reads`、`time_reads`、原始 `time_first`/`time_last`/`dt_min`/`dt_max`、`zero_dt`、`back_dt`、`grounded_true`、`reason=complete`），然后停止；`Destroy` 只把活动标志置假。**不转换时间单位、不计算 Hz、不区分新状态/旧状态**；汇总仅说明调用次数、字段读取是否返回、原始本地时钟差是否有零/回退。
- **离线测试**：`tests/test_client_probe_draft.py` **4/4 通过**（静态检查，不编译/不运行 Squirrel、不启动游戏）：(1) 草案为仅 `.txt` 且不在 mods 目录、无可加载目录，清单字段与回调匹配；(2) API 白名单/禁用写操作/控制流检查，确认先 `WaitFrame` 再校验普通铁驭再依次读取四字段并计目标 201 次；(3) 篡改 RunOn、加 `ConCommands`、删除 `Destroy`、加入 `SetOrigin`/`ClientCommand`/`FrameCount`/`WaitEndFrame`/`hz=`/提前结束条件等变体均被拒绝；(4) 汇总格式只含原始计数和 `Time()` 值，可解析出字段且不含 `hz`/`rate`/`server_update`/`source_update` 等状态更新宣称。
- **客户端/服务端隔离**：草案只标 `source=client`；现有服务端 0.1.3 结果（067：约 9.16 Hz，samples=6）仍为独立服务端基线；新 `observation_freshness` 拒绝 client/server 混段。未来若运行，两侧输出必须分别汇总，不能用各自 `Time()` 合并或相互换算频率。
- **未验证项**：Squirrel 语法/加载、客户端普通铁驭任意阶段实际可读性、`WaitFrame` 实际恢复节拍、`Time()` 单位和重置、`printt` 是否进入客户端日志及缓冲/可见性、`Destroy` 回调实际触发、运行中如果 API 报错是否会丢失汇总；均标【未知】。本草案没有可靠更新标记，即使运行后出现 20 Hz 读取也不能证明 20 Hz 新状态。

## 4. 缺口与下一次最小验证设计（未实施，需另行授权）

- **缺口**：没有独立于脚本自增序号和本地读表时间的服务器状态更新标记；无法从公开脚本/文档区分客户端本地铁驭字段是本地预测、插值还是服务器快照；普通铁驭步行/墙跑阶段的客户端连续读取仅见邻近上下文（泰坦驾驶舱位置、弹射后速度/接地），任意时刻可用性未证；`Time()` 单位与脚本用法矛盾、未校准；客户端探针未编译未运行；客户端与服务端时钟未对齐，禁止合并。
- **下一次最小对照设计（仅建议，不授权执行）**：在另行取得明确授权并遵守 D-049（控制台唯一进出）、250 ms 保护、全部 holds/阻塞的前提下，先只做一次极短静止无输入的只读联调准备：
  1. 离线核对拟部署客户端草案与服务端现有 0.1.3 的文本/清单/哈希，确认仅在全新临时副本中组装为可加载目录；本批不部署。
  2. 同一本机单人 Private Match 中分别记录客户端 `PP_CLIENT_PROBE_V1` 一条汇总与既有服务端 0.1.3 六窗/或单独结果；检查客户端 `calls=201`、`skips`、四字段读取计数及原始 `time_first`/`time_last`/`dt_min`/`dt_max`/`zero_dt`/`back_dt`，并确认 `printt` 输出位置与完整性。只回答“客户端普通铁驭接口是否可读、调用节拍是否稳定、字段是否返回”，不把读取节拍当作源更新频率。
  3. 若要判断预测/插值/服务器权威性，必须先找到独立可核对的服务器快照/更新证据，或由新授权任务设计同钟主动运动对照；当前不建议直接开始任何实机测试或训练。
- 当前保留全部暂停、阻塞与 D-050 退出低优先级；完成后停止等待审核。
