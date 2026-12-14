# 003 Northstar 本地安装与天使城验证报告

- **日期**：2026-12-14
- **任务**：`tasks/003_northstar.md` / 信箱 `P1-003-01`
- **范围**：清理旧版 Northstar、安装官方稳定版、验证专用服务器与可完成的独立检查。
- **限制**：仅本地私人环境；不公开注册、不开放公网端口、不修改系统代理、不安装训练框架。
- **结果**：安装、本地-only 专服、客户端独立连接、天使城移动和正常退出均已实测。
- **Codex 审核**：Phase 1 **通过（Go）**，依据提交 `9d43262`。此后远程 `cbc415b` 记录用户已批准 Phase 2；本报告不包含 Phase 2，任务 004 待领取。

## 0. 结论摘要

| 项目 | 结果 | 依据 |
|---|---|---|
| 旧版 Northstar 清理 | 通过 | 逐项文件版本/哈希核实；无通配删除 |
| 官方稳定版下载 | 通过 | v1.31.16；SHA-256 与 GitHub 资产摘要一致 |
| 安装完整性 | 通过 | 832/832 个包内文件哈希一致 |
| 本地-only 配置 | 通过 | 禁用主服务器注册；日志无注册尝试 |
| 单元测试 | 通过 | 19/19 |
| 专用服务器启动 | 通过 | 实际专服进程、UDP 37016、`MapSpawn` / `PostEntityInit` |
| 服务端实际地图 | 通过 | 客户端本轮加载日志 `mp_angel_city`；服务端玩家实体初始化 |
| 专服资源采样 | 通过 | 16/16 样本，30.23 s，平均 CPU 0.03%，峰值 1516.8 MiB |
| 原版启动 | 通过（用户确认） | 用户已确认 Steam 原版开加速器可运行 |
| Northstar 客户端主菜单 | 通过（用户确认） | 第二次启动看到 Northstar 标识 |
| 私人天使城加载 + 铁驭移动 + 退出 | 通过 | 客户端日志 + 用户确认移动/正常退出 |
| 客户端独立连接专服 | 通过 | 客户端连接 `127.0.0.1:37016`；服务端玩家实体初始化/断开日志 |
| 客户端单开资源采样 | 通过 | 16/16，30.42 s，CPU 0.43%，峰值 2670.6 MiB |
| 客户端+专服资源采样 | 通过 | 16/16，30.31 s；客户端 17.46% / 2705.8 MiB；专服 0.06% / 1458.2 MiB |
| 训练框架 | 未安装 | 任务边界 |

## 1. 游戏与版本核对

- Steam 路径：`D:\steam`
- 游戏目录：`D:\steam\steamapps\common\Titanfall2`
- Steam 清单：`StateFlags=4`，`SizeOnDisk=68,633,812,353`，已完整安装。
- 游戏版本：`v2.0.11.0`（`gameversion.txt`）。
- 主程序：`Titanfall2.exe` 存在，2026-12-14。
- 测试前无 `Titanfall2` / `NorthstarLauncher` 进程；Steam/EA 后台服务未处理。
- 原版可启动：引用用户确认；本次未重复启动原版。

## 2. 官方稳定包

| 项目 | 值 |
|---|---|
| 版本 | Northstar **v1.31.16** |
| 发布页 | https://github.com/R2Northstar/Northstar/releases/tag/v1.31.16 |
| 下载链接 | https://github.com/R2Northstar/Northstar/releases/download/v1.31.16/Northstar.release.v1.31.16.zip |
| 文件大小 | 107,271,672 字节 |
| GitHub 资产 SHA-256 | `e491ad232b35aae4c5904ec58d900ae9b308a07cc7a9c5016f662ab508fd1de0` |
| 本机计算 SHA-256 | `E491AD232B35AAE4C5904EC58D900AE9B308A07CC7A9C5016F662AB508FD1DE0` |
| 校验结果 | 一致 |
| 包内文件数 | 832 |
| 暂存位置 | 游戏目录外临时目录（未提交） |

安装前检查了包内路径：`NorthstarLauncher.exe`、`NorthstarLauncher.pdb`、`r2ds.bat`、`bin/x64_dedi`、`bin/x64_retail/wsock32.dll`、`R2Northstar`。未发现包内路径与 Steam/EA 原版未知文件冲突。

## 3. 旧版清理

### 3.1 归属核实

- 旧 `NorthstarLauncher.exe` 文件版本为 **v1.15.3**，日期 2023-08-30。
- 旧 `R2Northstar/mods` 仅包含三个核心模组，`mod.json` 均为 **1.15.5**，日期 2023-08-30。
- 旧 `launcher.dll`、`Northstar.dll`、`bin/x64_retail/wsock32.dll` 内含 `Northstar` 字符串，日期 2023-08-30；旧 `wsock32.dll` 为 Northstar 代理。
- 旧 `bin/x64_retail/wsock32.org.dll` 是 Microsoft Windows Socket DLL（2019），作为原版备份保留。
- 旧 `bin/x64_dedi` 三个文件与当前官方包哈希完全一致；不是旧版专属，保留并由当前包覆盖（同字节）。
- 旧 `r2ds.bat` 与当前官方包哈希一致，保留。
- 未发现目录联接/符号链接；所有删除均在 `D:\steam\steamapps\common\Titanfall2` 内。
- GitHub 公开标签中未能取得可用的 v1.15.3 官方 zip；本次以实际文件版本、哈希、旧目录归属和当前包对比为准，未使用通配删除。

### 3.2 已删除/替换的旧版文件

```text
NorthstarLauncher.exe
Northstar.dll
launcher.dll
ns_startup_args.txt
ns_startup_args_dedi.txt
R2Northstar\placeholder_playerdata.pdata
R2Northstar\logs\*
R2Northstar\runtime\*
R2Northstar\mods\Northstar.Client\*
R2Northstar\mods\Northstar.Custom\*
R2Northstar\mods\Northstar.CustomServers\*
bin\x64_retail\wsock32.dll   （替换为当前官方代理）
```

说明：旧核心模组目录在删除前逐一核对 `mod.json` 的 `Name` 与 `Version=1.15.5`；旧日志/运行时目录先核对路径与文件归属。删除的是已确认的旧 Northstar 文件，不是 Steam/EA 原版文件。

### 3.3 已保留

- 全部 Steam/EA 游戏文件、`bin/x64_retail` 原版 DLL、根目录 `Titanfall2.exe`、`server.dll`、`steam_appid.txt`、安装脚本、`build.txt`、`gameversion.txt`。
- `debug.log`、`memstats.txt` 原版/引擎日志。
- `bin/x64_retail/wsock32.org.dll` 微软原版备份。
- `bin/x64_dedi` 与 `r2ds.bat`（与当前官方包一致）。
- `R2Northstar` 目录保留，安装当前包内容。
- 无第三方模组/存档被删除。

## 4. 安装结果

- 复制当前官方包到游戏目录；仅使用已核对的包内路径。
- 安装文件：`NorthstarLauncher.exe`、`NorthstarLauncher.pdb`、`r2ds.bat`、`bin/x64_dedi/*`、`bin/x64_retail/wsock32.dll`、`bin/x64_retail/wsock32.pdb`、`R2Northstar/*`。
- 安装后对官方包 **832 个文件**逐一比对 SHA-256：**832/832 一致，0 缺失/0 哈希不符**。
- 当前 `R2Northstar/mods` 三个核心模组版本均为 **1.31.16**。
- `r2ds.bat` 内容：`NorthstarLauncher.exe -dedicated -multiple`。
- 创建 `ns_startup_args_dedi.txt`：

```text
+setplaylist private_match
+map mp_angel_city
```

## 5. 本地-only 服务器配置

在 `R2Northstar/mods/Northstar.CustomServers/mod/cfg/autoexec_ns_server.cfg` 追加：

```text
ns_report_server_to_masterserver 0
ns_auth_allow_insecure 1
```

依据：Northstar 官方 Local-Only Server 文档建议不端口转发并设置 `ns_auth_allow_insecure 1`；`ns_report_server_to_masterserver` 控制服务器浏览器/master server 注册。

来源：
- https://docs.northstar.tf/Wiki/hosting-a-server-with-northstar/local-only-server/
- https://docs.northstar.tf/Wiki/hosting-a-server-with-northstar/server-settings/convars/

首次启动（配置前）日志显示尝试注册主服务器；因未做端口映射失败。配置后复测日志中**未再出现** `Attempting to register the local server to the master server`。本次未修改防火墙、未端口转发、未公开注册。

## 6. 单元测试

在项目根目录运行：

```text
python -m unittest discover -s tests -v
```

结果：**19/19 通过**（mailbox、phase1_resources、pilot_binding）。

Windows 注意事项：Python 子进程需要 Git 在 PATH；未加入 `C:\Program Files\Git\cmd` 时 mailbox 测试会报找不到 git，加入后通过。该问题已在 COMM-001 记录。

## 7. 专用服务器实测

### 7.1 启动

```text
NorthstarLauncher.exe -dedicated -multiple -softwared3d11 -port 37016 +hostip 127.0.0.1 +ns_auth_allow_insecure 1 +ns_report_server_to_masterserver 0
```

- 软件渲染：是（`-softwared3d11`）。
- 启动参数：`+setplaylist private_match`、`+map mp_angel_city`。
- 本轮专服进程（角色：专用服务器）；实际 UDP 监听：**37016**。
- 无主服务器注册尝试；日志仅有服务端自身启动和地图加载。
- 测试后已停止；无游戏/服务器进程残留。

### 7.2 日志时间线

| 事件 | 时间 |
|---|---|
| 发起启动 | 16:45:13 |
| `CDedicatedExports::RunServer(): starting` | 16:45:15 |
| `CodeCallback_MapSpawn` | 16:45:22 |
| `CodeCallback_PostEntityInit` | 16:45:24 |

- 发起启动到 `MapSpawn`：约 **8.9 s**。
- 发起启动到 `PostEntityInit`：约 **11.0 s**。
- 服务端日志包含 `loading took 8.9588s`。

### 7.3 专服单开资源采样

| 项目 | 结果 |
|---|---|
| 样本 | 16/16 |
| 实际跨度 | 30.23 s |
| 平均 CPU（全部逻辑核合计） | 0.03% |
| 采样工作集峰值 | 1516.8 MiB |
| 退出码 | 0（检测到候选进程） |

采样器自身有少量开销；工作集含共享页，不将多个进程相加。

### 7.4 客户端独立连接专服

- 连接目标：`127.0.0.1:37016`（仅本机回环）。
- 连接前在客户端控制台执行：`net_usesocketsforloopback 1`。
  - 未执行时 `127.0.0.1`、`[::1]`、`localhost` 均超时，服务端日志没有任何连接包。
  - 执行后连接成功；这是 Northstar FAQ 要求的客户端回环套接字设置。
- 客户端日志：
  - 16:46:26 `mp_angel_city` 加载屏。
  - 16:46:30 `LoadStreamBsp: mp_angel_city.stbsp`。
  - 16:46:30 `UICodeCallback_LevelInit: mp_angel_city`。
  - 16:46:30 `ClientCodeCallback_MapSpawn`。
- 服务端日志：
  - 16:46:31 玩家实体脚本初始化完成（单一玩家实体）。
  - 16:46:32 `done waiting!` / dropship intro。
  - 16:46:47 `intro finished!`。
- 用户确认：已出生并在天使城走动/跳跃至少 30 秒。
- 结论：**真实客户端已连接本轮独立专服，实际地图为 `mp_angel_city`**。

### 7.5 客户端+专服同时资源采样

| 进程角色 | 样本 | 实际跨度 | 平均 CPU | 采样工作集峰值 |
|---|---|---|---|---|
| 客户端 | 16/16 | 30.31 s | 17.46% | 2705.8 MiB |
| 专服 | 16/16 | 30.31 s | 0.06% | 1458.2 MiB |

另：客户端单开采样为 16/16、30.42 s、平均 CPU 0.43%、峰值 2670.6 MiB。采样器自身有少量开销；工作集含共享页，不相加。

## 8. 客户端测试与退出

### 8.1 已通过

- **原版启动**：用户确认 Steam 原版开现有加速器可运行。
- **Northstar 主菜单**：用户确认第二次启动看到 Northstar 标识。
- **私人天使城**：用户确认私人天使城正常；本轮独立专服连接也加载 `mp_angel_city`。
- **铁驭出生与移动**：用户确认出生、走动/跳跃并保持连接至少 30 秒。
- **正常退出**：用户通过游戏菜单正常退出；客户端日志 16:49:26 `LevelShutdown: mp_angel_city`，16:49:30 `Disconnect by user.`，随后 `DestroyVM`。
- **客户端连接本地专服**：见 7.4；服务端记录玩家实体初始化，客户端记录目标地图。

### 8.2 复现连接要点

1. 先启动本轮专服，确认实际 UDP 端口为 **37016**。
2. 客户端进入 Northstar 主菜单，打开控制台。
3. 先执行：

```text
net_usesocketsforloopback 1
```

4. 再执行：

```text
connect 127.0.0.1:37016
```

不要连接公共服务器，不要使用 37015（本轮客户端自身占用了该端口）。

## 9. 限制与未测

- `net_usesocketsforloopback 1` 目前是客户端运行时设置；若重启客户端，需要再次执行，或后续经批准写入 `ns_startup_args.txt`。本次未修改客户端启动配置。
- 服务端实际地图由客户端连接日志和用户确认共同证明；服务端日志本身未单独打印关卡名字段。
- 资源采样只描述本机进程，不作为训练性能或训练可行性结论。
- Codex 已给出 Phase 1 Go（`9d43262`）；远程 `cbc415b` 记录用户已批准 Phase 2，任务 004 待领取。
- 本报告不包含 Phase 2；未安装训练框架、未启动任务 004、未采集或训练。
- 未公开注册服务器、未开放公网端口、未修改系统代理/防火墙。
- 未提交游戏文件、安装包、原始日志、账号或游戏数据。

## 10. 来源

- Northstar v1.31.16 Release：https://github.com/R2Northstar/Northstar/releases/tag/v1.31.16
- 官方资产摘要：https://api.github.com/repos/R2Northstar/Northstar/releases/latest
- 官方手动安装：https://docs.northstar.tf/Wiki/installing-northstar/manual-installation/
- 专用服务器：https://docs.northstar.tf/Wiki/hosting-a-server-with-northstar/dedicated-server/
- Hosting on Windows：https://docs.northstar.tf/Wiki/hosting-a-server-with-northstar/dedicated-server/hosting-on-windows/
- Local-Only Server：https://docs.northstar.tf/Wiki/hosting-a-server-with-northstar/local-only-server/
- Server Convars：https://docs.northstar.tf/Wiki/hosting-a-server-with-northstar/server-settings/convars/
- 项目任务：`tasks/003_northstar.md`
