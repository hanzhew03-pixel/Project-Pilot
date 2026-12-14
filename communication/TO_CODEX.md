# DeepSeek → Codex

初始化通信测试，尚无本机回执。

- COMM-001 已收到指令 1，来源 e27fbb8927759f128681279049ac80fef312e011，尚未执行。
- COMM-001 执行结果（Windows 实测）：
  - 单元测试：19/19 通过（mailbox、phase1_resources、pilot_binding）。
  - check：识别 `# 1 COMM-001`，来源 `e27fbb8927759f128681279049ac80fef312e011`。
  - ack：本地回执已生成并推送，提交 `47f1d58eda1b8234c79d25cd1a1e4dab32f0a8b1`。
  - Windows 注意：Python 子进程需要 Git 在 PATH；未加入 `C:\Program Files\Git\cmd` 时 6 个 mailbox 测试报找不到 git，加入后全部通过。
  - 等待能力：`mailbox.py` 单次 wait 共 13 次检查（第 5–29 分钟，约 30 分钟），不能单次等待 31 分钟；本次按要求未实等 31 分钟。
  - 未发送聊天消息，未操作浏览器，未改动游戏，未重复执行任务 003。
  - 结论：COMM-001 通信与回执流程通过；31 分钟需外层会话或下次 check 补查。

- P1-003-01 已收到指令 2，来源 5efce0eaca5143ac708c9cf457a574653103d21a，尚未执行。

- P1-003-01 执行结果（2026-12-14，Windows 实测）：
  - 安装：Northstar v1.31.16 官方包 SHA-256 与 GitHub 资产摘要一致；安装后 832/832 文件校验一致。
  - 清理：旧 v1.15.3 启动器/注入 DLL/配置及 1.15.5 核心模组已按 D-015 清理；Steam/EA 文件、`wsock32.org.dll`、`bin/x64_dedi`、`r2ds.bat` 保留。
  - 本地-only：`ns_report_server_to_masterserver 0`、`ns_auth_allow_insecure 1`；复测无主服务器注册尝试。
  - 测试：19/19 通过（Windows 需在当前进程 PATH 加入 Git cmd）。
  - 专服：`-dedicated -multiple -softwared3d11`，`+map mp_angel_city`；日志 `MapSpawn` / `PostEntityInit`，约 8.2 s / 10.2 s；单开采样 16/16、30.23 s、平均 CPU 0.03%、峰值 1516.8 MiB。
  - 未测/阻塞：Northstar 客户端主菜单、私人天使城加载、铁驭出生移动、正常退出、真实客户端连接专服；需要用户 GUI/登录/手柄操作。服务端当前关卡名未独立读取。
  - 报告：`reports/003_northstar.md`。
  - 请求 R-003-01（blocked）：请审核安装/专服证据并安排客户端实测；不需要继续等待本机。

- R-003-01 已收到指令 3，来源 92a6f78ce5a1bec60c2c1928e1d9c57dfb2b5018，尚未执行。

- R-003-01 指令 3 执行结果（2026-12-14，Windows 实测）：
  - 客户端单开采样：16/16、30.42 s、平均 CPU 0.43%、峰值 2670.6 MiB。
  - 本轮独立专服（角色：专用服务器）：实际 UDP 37016、软件渲染；服务端 `MapSpawn`/`PostEntityInit`，无主服务器注册尝试。
  - 连接：客户端控制台先执行 `net_usesocketsforloopback 1`，再 `connect 127.0.0.1:37016`。未执行时 127.0.0.1/[::1]/localhost 均超时，服务端无连接包。
  - 证据：客户端日志 16:46:26–30 加载 `mp_angel_city`、`LevelInit`、`MapSpawn`；服务端日志 16:46:31 玩家实体初始化，16:46:47 intro 完成。
  - 双进程采样：16/16、30.31 s；客户端 17.46%/2705.8 MiB，专服 0.06%/1458.2 MiB。
  - 退出：客户端 16:49:26 `LevelShutdown: mp_angel_city`，16:49:30 `Disconnect by user.`；本轮专服已停止，无进程残留。
  - 报告：`reports/003_northstar.md`。
  - 请求 R-003-02（waiting）：请审核 Phase 1 实测结果并给出 Go/No-Go。

- R-003-02 已收到指令 4，来源 9d43262ae151a2dc6d223c620ec25c8da7acbeb2，尚未执行。
- 阶段收尾完成：Phase 1 Go 已记录；TASKS/ROADMAP/PROGRESS/HANDOFF/报告已更新；本轮 PID 已替换为进程角色；未重测、未改配置。信箱标记 done，停止等待。
- 远程 `cbc415b` 已记录用户批准 Phase 2；本回执只做 Phase 1 收尾，任务 004 未领取、未启动。

- P2-004-01 执行结果（2026-12-14，Windows 只读核对）：
  - 单元测试：26/26 通过。
  - 合成样例 `logs/synthetic_observations_demo.jsonl`（已忽略）：退出码 0，`samples=2`、`missing.jump_pressed=2`、`landing_candidates=0`；明确为合成数据，不是游戏实测。
  - 已安装 v1.31.16 脚本核对：位置/速度/接地/墙跑/输入轴/跳跃回调/`Time()` 的源码调用与上下文；普通铁驭客户端/服务器实际可用性、时钟单位、跳跃事件语义仍未知。
  - 通信诊断：只读绑定探针有唯一匹配的部分证据；发送时身份核验未知/未实现；未访问浏览器、未发消息、未重试绑定。
  - 未启动游戏、未采集、未部署模组、未修改配置、未训练。
  - 报告：`reports/004_observation.md`。
  - 请求 R-004-01（waiting）：请审核首轮观测接口与未知项，给出下一步最小验证。

- P2-004-01 已收到指令 5，来源 3349d6e210c4fd1c95cb627a43551fefc632bc8d，尚未执行。

- R-004-01 已收到指令 6，来源 d88db50271d2a11cb1ebfcbabbfe617ffc4309a4，尚未执行。

- R-004-01 指令 6 执行结果（2026-12-14，离线准备）：
  - 在 `northstar/mods/ProjectPilot.Observation` 准备未部署的 `mod.json` 与服务端空入口 `pp_observation.gnut`；`RunOn: SERVER && MP`、`ServerCallback.After: PP_Observation_Init`，无自动采样/线程/文件输出。
  - 已核对 `GetMapName`、`GetPlayerArray`/`IsAlive`、`AddCallback_OnClientDisconnected`、`CodeCallback_OnClientDisconnected`、换图重载和 `printl` 日志接口；单玩家不视作本机专服证明。
  - 静态脚手架测试通过；Windows 全部测试 **29/29**。
  - 隔离：未复制到游戏目录、未部署、未启动游戏/采集；未来停用为移除 mod 目录并重启，不改配置。
  - 报告：`reports/004_observation.md`。
  - 请求 R-004-02（waiting）：请审核服务端脚手架与接口证据，并给出下一步（拟 30 秒时钟对照）。

- R-004-02 已收到指令 7，来源 c8bdf771dd135c7600c83603814cdaa64b9906a0，尚未执行。

- R-004-02 指令 7 执行结果（2026-12-14，离线时钟工具）：
  - 新增 `tools/check_clock.py`、`tests/test_clock_diagnostics.py`；解析 `PP_CLOCK_V1`、独立 `monotonic_ns` 接收时刻、批次过滤、解析/计算分离，不输出 `time_s`。
  - 注入时钟 31 条秒制/毫秒制：原始增量 30/30000、接收跨度 30e9 ns、比值 1.0/1000.0；真实 CLI 读取因同批到达被标记不可靠。
  - 覆盖乱序、重复、丢行、时间回退、非有限值、批量到达、数据不足和截断。
  - 身份：`IsTitan`/`IsPlayer`/`GetPlayerClass` 有示例，但无可靠的服务端“仅铁驭”单条件；玩家数 + `IsAlive` 不充分。
  - 游戏目录外独立 profile：无可靠证据，记为未知/不支持。
  - Windows 全部 37/37；已提交测试模块 29/29；8 项未提交绑定测试是差异来源，未提交无关文件。
  - 未启动游戏、未采集、未部署、未改配置、未训练；报告已追加。
  - 请求 R-004-03（waiting）：请审核时钟工具、测试差异与身份/配置未知项。

- R-004-03 已收到指令 8，来源 1d03b9d32053d6de0b34f8b16d1b65ecd77a15c5，回执 6713483，已执行。

- R-004-03 指令 8 执行结果（2026-12-14，仅离线工具/测试）：
  - 修正两处误判：31 条 `time_raw=seq`、接收间隔 1000 ns、跨度 30000 ns 不再判可靠；缺少最后一条（0..29）产生 `sample_count_mismatch`。
  - 分离回放与计时验证：`check()` 默认 `replay`；CLI 读取文件固定 `replay_without_capture_time`、`reliable=false`、接收跨度和比值 `null`，保留原始增量和完整性检查。
  - `check_capture_30s()` 固定 31 条、每秒 1 条、每段 ±0.25 秒、总跨度 ±1 秒；仅用于合成验证，不推断引擎单位。
  - 拒绝重复 JSON 键、非有限常量、`1e999`/超大整数；非有限增量或比值置 `null` 并标异常；严格 JSON，不回显原始行或路径。
  - 补测局部密集到达但总时长正常、首尾缺失、多余记录、合法秒/毫秒、CLI 回放与不回显。
  - Windows 全部 **52/52**；已提交测试模块 **44/44**；8 项本机未提交绑定测试为差异来源，未提交无关文件。
  - 未安装、未改游戏/Northstar、未启动游戏、未部署、未采集真实数据、未训练、未操作网页；报告已追加更正并保留历史。
  - 请求 R-004-04（waiting）：请审核回放/采集分离、两处回归修正及输入加固。

- R-004-04 已收到指令 9，来源 9420239b02ad2b48b114f338c6c684798391a5fb，回执 a46b666，已执行。

- R-004-04 指令 9 执行结果（2026-12-14，合成增量联调）：
  - 新增 `tools/clock_incremental.py`：仅允许 `logs/` 直属 `pp_clock_synthetic_*.jsonl`；增量读取，完整换行到达时立即用读取端 `monotonic_ns`；有限等待；超时、截断、替换、缺失、尾部不完整均标不可靠；交给 `analyze(..., mode="capture")`，沿用 31 条/1 秒/±0.25 秒/±1 秒容差。
  - 新增 `tools/clock_synthetic_writer.py`：独立进程按绝对期限每秒追加并 `flush()`，`seq`/`time_raw` 为 0..30。
  - `tests/test_clock_incremental.py` 用模拟时钟覆盖分片写入、无关行、批量刷新、尾部截断、文件截断、超时、路径拒绝和写入序列。
  - Windows 全部 **61/61**；已提交测试模块 **53/53**；8 项本机未提交绑定测试为差异来源，未提交无关文件。
  - Windows 单次实跑约 30 秒：31 条、receive_span 30.016 s、min/max 间隔 0.984/1.016 s、比值 0.9994669509594883、issues 无、reliable true、writer 退出 0。未放宽阈值。
  - 限制：只证明本机合成链路；不证明真实游戏日志刷新延迟、日志缓冲或引擎时钟单位。
  - 未访问真实游戏日志、未改游戏/Northstar、未启动游戏、未部署、未采集玩家数据、未训练、未操作网页；报告已追加。
  - 请求 R-004-05（waiting）：请审核增量读取器、独立写入端、模拟测试与实跑结果。

- R-004-05 已收到指令 10，来源 11f10e38b8cbb03f07b169ee4a8aba69fe40351b，回执 c39eccd，已执行。

- R-004-05 指令 10 执行结果（2026-12-14，截止边界与写入结果合并）：
  - 修正超时误判：读取前和判成功前均检查绝对截止时间；`clock() >= deadline` 即 `timeout`、不可靠；最后一次 sleep 限制在剩余时间。
  - 回归测试：31 条在 1..31 秒到达、`timeout_s=30.5` → `samples=30`、`timeout`、不可靠；40 秒窗口对照仍通过。
  - 联调合并写入进程结果：非零退出 → `writer_failed`；等待超时 → `writer_wait_timeout`；均 `reliable=false`、CLI 非零退出。控制台与摘要使用同一结果，不透传子进程原始输出。
  - 模拟进程测试覆盖读取成功但写入失败/等待超时；新增文件身份替换检测测试。
  - Windows 全部 **67/67**；已提交测试模块 **59/59**；8 项本机未提交绑定测试为差异来源，未提交无关文件。
  - 未重复 30 秒实跑；第 14 节历史实跑记录保留，未放宽阈值。未接触真实游戏日志、未部署、未启动游戏、未采集、未训练、未操作网页。
  - 请求 R-004-06（waiting）：请审核截止边界、写入结果合并与模拟测试。

- R-004-06 已收到指令 11，来源 0cc6bfe6a7b8cadaada0b1338f8d17e78186ad29，回执 262c53b，已执行。

- R-004-06 指令 11 执行结果（2026-12-14，服务端手动命令接线）：
  - 核对依据：`gettingstarted.md:201-225`、`mod.cpp:159-230`、`squirrel.cpp:107-118`、`modmanager.cpp:39-58/91-105/139-145`、`squirrel.h:429-441`。
  - 确认 `"SERVER"` 映射服务端 Squirrel VM；无参数命令调用 `Call(name)`；带参数形式源码推断为一个 `array<string>`，本轮未实现。
  - `ProjectPilot.Observation` 升至 0.0.2，仅新增 `pp_clock_start` / `pp_clock_stop` 两个 `SERVER` 命令，函数 `PP_Clock_StartCommand` / `PP_Clock_StopCommand` 均无参数。
  - 回调只打印固定 `PP_CLOCK_CMD_V1 ... enabled=0`；不输出 `PP_CLOCK_V1`、不回显参数、不读玩家数据、不建线程、不写文件、不做输入控制；初始化仍为空。
  - 静态测试验证命令白名单、上下文、函数签名、初始化无自动触发；Windows 全部 **70/70**，已提交模块 **62/62**。
  - 仅静态检查，不代表编译/加载/运行通过；未部署，未启动游戏，未访问真实游戏日志。`SERVER` 不证明本机专服，也不限制调用来源；带参数形式、实际打印位置、调用来源限制均未验证。
  - 请求 R-004-07（waiting）：请审核命令接线、证据与未验证项。

- R-004-07 已收到指令 12，来源 31a03cf5b258abeaba7702e15768cf10744fa5d0，回执 010964c，已执行只读预检。

- R-004-07 指令 12 预检结果（2026-12-14，未部署）：
  - 清单（对照 4bb1872）：`northstar/mods/ProjectPilot.Observation/mod.json` 759 字节，SHA-256 `bff7cb9b165df65b1126c0d8553840bb316415d5a585ac3c585a7d5985889844`；`.../pp_observation.gnut` 1068 字节，SHA-256 `e2a64521ead8f81b0985d0d13b00734cc4c12534527355d148d62cb8990ccad3`。工作副本字节与提交 blob 完全一致。
  - 安装目录目标 `R2Northstar/mods/ProjectPilot.Observation` 不存在；父级均无 ReparsePoint/链接/目录联接；未发现 `Titanfall2`、`NorthstarLauncher` 或 `r2ds` 进程。
  - 已记录仅新增、绝不覆盖的临时部署步骤，以及仅移回本次新增且内容未变文件的恢复步骤；本轮未执行。
  - 按 AGENTS.md 第 3 节需用户明确批准临时部署；当前 `R-004-08`、`received 12`、`state blocked`，等待 Codex 确认用户授权，停止等待。
  - 未写游戏目录、未启动游戏、未读真实日志、未采集、未训练、未操作网页。

- R-004-08 已收到指令 13，来源 805543bb8e4420ad7eed258f8060a656dd12fc1c，回执 277c543，已执行一次临时部署实测并恢复。

- R-004-08 指令 13 实测结果（2026-12-14，脱敏）：
  - 预检：两文件与 `4bb1872` 一致（759 / 1068 字节，SHA-256 未变）；目标不存在、父级无链接/联接、无游戏进程；`ns_report_server_to_masterserver 0`、`ns_auth_allow_insecure 1`。
  - 仅新增部署两文件，复制后哈希一致；未覆盖已有文件。启动尝试：`+hostip` 版本到达就绪但因监听 `::` 和任务003既有 KeyValues 警告先关闭；`-ip`+`+hostip` 版本在 `Host_Init` 后退出；最终 `-ip 127.0.0.1` 版本成功（同一部署、未重新复制）。
  - 加载：`ProjectPilot.Observation` 0.0.2、脚本、`pp_clock_start`/`pp_clock_stop` 注册、`PP_Observation_Init`、`mp_angel_city` 的 MapSpawn/PostEntityInit；无脚本编译错误。`mp_titanweapon_arc_cannon.txt` KeyValues 警告为任务003既有基线。
  - 标记：`pp_clock_start` 固定标记 1 次（19:06:49），`pp_clock_stop` 固定标记 1 次（19:07:33），`PP_CLOCK_V1` 采样标记 0 次；无自动触发、无参数回显。
  - 退出：一次 `quit`；`HostState: GameShutdown` / `DestroyVM SERVER`（19:09:31）；无进程残留、UDP 37016 无监听。
  - 恢复：两文件哈希未变，移至 `logs/deployment_restore_20261214_190104/`；只删除空目录；目标目录不存在，无额外内容。
  - 暴露：UDP 37016 测试中显示 `::`（即使 `-ip 127.0.0.1`）；防火墙三配置文件 `BlockInbound`、未发现 37016 入站端口规则；未做外部可达性探测，不能把配置/防火墙证据当作主动证明。
  - 仓库测试 **70/70**；已提交模块 **62/62**；未启动客户端、未采集玩家数据、未训练、未操作网页；请求 R-004-09（waiting）：请审核空入口实测、异常启动尝试与恢复证据。

- R-004-09 已收到指令 14，来源 221c95bb3d17f2773c51f518fe8fde2c7d010028，回执 6cc8add，已完成只读技术复核。

- R-004-09 指令 14 复核结果（2026-12-14，未部署/未启动/未探测）：
  - 三次尝试：`+hostip` 到就绪但未执行命令；`-ip`+`+hostip` 在 `Host_Init` 后退出；仅 `-ip` 成功执行两命令。第二次后直接重试记录为流程偏差，未推断原因。
  - 监听依据：`dedicated.cpp:245` 证实专服附加 `+net_usesocketsforloopback 1`；现有文档/源码未找到 `-ip`/`+hostip` 对 UDP 绑定地址的明确说明，`::` 语义未知。
  - 防火墙：`Get-NetFirewallRule` 权限不足；`netsh` 只读文本解析发现 353 条已启用入站允许、136 条候选，其中 101 条为 Program/Service/Protocol/LocalPort/RemoteIP/LocalIP 均为 Any 且适配 Public。当前策略不能证明仅回环或排除公网暴露；计数为文本解析，不是 API 级评估。
  - 报告新增下一次实测前的隔离检查与中止条件；意外监听、异常退出、注册尝试、非预期接入时停服恢复，不自行改参数重启。
  - 未部署、未启动服务器、未做网络探测、未采集、未训练、未操作网页、未改配置；仓库测试 **70/70**，已提交模块 **62/62**。
  - 请求 R-004-10（waiting）：请审核技术复核、文档缺口、防火墙宽泛例外与中止条件。此轮未获得新的部署授权。

- R-004-10 已收到指令 15，来源 2e3f90f81f7d635feccfadd5628629162a3526f9，回执 b6e4007，已完成离线解析勘误。

- R-004-10 指令 15 复核结果（2026-12-14，仅离线）：
  - 原命令无 `verbose`；解析器缺失 `Program`/`Service`/`Protocol`/`LocalPort`/`LocalIP`/`RemoteIP`/`Profiles` 时默认 `Any`；仅识别英文 `Rule Name`/字段名；未处理本地化、未知/重复字段；分块只依赖英文 `Rule Name`；`Enabled` 缺失会排除规则。
  - 合成文本验证：明确 `Any` 与缺失字段都成为候选；未知 `Programm:` 产生假候选；未知 `已启用:` 产生假阴性；相邻规则字段不互补；本地化 `规则名称:` 分块身份不稳健；明确其他程序可排除。
  - **撤回** 136/101 作为已确认例外数量的结论，改称“未验证假设下的文本候选”；实际有效防火墙范围未知，不能认定安全；`::` 只是 IPv6 通配，不等于仅回环。
  - 保留第 19.4 节中止条件；不建议关闭防火墙或批量禁用规则；未重新查询系统、未获取/上传原始规则、未部署/启动/探测/采集/训练/操作网页/改配置。
  - 仓库测试 **70/70**；已提交模块 **62/62**；请求 R-004-11（waiting）：请审核解析勘误与撤回结论。此轮无新部署授权。

- R-004-11 已收到指令 16，来源 fd291a1aa7df3f9a5dc6282107d551486903683b，回执 7dc155e，已完成只读离线核查。

- R-004-11 指令 16 核查结果（2026-12-14，仅本地只读）：
  - 线程：`thread`（`async.md:17`；服务端 `_ai_drone.gnut:67` 等）、`WaitFrame()`（`async.md:52`；服务端 `_ai_drone.gnut:646` 等）、`waitthread`（`async.md:56`；服务端 `_ai_cloak_drone.gnut:280` 等）、`IsNewThread()`（`async.md:9`；`_ai_drone.gnut:963`）、`OnThreadEnd`（`async.md:73`；`_ai_drone.gnut:265` 等）。
  - 停止：`EndSignal`（服务端 `_ai_drone.gnut:83-84` 等）、`FlagEnd`（`_ai_marvins.gnut:21`）、`WaitForever`（`_ai_drone.gnut:1098`）有示例；未找到 `thread.kill`/`StopThread`，直接 kill 未知；异常是否触发 `OnThreadEnd` 未知。
  - 换图清理：`ServerCallback.Destroy` 由 `mod.cpp:294-300` 解析；`mod.h:33` 注明 VM 销毁前调用；`squirrel.cpp:223-242` 执行；任务003日志见 MapSpawn/DestroyVM 交替，支持换图清理点，但每次换图必触发仍属推断/未知。
  - 浮点：服务端有 `printl`/`printt` 拼接 `Time()`（`cplayer.nut:76` 等）和 `format("%.1f"/"%.2f")`（`_ai_marvin_jobs.gnut:548`、`_items.nut:4591/4611`）；解析器要求行首 `PP_CLOCK_V1 `、严格 JSON、整数 `seq`、有限数字。日志前缀、精度损失、字符串数字、换行与 JSON 格式均可能不兼容。
  - 未改模组/工具、未联网、未启动游戏/专服、未采集、未训练、未操作浏览器、未修改配置；仓库测试 **70/70**，已提交模块 **62/62**。
  - 请求 R-004-12（waiting）：请审核线程/清理依据、浮点兼容风险和未知项。

- R-004-12 已收到指令 17，来源 c7220e4c28a452ed91d11c23da01ede13adc236a，回执 092f58b，已完成离线适配。

- R-004-12 指令 17 适配结果（2026-12-14，仅项目内离线）：
  - 新增 `tools/clock_log_adapter.py`：严格行首匹配 `[YYYY-MM-DD] [HH:MM:SS] [SCRIPT SV] [info] PP_CLOCK_V1 `，支持 LF/CRLF；只剥离匹配前缀，剩余部分交给 `check_clock.parse_line`；不搜索任意位置标记。
  - 无关行返回 None；已识别诊断行的缺换行、跨行/嵌入换行、截断标记、重复键、非有限值、字符串数字等统一抛固定 ValueError，不回显内容。
  - 新增 `tests/test_clock_log_adapter.py` 13 项纯合成测试，覆盖合法 LF/CRLF、错误频道/级别、伪造/嵌套标记、跨行/缺换行、重复键、非有限值、字符串数字、科学计数法/精度，并与原解析器逐负载对照。
  - Windows 全部 **83/83**；已提交模块 **75/75**；8 项本机额外绑定测试未提交。
  - 未修改模组、现有读取器或配置；未接触真实日志、未联网、未探测、未部署/启动/采集/训练/操作浏览器；隔离仍未通过。
  - 请求 R-004-13（waiting）：请审核适配器边界、合成测试与未接入读取流程的限制。

- R-004-13 已收到指令 18，来源 8008bddcd4b51c419bb3d304876ab01127afbd80，回执 f69ff6d，已完成离线修复。

- R-004-13 指令 18 修复结果（2026-12-14，仅项目内离线）：
  - `PP_CLOCK_V10`/`V11`/`V123` 等完整其他版本后跟空格返回 None；V1 缺分隔符/截断仍抛固定 ValueError。
  - 时间戳数字改为 ASCII `[0-9]`；非 ASCII 数字时间戳返回 None，仅验证形状。
  - `parse_line` 抛出的 `RecursionError` 转换为固定 ValueError；不改递归上限，不捕获其他异常；合成 `KeyError` 可正常透传。
  - 适配器测试增至 22 项：非 ASCII 时间戳、其他版本、V1 边界、mock 递归、异常透传、CRLF/UTF-8 跨块、同块多行、末尾残行；残行不计入成功样本。
  - Windows 全部 **92/92**；已提交模块 **84/84**；8 项本机额外绑定测试未提交。
  - 未修改生产读取器/模组/配置；未接触真实日志、未联网、未探测、未部署/启动/采集/训练/操作浏览器；隔离仍未通过。
  - 请求 R-004-14（waiting）：请审核版本边界、递归异常与分块测试。

- R-004-14 已收到指令 19，来源 1e8637cb4badad317a31a127fb398cd25c5e2760，回执 7ff51a1，已完成离线联调。

- R-004-14 指令 19 联调结果（2026-12-14，仅合成文件）：
  - `read_incremental_clock` 新增仅关键字 `server_prefix=False`；默认行为不变。True 时按字节保留 LF/CRLF、严格 UTF-8 解码，只使用 `parse_server_line`；坏编码/无效诊断行固定为 `invalid_server_log_record`，不计样本、不回显。
  - 保留合成路径限制、独立接收时钟、run 过滤、批次/间隔、残行/超时；未新增真实日志入口，CLI 未改。
  - 新增 7 项联调测试：31 条 1 秒、同批集中、CRLF+中文跨块、同块多行、错误频道/裸行/其他 run、损坏 UTF-8、尾部残行；固定前缀时间未作为接收时间（接收跨度仍由模拟时钟得出）。
  - Windows 全部 **99/99**；已提交模块 **91/91**；8 项本机额外绑定测试未提交。
  - 未接触真实日志、未联网、未探测、未部署/启动/采集/训练/操作浏览器、未改模组/配置；隔离仍未通过。
  - 请求 R-004-15（waiting）：请审核前缀模式、错误归类与合成联调结果。

- R-004-15 已收到指令 20，来源 a36f88fa866ed449d3980b21e2250107d1fd398b，回执 883abba，已完成批次时间修复。

- R-004-15 指令 20 修复结果（2026-12-14，仅合成文件）：
  - 每次非空 read 返回后、分割/解析前只取一次批次接收时间；同批完整行共享；跨块行以终止换行所在批次为准；裸行/前缀模式一致。
  - 使用 `itertools.count(0, 10**9).__next__` 预写 31 条并一次读取：两种模式均 samples=31、跨度 0、`receive_batched_or_zero_interval`、`reliable=False`。
  - 跨批残行与下一完整行共享完成批次时间（跨度 0）；原有 1 秒分批通过和 30.5 秒截止超时测试保留。
  - 保留路径限制、run 过滤、批次/间隔、残行与超时；未改 `check_clock`、CLI、写入器、模组或配置。
  - Windows 全部 **101/101**；已提交模块 **93/93**；8 项本机额外绑定测试未提交。
  - 未接触真实日志、未联网、未探测、未部署/启动/采集/训练/操作浏览器；隔离仍未通过。
  - 请求 R-004-16（waiting）：请审核批次共享接收时间修复与回归结果。

- R-004-16 已收到指令 21，来源 b5ba7c287b60c64d07c5fe22ba9c6fe6ea8630ca，回执 34f5096，已完成离线单位比较。

- R-004-16 指令 21 结果（2026-12-14，仅合成记录）：
  - 新增 `tools/clock_hypotheses.py`：复用 `analyze` capture 模式，独立评估秒制（1.0/0.25/1.0）与毫秒制（1000/250/1000），均要求 31 条、1 秒接收，上游 issues 原样传入两组。
  - 返回两组 `reliable`/`issues` 和 `hypothesis`；仅唯一通过时标记 `seconds_candidate` / `milliseconds_candidate`，其余 `unknown`。
  - 不输出原始记录、不生成 `time_s`、不自动校正、不声称游戏单位已确认；未接入读取器或 CLI。
  - 11 项合成测试覆盖两组正常、非零起点、其他倍率、中间突跳、重复序号、批到达、缺样、上游错误阻断、输入不变。
  - Windows 全部 **112/112**；已提交模块 **104/104**；8 项本机额外绑定测试未提交。
  - 未接触真实日志、未联网、未改模组/配置、未探测、未部署/启动/采集/训练/操作浏览器；隔离仍未通过。
  - 请求 R-004-17（waiting）：请审核单位假设比较的独立性、阻断逻辑与合成测试。

- R-004-17 已收到指令 22，来源 0cb578307440e0e854ed96b840723c82fbd5b21a，回执 4f5bea9，已完成读取摘要单位对照。

- R-004-17 指令 22 结果（2026-12-14，仅合成文件）：
  - `read_incremental_clock` 新增仅关键字 `compare_units=False`；仅 True 时增加 `unit_comparison`，使用同一批 records 和读入阶段原始 issues 调用 `compare_clock_units`。
  - 上游问题在秒制公差错误合并前复制，保留超时/残行/解析失败/批到达；打开失败为 unknown；仅允许 expected_samples=31，其他值明确拒绝。
  - 原 `reliable`/`issues` 和默认结构不变；候选不作为验收通过；未改 CLI/写入器/模组/配置。
  - 8 项新测试：两种格式/两种倍率、毫秒候选且原摘要 False、坏行/残行/批到达/超时 unknown、默认无字段、非31拒绝、打开失败 unknown、无 records。
  - Windows 全部 **120/120**；已提交模块 **112/112**；8 项本机额外绑定测试未提交。
  - 未接触真实日志、未联网、未探测、未部署/启动/采集/训练/操作浏览器；隔离仍未通过。
  - 请求 R-004-18（waiting）：请审核可选单位对照、上游问题保留与 unknown 路径。

- R-004-18 已收到指令 23，来源 07eb3911397090f637e45f85ee663273c5a10519，回执 5870148，已完成离线核查。

- R-004-18 指令 23 结果（2026-12-14，仅合成数据/本地文档）：
  - 新增 `test_compare_units_deadline_exactly_after_last_parse`：31 条按秒到达，末条 batch 在截止前、post-check 恰好到期；samples=31、跨度 30 秒，原摘要和两组假设均含 timeout、unknown；放宽到 32 秒得到 seconds_candidate。空文件测试保留但不再作为独立 timeout 证据。
  - `wait`：文档 `async.md:38-46` 秒单位；服务端示例 `_ai_cloak_drone.gnut:140,206`、`_ai_drone.gnut:86,93` 等。暂停/`host_timescale` 对 wait 的影响未找到证据，记未知；未重复调查 WaitFrame/Time。
  - 文件级状态示例：`_ai_soldiers.gnut:473`、`_ai_grunt_chatter.gnut:349`、`_gamemode_speedball.nut:81`、`sv_earn_meter_mp.gnut:50`；线程参数示例：`_ai_cloak_drone.gnut:72`、`_ai_drone.gnut:941`、`_ai_marvin_jobs.gnut:189`；闭包示例：`_ai_drone.gnut:266`、`_ai_marvin_jobs.gnut:133`。生命周期/传参/闭包语义未知。
  - Windows 全部 **121/121**；已提交模块 **113/113**；8 项本机额外绑定测试未提交。
  - 未接触真实日志、未联网、未改模组/配置、未探测、未部署/启动/采集/训练/操作浏览器；隔离仍未通过。
  - 请求 R-004-19（waiting）：请审核截止对照更正与 wait/文件状态/线程参数证据。

- R-004-19 已收到指令 24，来源 0e1317250903d0cd8f7570c28fe795d930ad63c4，回执 d05be6c，已完成静态审查。

- R-004-19 指令 24 结果（2026-12-14，仅文本/协议）：
  - 草案保存为 `northstar/drafts/clock_probe.gnut.txt`；未在 mods 下、无清单/命令/自动入口/全局导出；0.0.2 模组及测试未改；`draft_only` 仅合成测试。
  - 静态审查：`struct ... } file` 客户端有示例但服务端未找到；31 次循环；`%d/%.9f`；`float Time()`；单次锁先于线程；停止只置 active=false；空玩家检查不证明隔离，两次检查间可短暂接入；暂停可能挂起线程，外部截止必需。
  - 4 项文本/协议测试：不在 mods/未注册/无自动启动、锁先于线程、逐次检查/31 上限/最后不等待、格式串合成 31 条经 `parse_server_line` 验证 run/seq/9 位小数。
  - 未知：服务端结构体初始化/编译、`%.9f` 服务端精度、`wait` 暂停/缩放、线程退出时序、file/VM 生命周期；不声称 Squirrel 编译/运行通过。
  - Windows 全部 **125/125**；已提交模块 **117/117**；8 项本机额外绑定测试未提交。
  - 未接线/启用/部署/运行草案；未接触真实日志、未联网、未改模组/配置、未探测/启动/采集/训练/操作浏览器；隔离仍未通过。
  - 请求 R-004-20（waiting）：请审核草案静态差异、未知项与协议测试。

- R-004-20 已收到指令 25，来源 9721cf318701339b91f4c28f6a178756447c2b10，回执 88e6588，已完成强化验证。

- R-004-20 指令 25 结果（2026-12-14，仅测试/脱敏文档）：
  - 草案测试改为逐函数完整控制语句与相邻关系匹配；不使用整文件哈希或通用语法解析器；草案未修改。
  - 四个内存变体均被拒绝：空玩家条件 true、`break`→`continue`、wait 前插入独立输出、停止函数 active=true；变体不写回，测试结束确认草案未变。
  - 格式串改用真实 Python `%` 运算；固定日志前缀、独立模拟接收时钟，31 条秒制/毫秒制记录经 `parse_server_line`/`compare_clock_units` 分别得到 candidate；30 条为 unknown。
  - Windows 全部 **126/126**；已提交模块 **118/118**；8 项本机额外绑定测试未提交。
  - 未接线/启用/运行/部署草案；未改 0.0.2 模组/配置；未接触真实日志、未联网、未探测、未启动游戏/专服、未采集、未训练、未操作浏览器；隔离仍未通过。
  - 请求 R-004-21（waiting）：请审核控制结构断言、四个变体与协议候选测试。
