# 001 环境调查报告

- **日期**：2026-12-14
- **执行者**：本地实施 AI
- **范围**：Windows 10 本机只读检查；未安装、未卸载、未修改任何软件/驱动/游戏文件/系统设置。
- **敏感信息**：本文已对用户名路径做脱敏；未读取或输出密码、API Key、账号凭据。

## 0. 结论摘要

| 项目 | 结论 |
|---|---|
| 系统 | Windows 10 Pro 22H2，Build 19045，64 位；**已于 2025-10-14 结束支持** |
| CPU | AMD Ryzen 5 5600，6 核 12 线程，满足游戏与服务器需求 |
| 内存 | 15.95 GiB；运行“客户端 + 服务器 + 训练”时偏紧 |
| GPU | AMD Radeon RX 6800，15.98 GB 显存，驱动 32.0.21045.29003 |
| 磁盘 | C: 剩余 51.39 GB；D: 剩余 663.31 GB；D 盘充足 |
| Python | 3.11.9，pip 24.0；当前仅有 numpy，无 PyTorch/ONNX Runtime |
| Git | 未检测到 |
| VS Build Tools | 未检测到（仅有 VS Code） |
| Steam | `D:\steam` |
| Titanfall 2 | **未完成安装**；Steam 清单 `SizeOnDisk=0`，缺少 `Titanfall2.exe` |
| Northstar | **未安装当前版本**；存在 2023 年旧版 v1.15.3 残留约 0.14 GB |

**一句话**：硬件足够跑本地服务器与小型 CPU 训练；当前主要缺口是游戏未安装、Northstar 是旧残留、Git/VS Build Tools 未安装，以及 Windows 10 已结束支持。

---

## 1. 检查方法

使用 PowerShell 只读命令，主要包括：

- `Get-CimInstance Win32_OperatingSystem` / `Win32_Processor` / `Win32_ComputerSystem` / `Win32_PhysicalMemory`
- `Get-CimInstance Win32_VideoController`
- 注册表 `HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-...}` 读取实际显存
- `Get-CimInstance Win32_LogicalDisk`
- `python --version`、`py -0p`、`python -m pip --version`、`python -m pip list`
- `git --version`、`where.exe git`
- `vswhere.exe`、Visual Studio 安装目录、卸载项注册表
- Steam 注册表 `HKCU:\Software\Valve\Steam`
- `D:\steam\steamapps\libraryfolders.vdf`
- `D:\steam\steamapps\appmanifest_1237970.acf`
- 游戏目录文件清单、文件版本信息

未使用管理员权限修改任何内容；未写入系统目录。

---

## 2. 操作系统

| 项目 | 结果 |
|---|---|
| 版本 | Windows 10 Pro |
| 版本号 | 10.0.19045 |
| Build | 19045（22H2） |
| 架构 | 64-bit |
| 安装类型 | 本地桌面 |

### 支持状态

- Microsoft 官方生命周期页面显示：Windows 10（Home/Pro）于 **2025-10-14** 结束支持；22H2 是最后一个版本。
- 截至本报告日期（2026-12-14），消费级常规安全更新已结束。
- 这不影响本机“能否运行”游戏，但属于长期安全风险；本项目仅限本地私人使用，不应向公网暴露。

**来源**：
- Microsoft Lifecycle — Windows 10 Home and Pro：https://learn.microsoft.com/en-us/lifecycle/products/windows-10-home-and-pro

---

## 3. CPU 与内存

### 3.1 CPU

| 项目 | 结果 |
|---|---|
| 型号 | AMD Ryzen 5 5600 6-Core Processor |
| 核心/线程 | 6 核 / 12 线程 |
| 最大时钟 | 3501 MHz（WMI 报告值） |
| 架构 | x86-64 |

**评估**：满足 Northstar 专用服务器“3+ 核”要求；也适合运行小型 PyTorch CPU 策略网络。

### 3.2 内存

| 项目 | 结果 |
|---|---|
| 总物理内存 | 17,123,819,520 字节 ≈ 15.95 GiB |
| 内存条 | 2 × 8 GB |
| 速度 | 2667 MT/s |
| 型号 | KD48GU880-32A160U |

**评估**：Northstar 专用服务器单实例约 1.5–2 GB；但“游戏客户端 + 服务器 + Python 训练 + 浏览器/IDE”并发时，16 GB 会偏紧。多客户端自我对弈阶段可能不足。

---

## 4. GPU 与驱动

| 项目 | 结果 |
|---|---|
| 型号 | AMD Radeon RX 6800 |
| 显存 | 15.98 GB（注册表 `HardwareInformation.qwMemorySize`） |
| 驱动版本 | 32.0.21045.29003 |
| 驱动日期 | 2026-11-17（WMI） |
| 对应驱动包 | 版本号与 AMD Software: Adrenalin Edition 26.11.2 的 RDNA1/2 分支一致 |
| 状态 | OK |

说明：`Win32_VideoController.AdapterRAM` 报告约 4 GB，这是 32 位 WMI 字段的常见截断；注册表读取到的 15.98 GB 更可信。

**来源**：
- AMD Adrenalin 26.11.2 Release Notes：https://www.amd.com/en/resources/support-articles/release-notes/RN-RAD-WIN-26-11-2.html
  - 该版本同时列出 RDNA1/2 驱动 `32.0.21045.29003`，并声明支持 Windows 10 64-bit 21H2 及以上。

**评估**：RX 6800 满足游戏与 DirectX 11/12 需求；但机器学习软件栈的官方支持情况另见 `reports/001_amd_research.md`，不能仅凭“显卡支持 DX12”推断 PyTorch GPU 可用。

---

## 5. 磁盘

| 盘符 | 卷标 | 总容量 | 剩余 | 文件系统 |
|---|---|---|---|---|
| C: | — | 237.79 GB | 51.39 GB | NTFS |
| D: | 本地磁盘 | 931.51 GB | 663.31 GB | NTFS |

**评估**：
- 《泰坦陨落 2》Steam 商店页写“45 GB available space”；Steam 清单显示本次待下载约 32.65 GB、待暂存约 68.65 GB。D 盘 663 GB 充足。
- C 盘 51 GB 足够安装 Python 包/工具，但若后续缓存大量模型/数据，建议放 D 盘。
- 本报告不调整磁盘分区或清理文件。

---

## 6. Python / pip

| 项目 | 结果 |
|---|---|
| Python 版本 | 3.11.9 |
| Python 路径 | `C:\Users\<用户>\AppData\Local\Programs\Python\Python311\python.exe` |
| py launcher | 仅检测到 3.11（`-V:3.11 *`） |
| pip 版本 | 24.0 |
| 已安装相关包 | `numpy 2.4.6` |
| PyTorch | 未安装 |
| ONNX Runtime | 未安装 |
| gym/gymnasium/stable-baselines3 | 未安装 |

补充：`where.exe python` 还发现 WindowsApps 的 `python.exe` 和 LibreOffice 自带的 `python.exe`。当前命令行实际解析到 3.11.9；后续建议使用显式路径或虚拟环境，避免多个 Python 混淆。

**评估**：Python 3.11.9 满足当前 PyTorch（要求 Python >= 3.11）与 ONNX Runtime（要求 Python >= 3.11）的基线要求。暂不安装任何包。

---

## 7. Git 与 Visual Studio Build Tools

| 项目 | 结果 |
|---|---|
| Git | 未检测到；`git --version` 失败，常见安装路径不存在，卸载项无 Git |
| Visual Studio Build Tools | 未检测到；`vswhere.exe` 不存在，无 Visual Studio 安装目录 |
| VS Code | 已安装，版本 1.138.0（用户目录） |
| C/C++ 编译器 | 未检测到 MSVC 工具链 |

**影响**：
- Git 缺失不影响当前只读调查，但后续版本管理、拉取模组/源码会需要。
- VS Build Tools 缺失不影响运行 Northstar/Squirrel 模组，但编译 C++ 插件需要 MSVC + Windows SDK。
- 本阶段不安装；列入 Phase 1/3 待办。

---

## 8. Steam 与 Titanfall 2

### 8.1 Steam

| 项目 | 结果 |
|---|---|
| Steam 路径 | `D:\steam` |
| Steam 可执行文件 | `D:\steam\steam.exe` |
| 库文件夹 | 仅 `D:\steam`（`libraryfolders.vdf`） |
| 其他库 | 未发现 |

### 8.2 Titanfall 2 安装状态

Steam 清单 `D:\steam\steamapps\appmanifest_1237970.acf`：

| 字段 | 值 |
|---|---|
| appid | 1237970 |
| name | Titanfall® 2 |
| installdir | Titanfall2 |
| StateFlags | 1026 |
| SizeOnDisk | 0 |
| InstalledDepots | 空 |
| BytesToDownload | 32,650,601,168 |
| BytesDownloaded | 13,436,144 |
| BytesToStage | 68,647,554,858 |
| BytesStaged | 13,742,505 |
| LastUpdated | 0 |
| LastPlayed | 0 |

游戏目录 `D:\steam\steamapps\common\Titanfall2`：

| 项目 | 结果 |
|---|---|
| 文件数 | 756 |
| 总大小 | 约 0.14 GB |
| `bin\x64_retail\Titanfall2.exe` | **缺失** |
| `NorthstarLauncher.exe` | 存在，文件版本 **v1.15.3**，日期 2023-08-30 |
| `Northstar.dll` | 存在，6.9 MB |
| `r2ds.bat` | 存在 |
| `R2Northstar` profile | 约 132.4 MB，740 个文件 |
| `debug.log` | 2023-06-08 的旧日志，仅 Qt locale 警告 |

**结论**：
- 《泰坦陨落 2》**未完成安装**：Steam 清单 `SizeOnDisk=0`、`InstalledDepots` 为空，目录缺少主程序。
- 目录中存在 **旧版 Northstar v1.15.3 残留**（2023 年），不是当前稳定版 v1.31.16。
- 旧残留可能包含用户配置/日志；本阶段未删除、未覆盖。Phase 1 必须先备份再处理，避免冲突。

### 8.3 游戏官方系统要求（Steam）

| 项目 | 最低 | 推荐 |
|---|---|---|
| OS | Windows 7/8/8.1/10 64-bit | 同左 |
| CPU | Intel Core i3-6300T 或同级（4+ 硬件线程） | Intel Core i5-6600 或同级 |
| 内存 | 8 GB | 16 GB |
| 显卡 | GTX 660 2GB / HD 7850 2GB | GTX 1060 6GB / RX 480 8GB |
| DirectX | 11 | 11 |
| 存储 | 45 GB | 45 GB |

本机 CPU/GPU/内存/磁盘均超过推荐要求；Windows 10 64 位在官方支持范围内。

**来源**：
- Steam 商店页（Titanfall 2）：https://store.steampowered.com/app/1237970/Titanfall_2/
- Steam AppDetails API（用于读取上述要求）：https://store.steampowered.com/api/appdetails?appids=1237970&l=english

---

## 9. 与项目相关的环境判断

### 9.1 可以支持的部分

- 本地 Northstar 服务器：CPU/内存/磁盘满足官方最低要求。
- 无头/软件渲染服务器：有 `-softwared3d11` 方案；本机也有真实 GPU，可两种方式都测。
- 小型 PyTorch CPU 训练：6 核 12 线程 + 16 GB 可跑结构化状态的小策略。
- 数据/日志存储：D 盘 663 GB 充足。

### 9.2 需要关注的部分

1. **Windows 10 已结束支持**：不再有常规安全更新；仅本地使用，禁止公网暴露。
2. **16 GB 内存**：客户端 + 服务器 + 训练同时运行可能吃紧；需要监控并限制并发。
3. **旧 Northstar 残留**：v1.15.3 与当前 v1.31.16 相差很多；直接覆盖可能留下不兼容文件。
4. **Git/VS Build Tools 缺失**：不影响当前阶段，但会影响版本管理和 C++ 插件路线。
5. **AMD GPU 软件栈**：不能假设 RX 6800 可直接用于 PyTorch 训练；详见 AMD 报告。
6. **多个 Python**：WindowsApps/LibreOffice 的 Python 可能造成误用；后续用虚拟环境和显式路径。

---

## 10. 本阶段未执行的操作

- 未安装/更新游戏、Steam、Northstar、EA App。
- 未安装/更新 Python 包、Git、VS Build Tools、驱动。
- 未修改注册表、防火墙、安全软件、电源计划。
- 未删除旧 Northstar 残留。
- 未启动游戏或服务器。
- 未读取/输出任何账号凭据。

---

## 11. 建议的下一步（需用户确认）

1. 用户确认是否进入 Phase 1。
2. 备份 `D:\steam\steamapps\common\Titanfall2` 中的旧 Northstar 残留（至少 `R2Northstar`、启动器、`r2ds.bat`、启动参数）。
3. 通过 Steam 完成《泰坦陨落 2》安装。
4. 安装 Northstar 当前稳定版 v1.31.16（优先 FlightCore，或按官方手动安装指南）。
5. 启动本地专用服务器并加载 `mp_angel_city`。
6. 记录启动日志与资源占用。

详细任务见 `TASKS.md` 的 Phase 1。
