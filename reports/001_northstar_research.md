# 001 Northstar 调研报告

- **日期**：2026-12-14
- **执行者**：本地实施 AI
- **范围**：Northstar 官方 GitHub、官方文档、northstar.tf、dev 分支源码快照（下载于 2026-12-14）。
- **目的**：判断在 Northstar 本地私人服务器中做强化学习训练的可行性，特别是无头服务器、铁驭运动模拟、Squirrel 状态接口、回合重置与时间加速。
- **证据标记**：
  - **【已验证】**：官方文档、release notes、源码明确注释、可重复检查。
  - **【源码推断】**：由源码结构/注释推导，无官方文档直接确认。
  - **【未知】**：需要实测或逆向，不能当事实。

## 0. 结论摘要

| 问题 | 结论 | 证据等级 |
|---|---|---|
| Northstar 最新稳定版 | **v1.31.16**，2026-11-17 发布 | 【已验证】 |
| 安装方式 | FlightCore（推荐）或手动 zip；专用服务器用 `-dedicated` / `r2ds.bat` | 【已验证】 |
| Windows 10 兼容性 | 官方最低 Windows 8.1；Windows 10 64 位在支持范围内 | 【已验证】 |
| 专用服务器能否无画面运行 | **能**；`-softwared3d11` 使用软件 DirectX 11（WARP），官方称可用于真正无头服务器 | 【已验证】 |
| 服务器能否独立模拟铁驭移动 | **不能**（公开 API 范围内）；源码明确“bots don't work in retail”，无公开 Bot 生成 API | 【源码推断】 |
| Squirrel 能获取哪些运动状态 | 位置、速度、朝向、视角、地面、蹲下、墙跑、输入按键/轴；无文档化的滑铲标志 | 【已验证】+【未知】 |
| 是否有官方模组接口 | 有：Squirrel 模组 + C++ 插件 | 【已验证】 |
| 是否支持独立重置回合 | 没有公开的一键 API；`GameRules_ChangeMap` 可重载地图；内部 `SetGameState` 未文档化 | 【已验证】+【源码推断】 |
| 是否支持时间加速 | `host_timescale <factor>` 是官方开发测试文档给出的方式 | 【已验证】 |
| 纯无头服务器训练是否可行 | **当前不可行**；服务器可无画面，但不能独立产生铁驭运动 | 【源码推断】 |

**核心判断**：Northstar 的专用服务器适合“无画面托管游戏逻辑”，但不是“无头铁驭模拟器”。要做闭环 RL，至少需要一个真实客户端；动作注入是比服务器托管更大的技术缺口。

---

## 1. 最新稳定版与安装方式

### 1.1 版本

- GitHub 最新 release：**v1.31.16**。
- 发布日期：**2026-11-17**（UTC）。
- release 说明：修复 rpak 加载相关 bug。
- 发布资产：`Northstar.release.v1.31.16.zip`，约 107.3 MB。

**来源**：
- Release 页面：https://github.com/R2Northstar/Northstar/releases/tag/v1.31.16
- GitHub API（latest）：https://api.github.com/repos/R2Northstar/Northstar/releases/latest

**【已验证】** 截至 2026-12-14，GitHub API 的 `latest` 指向 v1.31.16，且不是 prerelease。

### 1.2 安装方式

官方首页给出两条路径：

1. **FlightCore（推荐）**：安装、更新、启动、模组管理一体化。
2. **手动安装**：下载 release zip，按官方手动安装指南复制文件；手动安装不会自动更新。

专用服务器：

- 启动 `NorthstarLauncher.exe` 时加 `-dedicated`。
- release 通常提供 `r2ds.bat`，内部就是带 `-dedicated` 启动。
- 专用服务器读取 `ns_startup_args_dedi.txt`，而不是 `ns_startup_args.txt`。

**来源**：
- northstar.tf 首页：https://northstar.tf/
- Basic Setup：https://docs.northstar.tf/Wiki/installing-northstar/basic-setup/
- Dedicated Server：https://docs.northstar.tf/Wiki/hosting-a-server-with-northstar/dedicated-server/

**【已验证】**

### 1.3 本机现状提醒

本机游戏目录中存在 **v1.15.3** 的旧 Northstar 残留（2023-08-30），而当前稳定版是 v1.31.16。两者跨度很大，直接覆盖可能留下不兼容文件。Phase 1 应先备份旧 `R2Northstar` profile 和启动器文件，再安装当前版本。

详见 `reports/001_environment.md`。

---

## 2. Windows 10 兼容性

### 2.1 Northstar 官方要求

- 专用服务器 Windows 最低要求：**Windows 8.1**（内置 WARP，或使用显卡）。
- 推荐 `-softwared3d11` 以使用软件 DirectX 11。
- 每服务器最低：8 GB 磁盘、3+ 核、3 GB+ 内存（实际每实例约 2 GB，稳定后约 1.2 GB）。

**来源**：
- Hosting on Windows：https://docs.northstar.tf/Wiki/hosting-a-server-with-northstar/dedicated-server/hosting-on-windows/

**【已验证】** Windows 10 高于最低要求，理论上兼容。

### 2.2 游戏官方要求

Steam 商店页写明《泰坦陨落 2》支持 **Windows 7/8/8.1/10 64-bit**，DirectX 11，最低 8 GB 内存，推荐 16 GB。

**来源**：
- Steam 商店页：https://store.steampowered.com/app/1237970/Titanfall_2/

**【已验证】**

### 2.3 重要风险：Windows 10 已结束支持

- Microsoft 官方生命周期：Windows 10（Home/Pro）于 **2025-10-14** 结束支持。
- 截至 2026-12-14，常规安全更新已停止。
- 这不等于“不能运行”，但长期使用有安全风险；本项目仅限本地私人实验，不应向公网开放端口。

**来源**：
- Microsoft Lifecycle：https://learn.microsoft.com/en-us/lifecycle/products/windows-10-home-and-pro

**【已验证】**

---

## 3. 专用服务器与无头运行

### 3.1 官方说明

官方 Dedicated Server 文档要点：

- 专用服务器允许在不使用完整客户端的情况下托管 Northstar 服务器，更轻量。
- 专用服务器“仍在开发中”，可用但可能有一些 bug。
- 启动参数 `-dedicated`；release 提供 `r2ds.bat`。
- 专用服务器仍需要 DirectX 11，通常需要物理 GPU；但可以用 `-softwared3d11` 强制软件模式。
- 官方原话大意：这是目前“真正无头专用服务器”的最佳方案；软件模式几乎不占 CPU，但可能占用最多约 1 GB 内存。
- 专用服务器本身常用 1.5–2 GB 内存。

**来源**：
- Dedicated Server：https://docs.northstar.tf/Wiki/hosting-a-server-with-northstar/dedicated-server/
- Hosting on Windows：https://docs.northstar.tf/Wiki/hosting-a-server-with-northstar/dedicated-server/hosting-on-windows/

**【已验证】** 专用服务器可以无画面运行；`-softwared3d11` 不要求物理 GPU。

### 3.2 NorthstarStubs

NorthstarStubs 是 D3D11/GFSDK 的 stub DLL，最初用于 Docker 镜像，目的是消除对真实/模拟 GPU 的依赖和开销。

- README 说明：stub 应放在 `bin/x64_retail`，替换原 DLL；加载成功会打印 `initializing d3d11 stub for northstar`。
- README 还说明：Northstar **未发布版本及之后**会将 stubs 默认包含；当前稳定版是否已默认包含，未在本报告验证。

**来源**：
- NorthstarStubs：https://github.com/R2Northstar/NorthstarStubs

**【已验证】** stubs 存在且用途明确。
**【未知】** 当前 v1.31.16 是否默认包含 stubs；官方文档仍推荐 `-softwared3d11`，因此以文档为准。

### 3.3 本机可行性

本机有 RX 6800，可直接跑硬件 D3D11；也可以用 `-softwared3d11` 把 GPU 留给训练/客户端。专用服务器单实例约 2 GB 内存，6 核 CPU 足够。

**结论**：托管层面可行；但这只是“服务器无画面”，不等于“训练无头”。

---

## 4. 服务器能否独立模拟铁驭移动？

### 4.1 结论

**不能。** 在 Northstar 当前公开 API 范围内，专用服务器不能独立生成/控制铁驭运动。

### 4.2 证据

1. **源码明确说 bots 在零售版不工作**  
   `mods/Northstar.CustomServers/mod/scripts/vscripts/sh_loadouts.nut` 中，bot 相关代码被 `#if DEV` 包裹，并注释：

   > “these are #if DEV'd until they work as their function names describe they should … bots don't work in retail at all”

   链接：https://github.com/R2Northstar/Northstar/blob/dev/mods/Northstar.CustomServers/mod/scripts/vscripts/sh_loadouts.nut#L3301-L3303

2. **`sv_stressbots` 明确“not currently used”**  
   `launcher/primedev/shared/misccommands.cpp` 中：

   > `{"sv_stressbots", "0"}, // not currently used but this is probably a bad default if we get bots working`

   链接：https://github.com/R2Northstar/Northstar/blob/dev/launcher/primedev/shared/misccommands.cpp#L377

3. **没有公开的 `CreateBot` / `SpawnBot` API**  
   在官方文档与源码快照中未发现 `CreateBot`、`SpawnBot`、`bot_create` 等公开函数；只有 `IsBot()` 之类的只读判断。`CreatePlayerDecoy()` 是诱饵，不是可控制的铁驭。

4. **专用服务器定位是“托管游戏逻辑”，不是“替代客户端物理”**  
   官方说 dedicated server 是“without having to use a full client”，但玩家实体仍由客户端连接驱动；服务器本身没有本地玩家。

**【源码推断】** 推断链：没有 Bot 生成 API + bots 在零售版不工作 + 服务器没有本地玩家 → 服务器不能独立产生铁驭运动。这个结论很强，但仍建议 Phase 2 用最小实验复核（连接/断开客户端，观察玩家实体是否存在）。

### 4.3 对训练的直接影响

- 不能只启动一个无头服务器就采集铁驭轨迹。
- 至少需要 1 个真实客户端连接；客户端负责输入和移动物理，服务器负责权威逻辑。
- 多智能体自我对弈需要多个客户端；16 GB 内存可能不够。
- “无头训练”应重新定义为“服务器无画面 + 客户端可低渲染/后台运行”，而不是“完全没有客户端”。

---

## 5. Squirrel 能获取哪些角色运动状态？

### 5.1 已文档化的实体 API

以下来自官方 Entities 参考页：https://docs.northstar.tf/Modding/reference/respawn/entities/

| API | 含义 | 备注 |
|---|---|---|
| `GetOrigin()` | 实体位置（vector） | 服务器脚本中广泛使用 |
| `GetAngles()` | 实体朝向（vector） | — |
| `GetVelocity()` | 实体速度（vector） | 服务器脚本中使用 |
| `EyePosition()` | 眼睛位置 | 服务器脚本中使用 |
| `EyeAngles()` | 眼睛朝向 | 服务器脚本中使用 |
| `GetViewVector()` | 视线方向 | 服务器脚本中使用 |
| `IsOnGround()` | 是否接触地面 | 文档说明返回 true/false |
| `GetGroundEntity()` | 当前地面实体 | — |
| `IsCrouched()` | 是否蹲下 | 文档说明返回 true/false |
| `IsCrouching()` | 是否蹲下 | 与上者类似，具体差异需实测 |
| `IsWallRunning()` | 是否墙跑 | 文档条目写的是 `void`，但描述说返回 true/false；**返回类型疑似文档错误**，使用前需验证 |
| `IsInputCommandHeld(int flag)` | 某个输入命令是否按住 | 适合做动作观测 |
| `GetInputAxisForward()` | 前后输入轴 | 适合做动作观测 |
| `GetInputAxisRight()` | 左右输入轴 | 适合做动作观测 |
| `SetOrigin(vector)` | 直接设置位置 | **不是输入模拟**；会破坏物理连续性 |
| `SetVelocity(vector)` | 直接设置速度 | **不是输入模拟**；可用于调试/强制状态 |

**【已验证】** 这些函数在文档中存在。
**【源码推断】** 其中 `GetVelocity`、`EyePosition`、`EyeAngles`、`GetViewVector`、`IsWallRunning` 在服务器脚本中被使用，说明服务器 VM 可读；但 `IsCrouched`/`IsCrouching` 的具体 VM 上下文未逐一验证。
**【未知】** `IsWallRunning()` 的真实返回类型与服务器端行为；`IsCrouched` 与 `IsCrouching` 的差异。

### 5.2 已文档化的运动回调

以下来自官方 Code Callbacks 参考页：https://docs.northstar.tf/Modding/reference/respawn/native_server/codecallback/

- `CodeCallback_OnPlayerJump(entity player)`
- `CodeCallback_OnPlayerDoubleJump(entity player)`
- `CodeCallback_OnPlayerDodge(entity player)`
- `CodeCallback_OnPlayerLeaveGround(entity player)`
- `CodeCallback_OnPlayerTouchGround(entity player)`
- `CodeCallback_OnPlayerMantle(entity player)`
- `CodeCallback_OnPlayerBeginWallrun(entity player)`
- `CodeCallback_OnPlayerEndWallrun(entity player)`
- `CodeCallback_OnPlayerBeginWallhang(entity player)`
- `CodeCallback_OnPlayerEndWallhang(entity player)`
- `CodeCallback_OnPlayerInputCommandChanged(entity player, int cmdsHeld, int cmdsPressed, int cmdsReleased)`
- `CodeCallback_OnPlayerInputAxisChanged(entity player, float horizAxis, float vertAxis)`

**【已验证】** 这些回调在文档中存在。
**【源码推断】** 它们适合做事件级状态记录（跳跃、落地、墙跑开始/结束、输入变化），比固定频率轮询更精确。

### 5.3 输入回调辅助函数

官方 Callbacks 页还列出：

- `AddPlayerHeldButtonEventCallback`
- `AddButtonPressedPlayerInputCallback`
- `AddButtonReleasedPlayerInputCallback`
- `MakePressedForwardCallbackStruct()` / `MakePressedBackCallbackStruct()` / `MakePressedLeftCallbackStruct()` / `MakePressedRightCallbackStruct()`
- `AddPlayerInputAxisEventCallback_Internal` 等

链接：https://docs.northstar.tf/Modding/reference/respawn/callbacks/

**【已验证】** 这些是“监听输入”的接口，不是“注入输入”的接口。

### 5.4 没有文档化的状态

- **没有 `IsSliding()`**：官方文档未列出滑铲状态。滑铲可能需要用“蹲下 + 在地面 + 速度/时间”间接推断，但这只是推测。
- **没有统一的 `MovementState` 枚举**：需要组合多个 API 和回调。
- **没有公开的“设置输入”函数**：未发现 `SetInput`、`SimulateInput`、`ForceButton` 之类的文档化 API。
- **`GetPlayerNetInt/Float/Bool` 存在**，但具体 netvar 名称未在本次调研中枚举；可能能读到更多状态，属于【未知】。

### 5.5 对 RL 观测/动作的含义

**观测**：足够做结构化状态向量：

- 位置、速度、朝向、视角；
- 地面/空中、蹲下、墙跑；
- 输入轴/按键；
- 事件（跳跃、落地、墙跑开始/结束）。

**动作**：不足。Squirrel 能“读输入”，不能“写输入”。`SetVelocity`/`SetOrigin` 是直接改状态，不是模拟“按 W/跳/蹲”，会破坏物理与策略的真实性。

**结论**：如果要做闭环 RL，动作接口是最大缺口；需要 C++ 插件/客户端 hook 或外部输入模拟，属于 Phase 3 的可行性 spike。

---

## 6. 官方模组接口

### 6.1 Squirrel 模组

官方 Getting Started 说明：

- 模组放在 `R2Northstar/mods/<Author.ModName>/`。
- 需要 `mod.json`，其中 `Scripts` 数组声明 `.nut/.gnut` 文件。
- `RunOn` 指定 VM 上下文，例如 `SERVER && MP`、`CLIENT && MP`、`( CLIENT || SERVER ) && MP`。
- 可通过 `ConVars`、`ConCommands` 暴露配置/命令。
- `ClientCallback` / `ServerCallback` 可在地图加载前后执行。

**来源**：
- Getting Started：https://docs.northstar.tf/Modding/guides/gettingstarted/

**【已验证】** 这是官方支持的本地实验接口。

### 6.2 C++ 插件

官方 Plugins 文档说明：

- 插件是 Northstar 加载的原生模块（`.dll`），放在 `<Northstar Profile>/plugins/` 或包的 `plugins/` 目录。
- 插件必须导出 `CreateInterface` 并实现必需接口。
- 插件拥有完整系统访问权限，风险高于 Squirrel，应优先用脚本。
- 可用 C++/Rust/Zig 等；官方给出示例模板。

**来源**：
- Plugins：https://docs.northstar.tf/Modding/plugins/
- Interfaces：https://docs.northstar.tf/Modding/plugins/interfaces/

**【已验证】** 插件接口存在，适合做 Squirrel 做不到的底层功能；但需要 MSVC/Windows SDK，且涉及 hook/逆向，风险高。

### 6.3 NorthstarMods

`NorthstarMods` 仓库说明其内容是“用于重建服务器端游戏逻辑并添加自定义内容的 Squirrel 脚本”，包含 `Northstar.Client`、`Northstar.Custom`、`Northstar.CustomServers` 等。

**来源**：
- NorthstarMods：https://github.com/R2Northstar/NorthstarMods

**【已验证】** 它是官方模组/脚本仓库，不是额外的“训练 API”。

---

## 7. 是否支持独立重置游戏回合？

### 7.1 官方文档给出的能力

`GameRules` 参考页列出：

- `GameRules_ChangeMap(string mapName, string gameMode)`：切换地图/模式。
- `GameRules_EndMatch()`：结束比赛。
- `GameRules_SetTeamScore` / `GetTeamScore` 等比分接口。
- `GameRules_GetUniqueMatchID()` 等。

**来源**：
- Gamerules：https://docs.northstar.tf/Modding/reference/respawn/native_server/gamerules/

官方 Basic Listen Server 文档给出示例：

```
sv_cheats 1; script GameRules_ChangeMap( "mp_forwardbase_kodai", "ctf" ); sv_cheats 0
```

说明：通过脚本切换地图通常需要 `sv_cheats 1`。

**来源**：
- Basic Listen Server：https://docs.northstar.tf/Wiki/hosting-a-server-with-northstar/basic-listen-server/

**【已验证】** `GameRules_ChangeMap` 是公开、可用的地图重载方式；它会重载地图，适合做“回合重置”的重型基线。

### 7.2 源码中的内部状态机

源码中存在：

- `SetRoundBased(state)`：设置 `level.nv.roundBased`。
- `SetGameState(int newState)`：设置服务器 gameState，触发 `GameStateChanged` 和进入回调。
- 多个 `GameStateEnter_*` 函数：WaitingForPlayers、PickLoadout、Prematch、Playing、WinnerDetermined、SwitchingSides、SuddenDeath、Postmatch。

链接：
- `SetRoundBased`：https://github.com/R2Northstar/Northstar/blob/dev/mods/Northstar.CustomServers/mod/scripts/vscripts/mp/_gamestate.nut#L126
- `SetGameState`：https://github.com/R2Northstar/Northstar/blob/dev/mods/Northstar.CustomServers/mod/scripts/vscripts/mp/_gamestate_mp.nut#L147

**【源码推断】** `SetGameState` 可以改变状态机，但它不是文档化的“重置回合”API；是否清理比分、实体、玩家位置、物理状态、回放等，未验证。不能假设它等价于完整 reset。

### 7.3 结论

- **没有公开的一键 `ResetRound()` / `RestartRound()` API。**
- 可靠基线：`GameRules_ChangeMap("mp_angel_city", "<mode>")`，重载地图，重置一切，但耗时较长。
- 轻量方案：调用内部 `SetGameState`，但属于未文档化用法，必须做隔离实验和回归测试。
- 回合制模式（LTS、Coliseum 等）内部有回合切换逻辑，但那是模式逻辑，不是通用 reset API。

**建议**：Phase 2 先测地图重载耗时（预计数秒到数十秒），把它作为 RL episode reset 的基线；不要一开始就依赖 `SetGameState`。

---

## 8. 是否支持模拟时间加速？

### 8.1 官方文档

Northstar 开发测试文档明确写：

> Use `host_timescale <factor>` to speed-up or slow-down the game.  
> For example `host_timescale 10` speeds up game by factor of `10`. Set to `1` to go back to default.

**来源**：
- Testing：https://docs.northstar.tf/Wiki/development/testing/

**【已验证】** `host_timescale` 是官方文档给出的时间缩放方式。

### 8.2 注意事项

- 该文档位于“Tips and toolkits”小节，小节开头写“might require `sv_cheats 1`”；因此是否需要 `sv_cheats` 未明确，需实测。
- 高倍率可能影响物理、碰撞、网络插值、动画事件和服务器 tick 预算；官方没有承诺 10× 下物理完全一致。
- 源码中存在 `CEngineServer__GetTimescale` 与 `sv_antispeedhack` 相关逻辑，说明时间缩放与服务器 tick 限制有交互；这不等于“稳定支持高倍率训练”。

链接：
- `ns_limits.cpp`：https://github.com/R2Northstar/Northstar/blob/dev/launcher/primedev/shared/exploit_fixes/ns_limits.cpp

**【已验证】** `host_timescale` 存在且文档化。
**【未知】** 高倍率稳定性、确定性、是否需要 `sv_cheats`、对 RL 训练数据分布的影响。

### 8.3 对训练的含义

- 时间加速可以缩短“等待游戏进程”的墙钟时间，是有价值的实验工具。
- 但不能假设 10× 下的轨迹与 1× 等价；如果用于训练，需要做 1× vs N× 的分布对比。
- 不建议把时间加速作为唯一提速手段；优先减少 episode 长度、并行环境（受内存限制）和模型规模。

---

## 9. 无头训练可行性评估

### 9.1 纯无头专用服务器训练

**结论：当前不可行。**

理由链：

1. 专用服务器可以无画面运行（`-softwared3d11`）——【已验证】。
2. 但服务器不能独立生成/控制铁驭——【源码推断】。
3. 没有公开的 Bot 生成 API；bots 在零售版不工作——【已验证】源码注释。
4. 因此没有客户端就没有铁驭运动数据，RL 环境无法 step。

### 9.2 混合架构（服务器 + 客户端）

**结论：有条件可行，但动作接口是瓶颈。**

- 服务器：无头/软件渲染，负责权威游戏逻辑、地图、回合、其他实体。
- 客户端：至少一个真实客户端，负责铁驭物理和输入。
- 状态采集：Squirrel 模组在服务器/客户端 VM 记录状态与事件。
- 动作注入：当前无公开 Squirrel API；需要 C++ 插件/客户端 hook/外部输入模拟，未验证。
- 重置：地图重载可用；轻量 reset 未知。
- 时间加速：可用，但稳定性未知。

### 9.3 数据采集 + 替代模拟器

**结论：可作为 fallback，但需要验证 sim-to-game 差距。**

- 用真实客户端采集轨迹（状态、动作、事件）。
- 训练一个简化物理/导航模拟器，或做行为克隆/离线 RL。
- 优点：不依赖实时客户端，训练快。
- 缺点：sim-to-game 差距；墙跑/滑铲等接触物理难以精确复刻；需要大量真实数据校准。
- 这是“如果动作接口不可行”的备选路线，不是当前首选。

### 9.4 多智能体自我对弈

**结论：近期不可行。**

- 需要多个客户端（无 Bot API）。
- 16 GB 内存 + 单 GPU 可能限制并发。
- 还需要动作接口、重置、评估协议。
- 应在单智能体闭环稳定后再考虑。

---

## 10. 未知事项清单

1. `SetGameState` 是否能安全、完整地重置回合（比分、实体、玩家、物理、回放）。
2. `host_timescale` 是否需要 `sv_cheats`，以及 2×/5×/10× 的物理一致性。
3. `IsWallRunning()` 的真实返回类型；`IsCrouched()` 与 `IsCrouching()` 的差异。
4. `GetPlayerNetInt/Float/Bool` 可读取的 netvar 名称与运动状态。
5. 是否存在未文档化的输入注入接口；C++ 插件能否安全注入输入。
6. 客户端能否在低渲染/软件渲染/后台模式下稳定运行。
7. 当前 v1.31.16 是否默认包含 NorthstarStubs；`-softwared3d11` 的实际内存/CPU 占用。
8. `mp_angel_city` 的 navmesh 质量与可墙跑表面标注。
9. 多客户端并发在 16 GB 内存下的可行性。
10. 专用服务器在 Windows 服务/无桌面会话中的行为（未测试）。

---

## 11. 给架构审核 AI 的建议

1. **不要把“纯无头服务器训练”作为近期架构假设。** 把“无头”限定为“服务器无画面”，训练架构按“服务器 + 客户端”设计。
2. **优先做动作接口 spike。** 在投入数据管线前，先验证能否以可接受的方式注入移动输入；如果不行，尽早转向“数据采集 + 替代模拟器”。
3. **Phase 1 先安装并验证混合架构。** 确认服务器可加载 `mp_angel_city`、客户端可连接、旧 Northstar 残留不冲突。
4. **Phase 2 先做只读采集。** 用 Squirrel 记录状态/事件，验证字段与频率；不要急着做闭环。
5. **reset 先用地图重载。** 把 `GameRules_ChangeMap` 作为可靠基线；轻量 reset 作为后续优化。
6. **时间加速只作为实验工具。** 必须做 1× vs N× 的一致性对比，不能默认等价。
7. **版本锁定。** 记录 Northstar v1.31.16、游戏 build、驱动版本；升级前跑回归。

---

## 12. 来源清单（访问日期 2026-12-14）

### 官方仓库与发布

- Northstar 主仓库：https://github.com/R2Northstar/Northstar
- 最新 release v1.31.16：https://github.com/R2Northstar/Northstar/releases/tag/v1.31.16
- GitHub API latest：https://api.github.com/repos/R2Northstar/Northstar/releases/latest
- NorthstarMods：https://github.com/R2Northstar/NorthstarMods
- NorthstarStubs：https://github.com/R2Northstar/NorthstarStubs
- northstar.tf：https://northstar.tf/

### 官方文档

- Basic Setup：https://docs.northstar.tf/Wiki/installing-northstar/basic-setup/
- Dedicated Server：https://docs.northstar.tf/Wiki/hosting-a-server-with-northstar/dedicated-server/
- Hosting on Windows：https://docs.northstar.tf/Wiki/hosting-a-server-with-northstar/dedicated-server/hosting-on-windows/
- Hosting on Linux：https://docs.northstar.tf/Wiki/hosting-a-server-with-northstar/dedicated-server/hosting-on-linux/
- Basic Listen Server：https://docs.northstar.tf/Wiki/hosting-a-server-with-northstar/basic-listen-server/
- Server file names / maps：https://docs.northstar.tf/Wiki/hosting-a-server-with-northstar/server-settings/file-names/
- Testing / host_timescale：https://docs.northstar.tf/Wiki/development/testing/
- Modding Getting Started：https://docs.northstar.tf/Modding/guides/gettingstarted/
- Plugins：https://docs.northstar.tf/Modding/plugins/
- Entities：https://docs.northstar.tf/Modding/reference/respawn/entities/
- Code Callbacks：https://docs.northstar.tf/Modding/reference/respawn/native_server/codecallback/
- Callbacks：https://docs.northstar.tf/Modding/reference/respawn/callbacks/
- Gamerules：https://docs.northstar.tf/Modding/reference/respawn/native_server/gamerules/
- Time：https://docs.northstar.tf/Modding/reference/respawn/native_server/time/

### 源码位置（dev 分支，下载于 2026-12-14）

- bot 注释：https://github.com/R2Northstar/Northstar/blob/dev/mods/Northstar.CustomServers/mod/scripts/vscripts/sh_loadouts.nut#L3301-L3303
- `sv_stressbots`：https://github.com/R2Northstar/Northstar/blob/dev/launcher/primedev/shared/misccommands.cpp#L377
- `SetRoundBased`：https://github.com/R2Northstar/Northstar/blob/dev/mods/Northstar.CustomServers/mod/scripts/vscripts/mp/_gamestate.nut#L126
- `SetGameState`：https://github.com/R2Northstar/Northstar/blob/dev/mods/Northstar.CustomServers/mod/scripts/vscripts/mp/_gamestate_mp.nut#L147
- `ns_limits.cpp`：https://github.com/R2Northstar/Northstar/blob/dev/launcher/primedev/shared/exploit_fixes/ns_limits.cpp

### 其他

- Steam Titanfall 2：https://store.steampowered.com/app/1237970/Titanfall_2/
- Microsoft Windows 10 Lifecycle：https://learn.microsoft.com/en-us/lifecycle/products/windows-10-home-and-pro
