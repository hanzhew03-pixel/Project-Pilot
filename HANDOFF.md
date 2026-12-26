# Project Pilot 交接

更新于 2026-12-19。已审至 [074](reports/074_console_stop_path_review.md)。D-052 已停止纯预检，D-053 授权 113 一次客户端静止短测：已完成并 [075](reports/075_client_probe_first_live_unknown_state.md) 如实报告首唤 `unknown_state`、无有效读数；权限已用、未重试，状态 blocked。以[远端状态](communication/STATUS.json)为准。

## 目前能确认的结果

- [051](reports/051_baseline_close.md) 复现了 BC1 屋顶、BC2 长路线、BC3 断崖的离线表现。三个模型独立，权重仅存本机。BC1 保存失败后有一次重跑，跨平台文件哈希不完全相同。
- [055](reports/055_low_rate_jump_batch.md) 一局 8 跳，前六跳可作低频诊断。第 7–8 跳仍封存，同局不计独立留出。尾段反馈超时，高频验收未通过。
- [067](reports/067_stationary_result.md) R-004-88 指令 105 控制台 0.1.3 实测：GO 后 47 s DONE、前 55 s 内完成六窗（A B C C B A，各 3 s），每窗 28 wakes/generated/distinct、最大间隔 116.669 ms，分组约 9.155/9.180/9.155 次/游戏时间单位；终态 617 字节与日志 window=3 校验一致。清理异常：自动 console quit 未退出客户端，后因后台工具 600 s 超时终止客户端/专服（退出码未知），已手动还原哈希全部一致、0 残留；无新蓝屏/应用崩溃。保留全部暂停与阻塞。
- [068](reports/068_20hz_source_review.md) R-004-89 指令 106 离线核查：服务端脚本循环约 9.16 Hz、门控已 0；未证实可直接读位置/速度/接地/时间且稳定约 20 Hz 的新接口。客户端侧 Squirrel VM（CLIENT && MP/ClientCallback + 同实体 API）仅示例，逐帧可用性、调度与预测/插值/权威性未知；事件回调非周期、配置 20 Hz 更新率非实测。新增 `tools/observation_rate.py` 与 8 个合成判读测试（50ms→20Hz、109ms→9.174Hz、重复/批量/停顿/回退/零时间戳/非法拒绝均通过，12/12 含维护），仅验证判读方法，samples=0 非实测。下一步建议另行授权客户端侧只读脚本探针最小对照。
- [069](reports/069_client_update_evidence.md) R-004-90 指令 107 离线：新增 `tools/observation_freshness.py` 与 8 个合成对照（每 50 ms 读 + 每 100 ms 源更新 → 本地 21 读取 vs 11 源更新；每 50 ms 源更新 → 21；预测/插值/未知不计；重复/跨段/冲突拒绝）；新增只读客户端探针草案 `northstar/drafts/client_probe_0.1.0/`（仅调用已核实客户端读取 API，无更新标记，仅原始 `Time()` 汇总，未部署）及 4 个静态测试。相关 4 模块合计 30/30（含既有 18）。已逐项核对 Northstar v1.31.16 客户端本地铁驭实体/位置/速度/接地/时间/初始化/退出调用上下文；未找到独立更新标记，不能区分本地预测/插值/服务器快照或证明约 20 Hz 新状态，samples=0。
- [070](reports/070_client_probe_bounds.md) R-004-91 指令 108 离线：保留 0.1.0；新增不可加载文本草案 0.1.1（等待/正式分离，天使城+本地同一存活普通铁驭+连续32次接地静止门控，等待4096/正式512唤醒独立上限，正式段失效/身份/运动/回退/持续零停滞立即停止且不拼接，单一带本轮标记/终止原因汇总；外部单调钟与250ms保护保留，Time仅原始值）与离线解析器 `tools/client_probe_summary.py`（拒绝旧轮次/截断/重复/字段计数冲突/伪成功；201读=200间隔，零间隔单列，原始时间不换算Hz）。相关测试42/42（含要求33项+新增9项），samples=0，未编译/未部署/未实机。仍缺开场结束外部同钟闸门、客户端运行可用性/单位、printt捕获与独立源更新标记。
- [071](reports/071_client_intro_state_gate.md) R-004-92 指令 109 离线：保留 0.1.0/0.1.1；核对 v1.31.16 经典降落舱服务端开场15s→Playing、客户端 gameState/GetParent/IsDropship 源码与限制；新增不可加载文本草案 0.1.2（V3，要求本轮 Prematch→有效运输舰父实体→正常 Playing→确认脱离，开场/延迟离舰静止不计32，正式段离开 Playing/重登舰/父无效/运动/回退/持续零停滞立即停止，独立预算4096/512、201读=200间隔、唯一轮次/原因/原始Time）与独立解析器 `tools/client_probe_state_summary.py`（与V2互拒，拒绝伪成功/计数/跨度冲突）。45+13=58/58 测试；samples=0，未编译/未部署/未实机；评估4096唤醒在≤273fps才够15s开场、高帧率/准备时间不能保证，外部单调钟/250ms仍必需；状态切换不是运动更新标记，不能证明20Hz。
- [072](reports/072_pre_short_test_check.md) R-004-93 指令 110 离线：61/61 复测（审核修正版 0.1.2 与 V3 沿用未改，哈希已核对）+7 项合成日志提取=68/68；独立复现等待玩家/选择装备不累计、登舰换人 `opening_identity_changed`、正常离舰路径、等待唤醒下界；新增 `tools/client_probe_log_extract.py`（仅内存/临时目录合成完整行日志，不读真实日志；逐行扫描不取末行，拒绝缺失/截断/重复/失败后成功/其他轮次/V2/跨行拆分/跨段标记，合法失败 complete=false）。可行性结论：离线准备通过，当前不直接启动实机短测；外部墙钟、4096 预算更正（15s 开场需平均周期≥3.66ms/频率≤273.07Hz，留32稳定约≤270.93Hz，高帧率/准备无保证）、250ms 仅适用明确时钟/输入反馈范围、067 客户端 `quit` 回显未退出导致正常收尾还原未闭环；未授权/未编译/未部署/未读真实日志。调用频率不等于状态更新率。
- [073](reports/073_trial_supervisor_restore_rehearsal.md) R-004-94 指令 111 离线：69/69 复测+16 项演练=85/85；复用修正版 extractor/V3（不改探针），新增 `tools/client_probe_trial.py`：TrialSupervisor 固定单一 60s 注入单调期限（准备/启动/GO 计时不重置）、到期拒收、一次模拟 console quit 不重试、退出未确认单列 `probe_stop_unconfirmed` 风险且不判成功（即使有 complete 汇总）；覆盖成功/失败/无输出/卡住/迟到/重复与跨行失败后成功/退出无确认/非零退出/提前退出；250ms 反馈保护独立保留不参与 60s。FixtureRehearsal 只在全新空临时根做0.1.2模板轮次替换、哈希清单、模拟部署与核验后零残留还原；拒绝已有目标/链接/重解析/真实 Windows junction；退出未确认/非零/内容/清单改动/未知文件/重解析均保留现场不删除未知项。假进程/注入时钟/临时夹具，无实机、无真实目录日志、未编译；列明与真实运行差异。samples=0。
- [074](reports/074_console_stop_path_review.md) R-004-95 指令 112 离线：修改前 90/90 复测；新增/更新后八模块 98/98（trial 29/29）；显式验证真实 Windows junction 与外部硬链接 3/3 未跳过。公开源码 v1.31.16 核对：`script_client`/`script_ui` 注册且 `ExecuteCode` 同步 `_call` 无超时/线程/锁；现有 0.1.2 已导出全局 `PP_ClientProbe_Destroy` → `Stop("destroyed")`，先锁存 active=false/emitted=true 后 Emit，循环在 WaitFrame 后读取前检查；候选停止命令 `script_client PP_ClientProbe_Destroy()`。客户端无 stdin 控制台线程（仅专服有），控制台回显/请求、拒绝日志、4096 唤醒、Time()、quit 回显均不作停采证明；Time() 文档单位与脚本秒级用法不一致、真实时钟/线程未实测；阻塞主线程/VM 时进程内无异步抢占路径。`TrialSupervisor` 增加可选假 `stop_channel` 与 `request_probe_stop()`（期限前至多一次、失败/跨期限不重试），结果区分 `stop_request_sent`/`reading_stopped_confirmed`/`exit_confirmed` 及 `process_exit_unconfirmed`；停采证据仅期限前接受的合法终态汇总或期限前确认进程退出，迟到恢复输出拒收、无证据标 `probe_stop_unconfirmed` 人工保留；8 项新测试覆盖无输出、destroyed 确认停采但退出未确认、已有终态免请求、阻塞跨期限、通道异常、恢复后迟到拒收、进程退出分别证据及恰好到期边界。未改冻结 0.1.2/解析器/提取器；无实机/无输入/未部署/未读真实日志；列明最小实机核对需求与阻塞限制。samples=0。
- [检查] 075 记录 2026-12-19 R-004-96 指令 113 唯一实机客户端短测：模板/部署/控制台/退出/还原闭环一次通过（t0后部署0.093s，22.140s开控制台核验，24.296s connect，32.093s首终态；33.078客户端/34.453专服退出码0；还原ok、0残留、端口无监听）。探针编译加载运行但首唤 `reason=unknown_state`（`wait_wakes=1`，四标志/正式计数/原始时间全0），有效读数0/样本0；未重试。详见 [075](reports/075_client_probe_first_live_unknown_state.md)。
- [物理表](docs/PHYSICS.md) 区分现用配置和候选。下一步先解决采样与同步，再按 D-044 做独立验证。五分钟真人展示仅为讨论方案。
- [057](reports/057_jump_cadence_and_refresh_audit.md) 全段平均 9.22 Hz。[059](reports/059_feedback_timing_recheck.md) 验证了合成时序工具。[060](reports/060_feedback_order.md) 提示序号 223 与 224、225 所在两批的 360 ms 是批末记录间隔，不能确定反馈是否被接受。候选源码无启动时哈希。
- [061](reports/061_feedback_guard.md) 仓库适配器 1f46076 的反馈保护通过七组离线验证。默认 250 ms 不变。先释放再判终态，首次失败不能被清理成功覆盖。历史运行器未修复、未部署，禁止直接复用。实机前仍需接入返回值检查、终态复核和同钟记录。见[审核](communication/REVIEW.md)。
- [062](reports/062_sampling_cadence.md) 静态核查未定位低频原因。短测在同局比较等待方式和额外状态查询，结果见 067。
- [063](reports/063_stationary_cadence.md) 专服启动一次，连接前退出，退出原因未明。客户端和连接均零次，采样 0 秒、0/6 窗。按本机报告，已还原且无进程残留。探针首条标记在玩家出生后，不能作为连接前就绪条件。见[审核](communication/REVIEW.md)。
- [064](reports/064_supervision_check.md) 四组离线模拟支持同一进程保留句柄和记录退出码。连接前判据已做[内存原型](tools/cadence_preflight.py)，不启动进程、不访问网络、不代表已连接。实际初始化标记、端点归属和无自动按键收尾仍未验证。
- [065](reports/065_preflight_review.md) Windows 离线通过。独立专服真实绑定和无模拟键鼠正常退出仍未证实。以用户现场确认的控制台流程为准，按环境分列。
- [066](reports/066_stationary_series.md) R-004-88 五轮实机阶段对账（blocked）：轮 1–3/5 为 UI/监督脚本/DPI/焦点/提前正常退出等失败，均还原；轮 4 按用户确认的控制台方案 A 成功进入本机专服对局 1 次且初始化记录完整，但 0.1.2 探针 12 秒初始稳定上限早于约 15 秒降落舱开场，写出 `STOP not_ready`，无 READY/WIN、有效六窗 0/6；客户端与专服均正常控制台退出（退出码 0），全部哈希还原、0 残留。本批 `samples=0`，见审核。

## 不可自动恢复

R-004-60 实机暂停保留。R-004-61 原 74 复盘未完成，R-004-78 高频采集仍受阻。历史蓝屏根因未明。第 93 条及后续低频重测已结束，不再启动，不放宽 250 ms 保护。第 100 条不得重试。D-048 连续测试已达停止条件，D-049 控制台唯一进出方式继续生效。训练和系统变更未获授权。

[下一步](TASKS.md) · [恢复步骤](SESSION_HANDOFF.md) · [旧交接](history/2026-12-18/HANDOFF.md)

## 2026-12-26 最新交接

075 已复核，见[076](reports/076_offline_probe_triage.md)。本地保留原始证据。MiMo 追加 10 个匿名时间窗边界向量已验收并纳入回归。不得重跑 113 或启动训练。

## 2026-12-26 · 离线批次 077

工作分支见 [077](reports/077_roof_drill.md)。先读 D-054。仅做本机原创训练场和离线验证，不能以原始跑通率放行模型。保留 113 的停止状态。未审核文件不合入。

## 078

先看[物理验收协议](docs/MOTION_GATE.md)和[报告](reports/078_motion_gate.md)。下一步做控制误差与判定时序压力测试。未取得可用于 D-054 的独立实测。

## 离线交接 079

见 [报告 079](reports/079_delay_sweep.md)。固定延迟补偿完成 660/660，精确碰撞对照与阈值边界通过。实测合格场次仍为零。 补齐逐帧轨迹测量，保持 D-053 和 D-054 限制。

## 离线交接 080

见 [报告 080](reports/080_district.md)。原创街区两种策略各通过 24 个组合。十项指标仅为合成自检。 比较连续转向的最低速度、停顿与完成率，保持实机和训练暂停。

## 离线交接 081

见 [报告 081](reports/081_turns.md)。连续侧移消除了所测弯道的零速帧。未改物理，未通过实机门槛。 审核 MiMo 第 6 批及以后草稿，增加不同延迟相位和独立种子。保持 D-053、D-054。
