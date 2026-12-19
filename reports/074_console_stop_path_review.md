# 074 · 客户端停采路径与独立限时边界核对（R-004-95 指令 112）

```pilot-json
{
  "request": "R-004-95", "instruction": 112, "checkpoint": 1,
  "revision": "5be36cfb3eb3e45bc0907a6e7ce279a1f7fd95e8",
  "kind": "check", "samples": 0, "independent": false,
  "tests": [98, 98], "issue": "none", "errors": {}
}
```

- **日期**：2026-12-19。
- **范围与边界**：仅 Windows 离线核对与离线代码/测试。未启动游戏、专服或启动器，未部署，未输入（不发送键鼠/控制台/stdin），未训练，未安装或改系统，未接触真实安装目录、真实客户端日志或实时进程；保留 D-049（控制台唯一进出）、D-050（约 20 Hz 目标，067 退出异常低优先级不专项）及 250 ms 保护；当前远端 holds 为 `R-004-60`（D-051 已取消 `R-004-40` 支线，本轮不恢复旧支线），原阻塞保留；**未改动探针版本、0.1.2 模板/脚本、V2/V3 解析器或 `client_probe_log_extract.py`**。所有新增逻辑只在假进程/假停止通道/可控单调时钟上运行，**无实测样本（samples=0）**。

## 1. 复测、Windows 目录联接与硬链接

- **111 基线复测（修改前）**：`python -B -m unittest tests.test_observation_rate tests.test_maintenance tests.test_observation_freshness tests.test_client_probe_draft tests.test_client_probe_revision tests.test_client_probe_state_revision tests.test_client_probe_log_extract tests.test_client_probe_trial` → **90/90 通过**，退出 0（内部 0.354 s / 进程 0.553 s）。全程离线合成/假对象/临时目录。
- **本轮修改后复测**：同上八模块 → **98/98 通过**（内部 0.325 s / 进程 0.509 s，退出 0）；其中 `tests.test_client_probe_trial` **29/29**（内部 0.234 s / 进程 0.387 s）。原 90 项中仅 1 项按新区分更新断言（见 §3），其余原测试保持通过；新增 8 项覆盖客户端停止路径与三状态区分。69 项非演练模块未改动并全部通过。
- **Windows 目录联接与硬链接实机 OS 对象测试（离线临时目录）**：`test_fixture_rejects_real_windows_junction`（`_winapi.CreateJunction` 创建真实 Windows 目录联接指向夹具外目录，`prepare()` 在写入前以 `link or reparse` 拒绝，夹具外文件保持不变）、`test_external_hardlink_prevents_restore`（`os.link` 在夹具外建立硬链接，`restore()` 以 `link_or_reparse` 保留现场且 `files_deleted=0`）、`test_partial_restore_reports_actual_counts` 共 **3/3 通过**（退出 0，均实际运行未跳过）；另目录联接/重解析属性单测与硬链接的 `st_nlink != 1` 检查通过。

## 2. 公开源码与已归档资料核对（Northstar v1.31.16，访问日期 2026-12-19）

以下行号来自 tag v1.31.16 公开源码/文档（仅通过 GitHub 读取公开内容；未读取本机真实安装目录）：

- **【已验证】客户端控制台脚本命令存在且同步执行**：
  - [`launcher/primedev/squirrel/squirrel.cpp#L844-L845`](https://github.com/R2Northstar/Northstar/blob/v1.31.16/launcher/primedev/squirrel/squirrel.cpp#L844-L845)：在 `client.dll` 加载时注册 `script_client` 与 `script_ui`（flags `FCVAR_CLIENTDLL`，不是服务器 `script` 的 cheat 限制）；`script_client` 描述为 “Executes script code on the client vm”。
  - [同文件 `#L630-L633`](https://github.com/R2Northstar/Northstar/blob/v1.31.16/launcher/primedev/squirrel/squirrel.cpp#L630-L633)：`ConCommand_script<CLIENT>` 调用 `g_pSquirrel[CLIENT]->ExecuteCode(args.ArgS())`。
  - [同文件 `#L257-L279`](https://github.com/R2Northstar/Northstar/blob/v1.31.16/launcher/primedev/squirrel/squirrel.cpp#L257-L279)：`ExecuteCode` 检查 VM 已初始化后 `compilebuffer(..., "console")`，随后 `pushroottable` 并直接 `_call(m_pSQVM->sqvm, 0)`；**没有新线程、没有超时/取消参数、没有加锁**，在调用线程同步调用；若 VM 未初始化只记错误返回。
  - [同文件 `#L845` 与 `cl_titan_cockpit.nut#L242`](https://github.com/R2Northstar/Northstar/blob/v1.31.16/mods/Northstar.Client/mod/scripts/vscripts/client/cl_titan_cockpit.nut#L242)：公开客户端脚本注释中已有 `script_client ReloadScripts(); script_client GetLocalViewPlayer().GetCockpit().Destroy()` 用法，支持 `script_client <Squirrel表达式>` 控制台语法。
- **【已验证】现有 0.1.2 已提供可被调用的全局停止入口，无需改探针**：
  - `northstar/drafts/client_probe_0.1.2/pp_client_probe.gnut.txt:10-11` 声明 `global function PP_ClientProbe_Init` 与 `global function PP_ClientProbe_Destroy`；[`62-65`](northstar/drafts/client_probe_0.1.2/pp_client_probe.gnut.txt) 的 `PP_ClientProbe_Destroy()` 调用 `PP_ClientProbe_Stop( "destroyed" )`。
  - [同文件 `80-90`](northstar/drafts/client_probe_0.1.2/pp_client_probe.gnut.txt)：`PP_ClientProbe_Stop` 先查 `file.emitted`，随后**先置 `file.emitted = true`、`file.active = false`，再调用 `PP_ClientProbe_Emit(reason)`**；`Emit` 只输出一行 V3 汇总（reason 可为 `destroyed`，冻结 V3 解析器将其作为合法失败 `complete=false`）。
  - 等待循环 `93-100` 与正式循环 `238-245` 均在 `WaitFrame()` 后、任何计数/字段读取前检查 `if ( !file.active || file.emitted ) return`；`PP_ClientProbe_Init` 在 `active || emitted` 时直接返回，不会重入。故一旦 `PP_ClientProbe_Destroy()` 在该客户端 VM 内执行完成，状态已锁存，后续唤醒不会继续读取。
  - 因此候选控制台停止命令为 **`script_client PP_ClientProbe_Destroy()`**（ASCII，35 字符，低于 `CCommand` 512 上限）。不需要新增探针版本、字段或门控；未做新草案。
- **【已验证】执行线程/输入通道边界**：
  - [`launcher/primedev/dedicated/dedicated.cpp#L88-L113`](https://github.com/R2Northstar/Northstar/blob/v1.31.16/launcher/primedev/dedicated/dedicated.cpp#L88-L113) 与 [`#L258-L280`](https://github.com/R2Northstar/Northstar/blob/v1.31.16/launcher/primedev/dedicated/dedicated.cpp#L258-L280)：只有**专服**创建 `CONIN$`/`stdin` `ConsoleInputThread`，该线程仅 `Cbuf_AddText` 入队，并注明帮助打印须在主线程执行；Northstar 源码中客户端没有 stdin 控制台线程或外部进程命令入口。
  - [`launcher/primedev/logging/sourceconsole.cpp#L60-L78`](https://github.com/R2Northstar/Northstar/blob/v1.31.16/launcher/primedev/logging/sourceconsole.cpp#L60-L78)：`OnCommandSubmitted` 钩子只先打印 `] <命令>` 再调用原函数；**回显只是输入被提交/打印，不等于命令体成功执行**。客户端游戏内控制台 GUI 的分发线程与焦点行为不在公开 Northstar 源码中。
  - [`launcher/primedev/squirrel/squirrel.h#L296-L301`](https://github.com/R2Northstar/Northstar/blob/v1.31.16/launcher/primedev/squirrel/squirrel.h#L296-L301)：`SquirrelManager::Call` 明确警告“调用时假定 Squirrel VM 已停止/阻塞，若 VM 正在运行调用可能导致栈破坏崩溃；异步应使用 `AsyncCall`”；`ExecuteCode` 没有此保护/队列。`AsyncCall`（同文件 `#L265-L294`）需排入消息队列，在 [`hoststate.cpp#L146-L169`](https://github.com/R2Northstar/Northstar/blob/v1.31.16/launcher/primedev/engine/hoststate.cpp#L146-L169) 的 `FrameUpdate` 中由主帧调用 `ProcessMessageBuffer` 执行，但它没有暴露为外部控制台命令。
  - **【源码推断】** 正常客户端帧中 `WaitFrame()` 让出脚本线程，VM 处于可调用间隙；若 `script_client` 的控制台分发也在主线程帧间隙（Cbuf 执行）发生，则调用 `PP_ClientProbe_Destroy()` 应能安全设置标志并输出 `destroyed`。但客户端控制台分发线程与 VM 执行的具体先后未在公开源码中给出，且 `Call/ExecuteCode` 对运行中 VM 的崩溃风险提示存在，**不能当作已验证**；若主线程/控制台阻塞，命令无法执行。`AsyncCall`/帧更新也依赖主线程恢复，不能中断阻塞调用。
- **【已验证】`reload_mods`/`disconnect`/VM Destroy 不是可保证的按时停采路径**：
  - [`launcher/primedev/mods/modmanager.cpp#L858-L861`](https://github.com/R2Northstar/Northstar/blob/v1.31.16/launcher/primedev/mods/modmanager.cpp#L858-L861)、[`#L109-L112`](https://github.com/R2Northstar/Northstar/blob/v1.31.16/launcher/primedev/mods/modmanager.cpp#L109-L112)：`reload_mods` 只调用 `LoadMods`→`UnloadMods`，没有销毁 Squirrel VM，不会停止已运行的客户端探针脚本。
  - [`squirrel.cpp#L223-L243`](https://github.com/R2Northstar/Northstar/blob/v1.31.16/launcher/primedev/squirrel/squirrel.cpp#L223-L243)、[`#L445-L459`](https://github.com/R2Northstar/Northstar/blob/v1.31.16/launcher/primedev/squirrel/squirrel.cpp#L445-L459)：`VMDestroyed` 在引擎销毁 VM 时调用已注册的 `Destroy` 回调（0.1.2 即 `PP_ClientProbe_Destroy`）。但引擎何时销毁客户端 VM（`disconnect`/地图卸载等）及时限不在公开 Northstar 源码中，且 `disconnect` 本身也需客户端主线程处理；不能作按时保证。`script_client PP_ClientProbe_Destroy()` 直接调用同一全局入口，不依赖地图卸载或进程退出。
- **时钟语义与保护范围**：
  - [`docs/Modding/reference/respawn/native_server/time.md#L5-L8`](https://github.com/R2Northstar/Northstar/blob/v1.31.16/docs/docs/Modding/reference/respawn/native_server/time.md#L5-L8) 对 `float Time()` 的文档写“Get ms since the VM has been started”，但公开客户端脚本却按“秒量级”使用：例如 [`cl_gamestate.gnut#L251`](https://github.com/R2Northstar/Northstar/blob/v1.31.16/mods/Northstar.Client/mod/scripts/vscripts/client/cl_gamestate.gnut#L251) `gameStartTime - Time()` 倒计时、[`cl_damage_indicator.gnut#L463`](https://github.com/R2Northstar/Northstar/blob/v1.31.16/mods/Northstar.Client/mod/scripts/vscripts/client/cl_damage_indicator.gnut#L463) `Time() - startTime < 0.25`（秒级阈值）。文档描述与用法不一致，**实际单位、起点（VM 启动/地图/暂停/回退）未离线核实【未知】**；且 `Time()` 是 VM 游戏时钟，不是外部墙钟，不能用来判 60 s 或 250 ms，也不能把 4096 次 `WaitFrame`/唤醒、日志拒绝或 `quit` 回显当停采证明。
  - [`docs/Modding/squirrel/async.md#L52`](https://github.com/R2Northstar/Northstar/blob/v1.31.16/docs/docs/Modding/squirrel/async.md#L52)：`WaitFrame()` 让出游戏帧，客户端循环用 `WaitFrame` 而非 `wait 0`；线程是协作调度的 Squirrel 线程，不是独立 OS 线程，无法在主线程阻塞时自行运行。250 ms 输入/反馈看门狗保护仍按原范围保留，不替代外部 60 s 期限，本静态无输入演练不启用输入模块（`feedback_250ms_guard_applied=false`）。

## 3. 监督器适配与三状态区分（`tools/client_probe_trial.py`）

- 不修改冻结探针与解析口径；在既有 `TrialSupervisor` 增加可选注入 `stop_channel`（仅假通道，本仓库不实现真实键鼠/控制台/stdin/子进程发送）与 `STOP_COMMAND = "script_client PP_ClientProbe_Destroy()"`；新增 `request_probe_stop()`：
  - 仅在单一 60 s 期限前触发；先检查当前已接受缓冲是否已有合法终态汇总（`complete`/`probe_failed`），有则记 `reading_stopped_confirmed`，不再发停止请求；
  - 若尚无终态证据，调用假停止通道一次并传入 `STOP_COMMAND`；**无论返回/异常/跨期限都不重试**；记录 `stop_request_sent`、`stop_request_count`、`stop_request_offset_ns`、`stop_request_error`、`stop_command`。通道调用与准备/GO/收尾共用同一固定期限，到期/跨期限置 `expired` 并记 `deadline_expired`。请求发送或回显本身**不置** `reading_stopped_confirmed`。
  - `offer_output` 保持到期（`now >= deadline_ns`）即拒收，不进入解析缓冲；迟到恢复的 `destroyed`/`complete` 均不能成为停采或成功证据。
- `finish()` 结果显式拆成三组，不再把“进程退出未确认”直接等同于“探针停采未确认”：
  - **请求状态**：`stop_request_sent`/`stop_request_count`/`stop_request_offset_ns`/`stop_request_error`/`stop_command`。
  - **已停止读取**：`reading_stopped_confirmed`、`reading_stop_evidence`（`client_terminal_summary:<reason>` 或 `process_exit_before_deadline`）、`probe_stop_unconfirmed`。仅当期限前已接受缓冲解析出合法本轮 V3 终态汇总（`Stop` 先锁存后 `Emit`，故汇总到达证明停止函数已执行；到达发生在期限前蕴含生成在期限前），或进程在期限前已确认退出，才记停采证据；否则 `probe_stop_unconfirmed=true`、`risks` 含 `"probe_stop_unconfirmed"`、`manual_required=true`。被拒收/重复/非法日志、请求回显、quit 回显、4096/唤醒预算、`Time()` 均不作证据。
  - **进程退出**：`exit_confirmed`/`exit_code`、`process_exit_unconfirmed`；退出请求至多一次不重试，退出未确认仍为 `manual_unconfirmed_exit` 并人工保留现场，与停采证据分别报告；成功仍必须同时有合法 `complete` 汇总、无到期/迟到拒收、退出确认码 0。
  - 语义修正：原 `probe_stop_unconfirmed` 仅取 `not exit_confirmed`；现改为取 `not reading_stopped_confirmed`，并新增 `process_exit_unconfirmed`。对应更新 1 项旧测试断言（已有 `complete` 汇总但进程未退出时：停采已确认、风险 `[]`，但进程退出仍未确认、仍 `manual_required=true`、`manual_unconfirmed_exit`）。
- **新增/更新场景测试（`tests/test_client_probe_trial.py`，共 29 项全部通过；新增 8 项）**：
  1. `test_stop_command_uses_frozen_global_destroy_and_existing_console`：核对命令精确为 `script_client PP_ClientProbe_Destroy()`、长度≤511、冻结模板含全局 Destroy/Stop 先锁存后 Emit/三处循环检查、Version 仍 0.1.2、工具源码无 `SendInput`/`keybd_event`/`ctypes`/`subprocess`/`stdin`/`time` 等真实输入或子进程调用。
  2. `test_stop_request_without_terminal_marker_is_not_stop_proof`：t=55 s 发送一次停止请求、t=56 s 二次调用不重发、t=60 s 收尾；无终态证据 → `stop_request_sent=true/count=1/offset=55 s`，`reading_stopped_confirmed=false`、`probe_stop_unconfirmed=true`、`process_exit_unconfirmed=true`、`risks=["probe_stop_unconfirmed"]`、`manual_required=true`，退出请求仍至多 1 次，二次 `finish` 幂等，结果 JSON 不含轮次。
  3. `test_destroyed_marker_proves_read_stop_separate_from_process_exit`：t=55 s 请求停止，t=56 s 收到合法 `reason=destroyed` V3 终态汇总，t=57 s 收尾且假进程忽略退出请求 → `summary_state=probe_failed`、`reading_stopped_confirmed=true`、`reading_stop_evidence=client_terminal_summary:destroyed`、`probe_stop_unconfirmed=false`、`risks=[]`，但 `exit_confirmed=false`、`process_exit_unconfirmed=true`、`manual_required=true`、`outcome=manual_unconfirmed_exit`；请求与退出清理各 1 次。
  4. `test_terminal_output_before_shutdown_skips_stop_request`：t=10 s 已收到合法 complete 或合法失败 `prematch_missing`，t=55 s 调用停止请求不再发命令（通道调用 0）→ `stop_request_sent=false`、`reading_stopped_confirmed=true`，分别 `outcome=success`/`probe_failed`。
  5. `test_blocked_stop_channel_expires_and_recovery_output_rejected`：假通道阻塞 5 s 跨过 60 s 期限 → `expired=true`；到期后恢复送来的 `destroyed` 与 `complete` 均被拒收（`late_rejected_chunks=2`、`accepted_chunks=0`），二次请求不重发；`reading_stopped_confirmed=false`、风险/人工处理保留、`summary=None`、`success=false`。
  6. `test_failed_stop_channel_is_not_retried_and_late_marker_cannot_help`：假通道抛异常 → `console_stop_error`、`stop_request_error=true`，再次调用不重试（调用仍 1 次）；到期后 `destroyed` 被拒收，停采未确认、`success=false`、退出仍至多 1 次。
  7. `test_process_exit_before_deadline_is_separate_stop_evidence`：无任何输出，t=20 s 收尾、假进程确认退出 0 → 停采证据为 `process_exit_before_deadline`、`probe_stop_unconfirmed=false`、`risks=[]`、`manual_required=false`、`outcome=missing_output`；未发停止请求。说明进程退出与探针终态证据分开来源。
  8. `test_process_exit_at_deadline_without_summary_has_no_stop_proof`：t=60 s 恰到期、无输出，进程确认退出 0 也不足证明期限前停采 → `reading_stopped_confirmed=false`、`probe_stop_unconfirmed=true`、`manual_required=true`、`outcome=deadline_exceeded`（保守边界）。
  - 旧测试更新：`test_exit_unconfirmed_with_complete_summary_is_manual` 反映停采已由 `complete` 汇总证实、进程退出未确认单列；其余原测试未改。
- **能力边界（未解决/未知）**：
  - 本适配只处理“控制台通道可送达且客户端主循环能执行 `script_client` 时，在期限前停止探针并区分三状态”。**客户端主线程/VM/控制台阻塞时，进程内没有任何异步计时/抢占路径可按时执行停止**；阻塞调用也不会被 `request_probe_stop()` 中断。外部监督器只能发送一次请求、拒收到期后数据、标记 `probe_stop_unconfirmed` 并人工处理，不能证明实际已停采或保证恢复后客户端未再读。
  - 无客户端终态输出时（`printt` 丢失/缓冲/未加载/只读日志不可见）无法证明停采；本轮未新增 `NSSaveFile` 停止确认草案（会引入写盘/异步写线程语义，且仍需客户端主循环执行），避免在无实机证据时叠加新草案层。
  - `script_client` 与 VM 并发/栈安全、真实执行线程、客户端控制台输入焦点与送达、0.1.2 实际编译加载、`printt` 输出捕获均**未实机验证**（不把公开源码推断当实测）。067 的 `quit` 回显未退出仍未排查，按 D-050 保持低优先级，不设为前置，不做退出专项。

## 4. 仍需实机授权的最小核对需求（本轮均未执行）

1. **真实客户端正常停采路径**：在获新授权后加载冻结 0.1.2（或经审查的非生产诊断版本），在等待段/正式段运行中通过 067 已有控制台方式输入 `script_client PP_ClientProbe_Destroy()`；核对不崩溃、仅一条 `reason=destroyed` 本轮终态汇总、重复调用/引擎后续 Destroy 不重复输出、之后唤醒不再增加读数（若需观测计数，需另行审查只读诊断入口，不改现有测量字段/门控）、命令到汇总的输出/可见时延。
2. **退出请求无响应时独立停采**：在 `quit` 仅回显/不退出进程的场景下核对上述停止命令仍能执行并停止读取；进程退出与清理独立按低优先级另行处理（不强杀、不进入退出专项）。
3. **阻塞/恢复场景**：另行授权受控阻塞/恢复测试，确认主线程阻塞时命令不执行、监督器到期拒收且不误报停采；若需要系统级冻结/终止才能保证墙钟停采，须由审核方决定边界（当前不强杀、不新增系统依赖/不改设置）。
4. **输出通道与线程安全**：确认 `script_client` 实际分发线程与 Squirrel VM 调度无崩溃/竞态、`printt`/日志捕获是否可靠；若输出不可靠再评估最小停止确认草案。

## 5. 变更与交接

- 代码/测试提交：`5be36cfb3eb3e45bc0907a6e7ce279a1f7fd95e8`（`tools/client_probe_trial.py`、`tests/test_client_probe_trial.py`、`tools/README.md`）；未改冻结 0.1.2/解析器/提取器。
- 本报告与文档更新：`reports/074_console_stop_path_review.md`、`docs/README.md`、`HANDOFF.md`、`PROGRESS.md`、`TASKS.md`、信箱状态。复测 98/98 通过；无实机样本、无新增授权；完成后按规范推送核实、至多提醒一次并停止。
