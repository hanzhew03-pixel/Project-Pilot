# 001 汇总报告（供架构审核 AI 直接审阅）

- **项目**：Project Pilot
- **日期**：2026-12-14
- **阶段**：Phase 0 — 项目初始化与只读环境调查
- **执行者**：本地实施 AI
- **状态**：Phase 0 已完成；**未安装/修改任何软件、驱动、游戏文件或系统设置**；等待审核与用户批准进入 Phase 1。

---

## 1. 项目背景（给审核 AI 的最小上下文）

目标：在《泰坦陨落 2》的 Northstar **本地私人服务器**中，研究基于结构化游戏数据的强化学习智能体。

- 第一张地图：天使城 `mp_angel_city`。
- 初期：铁驭移动、墙跑、滑铲、跳跃、地图导航。
- 后期：离子泰坦（Ion）、多智能体自我对弈。
- 优先：无头服务器训练的可行性。
- 边界：仅本地私人实验，不连接公共对战服务器；用户无编程基础，操作需自动化/逐步说明。

角色：

- 用户：项目所有者，负责批准安装/不可逆操作。
- 本地实施 AI：环境、代码、测试、文档。
- 架构审核 AI：总体架构与技术审核（即本报告的读者）。

---

## 2. 本机环境快照

| 项目 | 结果 |
|---|---|
| OS | Windows 10 Pro 22H2，Build 19045，64 位 |
| CPU | AMD Ryzen 5 5600，6C/12T，3.5 GHz |
| RAM | 15.95 GiB（2 × 8 GB，2667 MT/s） |
| GPU | AMD Radeon RX 6800，15.98 GB 显存 |
| GPU 驱动 | 32.0.21045.29003（版本号与 Adrenalin 26.11.2 的 RDNA1/2 分支一致） |
| 磁盘 | C: 剩余 51.39 GB；D: 剩余 663.31 GB |
| Python | 3.11.9，pip 24.0；仅有 numpy 2.4.6，无 PyTorch/ONNX |
| Git | 未检测到 |
| VS Build Tools | 未检测到（仅有 VS Code） |
| Steam | `D:\steam` |
| Titanfall 2 | **未完成安装**；清单 `SizeOnDisk=0`，缺少 `Titanfall2.exe` |
| Northstar | **未安装当前版本**；存在 2023 年旧版 v1.15.3 残留约 0.14 GB |

**关键风险**：Windows 10 22H2 已于 2025-10-14 结束支持；16 GB 内存对“客户端 + 服务器 + 训练”并发偏紧；旧 Northstar 残留需先备份再清理。

详细环境证据：`reports/001_environment.md`。

---

## 3. Northstar 调研结论

### 3.1 版本与安装

- 最新稳定版：**v1.31.16**，2026-11-17 发布。
- 安装：FlightCore（推荐）或手动 zip；专用服务器 `-dedicated` / `r2ds.bat`，读取 `ns_startup_args_dedi.txt`。
- Windows 10 兼容：官方专用服务器最低 Windows 8.1；游戏 Steam 版支持 Win7/8/8.1/10 64 位。**兼容，但 Windows 10 已 EOL。**

### 3.2 无头服务器

**【已验证】** 专用服务器可通过 `-softwared3d11` 使用软件 DirectX 11（WARP）无画面运行；官方称可用于“truly headless dedicated servers”。每实例约 1.5–2 GB 内存、3+ 核、8 GB 磁盘。

**但这只是“服务器无画面”，不是“训练无头”。**

### 3.3 关键限制：服务器不能独立模拟铁驭移动

**【源码推断，证据强】**

- 源码注释明确：bot 代码被 `#if DEV` 包裹，且 **“bots don't work in retail at all”**。
- `sv_stressbots` 注明 **“not currently used”**。
- 官方文档/源码中未发现公开的 `CreateBot` / `SpawnBot` API。
- 专用服务器没有本地玩家；玩家实体由客户端连接驱动。

→ **没有客户端，就没有铁驭运动数据；纯无头服务器训练当前不可行。**

证据：
- https://github.com/R2Northstar/Northstar/blob/dev/mods/Northstar.CustomServers/mod/scripts/vscripts/sh_loadouts.nut#L3301-L3303
- https://github.com/R2Northstar/Northstar/blob/dev/launcher/primedev/shared/misccommands.cpp#L377

### 3.4 Squirrel 状态接口

**【已验证】可读**：

- 位置：`GetOrigin()`
- 速度：`GetVelocity()`
- 朝向：`GetAngles()`、`EyeAngles()`
- 眼睛位置：`EyePosition()`
- 视线：`GetViewVector()`
- 地面：`IsOnGround()`、`GetGroundEntity()`
- 蹲下：`IsCrouched()`、`IsCrouching()`
- 墙跑：`IsWallRunning()`（文档返回类型写成 `void`，疑似文档错误）
- 输入：`IsInputCommandHeld()`、`GetInputAxisForward()`、`GetInputAxisRight()`

**事件回调**：跳跃、二段跳、闪避、离地、落地、登墙、墙跑开始/结束、墙挂开始/结束、输入命令/轴变化。

**缺口**：

- 没有文档化的 `IsSliding()`；滑铲需间接推断。
- 没有公开的“设置输入”API；`SetVelocity`/`SetOrigin` 是直接改状态，不是模拟按键。
- 动作注入可能需要 C++ 插件/客户端 hook，**未验证**。

文档：
- https://docs.northstar.tf/Modding/reference/respawn/entities/
- https://docs.northstar.tf/Modding/reference/respawn/native_server/codecallback/
- https://docs.northstar.tf/Modding/reference/respawn/callbacks/

### 3.5 回合重置

- **没有公开的一键 `ResetRound()` / `RestartRound()` API。**
- 可靠基线：`GameRules_ChangeMap("mp_angel_city", "<mode>")`，重载地图；官方示例需要 `sv_cheats 1`。
- 源码存在内部 `SetGameState(int)`，但未文档化；是否完整清理比分/实体/物理状态未知。
- 回合制模式内部有回合切换，但不是通用 reset API。

建议：Phase 2 先测地图重载耗时，作为 episode reset 基线；轻量 reset 后续再研究。

文档：
- https://docs.northstar.tf/Modding/reference/respawn/native_server/gamerules/
- https://docs.northstar.tf/Wiki/hosting-a-server-with-northstar/basic-listen-server/

### 3.6 时间加速

- 官方开发测试文档：`host_timescale <factor>`，例如 `host_timescale 10`；`1` 恢复默认。
- 该小节提示“might require `sv_cheats 1`”，未明确。
- 高倍率物理一致性、确定性、稳定性未知；不能假设 10× 与 1× 等价。

文档：
- https://docs.northstar.tf/Wiki/development/testing/

### 3.7 模组接口

- Squirrel 模组：`R2Northstar/mods/<Author.ModName>/mod.json` + `Scripts` + `RunOn`。
- C++ 插件：`R2Northstar/plugins/*.dll`，需实现接口；拥有完整系统权限，风险高。
- 均可在本地私人服务器使用，无需公共服务器。

文档：
- https://docs.northstar.tf/Modding/guides/gettingstarted/
- https://docs.northstar.tf/Modding/plugins/

---

## 4. AMD ML 环境结论

| 路径 | 结论 | 证据 |
|---|---|---|
| **PyTorch CPU** | **推荐基线**；torch 2.15.0 要求 Python >=3.11，本机 3.11.9 可用；CPU 训练支持 | 【已验证】 |
| **PyTorch + DirectML** | 可用于训练/推理的 public preview，但 `torch-directml` 最新仅 0.2.5.dev240914（2024-09），锁定 `torch==2.4.1`；DirectML 维护模式；**不作基线** | 【已验证】 |
| **ROCm HIP SDK** | RX 6800 + Windows 10 22H2 在 HIP SDK 支持表中 | 【已验证】 |
| **ROCm + PyTorch Windows** | 官方 PyTorch Windows 矩阵仅 Windows 11 + 特定 RDNA3/4/Ryzen AI；**不含 RX 6800** | 【已验证】 |
| **TheRock gfx1030 Windows** | 开发分支标为 Release Ready，但项目自身声明未稳定；**实验路径，不作基线** | 【已验证】+【未知】 |
| **ONNX Runtime CPU** | 1.32.0，Python >=3.11；适合推理/部署 | 【已验证】 |
| **ONNX Runtime DirectML** | 1.24.4；Windows 10 1903+、DX12、AMD GCN+；**推理 EP**，未找到 DML 训练 EP 官方说明 | 【已验证】 |

**结论**：不要因为“有 16 GB 显卡”就假设 GPU 训练可用。当前最稳的是 **PyTorch CPU**；GPU 加速是可选研究项，不是关键路径。

详细证据：`reports/001_amd_research.md`。

---

## 5. 对架构的关键影响

### 5.1 纯无头训练不可行（当前公开 API）

- 服务器可以无画面，但不能独立产生铁驭运动。
- 必须有至少一个真实客户端。
- “无头训练”应重新定义为“服务器无画面 + 客户端低渲染/后台运行”，或“数据采集 + 替代模拟器”。

### 5.2 动作接口是最大技术缺口

- Squirrel 能读输入/状态，不能写输入。
- `SetVelocity`/`SetOrigin` 不是真实动作模拟，会破坏物理连续性。
- C++ 插件/客户端 hook 可能可行，但需要逆向、编译工具和风险控制；未验证。
- 如果动作接口不可行，闭环 RL 不成立，应转向：
  - 行为克隆/离线 RL；
  - 数据采集 + 简化模拟器；
  - 仅做导航/路径规划（不依赖真实物理输入）。

### 5.3 重置与时间加速是“可用但未验证”

- 地图重载是可靠 reset 基线，但慢。
- `SetGameState` 是未文档化捷径，不能假设安全。
- `host_timescale` 可加速，但高倍率物理一致性未知；只能作为实验工具。

### 5.4 资源限制

- 16 GB RAM：客户端 + 服务器 + 训练并发紧张；多客户端自我对弈更紧张。
- RX 6800 16 GB VRAM 对小型 RL 足够，但软件栈不支持；显存不是主要矛盾。
- D 盘 663 GB 充足；C 盘 51 GB 需注意 Python 缓存/模型。

---

## 6. 建议的路线（待审核）

### 6.1 近期（Phase 1）

1. 用户批准后，备份旧 Northstar v1.15.3 残留。
2. 安装《泰坦陨落 2》。
3. 安装 Northstar v1.31.16（FlightCore 或手动）。
4. 启动本地专用服务器（先硬件 D3D11，再试 `-softwared3d11`）。
5. 加载 `mp_angel_city`，客户端连接，确认无公共服务器连接。
6. 记录启动时间、CPU/内存、日志。

### 6.2 Phase 2

- 只读 Squirrel 采集模组，记录状态/事件。
- 验证服务器/客户端 VM 中哪些 API 可用。
- 测地图重载 reset 耗时。
- 测 `host_timescale` 1×/2×/5×/10× 一致性。
- 建立数据 schema。

### 6.3 Phase 3 前置 spike（关键）

在投入数据管线前，先做 1–3 天的“动作接口可行性 spike”：

- 方案 A：C++ 插件 hook 客户端输入；
- 方案 B：外部输入模拟（如虚拟手柄/键鼠）；
- 方案 C：客户端侧脚本 + 服务器 RPC；
- 评估：稳定性、延迟、是否破坏物理、是否可重复、是否影响账号/服务条款。

**如果 spike 失败，立即转向“数据采集 + 替代模拟器/离线 RL”，不要继续堆闭环代码。**

### 6.4 训练基线

- PyTorch CPU + 小型策略（MLP/GRU/PPO）。
- 结构化状态，不从像素开始。
- 先做短路线/分段课程，不做全地图端到端。

---

## 7. 需要审核 AI 明确回答的问题

1. **是否接受“无头服务器 + 至少一个客户端”作为近期主架构？**  
   如果不接受，是否现在就转向“数据采集 + 替代模拟器”？

2. **是否允许 Phase 3 进行 C++ 插件/客户端 hook 的动作注入实验？**  
   这需要安装 VS Build Tools、可能涉及逆向/ hook；风险和工程量较高。

3. **是否接受 PyTorch CPU 作为 Phase 3 基线？**  
   如果 GPU 训练是硬性要求，是否需要先做 DirectML/TheRock 兼容性 spike？

4. **回合重置是否接受“地图重载”作为基线？**  
   还是要求先实现轻量 `SetGameState` reset？

5. **Windows 10 是否长期保留？**  
   项目周期长的话，是否规划 Windows 11 或 Linux？16 GB 内存是否考虑升级？

6. **Phase 3 的 go/no-go 标准是什么？**  
   建议：动作接口可稳定重复、reset 可重复、采集频率足够、物理不被破坏。

---

## 8. 本阶段未执行的操作

- 未安装/更新游戏、Steam、Northstar、EA App。
- 未安装/更新 Python 包、Git、VS Build Tools、驱动、ROCm。
- 未修改注册表、防火墙、安全软件、电源计划。
- 未删除旧 Northstar 残留。
- 未启动游戏/服务器。
- 未读取/输出任何账号凭据、密码、API Key。

---

## 9. 关键来源

- Northstar v1.31.16：https://github.com/R2Northstar/Northstar/releases/tag/v1.31.16
- Northstar 文档：https://docs.northstar.tf/
- 专用服务器：https://docs.northstar.tf/Wiki/hosting-a-server-with-northstar/dedicated-server/
- Windows 托管要求：https://docs.northstar.tf/Wiki/hosting-a-server-with-northstar/dedicated-server/hosting-on-windows/
- 开发测试 / host_timescale：https://docs.northstar.tf/Wiki/development/testing/
- Squirrel Entities：https://docs.northstar.tf/Modding/reference/respawn/entities/
- Code Callbacks：https://docs.northstar.tf/Modding/reference/respawn/native_server/codecallback/
- Gamerules：https://docs.northstar.tf/Modding/reference/respawn/native_server/gamerules/
- 模组入门：https://docs.northstar.tf/Modding/guides/gettingstarted/
- 插件：https://docs.northstar.tf/Modding/plugins/
- NorthstarStubs：https://github.com/R2Northstar/NorthstarStubs
- bot 源码注释：https://github.com/R2Northstar/Northstar/blob/dev/mods/Northstar.CustomServers/mod/scripts/vscripts/sh_loadouts.nut#L3301-L3303
- PyTorch：https://pytorch.org/get-started/locally/
- torch-directml：https://learn.microsoft.com/en-us/windows/ai/directml/pytorch-windows
- ROCm Windows 要求：https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/shared/hipsdk/reference/system-requirements.html
- ROCm PyTorch Windows 矩阵：https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/compatibility/compatibilityryz/windows/windows_compatibility.html
- ONNX Runtime DirectML：https://onnxruntime.ai/docs/execution-providers/DirectML-ExecutionProvider.html
- Windows 10 生命周期：https://learn.microsoft.com/en-us/lifecycle/products/windows-10-home-and-pro

---

## 10. 一句话请求

请审核并明确：**是否接受“无头服务器 + 客户端 + 动作接口 spike”的混合路线，以及 PyTorch CPU 作为 Phase 3 基线**；若接受，下一步将按 `TASKS.md` Phase 1 执行安装与最小服务器验证。
