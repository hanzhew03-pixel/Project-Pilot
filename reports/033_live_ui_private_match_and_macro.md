# 033 · 天使城私人比赛界面操作流程与鼠标宏（2026-12-16）

- **日期**：2026-12-16
- **来源**：用户直接指令（R-004-61 进行中；R-004-60 保持 blocked，`R-004-40`、`R-004-60` 两项 holds 保留）
- **范围**：本机普通权限操作记录、系统/应用日志只读核对、鼠标界面自动化脚本；不启动公共服务器、不修改系统/驱动/游戏文件，不提交原始日志、转储、账号或本机路径。

## 1. 本次相关操作时间线

### 1.1 指令 74 领取与只读中断（17:14–17:19）

- 按信箱流程 `check R-004-61` 核对指令 74（正文与来源一致；当前远端提交为移交提交后的 `ee6ce92`，指令正文 blob 与 `4f7c32b` 一致），执行 `ack`，只提交并推送 `communication/STATUS.json` 与 `communication/TO_CODEX.md`（回执提交 `43619df`），远端验证一致。
- 随后开始普通权限只读复盘：仅读取报告 030/031/032、历史本地运行脚本与目录清单、只读查询系统/应用事件；未启动游戏/专服/测试，未运行旧启动脚本，未改系统或配置。
- **17:19:40** 系统再次重启（WER 1001：`0x1A MEMORY_MANAGEMENT`，参数1/子码 `0x41792`；Kernel-Power 41；volmgr 161 转储创建失败）。此前只读操作期间没有游戏进程。按指令 74 的“系统不稳定立即停下”，停止任务 74 后续工作，指令 74 要求的离线复盘报告未完成；本报告 033 用于记录随后用户直接指定的界面操作流程与鼠标宏。
- 17:20 左右用户报告花屏前有 OpenCode 报错终止；只读查看 OpenCode 日志仅见 `16:55:52` 一条 `request failed`（`FileSystem.list`/`ServerProcess.start`）；三次 OpenCode 启动（16:11:34、16:30:10、17:20:54）紧随三次系统重启之后。此观察仅作记录，不据此判定因果。

### 1.2 用户授权的一次性专服测试（17:27）

- 用户明确要求“正常打开一次 Northstar 服务器，检测游戏本身是否能够正常运行”。
- 直接按标准参数启动一次本机专服（`-dedicated -multiple -softwared3d11 -ip 127.0.0.1 -port 37016 +ns_auth_allow_insecure 1 +ns_report_server_to_masterserver 0`），未运行旧自动化脚本、未部署模组、未启动客户端、未发送输入。
- 结果：约 **15.2 s** 完成 `CodeCallback_MapSpawn` 与 `CodeCallback_PostEntityInit`；随后保持运行 12 s 存活；日志无 `SCRIPT ERROR`/`COMPILE ERROR`；测试后由本次操作关闭，专服进程 0 残留；期间无新增系统严重/错误或应用崩溃事件。

### 1.3 自动化控制台连接测试失败（17:30）

- 用户要求“客户端启动并连接”；以一次性脚本启动专服与客户端，等待认证后通过前台 `SendInput` 向客户端控制台输入 `net_usesocketsforloopback 1` 与 `connect 127.0.0.1:37016`（未加载项目模组）。
- 专服 17:29:56 启动，`MapSpawn`/`PostEntityInit` 正常；客户端 17:30:18 启动，17:30:42 认证完成；17:30:56 客户端开始加载 `mp_angel_city`；**17:30:58 客户端崩溃**：`NorthstarLauncher.exe` 在 `rtech_game.DLL + 0x53eb` 发生 `0xc0000005` 访问冲突（同一故障偏移与 WER 故障桶同 16:19、16:24 两次）。
- 服务端日志没有玩家连接完成记录，未进入地图；脚本清理后无残留进程。**17:31:08 Windows Defender `MsMpEng.exe` 也在 `mpengine.dll` 发生 `0xc0000005` 崩溃**并触发服务恢复；本次未发生整机重启或新的内核 bugcheck。按“一次启动、不重试”原则未重试。

### 1.4 用户手动界面进入私人比赛并验证（18:35–18:43）

- 用户说明已手动打开游戏；随后要求用鼠标操作直接进入 Northstar 私人匹配房、选择天使城开局，**不使用控制台**（后续补充允许方向键/回车）。
- 按 1.5 的纯鼠标界面流程操作：
  - 18:35 左右点击 Launch Northstar 进入 Northstar 多人菜单，Private Match → Map → 选择 `ANGEL CITY`；
  - 18:36 左右点击 `START MATCH`，出现倒计时并开始加载；
  - 日志确认 `UpdateLoadingLevelName: mp_angel_city`、`SERVER CodeCallback_PostEntityInit`、`CLIENT CodeCallback ClientCodeCallback_MapSpawn called`；
  - 进入对局后画面显示 Angel City、比分 `0:0`、倒计时约 `9:20`；客户端进程存活且 `Responding=True`；本次操作期间应用事件 1000 数量 0，系统仍为 17:19:40 启动的同一次会话，未重启；游戏保持打开。
- 18:39 左右按用户要求结束比赛并退回桌面：
  - 对局内按 Esc → 点击 `GAME` → 确认 `Yes: Leave match.`；
  - 返回 Private Lobby 后按 Esc → 确认 `Yes: Leave Private Match Lobby` → 出现 `CONNECTING TO LOBBY...` 时点击 `Quit to main menu`；
  - 返回多人菜单后按 Esc → 确认 `Yes: Return to Main Menu`；
  - 主菜单点击 `Quit` → 确认 `Quit`；
  - 5 s 后检查 `Titanfall2`/`NorthstarLauncher`/`r2ds` 进程数为 0，已回到桌面。

## 2. 已标定的纯鼠标 UI 流程（无控制台）

坐标按本机物理游戏窗口 `(0, 0, 2066, 1193)` 标定，通过桌面快捷方式启动：

| 步骤 | 目标 | 坐标 (x,y) | 点击后等待 |
|---|---|---:|---:|
| 1 | 主菜单 MULTIPLAYER（展开 Launch Northstar） | 600, 840 | 1.0 s |
| 2 | Launch Northstar | 550, 900 | 11.0 s |
| 3 | Private Match | 510, 360 | 7.0 s |
| 4 | Map 标签 | 300, 435 | 1.2 s |
| 5 | ANGEL CITY 地图卡片 | 330, 1015 | 1.2 s |
| 6 | START MATCH | 300, 275 | 等待日志出现天使城加载与 ClientCodeCallback_MapSpawn |

- 启动方式：桌面快捷方式 `NorthstarLauncher.exe.lnk`（指向本机 Northstar 启动器，工作目录为游戏目录，无额外参数）。
- 不输入任何控制台命令；不部署模组；不发送游戏动作控制。
- 脚本仅等待新日志中的认证与天使城加载标记，失败时停止且不重试、不关闭游戏。

## 3. 鼠标宏脚本

- `tools/pp_auto_angel_city.py`：Python 标准库 + Win32 ctypes 实现，纯鼠标点击；启动前检查无游戏/专服进程、解析桌面快捷方式与日志目录、通过 `os.startfile` 打开快捷方式、等待认证与模组加载、按上表点击、以点击前日志长度为基线等待本次天使城加载标记；成功则保持游戏在对局中，失败弹出提示并写入本机 `logs/pp_auto_angel_city.log`；不自动重试或杀进程。
- `tools/pp_auto_angel_city.cmd`：双击入口，优先使用 `pythonw` 隐藏窗口运行；无需安装额外依赖。
- 兼容处理：按当前游戏窗口矩形换算坐标；如窗口/分辨率/UI 布局变化需重新标定坐标。
- 验证状态：
  - `python -m py_compile` 通过；
  - `tests/test_pp_auto_angel_city.py` **3/3 通过**（步骤顺序与目标、源码不含控制台/连接命令、`--dry-run` 计划输出）；
  - `--dry-run` 显示当前窗口 `(0,0,2066,1193)` 与上表坐标一致；
  - **完整脚本自动从启动到进入对局尚未实机运行验证**（本轮按用户要求结束对局回桌面后仅做静态/离线验证；手动相同 UI 点击路径和坐标已实测成功）。运行后若异常请立即停止，不自动重试。

## 4. 判断与边界

- 手动鼠标 UI 路径可正常进入天使城私人比赛并保持稳定，且退出桌面无残留；说明客户端在正常界面路径下可运行。
- 17:30 自动化控制台连接在同一点位重复触发 `rtech_game.DLL + 0x53eb` 崩溃；结合手动 UI 稳定，对自动化控制台连接路径保持冻结，不再使用旧控制台连接脚本。
- 之前内核 `0x1A`/`0x7A` 与 17:19（仅只读查看期间）仍属独立未解问题；不能因手动界面正常而忽略，也不能据此断定单一路径为全部根因。
- 未修改系统/驱动/游戏核心文件；未回退驱动；未进行真实训练；R-004-60 仍 blocked，`R-004-40`/`R-004-60` 两项 holds 保留，本报告不自动解除暂停或恢复实测。
