# 工具目录

从仓库根目录运行 `python -B -m tools.regression`。Python 3.11+，信箱测试使用 Git 临时仓库。保留现有模块名和 Windows 启动路径。新增测试时把模块名加入 [回归分组](regression.py)，避免自动执行未审核的本机操作。

D-049 规定实机只用控制台。旧启动入口仅保留停用提示，维护测试只读源码。

| 回归组 | 模块与依赖方向 |
|---|---|
| motion | [pilot_sim](pilot_sim.py) 提供时间步、碰撞和自由飞行。[urban_arena](urban_arena.py) 依赖它与 [route_course](route_course.py)。[单跳对照](jump_compare.py)、[加速诊断](boost_screen.py)、[置信下限](physics_confidence.py) 独立输出诊断 |
| courses | [parkour](parkour.py) 封装 Arena。[ravine](ravine.py) 扩展速度判定，[long_course](long_course.py) 复用它。模型入口为 [BC1](parkour_bc.py)、[BC2](parkour_bc2.py)、[BC3](ravine_bc.py)，依赖 NumPy |
| observations | [v1](check_observations.py)、[v2](check_motion.py) 校验后由 [record_motion](record_motion.py) 生成派生量。[jump_batch](jump_batch.py) 只适用原高频计划。[反馈时序合成核对](feedback_timing.py) 仅用临时目录与合成环形文件，不读真实归档。[扩展探针](stage_extra_probe.py) 仅用于暂存。[观测频率判读](observation_rate.py) 只测单段记录时间戳的节拍，不判定底层状态更新。[本地读取与源更新对照](observation_freshness.py) 另需调用方提供独立源标记与来源类别，仅离线比较，不访问游戏 |
| maintenance | [信箱](mailbox.py) 测试只使用临时仓库。[维护测试](../tests/test_maintenance.py) 校验归档、入口链接、分组与信箱序号 |

[连接前证据原型](cadence_preflight.py) 只接受调用方提供的快照，不访问端口或启动进程。候选文本仅在内存生成，不接入旧的暂存命令。

[连续静止短测](cadence_trial.py) 独立生成 0.1.3 暂存副本并校验 3 秒窗口的终态汇总，见 [D-049](../tasks/004_cadence_series.md)。不部署或启动游戏。

[静止采样工具](cadence_probe.py) 只生成隔离副本或校验汇总，不启动游戏。范围见 [D-047](../tasks/004_cadence.md)。

训练脚本、真实游戏启动与输入、平台专属集成和系统工具不由回归入口启动。通过离线测试只证明已测代码行为。权限见 [协作规范](../AGENTS.md)。

[协作检查](collaboration.py) 读取信箱与 Git 历史，调用 [报告校验](report_check.py) 生成摘要。格式及触发范围见 [协作 v2](../docs/COLLABORATION.md)。

运行 `python -B -m tools.observation_rate [JSONL]`，省略路径时读标准输入。仅输入同次运行的单段记录。若带 session、run_id 或 map，全段须保持一致。同序号的时间、位置、速度和接地必须一致才算重复读取。工具不回显自定义来源名。未提供段标识时无法识别所有跨段拼接。记录频率不能单独证明实际状态刷新频率。

运行 `python -B -m tools.observation_freshness [JSONL]`，省略路径时读标准输入。每条记录另带 `state_origin`（server_snapshot、local_prediction、interpolation、unknown）和 `source_update`（server_snapshot 必须为独立的非负整数源标记，其他来源可空或整数但不计入）。`server_source_updates` 含首个有效快照，`server_marker_advances` 仅统计后续超过此前最大标记的次数，不补跳号、不推断服务器频率；本地重编号、重复读取、补帧/插值、预测和未知来源均不增加服务器新状态。相同源标记对应不同状态、同序号冲突、混合来源/会话均拒绝。`state_origin` 与 `source_update` 是离线调用方声明，不是已验证的游戏接口。

运行 `python -B -m tools.client_probe_summary --check <32位本轮标记>`，从标准输入读取一条客户端 `PP_CLIENT_PROBE_V2` 脱敏汇总（需完整换行）。仅接受本轮标记、单行且字段集合完整；拒绝旧轮次、截断、重复、字段计数冲突、非有限数值、未停止的持续零间隔和失败后伪成功。201 次正式读取仅计 200 个间隔，零间隔单列；只输出本地原始 `Time()` 值并命名为 `_raw`，不换算单位、不计算频率、不代填 `source_update` 或合并服务端数据。0.1.1 草案模板中的 `__ROUND__` 只能在未来另行授权后以一次性本轮标记替换，本工具不部署。

客户端摘要的退出码 0 仅说明格式与计数校验通过。失败原因会保留并返回 complete=false。读取结果还需检查 complete。时间跨度必须与正间隔数、实际极值及六位小数精度相容。完整摘要仍不能证明开场结束或服务器刷新率。

运行 `python -B -m tools.client_probe_state_summary --check <32位本轮标记>`，校验 0.1.2 草案的 `PP_CLIENT_PROBE_V3` 单行汇总；与 V2 解析器互不认可。V3 额外核对 `saw_prematch`→`saw_dropship`→`saw_playing`→`saw_detached` 证据链、等待/正式独立上限、正式段离开 Playing/重新登舰/父实体无效立即终止、201 读仅 200 间隔与零间隔单列。输出仍只有计数和 `_raw` 原始本地时间；状态门控不是运动更新标记，不证明 20 Hz 新状态，不部署任何草案。

运行 `python -B -m tools.client_probe_log_extract --check <32位本轮标记>`，从标准输入读取**合成**完整行日志（内存或临时目录演练；工具不打开真实日志路径），扫描全部完整 ASCII 行而非只取最后一行，提取唯一本轮 V3 汇总后交给 V3 解析器。缺失、截断、重复、失败后成功、其他轮次/V2/未知标记、跨行分裂/跨段拼接均拒绝；合法失败保留 `complete=false`。真实客户端日志格式未知，实际前缀、缓冲、换行、颜色码或日志切片需未来实测后另行适配。

`tools/client_probe_trial.py` 仅供离线演练：`TrialSupervisor` 只接受假进程（`request_console_quit`/`poll_exit`）、可控单调时钟及可选假停止通道（仅向通道传入 `STOP_COMMAND = "script_client PP_ClientProbe_Destroy()"` 字符串，不真实输入、不访问 stdin、不启动进程）。在准备前固定单一 60 s 期限、准备与 GO 均计时、到期拒收数据、至多一次模拟控制台退出请求、不重试/不杀进程。`request_probe_stop()` 在期限前至多发送一次停止请求并区分：`stop_request_sent`/`stop_request_count`（已发请求或回显不算停采）、`reading_stopped_confirmed` 与 `reading_stop_evidence`（只认期限前已接受的合法终态汇总，或期限前确认进程退出；二者来源单列）、`exit_confirmed`/`process_exit_unconfirmed`（进程退出独立）。无证据时 `probe_stop_unconfirmed`/`risks=["probe_stop_unconfirmed"]` 并要求人工保留；通道阻塞/异常/迟到恢复输出不重试、不转成功。250 ms 输入反馈保护独立保留，不替代 60 s 期限，不用客户端 `Time()`、4096 唤醒、拒收日志或 quit 回显作停采证明。`script_client` 的真实执行线程、阻塞时无法执行及输出可见性仍需实机授权验证。`FixtureRehearsal` 仅在空白临时根内做 0.1.2 模板轮次替换、哈希清单、模拟部署与核验后零残留还原；已有目标、链接/重解析点、退出未确认、内容/清单被改或未知文件均拒绝还原并保留现场，不删除未知内容。测试不接触真实安装目录、真实日志或进程。

## 客户端失败诊断

`client_probe_triage.triage` 读取调用者提供的已配对日志，返回匿名分类。`probe_diagnostics.aggregate` 汇总分类与时间差桶。输入约束与证据见[报告 076](../reports/076_offline_probe_triage.md)。
