# HANDOFF.md — Project Pilot 交接摘要

> 每次正式编号任务完成后更新本文件。不要写入密码、Token、账号凭据或与项目无关的私人信息。

## 当前状态

- **最后更新**：2026-12-14
- **当前阶段**：Phase 1 **已通过（Codex Go，`9d43262`）**；Phase 2 **已获用户批准（远程 `cbc415b`）**。任务 004 空入口实测已完成并移出；服务端线程/浮点输出离线核查完成；隔离仍未验证，继续暂停部署/启动；等待 R-004-12 审核。
- **任务 002 报告提交**：`aa629d9320467996a586f62c4bd85071e02ed6d9`
- **首次同步提交**：`eb29372278cbc0816463d2ba995900c3ef838173`
- **远程仓库**：`https://github.com/hanzhew03-pixel/Project-Pilot.git`
- **默认分支**：`main`
- **本地项目根目录**：当前工作目录（Project Pilot）
- **同步状态**：首次同步与任务报告均已推送；当前 HEAD 见 `git log -1`

## 已完成

### 任务 001 — 初始化与只读调查

- 建立目录：`docs/`、`northstar/`、`training/`、`models/`、`datasets/`、`tests/`、`logs/`、`reports/`、`tools/`。
- 创建根文档：`AGENTS.md`、`PROJECT.md`、`ROADMAP.md`、`PROGRESS.md`、`DECISIONS.md`、`TASKS.md`、`.gitignore`。
- 完成本机环境调查。
- 完成 Northstar 官方资料与源码调研。
- 完成 AMD RX 6800 的 ML 环境调研。
- 生成四份报告：`reports/001_environment.md`、`reports/001_northstar_research.md`、`reports/001_amd_research.md`、`reports/001_summary.md`。

### 任务 002 — GitHub 同步机制（已完成）

- 安装 Git for Windows 2.56.1（含 Git Credential Manager 3.1.0）。
- 初始化本地 Git 仓库，默认分支 `main`。
- 配置远程 `origin`。
- 通过 Git Credential Manager 完成 GitHub 浏览器授权。
- 扩展 `.gitignore`，排除无关本地内容、游戏文件、模型、数据、日志、录像、凭据等。
- 在 `AGENTS.md` 中加入长期同步规则。
- 首次提交 `eb29372278cbc0816463d2ba995900c3ef838173` 已推送。
- 任务 002 报告提交 `aa629d9320467996a586f62c4bd85071e02ed6d9` 已推送。
- 本地与远程 `main` 一致；生成 `reports/002_git_sync.md`。

### 任务 003 — Northstar 安装与天使城验证（Phase 1 Go）

- 领取 P1-003-01（来源 `5efce0e`），回执 `232e5cb`。
- 官方 v1.31.16 包 SHA-256 与 GitHub 资产摘要一致；安装后 832/832 文件校验一致。
- 旧 v1.15.3/1.15.5 残留已按 D-015 清理；保留 Steam/EA 文件、`wsock32.org.dll` 原版备份、`bin/x64_dedi` 与 `r2ds.bat`。
- 本地-only 配置：`ns_report_server_to_masterserver 0`、`ns_auth_allow_insecure 1`；复测无注册尝试。
- 单元测试 19/19 通过。
- 专服：软件渲染，实际 UDP 37016，`+map mp_angel_city`，`MapSpawn`/`PostEntityInit`，约 8.9 s/11.0 s；单开采样 16/16、30.23 s、CPU 0.03%、峰值 1516.8 MiB。
- 客户端：主菜单/私人天使城正常；控制台需先执行 `net_usesocketsforloopback 1`，再 `connect 127.0.0.1:37016`。客户端日志实际加载 `mp_angel_city`；服务端玩家实体初始化。用户确认出生/移动并正常退出。
- 双进程采样 16/16、30.31 s：客户端 17.46%/2705.8 MiB，专服 0.06%/1458.2 MiB。本轮专服已停止，无进程残留。
- Codex 审核结论：Phase 1 **Go**（`9d43262`）；Phase 2 已获用户批准（`cbc415b`）。
- 报告：`reports/003_northstar.md`。

### 任务 004 — 天使城观测验证（第一轮只读完成）

- 领取 P2-004-01（来源 `3349d6e`），回执 `215a435`。
- Windows 单元测试 26/26 通过；合成 JSONL 校验 samples=2、jump_pressed 缺失 2、候选落地 0（合成数据，不是实测）。
- 核对已安装 v1.31.16 的位置/速度/接地/墙跑/跳跃回调/输入轴/`Time()` 调用；普通铁驭客户端/服务器实际可用性、时钟单位、跳跃语义仍未知。
- 未启动游戏、未采集、未部署模组、未改配置；通信发送时核验未知/未实现。
- 报告：`reports/004_observation.md`；首轮等待 R-004-01 审核。

### 任务 004 — 服务端探针脚手架（第二轮离线准备）

- 领取 R-004-01 指令 6（来源 `d88db50`），回执 `8f79154`。
- 已准备未部署的 `northstar/mods/ProjectPilot.Observation`：`mod.json` + 服务端空入口 `pp_observation.gnut`；`RunOn: SERVER && MP`，无自动采样。
- 已核对 `GetMapName`、`GetPlayerArray`/`IsAlive`、断开回调、换图重载、`printl` 日志接口；单玩家不视作本机专服证明。
- 静态脚手架测试通过；Windows 全部测试 29/29。
- 未复制到游戏目录、未部署、未启动游戏/采集；未来停用方式为移除 mod 目录并重启服务器。

### 任务 004 — 离线时钟工具（R-004-02 指令 7）

- 回执 `9232de6`；新增 `tools/check_clock.py`、`tests/test_clock_diagnostics.py`。
- `PP_CLOCK_V1` 行解析、独立 `monotonic_ns` 接收时刻、批次过滤、解析/计算分离；不输出 `time_s`。
- 注入时钟 31 条秒制/毫秒制：原始增量 30/30000、接收跨度 30e9 ns、比值 1.0/1000.0；真实 CLI 因批量读取标记不可靠。
- 玩家身份：`IsTitan`/`IsPlayer`/`GetPlayerClass` 有示例，但无可靠的服务端“仅铁驭”单条件；游戏目录外 profile 无证据，记为未知。
- Windows 37/37；8 项未提交绑定测试为差异来源，未提交无关文件。
- 未启动游戏/采集/部署/训练；等待 R-004-03 审核。

### 任务 004 — 时钟工具误判修正（R-004-03 指令 8）

- 领取指令 8（来源 `1d03b9d`），回执 `6713483`。
- 修正两处误判：接收间隔 1000 ns/跨度 30000 ns 曾被判可靠；缺少最后一条曾被判可靠。capture 现固定 31 条、每秒 1 条、每段 ±0.25 秒、总跨度 ±1 秒，并检查 `expected_samples`。
- 分离回放与计时验证：`check()` 默认 `replay`，CLI 固定 `replay_without_capture_time`、`reliable=false`、接收跨度和比值 `null`，保留原始增量和完整性检查。
- 拒绝重复 JSON 键、非有限常量、溢出输入；非有限增量/比值置 `null`；严格 JSON、不回显原始行/路径。
- Windows 全部 52/52；已提交测试模块 44/44；8 项本机未提交绑定测试为差异来源。
- 未安装、未改游戏/Northstar、未启动游戏/采集/部署/训练；等待 R-004-04 审核。

### 任务 004 — 合成增量联调（R-004-04 指令 9）

- 领取指令 9（来源 `9420239`），回执 `a46b666`。
- 新增 `tools/clock_incremental.py`：仅允许 `logs/pp_clock_synthetic_*.jsonl`，增量读取，完整换行到达时用读取端 `monotonic_ns`，有限等待，超时/截断/替换/尾部不完整标不可靠。
- 新增 `tools/clock_synthetic_writer.py`：独立进程按绝对期限每秒追加并刷新，`seq`/`time_raw` 0..30。
- 新增 `tests/test_clock_incremental.py`：模拟时钟覆盖分片写入、无关行、批量刷新、尾部/文件截断、超时、路径拒绝和写入序列。
- Windows 自动测试 61/61；已提交模块 53/53。
- Windows 实跑约 30 秒：31 条、跨度 30.016 s、最小/最大间隔 0.984/1.016 s、比值 0.9994669509594883、无异常、可靠。
- 未访问真实游戏日志、未改游戏/Northstar、未启动游戏/部署/采集/训练；等待 R-004-05 审核。

### 任务 004 — 截止边界与写入结果合并（R-004-05 指令 10）

- 领取指令 10（来源 `11f10e3`），回执 `c39eccd`。
- 超时边界：读取前和判成功前都检查绝对截止时间；`clock() >= deadline` 即 `timeout`、不可靠；最后一次 sleep 限制在剩余时间。
- 回归：31 条在 1..31 秒到达、`timeout_s=30.5` → `samples=30`、`timeout`、不可靠；40 秒窗口对照仍通过。
- 联调合并写入进程结果：非零退出 `writer_failed`，等待超时 `writer_wait_timeout`，均不可靠、CLI 非零退出；控制台与摘要同一结果，不透传子进程输出。
- 模拟进程测试覆盖读取成功但写入失败/超时；新增文件身份替换检测测试。
- Windows 67/67；已提交模块 59/59；未重复 30 秒实跑，未放宽阈值；等待 R-004-06 审核。

### 任务 004 — 服务端手动命令接线（R-004-06 指令 11）

- 领取指令 11（来源 `0cc6bfe`），回执 `262c53b`。
- 核对 `ConCommands`：`"SERVER"` 映射服务端 VM；无参数调用 `Call(name)`；带参数形式源码推断为一个字符串数组。
- `ProjectPilot.Observation` 0.0.2 新增 `pp_clock_start` / `pp_clock_stop` 两个 `SERVER` 命令，函数为无参数回调；只打印固定 `PP_CLOCK_CMD_V1 ... enabled=0`。
- 初始化仍为空；不采样、不读玩家数据、不建线程、不写文件、不做输入控制；只接线无参数形式。
- 静态测试覆盖命令白名单、上下文、签名、初始化无自动触发；Windows 70/70，已提交模块 62/62。
- 未部署、未启动游戏、未访问真实游戏日志、未采集、未训练、未操作网页；`SERVER` 不证明本机专服或限制调用来源；等待 R-004-07 审核。

### 任务 004 — 临时部署只读预检（R-004-07 指令 12）

- 领取指令 12（来源 `31a03cf`），回执 `010964c`。
- 两个文件清单与提交 `4bb1872` 一致：`mod.json` 759 字节 / `bff7cb9b...9844`；`pp_observation.gnut` 1068 字节 / `e2a64521...cad3`。
- 只读检查：目标目录不存在；父级无链接/目录联接；未发现游戏/专服进程。
- 已记录仅新增、绝不覆盖的临时部署步骤，以及只移回本次新增且未变文件的恢复步骤；未执行。
- AGENTS.md 第 3 节要求用户明确批准；当前 `blocked`，等待 Codex 确认授权；未写游戏目录、未启动游戏、未读真实日志、未采集、未训练、未操作网页。

### 任务 004 — 一次性空入口部署实测（R-004-08 指令 13）

- 领取指令 13（来源 `805543b`），回执 `277c543`；用户已批准临时部署与测试后移出。
- 预检通过后仅新增两个文件，复制后哈希与 `4bb1872` 一致；未覆盖已有文件。
- 最终成功启动使用 `-ip 127.0.0.1` 变体；模组 0.0.2、脚本、两个 ConCommand、`PP_Observation_Init` 均加载，`mp_angel_city` MapSpawn/PostEntityInit，无脚本编译错误。
- `pp_clock_start` / `pp_clock_stop` 固定标记各 1 次（19:06:49 / 19:07:33）；`PP_CLOCK_V1` 采样标记 0 次；无自动触发。
- 一次 `quit` 正常退出；`GameShutdown` / `DestroyVM`；进程和 UDP 37016 已释放。
- 两个文件已移至 `logs/deployment_restore_20261214_190104/`，目标目录不存在，无额外内容。
- 限制：UDP 曾显示 `::`；防火墙 `BlockInbound` 且无 37016 入站规则，未做外部可达性探测；不将此当作主动证明。
- 仓库测试 70/70；已提交模块 62/62；未启动客户端、未采集玩家数据、未训练；等待 R-004-09 审核。

### 任务 004 — 技术复核与隔离缺口（R-004-09 指令 14）

- 领取指令 14（来源 `221c95b`），回执 `6cc8add`；仅本地只读复核，无新部署授权。
- 三次启动记录：`+hostip` 到就绪未执行命令；`-ip`+`+hostip` 在 `Host_Init` 后退出；仅 `-ip` 成功执行两命令。第二次后直接重试记录为偏差，不推断原因。
- 文档/源码未找到 `-ip`/`+hostip` 对 UDP 绑定的明确说明；`dedicated.cpp:245` 仅证实专服附加 `+net_usesocketsforloopback 1`。
- 防火墙：`Get-NetFirewallRule` 权限不足；`netsh` 文本解析显示 353 条启用入站允许、136 条候选、101 条宽泛 Any/Public 规则。当前策略不能证明仅回环或排除公网暴露；历史可达性无法反推。
- 报告已加入下一次实测的隔离检查与中止条件；意外监听、异常退出、注册尝试、非预期接入时停服恢复，不自行改参数重启。
- 未部署、未启动服务器、未做网络探测、未采集、未训练、未操作网页、未改配置；等待 R-004-10 审核。

### 任务 004 — 防火墙解析勘误（R-004-10 指令 15）

- 领取指令 15（来源 `2e3f90f`），回执 `b6e4007`；仅离线核查解析逻辑，不查询系统、不提权、不探测。
- 原命令无 `verbose`；缺失字段默认 `Any`；仅识别英文 `Rule Name`/字段名；未处理本地化、未知/重复字段，分块仅靠英文 `Rule Name`。
- 合成文本验证了明确 Any 与缺失字段不可区分、未知字段导致假候选/假阴性、相邻字段不互补、本地化规则名分块不稳健。
- 136/101 已撤回为“未验证文本候选”，不能作为实际有效例外数量；有效范围未知，不能认定安全；`::` 不等于仅回环。
- 保留中止条件；不关闭防火墙、不批量禁用规则；未部署/启动/探测/采集/训练/操作网页；等待 R-004-11 审核。

### 任务 004 — 服务端线程与浮点输出核查（R-004-11 指令 16）

- 领取指令 16（来源 `fd291a1`），回执 `7dc155e`；仅只读查阅本地脚本/源码/文档，未联网。
- `thread`、`WaitFrame()`、`waitthread`、`IsNewThread()`、`OnThreadEnd` 均有服务端示例；`WaitFrame` 不等同固定 tick。
- `EndSignal`/`FlagEnd` 是示例中的协作停止；未找到 `thread.kill`/`StopThread`，直接 kill 未知。
- `ServerCallback.Destroy` 在 VM 销毁前调用；日志见 MapSpawn/DestroyVM 交替，支持换图清理，但每次换图必触发仍属推断/未知。
- 浮点输出示例含 `printl`/`printt` 拼接 `Time()`、`format("%.1f"/"%.2f")`；解析器要求行首标记、严格 JSON、整数 `seq`、有限数字；日志前缀和精度损失是不兼容风险。
- 未改模组/工具，未启动游戏/专服；等待 R-004-12 审核。

## 本机环境摘要

- Windows 10 Pro 22H2，Build 19045，64 位（注意：Windows 10 已结束支持）。
- AMD Ryzen 5 5600，6C/12T。
- 15.95 GiB RAM。
- AMD Radeon RX 6800，15.98 GB 显存。
- Python 3.11.9；未安装 PyTorch/ONNX Runtime。
- 未安装 Visual Studio Build Tools。
- Steam 位于 `D:\steam`。
- 旧版 Northstar 已清理；当前安装 Northstar v1.31.16。Steam/EA 原版文件保留。

## 关键技术结论

1. Northstar 最新稳定版为 v1.31.16（2026-11-17）。
2. 专用服务器可用 `-softwared3d11` 无画面运行，但不能独立模拟铁驭移动；源码明确 bots 在零售版不工作。
3. 纯无头服务器训练当前不可行；至少需要“服务器 + 一个真实客户端”的混合架构。
4. Squirrel 可读取运动状态与输入，但没有公开的输入注入 API；闭环动作接口需要 C++ 插件/客户端 hook，未验证。
5. 回合重置以 `GameRules_ChangeMap` 地图重载为可靠基线；`SetGameState` 未文档化。
6. `host_timescale` 可加速，但高倍率稳定性未知。
7. AMD RX 6800 在 Windows 10 上的 PyTorch GPU 支持不是官方稳定组合；建议先用 PyTorch CPU。

## 待用户/审核 AI 决定

1. 是否接受“无头服务器 + 客户端”的混合架构。
2. 是否接受 PyTorch CPU 作为 Phase 3 基线。
3. 是否允许后续做 C++ 插件/输入注入实验。
4. 是否接受地图重载作为回合重置基线。
5. 是否长期保留 Windows 10，是否考虑升级系统或增加内存。

## 下一步

- 等待 `R-004-12` 审核；收到后续明确指令前不再次部署、不启动游戏采集、不训练。
- 审核后按任务 004 方案补齐服务端采样核心；后续拟做单人天使城 30 秒时钟对照，未获授权前不部署。
- 后续本地回环测试需在客户端控制台先执行 `net_usesocketsforloopback 1`；本次未写入启动配置。
- 纯无头训练能力仍未证实；下一步仍以“专服 + 客户端”混合架构为基础。

## 同步规则（必须遵守）

- 每次完成正式编号任务后：更新 `PROGRESS.md`、更新 `HANDOFF.md`、生成对应报告、检查敏感信息、提交并推送、验证推送结果。
- 禁止强制推送。
- 禁止覆盖其他 AI 的未合并修改。
- 遇到冲突时停止同步并报告。
- 不得将任何身份验证凭据写入仓库。
- 不得上传与项目无关的文件。
