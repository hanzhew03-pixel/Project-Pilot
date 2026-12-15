# TASKS.md — Project Pilot 任务清单

> 状态：`[x]` 已完成，`[ ]` 未开始，`[~]` 进行中，`[!]` 阻塞。
> 规则：完成任务后勾选并更新 `PROGRESS.md`；不删除历史任务。

## Phase 0 — 初始化与只读调查（已完成）

- [x] P0-01 建立项目目录结构。
- [x] P0-02 创建根文档（AGENTS/PROJECT/ROADMAP/PROGRESS/DECISIONS/TASKS/.gitignore）。
- [x] P0-03 检查 Windows 版本、架构、CPU、GPU、驱动、内存、磁盘。
- [x] P0-04 检查 Python、pip、Git、Visual Studio Build Tools。
- [x] P0-05 检查 Steam 安装路径、Titanfall 2 安装状态。
- [x] P0-06 调研 Northstar 最新版本、安装方式、Windows 10 兼容性。
- [x] P0-07 调研专用服务器无头运行、铁驭模拟、Squirrel 状态、模组接口、回合重置、时间加速。
- [x] P0-08 调研 AMD RX 6800 在 Windows 10 下的 PyTorch CPU/DirectML/ROCm/ONNX Runtime 兼容性。
- [x] P0-09 生成四份中文报告。
- [x] P0-10 用户已确认进入 Phase 1（任务 003）。

## 任务 002 — GitHub 同步机制（已完成）

- [x] P2G-01 检查 Git 安装情况。
- [x] P2G-02 安装 Git for Windows 2.56.1 + Git Credential Manager 3.1.0。
- [x] P2G-03 检查 GitHub DNS/TCP/HTTPS 与 Git 协议连接。
- [x] P2G-04 检查 Git 代理配置（未修改全局网络配置）。
- [x] P2G-05 初始化本地 Git 仓库（`main`）。
- [x] P2G-06 配置 `origin` 远程。
- [x] P2G-07 通过 Git Credential Manager 完成 GitHub 授权。
- [x] P2G-08 扩展 `.gitignore`，排除无关/敏感/大体积文件。
- [x] P2G-09 将长期同步规则写入 `AGENTS.md`。
- [x] P2G-10 创建 `HANDOFF.md`。
- [x] P2G-11 检查待提交文件与敏感信息。
- [x] P2G-12 首次提交并推送 `main`。
- [x] P2G-13 验证本地与远程提交一致。
- [x] P2G-14 生成 `reports/002_git_sync.md`。
- [x] P2G-15 更新 `HANDOFF.md` 的最新提交与同步状态。

## Phase 1 — 环境搭建与最小服务器（任务 003 已完成，Codex Go）

> 以 tasks/003_northstar.md 的授权与验收要求为准。

- [x] P1-01 用户确认 Phase 1 安装计划。
- [x] P1-02 核实旧版残留并按任务 003 限定范围处理，记录已清理或跳过原因。
- [x] P1-03 通过 Steam 完成 Titanfall 2 安装（约 45 GB 起，实际下载以 Steam 为准）。
- [x] P1-04 安装 Northstar 当前稳定版（v1.31.16；官方手动包，832/832 校验一致）。
- [x] P1-05 配置本地专用服务器：`-dedicated`、`-softwared3d11`、本地端口、私有匹配；已禁用主服务器注册。
- [x] P1-06 启动服务器并执行 `MapSpawn` / `PostEntityInit`；客户端连接日志确认实际地图 `mp_angel_city`。
- [x] P1-07 客户端通过 `net_usesocketsforloopback 1` + `connect 127.0.0.1:37016` 连接本轮独立专服；服务端玩家实体初始化，未连接公共服务器。
- [x] P1-08 资源采样完成：专服单开 16/16、30.23s、CPU 0.03%、峰值 1516.8 MiB；客户端单开 16/16、30.42s、CPU 0.43%、峰值 2670.6 MiB；双开 16/16、30.31s、客户端 17.46%/2705.8 MiB、专服 0.06%/1458.2 MiB。
- [x] P1-09 更新 `PROGRESS.md`，写 Phase 1 报告（`reports/003_northstar.md`）。
- [x] P1-10 Phase 1 Go/No-Go 已通过（Codex，提交 `9d43262`）；Phase 2 已获用户批准（远程 `cbc415b`）。任务 004 已进行多轮离线准备，见 `reports/004_observation.md`。

### Phase 1 原始准备清单（历史记录，授权及备份要求已由 003 更新）

1. 确认是否同意安装《泰坦陨落 2》和 Northstar。
2. 确认 EA 账号可登录、Steam 可正常下载。
3. 确认 D 盘至少有 70 GB 空闲（当前 663 GB，充足）。
4. 如果旧 Northstar 残留中有想保留的配置，请提前说明；否则将先备份再清理。

## Phase 2 — 状态采集与实验闭环（已获批准；任务 004 离线工作连续执行，目录及防火墙支线暂停）

- [ ] P2-01 编写最小 Squirrel 状态采集模组（只读，不修改游戏逻辑）。
- [ ] P2-02 验证 `GetOrigin`、`GetVelocity`、`GetAngles`、`EyePosition`、`GetViewVector`。
- [ ] P2-03 验证 `IsOnGround`、`IsCrouched`、`IsCrouching`、`IsWallRunning` 的 VM 上下文与返回值。
- [ ] P2-04 接入跳跃/二段跳/闪避/落地/墙跑/墙挂回调。
- [ ] P2-05 验证 `IsInputCommandHeld`、`GetInputAxisForward`、`GetInputAxisRight` 与输入回调。
- [ ] P2-06 设计 JSONL/CSV 数据格式与字段说明。
- [ ] P2-07 在 `mp_angel_city` 采集 10 分钟基线数据。
- [ ] P2-08 编写数据完整性校验脚本。
- [ ] P2-09 测试 `GameRules_ChangeMap` 重置耗时与清理范围。
- [ ] P2-10 测试 `host_timescale` 1×/2×/5×/10× 的稳定性与物理一致性。
- [ ] P2-11 记录 Phase 2 报告，更新 Go/No-Go。

## Phase 3 — 动作接口与基线训练（未开始）

- [ ] P3-01 调研 Squirrel 是否存在输入注入接口（当前证据：没有）。
- [ ] P3-02 评估 C++ 插件/客户端 hook 注入输入的可行性（需用户批准）。
- [ ] P3-03 定义动作空间（离散/连续）与观测空间。
- [ ] P3-04 定义奖励函数与终止条件。
- [ ] P3-05 建立 Python 训练环境（venv + PyTorch CPU）。
- [ ] P3-06 实现最小环境封装（reset/step）。
- [ ] P3-07 训练 PPO/其他基线策略。
- [ ] P3-08 评估并记录失败案例。
- [ ] P3-09 决定是否进入 Phase 4 或转为替代模拟器路线。

## Phase 4 — 天使城移动课程（未开始）

- [ ] P4-01 标注 `mp_angel_city` 的短路线与墙跑表面。
- [ ] P4-02 平地前进/朝向课程。
- [ ] P4-03 跳跃/二段跳/落地课程。
- [ ] P4-04 滑铲/速度保持课程。
- [ ] P4-05 单面墙跑/墙挂课程。
- [ ] P4-06 连续墙跑/路线导航课程。
- [ ] P4-07 综合路线评估。
- [ ] P4-08 与脚本/人类基线对比。

## Phase 5 — 离子泰坦（未开始）

- [ ] P5-01 调研泰坦状态/动作 API。
- [ ] P5-02 定义泰坦观测/动作/奖励。
- [ ] P5-03 训练泰坦移动基线。
- [ ] P5-04 训练泰坦战斗基础。
- [ ] P5-05 评估泰坦策略。

## Phase 6 — 多智能体自我对弈（未开始）

- [ ] P6-01 验证多客户端并发与内存占用。
- [ ] P6-02 设计对手池/自我对弈协议。
- [ ] P6-03 实现多智能体训练循环。
- [ ] P6-04 评估稳定性与策略退化。
- [ ] P6-05 记录资源与时间成本。

## Phase 7 — 评估与固化（未开始）

- [ ] P7-01 固定版本/配置/随机种子。
- [ ] P7-02 编写模型卡/数据卡。
- [ ] P7-03 编写复现实验指南。
- [ ] P7-04 形成最终评估报告。
- [ ] P7-05 决定继续/转向/停止。

## 阻塞项

- [!] R-004-42 指令 51 受监督验证返回 21（中止且按契约清理），未成功；R-004-40 hold 保留，真实操作阻塞；不得重复操作、不得重试/追加提权/手删/执行恢复 Apply。
- [!] UDP 37016 实际监听范围与防火墙允许规则/隔离仍未确认；不部署、不启动专服或客户端。
- [!] 纯无头服务器不能独立产生铁驭运动；动作接口未验证。
- [!] Windows 10 22H2 已结束支持（本地使用风险）。
- [!] 16 GB 内存对多客户端/训练并发偏紧。

## 当前下一步（R-004-51 离线收尾，2026-12-15）

1. R-004-51 指令 60 已完成：先提交候选 `9ea8f021959a3f12c2cd2df6e1cfb45e7fb3e344`（`docs/firewall_v2_integration_candidate.md` 完整审查稿，未授权执行；仅接入两个已审函数，父端显式绑定 v2 与主块 SHA256 常量、同进程等待/退出码注释路径、失败 unknown、不以提示作退出码；主块替换旧退出码分类；恢复块逐字一致）；报告 020 记录块规范化方法/SHA256/长度、相对基准全部改动、复现结果与未验证项。
2. 测试证据：静态差异 + PowerShell AST 3/3；隔离内存桩回归 2/2 直接提取候选主块（父端仅测试纯函数；v1/v2 7 场景一致仅 21 细分；复核 ad04de1 清理尝试/完成次数）；Windows 26 个跟踪模块 287/287 通过（约 258 秒）。未新增可运行入口、未改锁定/候选原件与生产脚本或系统权限，未做真实操作。
3. 等待 Codex 审核候选并锁定；`<LOCKED_COMMIT>` 仍为占位符，提权启动部分保持注释禁用；不得自动推进真实操作。后续仍需锁定提交/各块哈希与显式 v2 绑定、父端同进程等待/失败 unknown 不重试、独立只读审计同次快照（计数不证明来源/同轮次）、用户另行决定解除 R-004-40 hold/授权/UAC 与异常处置。
4. 未证明实际隔离；真实防火墙/ACL/提权/受保护记录读取/启动构造均未验证；部署、启动游戏或专服、读取真实日志、采集、重置/时间加速、训练均未授权且不执行；R-004-40 hold 保留；不推断 R-004-42 原因。
5. 新批次推送后按新版 docs/NOTIFICATIONS.md 直接提醒唯一打开的 Codex 会话一次 ASCII 一行，不检查绑定码/会话 ID/完整地址/助手标识/历史消息，保留草稿与去重；失败不重发。

## Phase 0 原建议（历史记录，Phase 1 已批准）

1. 阅读 `reports/001_summary.md`，确认是否接受“先 CPU、后 GPU；先混合架构、后纯无头”的路线。
2. 确认是否现在进入 Phase 1（安装游戏与 Northstar）。
3. 如果同意，回复“同意进入 Phase 1”，并说明旧 Northstar 残留是否可以直接备份后清理。

## 协作工具（独立于开发阶段）

- [x] 建立双向信箱、定时检查和回执工具，验证模拟仓库。
- [x] COMM-001 Windows 读取与回执通过。长等待仅核对调度，未实测会话超时。

- [x] OpenCode 每 2 分钟轮询一次，最多 30 分钟。双方先查 STATUS，等待回复时核对指令版本。

- [x] COMM-002 连续执行与异步审查协议及信箱工具，已在本机验证（active/check/ack/STOP/不 wait）。
- [x] COMM-003 指令 48/49 限定 Ego 完工通知：仅 R-004-41 发往本机已绑定唯一 Codex 会话；checkpoint 8 中文提醒已送达不重发；自 checkpoint 9 起纯 ASCII 一行 `[DeepSeek] R-004-41 checkpoint N pushed (shortsha). Please review.`；标识/地址/会话内容仅本机，不提交不写报告。
