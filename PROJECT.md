# PROJECT.md — Project Pilot 项目说明

## 1. 一句话目标

在《泰坦陨落 2》的 Northstar **本地私人服务器**中，利用结构化游戏数据研究强化学习智能体，先解决铁驭移动与天使城导航，再扩展到离子泰坦和多智能体自我对弈。

## 2. 项目范围

### 2.1 包含

- Northstar 本地服务器/客户端环境搭建与验证。
- 天使城 `mp_angel_city` 的地图数据、导航数据、角色运动状态采集。
- 铁驭移动技能研究：奔跑、跳跃、二段跳、墙跑、墙挂、滑铲、登墙、落地。
- 结构化状态/动作/奖励接口的可行性与实现。
- 单智能体强化学习基线（优先 CPU 可运行的小型策略）。
- 无头/低渲染服务器训练的可行性验证。
- 后期：离子泰坦驾驶、多智能体自我对弈。
- 可复现实验、日志、数据格式和文档。

### 2.2 不包含

- 连接或影响公共对战服务器。
- 制作面向公众发布的模组、外挂、作弊工具或商业产品。
- 绕过反作弊、DRM、账号限制或 EA/Respawn 的服务条款。
- 修改游戏以获取不公平的在线优势。
- 在本阶段安装任何软件或修改系统。
- 训练大型模型或下载大型数据集（当前硬件与阶段均不适合）。

## 3. 当前环境（2026-12-15 更新；初始只读检查见 `reports/001_environment.md`）

| 项目 | 结果 |
|---|---|
| 操作系统 | Windows 10 Pro 22H2，Build 19045，64 位 |
| CPU | AMD Ryzen 5 5600，6 核 12 线程，3.5 GHz 基准 |
| 内存 | 15.95 GiB（2 × 8 GB，2667 MT/s） |
| GPU | AMD Radeon RX 6800，16 GB 显存 |
| GPU 驱动 | 32.0.21045.29003（版本号与 Adrenalin 26.11.2 的 RDNA1/2 分支一致） |
| 系统盘 C: | 237.79 GB，剩余 51.39 GB（初始检查值） |
| 数据盘 D: | 931.51 GB，剩余 663.31 GB（初始检查值） |
| Python | 3.11.9（用户目录安装），pip 24.0 |
| Git | 已安装 Git for Windows 2.56.1（含 Git Credential Manager 3.1.0），见 `reports/002_git_sync.md` |
| Visual Studio Build Tools | 未检测到（仅有 VS Code） |
| Steam | `D:\steam` |
| Titanfall 2 | 已通过 Steam 安装（Phase 1 验证） |
| Northstar | v1.31.16 已安装，安装后 832/832 文件校验一致（见 `reports/003_northstar.md`） |

> 说明：初始环境调查保留在 `reports/001_environment.md`；安装与验证结果见 `reports/003_northstar.md`。

## 4. 当前技术理解（Phase 0 结论）

### 4.1 已确认

- Northstar 最新稳定版为 **v1.31.16**（2026-11-17 发布）。
- Northstar 官方支持 Windows 8.1 及以上；《泰坦陨落 2》Steam 版支持 Windows 7/8/8.1/10 64 位。
- 专用服务器可通过 `-dedicated` 启动；使用 `-softwared3d11` 可在无独立 GPU 的环境下以软件 DirectX 11（WARP）运行，官方文档称可用于“truly headless dedicated servers”。
- 专用服务器每实例约需 2 GB 内存、3+ 核、8 GB 磁盘；本机硬件满足。
- Northstar 提供 Squirrel 模组接口和 C++ 插件接口。
- Squirrel 可读取角色位置、速度、朝向、视角、是否在地面、是否蹲下、是否墙跑，以及输入按键/轴状态；有跳跃、二段跳、闪避、落地、墙跑、墙挂等回调。
- `host_timescale <factor>` 是官方开发测试文档给出的时间加速/减速方式。
- `GameRules_ChangeMap(map, mode)` 是官方文档给出的切换地图/模式方式。

### 4.2 关键限制

- **专用服务器不能独立模拟铁驭移动。** 官方源码注释明确写到“bots don't work in retail at all”，且没有公开的 `CreateBot`/`SpawnBot` API；`sv_stressbots` 也注明“not currently used”。服务器需要至少一个真实客户端连接，才能产生铁驭运动。
- **没有公开的 Squirrel API 用于注入玩家输入。** 现有接口主要是“读取输入/状态”和“响应回调”，不是“设置动作”。若要由 AI 控制铁驭，可能需要 C++ 插件/客户端 hook，属于未验证领域。
- **没有公开的一键“重置回合”API。** 可靠做法是 `GameRules_ChangeMap` 重载地图；源码中存在未文档化的 `SetGameState`，但不能假设它能完整重置分数、实体和物理状态。
- **纯无头服务器训练目前不可行（在公开 API 范围内）。** 可以做到“服务器无画面”，但不能做到“服务器独立产生铁驭运动数据”。现实路线是“无头服务器 + 至少一个客户端”的混合架构，或先采集数据再训练替代模拟器。
- **AMD RX 6800 在 Windows 10 上的 PyTorch GPU 支持不是官方稳定组合。** 官方 PyTorch on Windows 的 ROCm 支持矩阵只列 Windows 11 + 特定 RDNA3/4（及 Ryzen AI）硬件；RX 6800 不在其中。HIP SDK 本身支持 RX 6800 + Windows 10 22H2，但不等于 PyTorch 可用。DirectML 是可用的预览路径，但 `torch-directml` 最后更新于 2024-09，锁定 PyTorch 2.4.1，且 DirectML 已进入维护模式。
- **Windows 10 22H2 已于 2025-10-14 结束支持。** 本机仍可使用，但不再获得常规安全更新；本地私人实验可降低风险，不应向公网暴露。

> 以上技术结论的逐条来源、证据等级和未知事项，见 `reports/001_northstar_research.md` 与 `reports/001_amd_research.md`；本机事实见 `reports/001_environment.md`。

## 5. 推荐技术路线（Phase 1 已采用；Phase 3 方向仍待用户确认）

### 5.1 训练环境

- **基线：PyTorch CPU**。官方 Windows CPU 轮子可用，Python 3.11.9 兼容；结构化状态向量的小型策略网络在 6 核 CPU 上可运行。
- **可选：DirectML**。仅用于推理或小规模实验；需要接受旧版 PyTorch 2.4.1 锁定和包不再积极更新的风险。
- **暂不作为基线：ROCm on Windows**。RX 6800 + Windows 10 不在官方 PyTorch Windows 支持矩阵内；TheRock 开发分支虽将 gfx1030 标为 Windows Release Ready，但项目自身声明未稳定，需单独兼容性验证。
- **ONNX Runtime**：适合后续推理/部署；DirectML EP 是推理路径，不作为训练主路径。

### 5.2 游戏侧架构

优先级从高到低：

1. **无头专用服务器 + 一个真实客户端**：服务器负责游戏逻辑，客户端负责铁驭物理与输入；通过 Squirrel 模组采集状态，通过外部进程/插件实现动作接口（需验证）。
2. **本地 listen server + 客户端**：实现简单，但画面/渲染开销大；适合早起验证。
3. **数据采集 + 替代模拟器**：先用真实客户端采集轨迹，拟合/构建简化物理或导航模拟器，再在模拟器中训练；需要验证 sim-to-game 差距。
4. **纯服务器自我对弈**：当前公开 API 不支持，暂不作为近期目标。

### 5.3 第一张地图

- `mp_angel_city`（Angel City）已在 Northstar 地图列表中存在。
- 需要后续确认：导航网格是否完整、出生点、可墙跑表面、滑铲路线、边界/坠落区域。
- NorthstarNavs 提供自定义导航网格；本项目尚未检查 angel city 的具体 navmesh 质量。

## 6. 目录说明

| 目录 | 用途 |
|---|---|
| `docs/` | 长期文档、数据格式、接口约定 |
| `northstar/` | Northstar 配置、模组、脚本的开发副本 |
| `training/` | 训练代码、环境封装、配置 |
| `models/` | 模型检查点、导出模型（默认不入库） |
| `datasets/` | 采集数据、处理后数据（默认不入库） |
| `tests/` | 自动化测试、回放验证、回归测试 |
| `logs/` | 运行日志、实验日志（默认不入库） |
| `reports/` | 阶段性调查报告与审核材料 |
| `tools/` | 本地工具脚本（只读检查、转换、启动辅助） |

## 7. 成功标准（阶段性）

### Phase 0（已完成）

- 目录与文档建立。
- 环境事实清楚，风险与未知项明确。
- Northstar 关键问题有来源、有结论、有不确定性标注。
- AMD ML 兼容性结论不夸大、不虚构。

### Phase 1（已完成，Go `9d43262`）

- 游戏与 Northstar 稳定安装，本地服务器可启动。
- `mp_angel_city` 可加载，客户端可连接。
- 无头/软件渲染服务器可运行并记录资源占用。

### Phase 2（已获批准，进行中）

- 可稳定采集铁驭运动状态（位置、速度、朝向、地面/墙跑/蹲下/输入）。
- 可重复重置实验（至少地图重载级别）。
- 明确动作接口的可行路径（Squirrel 或 C++ 插件）。

### Phase 3+（未开始）

- 训练出可复现的移动基线策略。
- 在天使城完成指定路线/技能的成功率评估。
- 再讨论离子泰坦与多智能体。

## 8. 关键风险

| 风险 | 影响 | 缓解 |
|---|---|---|
| 纯无头服务器无法产生铁驭运动 | 核心路线受阻 | 尽早验证“服务器 + 客户端”混合架构 |
| 无公开输入注入 API | 无法做闭环 RL | 评估 C++ 插件/客户端 hook；或先做离线数据/替代模拟器 |
| Windows 10 已 EOL | 安全与驱动长期支持风险 | 仅本地使用；后续评估升级 Windows 11 或 Linux |
| 16 GB 内存 | 客户端 + 服务器 + 训练并发吃紧 | 分阶段运行；限制并行环境数；监控内存 |
| AMD GPU 软件栈不稳定 | GPU 加速不可依赖 | 以 CPU PyTorch 为基线；GPU 仅做可选实验 |
| 旧 Northstar 残留 | 安装冲突、版本混乱 | Phase 1 先备份/清理，再安装当前稳定版 |
| 游戏/模组接口变更 | 研究不可复现 | 锁定版本、记录 commit/版本、保留安装包 |

## 9. 相关文档

- `ROADMAP.md`：阶段与 gate。
- `PROGRESS.md`：当前进展。
- `DECISIONS.md`：决策记录。
- `TASKS.md`：任务清单。
- `reports/001_summary.md`：给架构审核 AI 的摘要。
