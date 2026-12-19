# 075 · 指令 113 一次天使城客户端实机静止短测（首个唤醒 unknown_state，无有效读数）

```pilot-json
{
  "request": "R-004-96", "instruction": 113, "checkpoint": 1,
  "revision": "83ff78f86c96e8ea8e3b3bcffbb742bdcf476ca7",
  "kind": "blocked", "samples": 0, "independent": false,
  "tests": [99, 99], "issue": "other", "errors": {}
}
```

- **日期**：2026-12-19。
- **范围与边界**：按 D-053 与指令 113 执行唯一一次真实客户端静止短测。普通权限；仅本机回环独立专服＋客户端游戏内控制台；未公开登记、未连接外部、未发送鼠标/菜单/旧宏/角色输入/训练；未安装或改系统；未修改游戏核心；R-004-60 仅对本次获准操作例外，其余暂停保持不变。仅临时加载冻结客户端 0.1.2（未改探针/解析器/提取器）；测试后一次准确退出并还原。**授权的一次实机机会已用，未重试、未重启、未扩项。**

## 1. 前置核对、备份与测试

- **前置**：远端 `STATUS.json` 为 R-004-96 / received 113 / active，无 `STOP.md`；本机无既有 Titanfall2/NorthstarLauncher/r2ds 进程；系统/应用事件窗口内未见新增蓝屏（最新 minidump 仍为 12/17 14:54）、新增应用崩溃（1000/1001）或严重系统错误，仅见既有重复 7016/2505 及一条 Windows Defender 知识更新失败事件；历史蓝屏根因仍未明。
- **离线测试**：`python -B -m unittest tests.test_observation_rate tests.test_maintenance tests.test_observation_freshness tests.test_client_probe_draft tests.test_client_probe_revision tests.test_client_probe_state_revision tests.test_client_probe_log_extract tests.test_client_probe_trial` → 退出 0，**99/99 通过**（内部 0.457 s / 进程 0.791 s）；已含 c763698 的“冲突尾行不得保留临时停采证据”修复。
- **模板哈希与独占部署**：核对 072 模板 LF 原文——`mod.json` 459 B SHA-256 `f7c53db0…`、脚本规范化 LF 11670 B SHA-256 `23a59250…`；仅将脚本唯一 `__ROUND__` 替换为本轮新生成 32 位小写十六进制标记。新建独占本地回合目录、独占暂存目录与游戏 `mods/ProjectPilot.ClientObservation.Draft/` 新目录（不存在/非链接/非重解析点，拒绝覆盖），以独占创建写入两文件；部署 `mod.json` SHA-256 `f7c53db0…`，部署脚本 SHA-256 `02f8f197…`（含本轮唯一标记）。`enabledmods.json` 原字节备份后临时加入 `ProjectPilot.ClientObservation.Draft: 0.1.2 = true`；自有 `ProjectPilot.LiveObservation` 两文件与 `save_data` 两文件原状/哈希记录（`b98a3f53…`/`7ed14399…`、`83e24203…`/`5fe852f2…`），未改原自有模组。
- **监督器**：本轮本地适配为单一前台监督进程（仅本机忽略目录），普通权限持有专服与客户端直接子句柄；独立 `time.monotonic` 从**部署准备前**起算，唯一 60 s 上限、55 s 收尾点；不依赖工具超时、同步阻塞调用、`Time()` 或帧数。控制台输入前逐次核对前台窗口归属、窗口响应、截图确认控制台打开（右侧暗区比例由 0.567 变为 0.803，差异 0.236），失焦拒绝发送；除必要控制台命令外无任何键鼠。只读本轮新生成的 `nslog*.txt`。

## 2. 实机阶段（相对 t0，t0 = 06:11:40Z，单一单调时钟）

| 阶段 | 相对 t0 | 证据 |
|---|---:|---|
| 独占回合计时/备份记录完成 | 0.062 s | 监督事件；原 `enabledmods.json` SHA-256 `c1c4703f…`、自有模组/save 4 文件哈希 |
| 暂存与目标部署核验完成 | 0.093 s | 2 文件哈希一致，目标新目录 |
| 专服启动 | 0.109 s | 直接子句柄；`NorthstarLauncher.exe -dedicated -ip 127.0.0.1 -port 37016 +ns_auth_allow_insecure 1 +ns_report_server_to_masterserver 0` |
| 客户端启动 | 0.687 s | 直接子句柄；`NorthstarLauncher.exe -multiple`；与专服日志文件名不同秒（新日志 `14-11-40`、`14-11-41`） |
| 客户端模组加载 | 约 2 s（日志秒级） | `'ProjectPilot.ClientObservation.Draft' contains Script 'pp_client_probe.gnut'`、`loaded successfully, version 0.1.2` |
| 专服地图加载完成（日志 `loading took`） | 约 16 s（日志秒级） | 第二轮新专服日志；`CodeCallback_MapSpawn` 已调用 |
| 专服/客户端就绪且客户端窗口前台 | 21.656 s | 监督事件（新专服日志 51198 B、新客端日志 80693 B、窗口 PID 与客户端句柄一致） |
| 控制台打开核验 | 22.140 s | 前台/响应/截图暗区对比通过；本地留图 |
| `net_usesocketsforloopback 1` 回车 | 23.500 s | 仅向已核验控制台键入 27 字符并回车 |
| `connect 127.0.0.1:37016` 键入开始/回车 | 23.781 / 24.296 s | 仅向已核验控制台键入 23 字符并回车；之后保持控制台打开且前台 |
| 客户端 VM 创建、探针初始化 | 约 31–32 s（日志秒级） | `CreateNewVM CLIENT`、`ClientCodeCallback_MapSpawn called`、`Running custom CLIENT script callback "PP_ClientProbe_Init"` |
| 探针终态行首次可见并接受 | 32.093 s | 新客户端日志出现本轮完整单行 V3 汇总；监督立即停止接收并收尾 |
| 正常控制台 `quit` 回车 | 32.406 s | 已核验控制台/前台；仅键入 4 字符并回车 |
| 客户端进程正常退出 | 33.078 s | 直接句柄确认退出码 **0**（`quit` 后约 0.67 s） |
| 专服进程正常退出 | 34.453 s | `stdin` 方式报 OSError 后改用附加本机专服控制台输入 `quit`，直接句柄确认退出码 **0** |
| 还原与复核完成 | 34.484 s | 见 §4；全部在 60 s 上限内，未触及 55 s 停采分支 |

- **实机日志证据（脱敏，原始日志仅留本机）**：
  - 客户端新日志（98811 B，SHA-256 前缀 `b3cbd65b…`）编译/加载无 `COMPILE ERROR`，含 `'ProjectPilot.ClientObservation.Draft' loaded successfully, version 0.1.2`、`CreateNewVM CLIENT`、`Running custom CLIENT script callback "PP_ClientProbe_Init"`，随后 1 条本轮汇总：
    `[14:12:12] [SCRIPT CL] [info] PP_CLIENT_PROBE_V3 <本轮标记> source=client reason=unknown_state saw_prematch=0 saw_dropship=0 saw_playing=0 saw_detached=0 wait_wakes=1 wait_resets=0 wait_stable=0 formal_wakes=0 formal_reads=0 intervals=0 positive_intervals=0 zero_intervals=0 pos_reads=0 vel_reads=0 grounded_reads=0 time_reads=0 grounded_true=0 zero_run_max=0 time_first=0.000000 time_last=0.000000 dt_min=0.000000 dt_max=0.000000`
  - 客户端日志随后含 `Calling Destroy callbacks for all loaded mods.`/`Executed Destroy callback PP_ClientProbe_Destroy.`（正常 `quit` 卸载）。
  - 专服新日志（54228 B，SHA-256 前缀 `33b1ec99…`）含客户端/玩家连接开始（14:12:11，玩家名与 UID 已脱敏）及 `started intro!`/`starting dropship intro!`（14:12:13）。
  - 监督器对新客户端日志**最终整段**调用修正版 `extract_summary` 与 V3 校验：`valid_within_deadline`，`reason=unknown_state`、`complete=false`（合法失败终态，不是成功）；日志为 ASCII 完整换行，未触发格式拒收。
- **首个失败点（实机新发现）**：探针成功编译加载并在首个 `WaitFrame` 后检查 `GetGameState()`；`wait_wakes=1`、四状态标志全 0、正式计数全 0，说明该返回值不属于脚本允许的 `Prematch/Playing/WaitingForPlayers/PickLoadout`，立即 `PP_ClientProbe_Stop("unknown_state")`。终止行日志秒级时刻 14:12:12（相对 t0 约 32 s，`connect` 回车后约 8 s），专服 `started intro!` 日志在 14:12:13（约 33 s）；日志仅到整秒且受缓冲影响，**首个唤醒早于或接近开场日志记录时刻**。脚本未打印数值状态，具体枚举值未知（结合公开枚举，可能是连接/加载过渡期的其他/未设状态，不能据此断言具体值或证明原因）；这是离线参考模型未覆盖的真实首个失败点。未修改探针，不重试。

## 3. 读数统计与保护边界

- **有效读数**：`formal_reads=0`、`formal_wakes=0`、`intervals=0`、`positive_intervals=0`、`zero_intervals=0`、`pos_reads=vel_reads=grounded_reads=time_reads=grounded_true=0`、`zero_run_max=0`、`time_first=time_last=dt_min=dt_max=0.000000`。仅 `wait_wakes=1`，未进入等待稳定或正式段，**无有效样本（samples=0）**；零间隔统计为 0 且不足以说明节拍，不能计算频率或据此认定约 20 Hz 新状态。067 服务端约 9.16 Hz 仍是唯一既有实测基线。
- **250 ms 保护**：本次为无角色输入、无输入反馈的静态控制台试验，未启用输入/反馈路径；250 ms 保护要求保留未放宽，未用 `Time()`、唤醒预算、工具超时或帧数替代外部 60 s 单调期限。本轮无退出异常、无卡死、无强杀、无重开。

## 4. 三状态区分、退出、还原与残留

- **命令请求**：已键入并回车 `net_usesocketsforloopback 1`、`connect 127.0.0.1:37016`、`quit`；未发送 `script_client PP_ClientProbe_Destroy()`（`probe_stop_attempted=false`），因探针在 55 s 前已发出合法终态，无需进入无终态停采分支。控制台命令回显/键入本身仅作请求证据，不作停采证明。
- **已停止读取证据**：最终整段新客户端日志通过修正版提取器与 V3 校验并给出 `reason=unknown_state` 合法终态；结合冻结脚本 `Stop` 先置 `emitted/active` 后输出且等待循环在下次读取前检查，记为 `client_terminal_summary:unknown_state`（停采证据已确认），**不是完成采样，也不是成功**。未把拒绝日志、唤醒预算或 quit 回显当停采证明。
- **进程退出**：客户端直接句柄退出码 **0**（33.078 s）；专服直接句柄退出码 **0**（34.453 s，附加控制台输入 `quit`）；退出确认与停采证据分开记录。
- **还原与残留**：因两端进程均正常退出且清单无异常，自动删除新部署模组的两份已核验文件与空目录并移除新模组目录；恢复原 `enabledmods.json` 字节（SHA-256 `c1c4703f…`）；自有模组 `b98a3f53…`/`7ed14399…`、旧 save_data `83e24203…`/`5fe852f2…` 哈希一致；当前游戏进程 0、相关本地 UDP 37016 无监听端点（`Get-NetUDPEndpoint`/`netstat` 均无）；原始新日志、备份、截图保留在本机忽略回合目录，未提交原始日志/账号/路径/本轮标记。
- **收尾结论**：监督、控制台送达、正常退出与零残留还原均一次通过；唯一失败在客户端探针首个唤醒的 `unknown_state` 判定。授权的一次机会已耗尽；本轮不重试、不做退出专项、不启动离线模拟替代轮次。

## 5. 变更与交接

- 报告路径：`reports/075_client_probe_first_live_unknown_state.md`；状态 `blocked`、checkpoint 1，保留当前 holds `R-004-60` 与原阻塞。未改动仓库代码/探针/解析器；本地监督适配与原始证据留在忽略目录。按规范推送核实后通知一次并停止；后续是否修正客户端开端状态门控、是否另授权复测由审核 AI/用户决定。
