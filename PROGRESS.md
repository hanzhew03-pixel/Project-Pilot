# PROGRESS.md — Project Pilot 进展记录

> 规则：按日期追加；不删除历史记录；敏感信息脱敏。

## 2026-12-14 — Phase 0 初始化与只读调查

### 已完成

- [x] 建立项目目录：`docs/`、`northstar/`、`training/`、`models/`、`datasets/`、`tests/`、`logs/`、`reports/`、`tools/`。
- [x] 创建根文档：`AGENTS.md`、`PROJECT.md`、`ROADMAP.md`、`PROGRESS.md`、`DECISIONS.md`、`TASKS.md`、`.gitignore`。
- [x] 完成本机只读环境调查（Windows/CPU/GPU/内存/磁盘/Python/pip/Git/VS Build Tools/Steam/Titanfall 2）。
- [x] 完成 Northstar 官方资料调研（GitHub、官方文档、release、源码快照）。
- [x] 完成 AMD RX 6800 在 Windows 10 下的 ML 环境调研（PyTorch CPU、DirectML、ROCm、ONNX Runtime）。
- [x] 生成四份报告：
  - `reports/001_environment.md`
  - `reports/001_northstar_research.md`
  - `reports/001_amd_research.md`
  - `reports/001_summary.md`

### 本机关键事实

- Windows 10 Pro 22H2，Build 19045，64 位。
- Ryzen 5 5600（6C/12T），15.95 GiB RAM，RX 6800 16 GB。
- GPU 驱动 32.0.21045.29003（版本号与 Adrenalin 26.11.2 的 RDNA1/2 分支一致，驱动日期 2026-11-17）。
- C: 剩余 51.39 GB；D: 剩余 663.31 GB。
- Python 3.11.9，pip 24.0；未检测到 Git、Visual Studio Build Tools。
- Steam 位于 `D:\steam`；Titanfall 2 **未完成安装**。
- 游戏目录存在 2023 年的旧版 Northstar v1.15.3 残留（约 0.14 GB，含 132.4 MB 的 `R2Northstar` profile），缺少 `Titanfall2.exe`。
- 当前 Python 环境只有 `numpy 2.4.6`，没有 PyTorch/ONNX Runtime。

### Northstar 关键结论

- 最新稳定版：`v1.31.16`，2026-11-17 发布。
- 安装方式：FlightCore（推荐）或手动 zip；专用服务器用 `-dedicated`，无头用 `-softwared3d11`。
- 官方最低系统：Windows 8.1；《泰坦陨落 2》Steam 版支持 Windows 10 64 位。
- 专用服务器可无画面运行，但**不能独立模拟铁驭移动**；源码明确“bots don't work in retail at all”，且无公开 Bot 生成 API。
- Squirrel 可读位置、速度、朝向、视角、地面、蹲下、墙跑、输入按键/轴；有跳跃/落地/墙跑等回调。
- 没有公开的输入注入 API；闭环动作接口需要 C++ 插件/客户端 hook，未验证。
- 没有公开的一键回合重置 API；`GameRules_ChangeMap` 是可靠的地图重载方式；`SetGameState` 存在但未文档化。
- `host_timescale` 是官方开发测试文档给出的时间加速方式；稳定性和 `sv_cheats` 限制需实测。

### AMD 关键结论

- **PyTorch CPU**：官方 Windows CPU 轮子可用；`torch 2.15.0` 要求 Python >= 3.11；本机 3.11.9 可用。
- **DirectML**：`torch-directml` 最后更新 2024-09，锁定 `torch==2.4.1`；DirectML 已进入维护模式；可作为实验/推理路径，不作为训练基线。
- **ROCm**：HIP SDK 支持 RX 6800 + Windows 10 22H2；但官方 PyTorch on Windows 支持矩阵仅 Windows 11 + 特定 RDNA3/4/Ryzen AI，RX 6800 不在其中。TheRock 开发分支将 gfx1030 Windows 标为 Release Ready，但项目未稳定，需单独验证。
- **ONNX Runtime**：CPU 1.32.0 可用；DirectML EP 1.24.4 面向推理，要求 Windows 10 1903+、DX12、AMD GCN+；不作为训练主路径。
- 结论：以 PyTorch CPU 为基线；GPU 加速暂不作为项目依赖。

### 阻塞与风险

- Phase 1 需要用户明确同意安装游戏/Northstar；本阶段未安装任何软件。
- 旧 Northstar v1.15.3 残留未清理；需先备份再处理，避免覆盖/冲突。
- Windows 10 22H2 已于 2025-10-14 结束支持；本地私人使用可降低风险，但不应暴露公网。
- 16 GB 内存对“客户端 + 服务器 + 训练”并发偏紧。
- 纯无头服务器训练在公开 API 范围内不可行；需验证“无头服务器 + 客户端”混合架构。

### 下一步

- 等待用户确认 `TASKS.md` 中的 Phase 1。
- 用户确认后：备份旧残留 → 安装游戏 → 安装 Northstar v1.31.16 → 启动本地服务器 → 验证 `mp_angel_city`。
- 不自行进入 Phase 2。

---

## 2026-12-14 — 任务 002：建立 GitHub 同步机制（已完成）

### 已完成

- 安装 Git for Windows **2.56.1**（含 Git Credential Manager 3.1.0）。
- 确认 Git 可用路径：`C:\Program Files\Git\cmd\git.exe`。
- 初始化本地 Git 仓库，默认分支 `main`。
- 配置本地提交身份（使用 GitHub noreply 邮箱，不暴露私人邮箱）。
- 添加远程 `origin`：`https://github.com/hanzhew03-pixel/Project-Pilot.git`。
- 配置 `credential.helper=manager`，通过 Git Credential Manager 完成 GitHub 浏览器授权。
- 远程仓库当前为空（无 `main` 提交），可以安全首次推送。
- 扩展 `.gitignore`：排除无关本地内容、游戏文件、模型、数据、日志、录像、压缩包、凭据等。
- 在 `AGENTS.md` 加入长期同步规则。
- 创建 `HANDOFF.md` 交接摘要。

### 网络与代理检查

- DNS 解析 `github.com` 成功（本次解析到 `57.155.223.240`）。
- `Test-NetConnection github.com -Port 443`：TCP 成功。
- `https://github.com` 网页 HEAD 请求：HTTP 200。
- 公开仓库 `https://github.com/git/git.git` 的 `git ls-remote`：成功。
- 私有仓库 `Project-Pilot` 在禁用交互提示时返回“需要用户名/登录”，说明需要身份验证；GCM 授权后远程查询成功。
- Git 全局 `http.proxy` / `https.proxy` / `core.gitproxy`：未设置。
- 环境变量 `HTTP_PROXY` / `HTTPS_PROXY` / `ALL_PROXY` / `GIT_PROXY_COMMAND`：未设置；`NO_PROXY` 有值（未记录具体值）。
- 观察：GitHub 连接存在间歇性超时/重置；公开仓库与网页访问正常，私有仓库授权后可用。未修改任何全局网络配置。

### 完成与验证

- 检查待提交文件与敏感信息：未发现 Token/API Key/私钥/真实用户目录路径。
- 首次提交：`eb29372278cbc0816463d2ba995900c3ef838173`（20 个文件）。
- 推送：`git push -u origin main` 成功；首次尝试因 GitHub 连接超时失败，使用 HTTP/1.1 重试成功。
- 远程一致性：首次同步后，远程 `refs/heads/main` 与本地 `HEAD` 均为 `eb29372278cbc0816463d2ba995900c3ef838173`。
- 生成 `reports/002_git_sync.md`；任务报告提交 `aa629d9320467996a586f62c4bd85071e02ed6d9`。
- 本仓库设置 `http.version=HTTP/1.1`（仅本地仓库，不改全局网络配置）。
- 最终文档修订提交见 `git log -1`。

### 问题/风险

- GitHub 连接偶发超时；推送失败时按“先重试、再报告”处理，不强制推送。
- 旧 Northstar v1.15.3 残留仍未清理（Phase 1 处理）。
- Windows 10 已结束支持；本地实验继续，但不暴露公网。

### 下一步

- 推送任务 002 报告与最终文档更新。
- 验证远程最新提交。
- 等待用户批准 Phase 1。

---

## 模板（后续追加）

```
## YYYY-MM-DD — <阶段/任务>

### 已完成
- ...

### 发现
- ...

### 问题/风险
- ...

### 下一步
- ...
```

## 2026-12-14 — 任务 003 进行中，补充 P1-08 资源采样

- 根据 tasks/003_northstar.md 和 docs/SESSION_003.md 更新授权记录。Steam 原版由用户确认，尚未收到 Northstar 本机实测报告。
- 新增只读工具及验收步骤。基于 6dda9a6，Linux Python 3.12.14 执行 `python3 -m unittest discover -s tests -v`，5 项模拟测试通过。非 Windows 运行返回 2，未采样。
- 【未知】Windows 进程名匹配和计数器读取、专服地图加载及本地连接。待 OpenCode 在 Windows 实测后出具报告。

## 2026-12-14 — OpenCode 通知防误发设计

- 在 AGENTS.md 和 docs/NOTIFICATIONS.md 规定单一目标绑定、发送前复核、去重和失败处理。本机状态目录已加入忽略规则。
- 【未知】Windows 端 Ego MCP 能否在提交时锁定目标。尚未绑定或实发，默认只用 GitHub 交接。此项独立于开发任务 003。

## 2026-12-14 — GitHub 双向信箱

- 新增 communication/ 和 tools/mailbox.py。首次 5 分钟，后续每 2 分钟，30 分钟内最多 13 次。等待结束后由同一 OpenCode 会话处理输出。
- 【已验证】Linux Python 3.12.14，python3 -m unittest discover -s tests -v 共 11 项通过，含 6 项信箱测试。临时 Git 仓库验证领取、重复处理保护和过期回复，模拟时钟验证调度，模拟网络超时后恢复。
- 【未知】Windows OpenCode 长等待、真实回执和聊天定位，待 COMM-001 核验。未启动常驻监听，未自动发送聊天消息。

## 2026-12-14 — 解除聊天绑定对信箱流程的影响

- 暂停 Ego MCP 定位与通知。COMM-001 可直接检查，后续请求推送成功后即可轮询。保留未领取指令和原有回执状态。
- 【未知】远端尚无绑定错误详情，不能确认本机卡点。GitHub 提交不会主动唤起 Codex。

## 2026-12-14 — 模型职责分工

- 按用户要求将 D-016 写入协作约定，明确训练前方案、异常暂停、复现和模型验收职责。未启动训练，未更改阶段授权。

## 2026-12-14 — COMM-001 审核与任务 003 调度

- 依据 59b0f90 的 Windows 反馈，19 项本地测试通过，Git 需在当前进程 PATH 中。确认收件和回执，长等待尚未完整实测。
- 用户委托 Codex 直接调度。上一轮已完成，派发 P1-003-01 核对进度并补齐 003，仍限 Phase 1。派发不代表本机已领取。

## 2026-12-14 — P1-003-01：Northstar 安装与专服验证

### 已完成

- 领取 P1-003-01（来源 5efce0e），推送回执 232e5cb。
- 官方包 v1.31.16：本机 SHA-256 与 GitHub 资产摘要一致；包内 832 文件安装后逐项校验一致。
- 清理旧版 Northstar：旧启动器 v1.15.3、旧注入 DLL、旧配置、旧 `R2Northstar` 日志/运行时/三个 1.15.5 核心模组；未使用通配删除。保留所有 Steam/EA 文件、`wsock32.org.dll` 原版备份、`bin/x64_dedi` 与 `r2ds.bat`（与当前包哈希一致）。
- 配置本地-only：`ns_report_server_to_masterserver 0`、`ns_auth_allow_insecure 1`；复测无主服务器注册尝试。
- 单元测试：19/19 通过。
- 专服：`-dedicated -multiple -softwared3d11`，启动参数 `+map mp_angel_city`；日志 `MapSpawn`/`PostEntityInit`；日志时间戳约 8.2 s / 10.2 s，轮询观测 12.3 s。
- 专服单开资源采样：16/16 样本，30.23 s，平均 CPU 0.03%，峰值 1516.8 MiB。
- 生成 `reports/003_northstar.md`。

### 未测/阻塞

- Northstar 客户端主菜单、私人天使城加载、铁驭出生移动、正常退出需要 GUI/登录/手柄；未测。
- 真实客户端连接本地专服、客户端单开/双开资源采样未测。
- 服务端当前关卡名未独立读取，只有启动参数 + `MapSpawn` 日志。
- 未安装训练框架，未进入 Phase 2。

### 下一步

- 用户按报告步骤完成客户端私人天使城与移动测试。
- 需要时再次启动本地-only 专服，验证客户端 `connect 127.0.0.1:37015`。
- 通过后由 Codex 审核并决定 Phase 1 Go/No-Go。

## 2026-12-14 — 任务 003 客户端反馈

- 用户第二次从 Northstar Launcher 启动，看见 Northstar 标识并确认私人天使城运行正常。首次进入的对局归属未知。不能据此确认第二次连接的是之前启动的独立专服。保留 R-003-01 阻塞状态，待核实连接及资源采样。
- 用户未看到消耗战。v1.31.16 源码将 aitdm 列入私人模式并归入 PvPvE，搜索按本地化显示名匹配。实际界面原因未知。该模式不是当前移动验证的必要条件。
- 官方源码（2026-12-14 核对） [模式表](https://github.com/R2Northstar/Northstar/blob/v1.31.16/mods/Northstar.CustomServers/mod/scripts/vscripts/lobby/sh_lobby.gnut#L19-L24)、[图标映射](https://github.com/R2Northstar/Northstar/blob/v1.31.16/mods/Northstar.CustomServers/mod/scripts/datatable/playlist_items.csv#L2-L3)、[分类与搜索](https://github.com/R2Northstar/Northstar/blob/v1.31.16/mods/Northstar.Client/mod/scripts/vscripts/ui/menu_mode_select.nut#L210-L332)。

## 2026-12-14 — 恢复 R-003-01，验证独立专服连接

- 先前因客户端需要用户操作暂停。用户已验证 Northstar 私人天使城并明确要求继续。指令 2 已领取，保留原信箱请求，回复指令 3。
- 独立专服此前已停止。实际连接、服务端地图和客户端资源仍待本机核验。仅继续 Phase 1，不把任务派发记为验收通过。

## 2026-12-14 — P1-003-01 指令 3：独立专服连接完成

- 领取指令 3（来源 92a6f78），回执 62fb3b8。
- 客户端单开采样：16/16、30.42 s、平均 CPU 0.43%、峰值 2670.6 MiB。
- 本轮独立专服（角色：专用服务器），实际 UDP 37016，软件渲染，`+map mp_angel_city`；`MapSpawn`/`PostEntityInit`，无主服务器注册尝试。
- 客户端最初 `127.0.0.1`、`[::1]`、`localhost` 均超时，服务端无连接包；执行 `net_usesocketsforloopback 1` 后连接成功。
- 客户端日志：16:46:26–30 加载 `mp_angel_city`，`LevelInit`、`MapSpawn`；服务端日志：16:46:31 玩家实体初始化，16:46:47 intro 完成。
- 双进程采样：16/16、30.31 s；客户端 17.46%/2705.8 MiB，专服 0.06%/1458.2 MiB。
- 用户正常退出：客户端 16:49:26 `LevelShutdown: mp_angel_city`，16:49:30 `Disconnect by user.`；本轮专服已停止，无进程残留。
- 报告已更新；等待 Codex/用户进行 Phase 1 Go/No-Go。

## 2026-12-14 — Phase 1 审核通过（Go）

- Codex 审核提交 `9d43262`：Phase 1 通过（Go）；依据 7.4/7.5/8 节，本机回环连接、天使城加载、专服玩家初始化、用户移动、资源采样及退出符合 ROADMAP 条件。
- 已按收尾指令更新 TASKS、ROADMAP、PROGRESS、HANDOFF 和 `reports/003_northstar.md`；报告与反馈中的本轮具体 PID 已替换为进程角色，采样值与历史结论保留。
- 信箱 `R-003-02` 标 `done`，停止等待。未重测、未改游戏配置、未启动采集或训练。

## 2026-12-14 — Phase 2 获批与信箱定时调整（远程 cbc415b）

- 用户批准进入 Phase 2，晚于指令 4 的待批准说明。Phase 1 收尾与新任务分开，保留待领取指令。下一任务方案见 tasks/004_observation.md。
- DeepSeek 在提交审核请求后立即运行 wait。第 5、10、15、20、25、30 分钟分别检查，最多 6 次，收到有效回复立即返回。旧进程不会热更新。
- Linux Python 单元测试 13 项通过，模拟验证第 30 分钟取信、提前返回和 Git 耗时不累积。未在 Windows 实等 30 分钟。

## 2026-12-14 — P2-004-01：任务 004 第一轮只读核对

- 领取 P2-004-01（来源 3349d6e），推送回执 215a435。
- Windows 单元测试：**26/26 通过**。
- 合成样例 `logs/synthetic_observations_demo.jsonl`（已忽略）：checker 退出码 0，`samples=2`、`missing.jump_pressed=2`、`landing_candidates=0`；明确标注为合成数据，不是游戏实测。
- 已核对已安装 v1.31.16 脚本：位置/速度/接地/墙跑/输入轴/跳跃回调/`Time()` 的源码调用与上下文；普通铁驭客户端/服务器实际可用性、`Time()` 单位、跳跃事件语义仍为未知。
- 未启动游戏、未采集、未部署模组、未修改配置、未训练。
- 通信诊断：只读绑定探针有唯一匹配的部分证据；发送时核验未知/未实现，不访问浏览器、不发消息。
- 报告：`reports/004_observation.md`；请求 R-004-01，等待 Codex 审核。

## 2026-12-14 — P2-004-01 指令 6：服务端探针脚手架

- 领取指令 6（来源 d88db50），回执 8f79154。
- 在项目 `northstar/mods/ProjectPilot.Observation` 准备未部署的 `mod.json` 和服务端空入口 `pp_observation.gnut`；`RunOn: SERVER && MP`，`ServerCallback.After: PP_Observation_Init`，无自动采样/线程/文件输出。
- 核对服务端接口：`GetMapName`、`GetPlayerArray`、`IsAlive`、`AddCallback_OnClientDisconnected`、`CodeCallback_OnClientDisconnected`、换图重载、`printl` 日志；区分脚本可见条件与外部核验条件。
- 新增静态脚手架测试；Windows 全部测试 **29/29 通过**。
- 明确隔离：未复制到游戏目录，未部署；若未来部署，停止服务器后放入/移除 `R2Northstar/mods` 并重启，不改配置文件。
- 后续拟在单人天使城做 30 秒时钟对照；本指令未授权部署或实测。
- 报告已追加；请求 R-004-02，等待 Codex 审核。

## 2026-12-14 — R-004-02 指令 7：离线时钟对照工具

- 回执 `9232de6`；在 `tools/check_clock.py`、`tests/test_clock_diagnostics.py` 实现 `PP_CLOCK_V1` 解析、独立接收时钟、批次过滤、解析/计算分离。
- 注入模拟时钟的 31 条秒制/毫秒制样例：原始增量 30/30000、接收跨度 30e9 ns、比值 1.0/1000.0；不输出 `time_s`。
- 真实 CLI 读取 31 行过快，接收跨度 0，标记 `receive_batched_or_zero_interval` 且不可靠；证明接收时间受缓冲影响，不能单独证明引擎单位。
- 已覆盖乱序、重复、丢行、时间回退、非有限值、批量到达、数据不足和截断。
- 身份区分：找到 `IsTitan`/`IsPlayer`/`GetPlayerClass`/观战者示例，但无可靠的服务端“仅铁驭”单条件；玩家数 + `IsAlive` 不充分。
- 游戏目录外独立测试配置：文档/`-profile` 只显示游戏目录内 profile；无可靠外部路径证据，记为未知/不支持。
- Windows 全部 37/37；本机未提交绑定测试 8 项是差异来源，未提交无关文件。
- 未启动游戏、未部署、未采集、未改配置、未训练；请求 R-004-03，等待审核。

## 2026-12-14 — R-004-03 指令 8：时钟工具误判修正

- 领取指令 8（来源 1d03b9d），回执 6713483；仅修改离线工具、测试、报告和信箱文件。
- 复现并修正两处误判：
  - 31 条 `time_raw=seq`、接收间隔 1000 ns、跨度 30000 ns 曾被判可靠；现在 capture 固定 31 条、每秒 1 条、每段 ±0.25 秒、总跨度 ±1 秒，接收跨度异常即不可靠。
  - 缺少最后一条（0..29）曾被判可靠；现在 capture 固定 `expected_samples=31`，产生 `sample_count_mismatch`。
- 分离文件回放与计时验证：`check()` 默认 `replay`，CLI 读取文件固定标记 `replay_without_capture_time`，`reliable=false`，接收跨度和比值置 `null`，保留原始增量和完整性检查。
- 加固输入/输出：拒绝重复 JSON 键、非有限常量、`1e999` 和超大整数；非有限增量/比值置 `null` 并标异常；严格 JSON、不回显原始行或路径。
- 补测局部密集到达但总时长正常、首尾缺失、多余记录、合法秒/毫秒、CLI 回放与不回显。
- Windows 全部 **52/52**；已提交测试模块 **44/44**；8 项本机未提交绑定测试为差异来源，未提交无关文件。
- 未安装、未改游戏或 Northstar、未启动游戏、未部署、未采集真实数据、未训练、未操作网页。
- 报告已追加更正（保留第 9 节历史）；请求 R-004-04，等待审核。

## 2026-12-14 — R-004-04 指令 9：合成增量联调

- 领取指令 9（来源 9420239），回执 a46b666；仅新增只读增量读取器、独立写入端、测试和脱敏报告。
- `tools/clock_incremental.py`：仅允许 `logs/` 直属的 `pp_clock_synthetic_*.jsonl`；分片和无关行处理；完整换行到达时立即用读取端 `monotonic_ns`；有限等待；超时、文件截断/替换/缺失、尾部不完整均标不可靠；沿用第 8 条 31 条/1 秒/±0.25 秒/±1 秒容差。
- `tools/clock_synthetic_writer.py`：独立进程按单调时钟绝对期限每秒追加并 `flush()`，`seq`/`time_raw` 为 0..30。
- `tests/test_clock_incremental.py`：模拟时钟覆盖分片写入、无关行、批量刷新、尾部截断、文件截断、超时、非合成路径拒绝、写入端序列。
- 自动测试：Windows **61/61**；已提交测试模块 **53/53**。
- Windows 实跑一次约 30 秒：samples 31、receive_span 30.016 s、min 0.984 s、max 1.016 s、ratio 0.9994669509594883、issues 无、reliable true、writer 退出 0；未放宽阈值。
- 限制：只证明本机合成链路；不证明真实游戏日志刷新延迟、缓冲或引擎时钟单位。
- 未访问真实游戏日志、未改游戏/Northstar、未启动游戏、未部署、未采集玩家数据、未训练、未操作网页。
- 报告已追加；请求 R-004-05，等待审核。

## 2026-12-14 — R-004-05 指令 10：截止边界与写入结果合并

- 领取指令 10（来源 11f10e3），回执 c39eccd；仅修改合成工具、测试和脱敏文档。
- 修正超时误判：读取数据前和判成功前均检查绝对截止时间；`clock() >= deadline` 即 `timeout`、不可靠；最后一次 sleep 限制在剩余时间内。
- 回归测试：31 条在 1..31 秒到达、`timeout_s=30.5` 时 `samples=30`、`timeout`、不可靠；40 秒窗口对照仍通过。
- 联调结果合并：写入进程非零退出追加 `writer_failed`，等待超时追加 `writer_wait_timeout`，两者均 `reliable=false`、CLI 非零退出；控制台与摘要使用同一结果，不透传子进程原始输出。
- 模拟进程测试覆盖读取成功但写入失败/等待超时；新增文件替换身份检测测试。
- Windows 全部 **67/67**；已提交测试模块 **59/59**；未重复 30 秒实跑，未放宽阈值。
- 未访问真实游戏日志、未改游戏/Northstar、未启动游戏、未部署、未采集、未训练、未操作网页；请求 R-004-06，等待审核。

## 2026-12-14 — R-004-06 指令 11：服务端手动命令接线

- 领取指令 11（来源 0cc6bfe），回执 262c53b；仅修改项目工作副本内的观测脚手架、测试和脱敏文档。
- 核对 ConCommands 依据：`gettingstarted.md:201-225`、`mod.cpp:159-230`、`squirrel.cpp:107-118`、`modmanager.cpp:39-58/91-105/139-145`、`squirrel.h:429-441`；确认 `"SERVER"` 映射服务端 VM、无参数调用 `Call(name)`、带参数为一个字符串数组。
- `ProjectPilot.Observation` 升至 `0.0.2`，新增 `pp_clock_start` / `pp_clock_stop` 两个 `SERVER` 命令；函数 `PP_Clock_StartCommand` / `PP_Clock_StopCommand` 均为无参数。
- 回调只打印固定 `PP_CLOCK_CMD_V1 ... enabled=0`，不输出 `PP_CLOCK_V1`、不回显参数、不读玩家数据、不建线程、不写文件；`PP_Observation_Init` 仍为空。
- 只接线无参数形式；带参数形式、实际加载/打印、调用来源限制均未验证；`SERVER` 上下文不证明本机专服。
- 更新静态测试：命令白名单、上下文、函数签名、初始化无自动触发，并保留采样/输入/文件写入禁令。
- Windows 全部 **70/70**；已提交测试模块 **62/62**；静态检查不代表编译或运行通过。
- 未部署、未启动游戏、未访问真实游戏日志、未采集、未训练、未操作网页；请求 R-004-07，等待审核。

## 2026-12-14 — R-004-07 指令 12：临时部署只读预检

- 领取指令 12（来源 31a03cf），回执 010964c；仅做只读预检和脱敏文档。
- 两个文件清单：`mod.json` 759 字节、SHA-256 `bff7cb9b...9844`；`pp_observation.gnut` 1068 字节、SHA-256 `e2a64521...cad3`；工作副本字节与提交 `4bb1872` blob 完全一致。
- 安装目录目标 `R2Northstar/mods/ProjectPilot.Observation` 不存在；父级均无 ReparsePoint/链接/目录联接；未发现 `Titanfall2`/`NorthstarLauncher`/`r2ds` 进程。
- 记录仅新增、绝不覆盖的临时部署步骤，以及只移回本次新增且未变文件的恢复步骤；本轮未执行。
- 按 AGENTS.md 第 3 节需要用户明确批准；等待 Codex 确认授权，状态 `blocked`，停止等待。
- 未写游戏目录、未启动游戏、未读真实日志、未采集、未训练、未操作网页；请求 R-004-08。

## 2026-12-14 — R-004-08 指令 13：一次性空入口部署实测

- 领取指令 13（来源 805543b），回执 277c543；用户已明确批准本次临时部署与测试后移出。
- 重新预检源文件与 `4bb1872` 一致（759/1068 字节，SHA-256 未变）；目标不存在、父级无链接、无游戏进程；配置 `ns_report_server_to_masterserver 0`、`ns_auth_allow_insecure 1`。
- 仅新增部署两个文件到 `R2Northstar/mods/ProjectPilot.Observation`，复制后哈希一致；未覆盖已有文件。
- 同一份部署进行启动尝试：`+hostip` 版本到达就绪但因监听 `::`/既有 KeyValues 警告先关闭；`-ip`+`+hostip` 版本在 `Host_Init` 后退出；最终 `-ip 127.0.0.1` 版本成功。
- 成功加载：模组 0.0.2、脚本、两个 ConCommand、`PP_Observation_Init`、`mp_angel_city` 的 MapSpawn/PostEntityInit；无脚本编译错误。
- 命令证据：`pp_clock_start` 标记 1 次（19:06:49），`pp_clock_stop` 标记 1 次（19:07:33），`PP_CLOCK_V1` 采样标记 0 次；无自动触发。
- 通过定向控制台输入发送一次 `quit`；日志 `HostState: GameShutdown` / `DestroyVM SERVER`（19:09:31），进程和 UDP 37016 均退出。
- 恢复：两个文件哈希未变，移至 `logs/deployment_restore_20261214_190104/`，只删除空目录；目标目录确认不存在，无额外内容。
- 限制：UDP 监听显示 `::`；防火墙三配置文件均 `BlockInbound` 且未发现 37016 入站规则；未做外部可达性探测，不能把配置证据当作主动证明。
- 仓库测试 70/70；已提交模块 62/62；未启动客户端、未采集玩家数据、未训练、未操作网页；请求 R-004-09，等待审核。

## 2026-12-14 — R-004-09 指令 14：技术复核与隔离缺口

- 领取指令 14（来源 221c95b），回执 6cc8add；仅本地只读复核，无新部署授权。
- 梳理三次启动：第一次 `+hostip` 到达就绪但未执行命令；第二次 `-ip`+`+hostip` 在 `Host_Init` 后退出；第三次仅 `-ip` 成功执行两个命令。记录第二次后直接重试为流程偏差，不推断原因。
- 监听依据：源码 `dedicated.cpp:245` 追加 `+net_usesocketsforloopback 1`；FAQ 提到回环设置；未找到 `-ip`/`+hostip` 对 UDP 绑定的明确说明，`::` 语义仍未知。
- 防火墙：`Get-NetFirewallRule` 权限不足；`netsh` 只读文本解析发现 353 条启用入站允许规则、136 条候选，其中 101 条为 Program/Protocol/Port/RemoteIP/LocalIP 均为 Any 且适配 Public。当前策略不能证明仅回环或排除公网暴露；计数来自文本解析，不是 API 级评估。
- 报告新增下一次实测前的隔离检查与中止条件：意外监听、异常退出、注册尝试、非预期接入等立即停服恢复，不自行改参数重启。
- 未部署、未启动服务器、未做网络探测、未采集、未训练、未操作网页、未改配置；仓库测试 70/70，已提交模块 62/62。
- 请求 R-004-10，等待审核。

## 2026-12-14 — R-004-10 指令 15：防火墙解析勘误

- 领取指令 15（来源 2e3f90f），回执 b6e4007；仅离线核查原解析逻辑，不重新查询系统、不提权、不探测。
- 原命令无 `verbose`；解析器缺失字段默认 `Any`；只识别英文 `Rule Name`/字段名；未处理本地化、未知字段、重复字段；分块只依赖英文 `Rule Name`。
- 合成文本验证：明确 Any 与缺失 Program/Service 都成为候选；未知 `Programm:` 导致假候选；未知 `已启用:` 导致假阴性；相邻规则字段不互补；本地化 `规则名称:` 使分块身份不稳健；具体其他程序可排除。
- 撤回 136/101 作为已确认例外数量的结论；改称“未验证假设下的文本候选”。实际有效防火墙范围无法确认，不能据此认定安全；`::` 不等于仅回环。
- 保留第 19.4 节中止条件；不建议关闭防火墙或批量禁用规则；未重新查询系统、未获取/上传原始规则、未部署/启动/探测/采集/训练/操作网页。
- 仓库测试 70/70；已提交模块 62/62；请求 R-004-11，等待审核。

## 2026-12-14 — R-004-11 指令 16：服务端线程与浮点输出核查

- 领取指令 16（来源 fd291a1），回执 7dc155e；仅只读查阅本地脚本/源码/文档，未联网。
- 线程：`thread`（小写）、`WaitFrame()`（大写 W/F）、`waitthread`、`IsNewThread()`、`OnThreadEnd` 均有服务端示例；`WaitFrame` 只表示一帧，不能等同固定 tick。
- 停止：`EndSignal` / `FlagEnd` 为文档和服务端示例中的协作停止方式；未找到 `thread.kill`/`StopThread` 示例，直接 kill 记为未知。
- 换图清理：`ModScriptCallback.DestroyCallback`（`mod.h:33`）、`ServerCallback.Destroy`（`mod.cpp:294-300`）在 VM 销毁前调用（`squirrel.cpp:223-242`）；任务 003 日志可见 MapSpawn 与 DestroyVM 交替，支持作为清理点，但“每次换图必触发”仍为源码推断/未知。
- 浮点输出：服务端示例含 `printl`/`printt` 拼接 `Time()`、`format("%.1f")`/`"%.2f"`；解析器要求行首 `PP_CLOCK_V1 `、严格 JSON、整数 `seq`、有限数字 `time_raw`。日志前缀、精度损失、字符串数字、换行和 JSON 格式均可能不兼容。
- 未修改模组/工具、未启动游戏/专服、未采集、未训练、未操作浏览器、未修改配置；仓库测试 70/70，已提交模块 62/62。
- 请求 R-004-12，等待审核。

## 2026-12-14 — R-004-12 指令 17：服务端日志前缀适配器

- 领取指令 17（来源 c7220e4），回执 092f58b；仅项目内离线适配，不接入读取流程。
- 新增 `tools/clock_log_adapter.py`：严格匹配 `[YYYY-MM-DD] [HH:MM:SS] [SCRIPT SV] [info] PP_CLOCK_V1 ` 前缀，支持 LF/CRLF，只剥离匹配前缀并复用 `check_clock.parse_line`。
- 无关行返回 None；已识别诊断行的截断、跨行/缺换行、重复键、非有限值、字符串数字等统一抛固定 ValueError，不回显内容。
- 新增 `tests/test_clock_log_adapter.py` 13 项纯合成测试，覆盖合法 LF/CRLF、错误频道/级别、伪造/嵌套标记、跨行/缺换行、重复键、非有限值、字符串数字、科学计数法、小数精度，并对照原解析器。
- Windows 全部测试 **83/83**；已提交模块 **75/75**；8 项本机额外绑定测试未提交。
- 未修改模组、现有读取器或配置；未接触真实日志、未联网、未部署、未启动游戏/专服、未采集、未训练、未操作浏览器；隔离仍未通过。
- 请求 R-004-13，等待审核。

## 2026-12-14 — R-004-13 指令 18：适配器版本边界与递归错误

- 领取指令 18（来源 8008bdd），回执 f69ff6d；仅修改适配器、测试和脱敏文档。
- `PP_CLOCK_V10/V11/V123` 等完整其他版本返回 None；真正缺分隔符/截断的 V1 仍抛固定 ValueError。
- 时间戳数字限定 ASCII `[0-9]`；非 ASCII 数字返回 None，仅验证形状。
- 解析时 `RecursionError` 转换为固定 ValueError；不改递归上限，不捕获所有异常。
- 测试增至 22 项：非 ASCII 时间戳、其他版本、V1 缺分隔符、mock 递归异常、非递归异常透传，以及 CRLF/UTF-8 跨块、同块多行、末尾残行。
- Windows 全部 **92/92**；已提交模块 **84/84**；8 项本机额外绑定测试未提交。
- 未修改生产读取器/模组/配置；未接触真实日志、未联网、未部署/启动/采集/训练/操作浏览器；隔离仍未通过。
- 请求 R-004-14，等待审核。

## 2026-12-14 — R-004-14 指令 19：增量读取器服务端前缀模式

- 领取指令 19（来源 1e8637c），回执 7ff51a1；仅修改读取函数模块、测试和脱敏文档。
- `read_incremental_clock` 新增仅关键字 `server_prefix=False`，默认行为不变。
- 显式 True 时按字节保留 LF/CRLF、严格 UTF-8 解码，只使用 `parse_server_line`；坏编码/无效诊断行归入固定 issue `invalid_server_log_record`，不计样本、不回显。
- 保留合成路径限制、独立接收时钟、run 过滤、批次/间隔、残行和超时判定；未新增真实日志入口，CLI 未改。
- 新增 7 项读取器联调测试：31 条 1 秒、同批集中、CRLF+中文跨块、同块多行、错误频道/裸行/其他 run、损坏 UTF-8、尾部残行；默认模式原测试仍通过。
- Windows 全部 **99/99**；已提交模块 **91/91**；8 项本机额外绑定测试未提交。
- 未接触真实日志、未联网、未部署/启动/采集/训练/操作浏览器、未改模组/配置；隔离仍未通过。
- 请求 R-004-15，等待审核。

## 2026-12-14 — R-004-15 指令 20：批次接收时间更正

- 领取指令 20（来源 a36f88f），回执 883abba；仅修改读取函数、测试和脱敏文档。
- 修复同一次非空 read 内逐行调用 `clock()` 导致的假间隔：每批只取一次接收时间，同批完整行共享；跨块行以终止换行所在批次为准；裸行/前缀模式一致。
- 保留读取前后截止检查、路径限制、run 过滤、批次/间隔、残行与超时；未改 `check_clock`、CLI 或写入器。
- 回归：31 条一次读取在两种模式下均为 samples=31、跨度 0、`receive_batched_or_zero_interval`、不可靠；跨批残行+下一完整行共享批次时间；1 秒分批和 30.5 秒截止测试仍通过。
- Windows 全部 **101/101**；已提交模块 **93/93**；8 项本机额外绑定测试未提交。
- 未接触真实日志、未部署/启动/采集/训练/操作浏览器、未改模组/配置；隔离仍未通过。
- 请求 R-004-16，等待审核。

## 2026-12-14 — R-004-16 指令 21：秒制/毫秒制假设比较

- 领取指令 21（来源 b5ba7c2），回执 34f5096；仅新增离线模块、测试和脱敏文档。
- 新增 `tools/clock_hypotheses.py`：复用 `analyze` capture 模式，独立评估秒制（1.0/0.25/1.0）与毫秒制（1000/250/1000）；31 条、1 秒接收、上游 issues 原样传入。
- 唯一通过时标记 `seconds_candidate` / `milliseconds_candidate`，其余 `unknown`；不输出记录、不生成 `time_s`、不自动校正、未接读取器/CLI。
- 11 项合成测试覆盖两组正常、非零起点、其他倍率、中间突跳、重复序号、批到达、缺样、上游错误阻断及输入不变。
- Windows 全部 **112/112**；已提交模块 **104/104**；8 项本机额外绑定测试未提交。
- 未接触真实日志、未联网、未改模组/配置、未探测、未部署/启动/采集/训练/操作浏览器；隔离仍未通过。
- 请求 R-004-17，等待审核。

## 2026-12-14 — R-004-17 指令 22：读取摘要单位对照

- 领取指令 22（来源 0cb5783），回执 4f5bea9；仅改读取模块、测试和脱敏文档。
- `read_incremental_clock` 新增仅关键字 `compare_units=False`；仅 True 时增加 `unit_comparison`，使用同一批 records 和读入阶段原始 issues 调用 `compare_clock_units`。
- 上游问题在秒制公差错误合并前复制，保留超时/残行/解析失败/批到达；打开失败也为 unknown；仅允许 expected_samples=31，其他值抛 ValueError。
- 原 `reliable`/`issues` 语义和默认结构不变；候选不作为验收通过；未改 CLI/写入器/模组/配置。
- 8 项新测试：两种格式/两种倍率、毫秒候选且原摘要 False、坏行/残行/批到达/超时 unknown、默认无字段、非31拒绝、打开失败 unknown、无 records。
- Windows 全部 **120/120**；已提交模块 **112/112**；8 项本机额外绑定测试未提交。
- 未接触真实日志、未联网、未改模组/配置、未探测、未部署/启动/采集/训练/操作浏览器；隔离仍未通过。
- 请求 R-004-18，等待审核。

## 2026-12-14 — R-004-18 指令 23：截止对照更正与服务端时钟证据

- 领取指令 23（来源 07eb391），回执 5870148；仅改测试和脱敏文档，未改生产代码。
- 新增有对照的截止测试：31 条前缀记录按秒到达，末条 batch 在截止前、post-check 恰好到期；到期时 samples=31、跨度 30 秒、原摘要/两组假设均含 timeout、候选 unknown；放宽到 32 秒时得到 seconds_candidate。空文件测试保留但不再视为独立 timeout 证据。
- 只读核对 `wait`：文档 `async.md:38-46` 秒单位，服务端示例 `_ai_cloak_drone.gnut:140,206`、`_ai_drone.gnut:86,93` 等；暂停/host_timescale 对 wait 的影响未知。
- 文件级状态与线程参数示例：`file.militiaTitlesIndex`、`file.chatterEvents`、`file.flagCarrier`、`thread ...(args)`、`waitthread ...(args)`、闭包捕获；生命周期/传参语义未知。
- Windows 全部 **121/121**；已提交模块 **113/113**；8 项本机额外绑定测试未提交。
- 未接触真实日志、未联网、未改模组/配置、未探测、未部署/启动/采集/训练/操作浏览器；隔离仍未通过。
- 请求 R-004-19，等待审核。

## 2026-12-14 — R-004-19 指令 24：空服时钟诊断草案

- 领取指令 24（来源 0e13172），回执 d05be6c；仅新增草案文本、测试和脱敏文档。
- 草案保存为 `northstar/drafts/clock_probe.gnut.txt`，未加入模组/清单/命令/自动入口，0.0.2 模组及测试未改。
- 静态审查结构体初始化、循环、格式串、Time 类型、函数可见性、单次锁、停止、空玩家检查；列出服务端结构体示例缺失、`%.9f`、暂停/缩放、线程退出时序等未知项。
- 新增 4 项文本/协议测试：不在 mods/未注册/无自动启动、锁先于线程、逐次检查/31 上限/最后不等待、提取格式串合成 31 条经 `parse_server_line` 验证。
- Windows 全部 **125/125**；已提交模块 **117/117**；8 项本机额外绑定测试未提交。
- 未接线/启用/部署/运行草案；未接触真实日志、未联网、未改模组/配置、未探测/启动/采集/训练/操作浏览器；隔离仍未通过。
- 请求 R-004-20，等待审核。

## 2026-12-14 — R-004-20 指令 25：草案控制结构强化

- 领取指令 25（来源 9721cf3），回执 88e6588；仅改草案测试和脱敏文档，草案/0.0.2 未变。
- 测试改为逐函数完整控制语句与相邻关系匹配；四个内存变体（空玩家 true、break→continue、wait 前插入独立输出、停止 active=true）均被拒绝，变体不写回。
- 格式串改用真实 Python `%` 运算；31 条秒制/毫秒制记录经固定前缀、独立模拟接收时钟、`parse_server_line` 和 `compare_clock_units` 分别得到 candidate；30 条为 unknown。
- Windows 全部 **126/126**；已提交模块 **118/118**；8 项本机额外绑定测试未提交。
- 未接线/运行/部署草案；未接触真实日志、未联网、未改模组/配置、未探测/启动/采集/训练/操作浏览器；隔离仍未通过。
- 请求 R-004-21，等待审核。

## 2026-12-14 — R-004-21 指令 26：管理员只读防火墙检查尝试

- 领取指令 26（来源 5533c28），回执 5216b7f；先确认无既有管理员结果。
- 仅进行一次 `Start-Process -Verb RunAs` 受限查询尝试；系统启动阶段返回“参数不正确”，未执行查询、未产生脱敏汇总、未启动管理员查询进程。
- 按指令不重试、不再请求提权；本次授权记录为中止。未读取任何防火墙规则，未保存/上传原始规则、地址、路径或主机名。
- 当前活动配置/默认入站/规则匹配全部未知；不复用已撤回计数，不把缺失字段当 Any；不证明仅回环或公网可达。
- 未修改系统/配置/防火墙；未探测网络、未部署/启动游戏或专服、未采集、未训练、未操作浏览器。
- 仓库测试 126/126；已提交模块 118/118；请求 R-004-22，等待审核。

## 2026-12-14 — R-004-22 指令 27：启动参数诊断与 0.0.3 候选包

- 领取指令 27（来源 bc2a7cd），回执 a08c3c8；普通权限连续完成离线工作。
- 启动参数诊断：原参数 32,891 字符，超过 Windows 约 32,767 上限；小占位符正常，等长占位符普通子进程报“filename or extension is too long”，12,200 字符占位符（参数 32,563）正常；`-File` 被执行策略拒绝。最小修正为压缩编码负载到上限以下；UAC/管理员路径未验证，未 RunAs/提权/改策略。
- 新增 `northstar/drafts/clock_probe_0.0.3/` 两个 `.txt`：复用草案核心与 0.0.2 命令接口；补齐导出、空初始化、Destroy 停止；批次占位符默认拒绝，只允许 32 位小写十六进制；单次锁、逐轮检查、31 上限、无自动启动；原草案/模组未改。
- 5 项候选测试：清单/入口一致、无自动、默认/错误批次拒绝、锁与停止、格式串→实际增量读取→单位比较；30 条提前停止 unknown。
- Windows 全部 **131/131**；已提交模块 **123/123**；8 项本机额外绑定测试未提交。
- 实测前缺口：Squirrel 未编译/加载、批次未替换、wait 暂停/缩放、Destroy/VM 时序、真实日志前缀、隔离/防火墙、管理员 UAC 均未验证。
- 未安装/探测/接触真实日志/改游戏目录/部署/启动/采集/训练/操作浏览器；请求 R-004-23，等待审核。

## 2026-12-14 — 恢复 R-004-08

此前等待临时部署授权。用户已明确同意首次模组加载测试及测试后移出。Codex 核对 60578b0 的两份文件哈希与第 17 节清单一致，仓库 62 项测试通过。仅授权本次 0.0.2 空入口在本机私人专服验证，不含玩家数据采集或训练。部署、编译加载、命令输出与恢复结果仍待 Windows 实测。

## 2026-12-14 — 任务 004 一次性只读授权

用户已同意由 DeepSeek 对本机 Windows 防火墙做一次管理员只读检查。范围与停止条件见 tasks/004_observation.md。记录时第 25 条尚待领取，未覆盖或追加信箱指令。待 R-004-21 交接后由 Codex 正式派发。尚未执行，实测继续暂停。

## 2026-12-14 — 信箱轮询调整

OpenCode 新启动的 wait 在第 2 至 30 分钟检查 15 次，先读 STATUS，再核对回复版本。Codex 已调整为状态优先，平台定时任务最短为 10 分钟，保留原周期。Linux 119 项测试通过，含模拟计时及状态不变仅更新正文的回归。

## 2026-12-14 — R-004-23 指令 28：候选占位符修正与跨批次过滤

- 领取指令 28（来源 fe4d8da），回执 a3d374d；只修改 0.0.3 候选 `.txt` 与相关测试。
- 候选文本：移除 `PP_Clock_Probe` 的 global 导出，只保留清单四个入口；删除冗余占位符常量，全文占位符只剩 `PP_CLOCK_BATCH` 初始化一处；验证改为长度 32 + 小写十六进制，默认占位符（30 字符）和 `draft_only`（10 字符）均被拒绝；守卫、单次锁、逐轮中止、停止/销毁不变。
- 测试增至 7 项：导出集合恰等于清单入口；内存渲染严格校验合成批次和唯一替换点；结构守卫/中止；格式串到增量读取与单位比较；提前停止 unknown；另一合法批次 31 条 → 0 条、timeout、unknown；目标/其他批次交替 → 只统计目标 31 条。
- 计数：11 个 git 跟踪模块 **126/126**；`test_mailbox` 9/9（bc2a7cd 的 8→9 已计入）；5c65aab 同一模块集合静态计数 124；全套 discover **134/134**（含 8 项本机未提交绑定测试）。
- 缺口：Squirrel 编译/加载、真实批次替换、wait 暂停/缩放、Destroy/VM 时序、真实日志前缀、隔离/防火墙、管理员 UAC 均未验证。
- 未变更 0.0.2/原草案；未运行候选、读真实日志、联网调查、探测、改配置、部署、启动游戏或专服、采集、训练、操作浏览器；请求 R-004-24，等待审核。

## 2026-12-14 — 任务 004 新增一次只读检查授权

用户已同意在 Codex 审核通过精简方案后再尝试一次管理员只读检查。范围见 tasks/004_observation.md 末节。记录时指令 29 尚待领取，未修改信箱，未启动检查。实测仍暂停。
