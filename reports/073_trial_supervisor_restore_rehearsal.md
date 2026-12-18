# 073 · 离线演练：60 s 独立限时、模拟收尾与临时夹具还原（R-004-94 指令 111）

```pilot-json
{
  "request": "R-004-94", "instruction": 111, "checkpoint": 1,
  "revision": "4d776fe050f42f63308c3a9db2bede5b37ad3f5f",
  "kind": "check", "samples": 0, "independent": false,
  "tests": [85, 85], "issue": "none", "errors": {}
}
```

- **日期**：2026-12-19。
- **范围与边界**：仅 Windows 离线演练。未启动游戏、专服或启动器，未接触真实安装目录或日志，未部署，未发送输入，未训练，未安装或改系统，未连接外部服务。保留 D-049 控制台唯一进出、D-050 约 20 Hz 目标、250 ms 保护要求、全部 holds（`R-004-40`、`R-004-60`）及原阻塞；067 退出异常仍按 D-050 暂不专项，不设为前置。**未改动探针版本/0.1.2 文本/V2/V3 解析器**；所有新逻辑仅用于离线假进程、可控时钟及临时夹具；**无实测样本（samples=0）**。

## 1. 复测 69 项与修正版提取器混合失败校验

- **要求复测**：`python -B -m unittest tests.test_observation_rate tests.test_maintenance tests.test_observation_freshness tests.test_client_probe_draft tests.test_client_probe_revision tests.test_client_probe_state_revision tests.test_client_probe_log_extract` → **69/69 通过**，退出 0（内部 0.070 s，进程 0.249 s）。
- **新增演练测试**：`tests/test_client_probe_trial.py` **16/16 通过**（内部 0.210 s，进程 0.360 s）；全部相关模块合计 **85/85 通过**（内部 0.260 s，进程 0.435 s）。全部离线合成/假对象/临时夹具，未读写真实日志或游戏目录。
- **复核跨行失败修正**：审核提交 `0061a73` 在 `tools/client_probe_log_extract.py` 增加“拼接全部行仅用于检测额外标记”的校验（`"".join(lines).count(TOKEN) != 1` → `split protocol marker`），仍只解析完整原行。其测试对 `PP_CLIENT_PROBE_` 每个内部位置插入 CRLF 的失败行与成功行两种先后次序共 30 例均拒绝。本批 69 项通过；新增演练中再次构造“跨行拆分的失败行 + 完整成功行”送入 `TrialSupervisor`，结果为 `summary_state=rejected`、`outcome=invalid_output`、`summary=None`、`success=false`，确认混合失败不能判成功。仅适用于约定合成格式；带额外前缀的续行仍无保证。

## 2. 独立监督演练：`tools/client_probe_trial.py`（`TrialSupervisor`）

- **复用与边界**：复用修正后的 `client_probe_log_extract.extract_summary`（内部调用 V3 解析器）处理合成输出；未新建探针版本。`TrialSupervisor` 只接受注入的单调时钟和假进程接口 `request_console_quit()` / `poll_exit()`；不导入/调用 `subprocess`、`time.sleep`、`Popen`、`kill`/`terminate`、`os._exit`、`signal`；不启动真实进程，不读客户端 `Time()` 或帧数。
- **单一 60 s 期限**：构造函数在任何准备步骤前调用注入时钟并固定 `deadline_ns = start + DURATION_NS (60_000_000_000 ns)`；`note_prepare`、`note_launch`、`note_go` 只记录相对起始的耗时偏移，不重设期限。`remaining_ns()` 用实时时钟减同一期限。`FINISH` 后 `finish()` 幂等返回同一结果。
- **到期停止接受数据**：`offer_output` 在 `now >= deadline_ns`（含恰好到期）或已关闭后返回 False，计入 `late_rejected_chunks/bytes` 并记 `late_data_rejected`，绝不进入候选缓冲；到期后的数据即使完整也不会被解析为成功。
- **单次模拟控制台收尾、禁止重试**：若 `poll_exit()` 已确认进程退出，不发送退出请求；否则 `finish()` 至多调用一次假进程 `request_console_quit()`，随后只 poll 一次，不在失败/未确认时重试。第二次 `finish()` 返回同一结果且假进程调用次数不增加（已测仍为 1）。请求抛异常也只记录 `console_quit_error` 并保留未确认退出，不重试。
- **探针停采风险单列**：只有进程退出被确认（`exit_confirmed=true`）才认为停止采样可确认；只要退出未确认，结果 `probe_stop_unconfirmed=true`、`risks=["probe_stop_unconfirmed"]`、`manual_required=true`。即使已解析到 `complete=true` 的合法 V3 汇总，若进程退出未确认，仍判 `manual_unconfirmed_exit`、`success=false`，不把脚本自己的终态行当作进程已停的充分证明；无输出且进程仍在时同时列 `deadline_expired`、`missing_output`、`exit_unconfirmed`、`probe_stop_unconfirmed`。
- **合成流程覆盖（全部离线、假进程与注入时钟；结果均为脱敏相对量/计数）**：

| 场景 | 演练设置（合成） | 结果摘要 |
|---|---|---|
| 成功 | t=0 准备，t=8 s 启动，t=12 s GO，t=15 s 收到合法 complete V3 汇总，t=15.5 s 收尾；假进程响应一次退出请求返回 0 | `outcome=success`、`success=true`、`summary.complete=true`、`cleanup_requests=1`、`exit_confirmed=true/exit_code=0`、`manual_required=false`、`risks=[]`、`issues=[]`；阶段偏移 0/8/12 s；输出无轮次/原始行 |
| 准备也计时 / 期限不重设 | 20 s 准备 + 10 s 启动 + 5 s GO 后剩余 25 s；t=59.9 s 收据接受、t=59.95 s 收尾成功；另组 t=60 s GO/输出 | 前者 `deadline_relative_ns=60 s`、成功；后者 `expired=true`、`go=false`、输出拒收、`outcome=deadline_exceeded`、含 `late_data_rejected`/`deadline_expired` |
| 合法失败摘要 | 合法 V3 失败（`complete=false`，缺 Prematch）且正常退出 0 | `outcome=probe_failed`、`success=false`、`summary.complete=false`、`summary.reason=prematch_missing`、`manual_required=false`、`cleanup_requests=1` |
| 无输出 | 无任何输出，t=20 s（未到期）收尾，假进程响应退出 0 | `outcome=missing_output`、`summary_state=missing`、`summary=null`、`exit_confirmed=true`、`manual_required=false`、`cleanup_requests=1` |
| 卡住 / 到期 / 退出无确认 | t=60 s 收尾、无输出，假进程忽略唯一一次退出请求 | `outcome=manual_unconfirmed_exit`、`expired=true`、`manual_required=true`、`risks=["probe_stop_unconfirmed"]`、`cleanup_requests=1`；第二次 `finish()` 调用次数仍 1 |
| 迟到输出 | t=60 s（恰好到期）才到达完整汇总；另一组 t<60 收到 complete 后 t>60 再收到失败行 | 到期后输出被拒（`late_rejected_chunks=1`），`success=false`、`outcome=deadline_exceeded`、`expired=true`；先前已接受的 complete 汇总保留但被到期覆盖，不判成功 |
| 重复 / 失败后成功 / 跨行拆分失败后成功 | 两条 complete、失败+成功、成功+失败、跨 CRLF 拆分失败+成功，均在期限内输入 | `summary_state=rejected`、`summary=null`、`outcome=invalid_output`、`success=false`；混合失败不判成功 |
| 退出无确认（已有 complete 汇总） | 合法 complete 已收到，但假进程忽略退出请求 | 汇总 `complete=true` 但 `outcome=manual_unconfirmed_exit`、`success=false`、`manual_required=true`、`risks=["probe_stop_unconfirmed"]` |
| 非零退出 / 控制台请求异常 | 假进程确认退出码 2；或请求抛异常且仍未确认退出 | 前者 `outcome=manual_nonzero_exit`、`manual_required=true`、无停采风险（进程已确认退出）；后者 `console_quit_error` 且 `risks=["probe_stop_unconfirmed"]`，不重试 |
| 已提前退出 | 进程在收尾前已确认退出 | 不发退出请求（`cleanup_requests=0`，假进程调用 0），合法 complete 可判 `success` |

- **250 ms 保护适用范围**：`FEEDBACK_GUARD_NS = 250_000_000` 仅作为独立常量保留/说明，不参与本监督器的 60 s 期限；结果明确 `feedback_250ms_guard_applied=false`。本次控制台无输入演练未启用输入模块，250 ms 输入反馈看门狗不驱动收尾，也不能把 250 ms 当作整个试次期限；未来任何输入/反馈路径的 250 ms 保护仍保持且不得放宽/以客户端 `Time()` 或帧数替代。监督器只使用注入单调时钟的单一 60 s 墙钟。

## 3. 临时夹具：模板轮次替换、哈希清单与还原（`FixtureRehearsal`）

- **夹具边界**：仅接受存在的全新空临时根（真实目录，非链接/重解析；根内必须为空）。先核对模板与目标路径，再写任何文件；`FixtureRehearsal` 不访问真实游戏目录，不读取真实日志。
- **模板轮次替换**：只读 0.1.2 原模板 `northstar/drafts/client_probe_0.1.2/mod.json.txt` 与 `pp_client_probe.gnut.txt`（测试前后模板字节 SHA-256 不变）；校验 Version `0.1.2`、无 `ConCommands/ConVars`、单脚本 `RunOn "CLIENT && MP && !LOBBY"`、ClientCallback `After/Destroy`、脚本 `__ROUND__` 恰一处且含 `PP_CLIENT_PROBE_V3 `；在内存中替换为合成 32 位轮次，不修改探针版本。渲染结果仅写入夹具的暂存和模拟目标，含真实目录布局 `mod.json`、`mod/scripts/vscripts/pp_client_probe.gnut`；测试确认输出含轮次、无 `__ROUND__`、清单可解析且哈希与清单一致。
- **哈希清单与模拟部署**：`staging/ProjectPilot.ClientObservation.Draft/` 与 `simulated_game/R2Northstar/mods/ProjectPilot.ClientObservation.Draft/` 均以独占方式创建；`hash_manifest.json` 记录 `version=1` 及各文件（`mod.json`、`mod/scripts/vscripts/pp_client_probe.gnut`）字节数与 SHA-256（LF 规范内容）。验证暂存/目标/清单共 5 个文件哈希与清单一致。
- **拒绝已有目标、链接或重解析点**：已有目标目录（含 sentinel）或已有目标文件均在写入前被拒（`target already exists`），sentinel 字节保持不变，未创建 staging/manifest；模拟父路径/夹具根为重解析点被拒（`link or reparse point`/`fixture root invalid`）；另用真实 Windows 目录联接（`_winapi.CreateJunction`）把 `simulated_game` 指向夹具外目录，`prepare()` 在写入前拒绝，夹具外目录文件未被改动；`_is_reparse` 的 Windows 重解析属性（`FILE_ATTRIBUTE_REPARSE_POINT`）检测单测通过。
- **零残留还原路径**：`restore(exit_confirmed=True, exit_code=0)` 先扫描整个夹具：发现任何链接/重解析、未知文件或目录、期望文件缺失、内容/清单被改均转人工保留。仅当所有预期文件字节与清单完全一致、无额外项时，才删除已核验的 5 个已知文件并逐一 `rmdir` 仅含已知空的目录；测试结果 `status=restored_zero_residual`、`residual=false`、`manual_required=false`、`probe_stop_unconfirmed=false`、`files_deleted=5`、删除 12 个已知目录，夹具根最终为空。
- **需人工处理/保留现场的路径（不删除任何未知内容）**：
  - `exit_confirmed=False` → `status=manual_preserve`、`reason=exit_unconfirmed`、`manual_required=true`、`residual=true`、`files_deleted=0`、`risks=["probe_stop_unconfirmed"]`；全部原文件字节快照保持不变。
  - 确认非零退出码 → `manual_preserve`、`reason=exit_nonzero`，全部原文件保持不变；`probe_stop_unconfirmed=false`。
  - 修改目标脚本内容 → `manual_preserve`、`reason=content_modified`；修改后的字节及暂存文件均保留。
  - 目标中新增未知文件 → `manual_preserve`、`reason=unexpected_content`；未知文件与已知文件全部保留。
  - 修改哈希清单 → `manual_preserve`、`reason=manifest_modified`；修改后的清单与部署文件保留。
  - 将目标文件标为重解析/链接 → `manual_preserve`、`reason=link_or_reparse`；原字节与其他夹具内容保留。
- 两条路径（零残留自动还原、异常/内容变动保留现场交人工）均在临时目录验证；不删除未知文件、不覆盖已有目标。

## 4. 与真实运行仍差的条件（仅列差异，不重复可行性综述）

- 本演练的进程是假对象、时钟是注入函数、退出/请求结果可配置；未编译/加载 Squirrel，未运行真实客户端/专服，未验证真实控制台 `quit` 回显、进程句柄退出确认、退出码或 067 的客户端退出异常（仍低优先级，不专项），也未验证真实监督器与真实工具/宿主生命周期配合。
- 夹具仅模拟路径/文件字节/哈希/重解析属性；真实游戏/Antivirus/系统 ACL、只读属性、Steam/OneDrive 同步、现有 mod 与 `enabledmods.json` 备份修改、真实客户端日志文件格式（前缀/ANSI/缓冲/换行/轮转/多轮次残留）、真实端口/进程/句柄清理均未演练；真实还原可能需归档/移回备份而非本夹具的直接核验删除，需另按新授权核对。
- 250 ms 输入反馈保护、实际客户端 `WaitFrame` 节拍与 4096 预算余量、真实日志提取适配、正常收尾与自动还原的端到端时效未在真实环境验证；监督器目前只验证离线控制逻辑，不是实机安全授权。无新增实机授权，未接触真实进程、目录或日志。

- 完成后停止等待审核；保留全部 holds、原阻塞及 D-050 退出低优先级。
