# 060 · 055 最终运行器反馈顺序静态审查（R-004-82 指令 97）

```pilot-json
{
  "request": "R-004-82", "instruction": 97, "checkpoint": 1,
  "revision": "eaf8170926d4be8b579ef10cc40896d77f1d3ea2",
  "kind": "check", "samples": 0, "independent": false,
  "tests": [0, 0], "issue": "none", "errors": {}
}
```

- **日期**：2026-12-18
- **调查边界（本批行为）**：仅静态查看项目内已有的自有运行器脚本、`tools/live_input_adapter.py` 源码及已脱敏报告 055/057/059/REVIEW；**未启动、未导入、未执行运行器**，未读取原始流、日志、封存跳跃、游戏目录或凭据；未启动游戏/专服、未采集/输入/训练/安装、未改配置/探针/适配器/250 ms 保护；保留两项 holds 与 `R-004-61`/`R-004-78` 原阻塞。
- **通知与轮询安排（与调查行为分开）**：本报告提交并核实推送后，按用户要求通过 Ego 浏览器提醒 Codex 一次，并每 2 分钟轮询一次、持续 30 分钟；若期间收到新指令则按信箱协议核对后处理。调查本身不触发提醒/轮询。

## 1. 055 最终运行器是否存在及版本依据

- 存在两个低频重测批次的本地运行器脚本；两者内容完全相同（30173 字节、mtime `2026-12-18 10:34:55`、SHA-256 `78e8fee4d1b6b37226604f7ca3a82bc8ab35369b78a69d2964762529fa2e84fb`）。其中最终低频批次目录创建于 `10:35:15`，晚于首次失败批次（`10:32:56`）；源码含 `base_start` 的 `nonlocal` 修复，与报告 055 第 11–12 行所述“首次 `base_start` 作用域错误中止、用户再授权后第二次运行”一致；源文件头部与主体行为（seq 校验、8 槽、`feedback_timeout` 路径）与 055 最终结果一致。
- **版本依据限制（未知/缺口）**：运行器不在 Git 跟踪范围，无内嵌版本号、提交号或启动时哈希清单；首次失败目录中的脚本在本地修正后被复制用于第二次运行，因此两目录脚本哈希相同，单靠内容不能区分首次/最终；最终归属只能由批次目录创建顺序/名称、源码修复特征与报告 055 叙述推断（本地可信度较高，但非密码学或仓库提交级证明）。未读取本地原始事件/结果来补证；不重建或恢复任何文件。

## 2. 调用顺序与关键位置（055 最终运行器源码行号）

以下为本机最终低频运行器脚本源码中的顺序（仅描述，不复制源码）：

1. **读环形/解析**：`parse_stream()`（175–196）每次读取本地 `stream_live.txt` 全字节；非空且以换行结尾才解码；逐行要求 `PP_LIVE_V1 ` 前缀并 `json.loads`，任一行不满足返回 `None`；`valid_row()`（199–222）校验 13 字段、version/map/source/seq、有限数值及 bool 字段。读取/解析失败（部分行、编码、OSError）不进入接受流程，也不刷新反馈；部分数据被后续轮询重试读取，直到完整。
2. **去重与顺序**：`process_file_items()`（430–521）：`seq < next_seq` 直接跳过（439–440，旧环形行、不刷新反馈）；`seq > next_seq` 抛 `stream_gap`（441–442）；`valid_row` 失败抛 `invalid_stream_row`（443–444）；仅 `seq == next_seq` 继续。
3. **记录到达**：通过校验后先 `raw_handle.write`、`rows.append`、`total_rows/new_count` 增加（498–501），后续校验基线/漂移/速度/接地转移/回调（502–514），`next_seq += 1`（514）；本轮有新行时 `raw_handle.flush()` 并写 `accepted` 事件（517–520）。该 `accepted` 的 `mono=time.monotonic()` 在整批循环**之后**记录，只含 `count`、`next_seq`、`latest_seq`、`latest_t_rel`，不含每行各自时间或 `note_feedback()` 返回值。
4. **刷新反馈**：每接受一行调用 `adapter.note_feedback()`（515），位置在 `rows.append`/`raw_handle.write` 之后、批量 `accepted` 事件/flush 之前。`tools/live_input_adapter.py:132–139` 的 `note_feedback()` 在 `_aborted or _stop` 时返回 `False` 且**不更新** `_last_feedback`；否则持 `RLock` 置 `_active=True`、`_last_feedback=clock()` 返回 `True`。运行器**忽略该返回值**（515 未检查）。
5. **保护检查**：`LiveInputAdapter` 监控线程 `_watchdog_loop`（260–276）每 `poll_interval≈0.05 s`（106–108）持同一 `RLock` 检查前台与 `clock()-_last_feedback > 0.25`；超时调用 `_abort_locked("feedback_timeout")`（245–250）：置 `_aborted=True`、`_active=False`、释放按键。运行器主循环在顶部检查 `adapter.aborted`（599–602），`check_trigger()` 在发送前也检查（569–570）；`finally` 无条件 `adapter.release()` 并读取 `adapter.aborted/abort_reason`（668–678）。
6. **触发与退出**：`check_trigger()`（523–591）若 `slot_index >= 8` 立即返回（525–526，不检查 `adapter.aborted`）；否则检查稳定/前跳/保护后才 `apply`。主循环（598–617）每轮顶部检查 deadline/aborted/焦点/进程，再 `parse_stream()` → `process_file_items()` → `check_trigger(latest)`；若 `latest.time_s - t0 >= END_REL` 置 `stop_ok=True` 并 break（612–616）；成功路径（619–655）不复查 `adapter.aborted`；异常路径（660–667）记录 `abort_reason` 并 exit2。

## 3. 时间源、锁与“超时后到达是否仍可能记入批次”

- **时间源**：游戏流 `time_s` 来自服务端时钟（与 `t0` 求差用于基线与计划槽），本机事件与适配器使用 `time.monotonic()`（运行器 `start/deadline` 238–239、`event()` 272、`accepted.mono` 520、`check_trigger` 536/578；适配器 `clock=time.monotonic`、`feedback_timeout=0.25`）；两者无同一时间轴映射，不能把 `time_s` 与单调时钟直接相减得到阶段延迟。
- **锁**：适配器内部 `RLock`（`live_input_adapter.py:98`）保护 `note_feedback/apply/release/watchdog`；运行器主线程的环形读取、解析、`rows`/事件追加不在该锁内。因此监控线程可在主线程读文件/处理批次期间并发置 `_aborted`。
- **源码事实：超时后到达仍可能记入批次**：主循环只在顶部检查 `adapter.aborted`（601–602）。若监控线程在顶部检查之后、`process_file_items()` 完成之前超时，则该批新行仍会经过 `raw_handle.write/rows.append/next_seq+=1`，并写 `accepted` 事件；此时 `note_feedback()` 返回 `False` 不会刷新 `_last_feedback`，但返回值被忽略。之后：
  - 若还有未发送槽位，`check_trigger()` 的 `adapter.aborted` 检查（569–570）会抛 `adapter_aborted`，不会发键；
  - 若 8 槽已用完，`check_trigger` 在 525–526 直接返回，不检查 `adapter.aborted`；若同时满足 `t_rel>=END_REL`，主循环可 `stop_ok=True` 并 break（614–616），成功路径不再检查 aborted（619–655），仅 `finally` 留下 `adapter_aborted=True`；这是源码允许的**可能路径**，报告 055 实际结果为 `abort_reason=feedback_timeout`（不是成功），因此不能断言本轮走了成功漏检路径。
- **“记录到达 / 反馈被接受 / 保护已触发”区分**：
  - **记录到达**：`raw_handle.write`、`rows.append`、`accepted` 事件（498–520），只受 seq/格式校验影响，**不受适配器是否已超时限制**；
  - **反馈被接受**：`note_feedback()` 返回 True 且更新 `_last_feedback`（`live_input_adapter.py:132–139`）；适配器已 aborted 时返回 False、不刷新；运行器未记录每次调用的真假或时间；
  - **保护已触发**：监控线程在 `_watchdog_loop` 内超时调用 `_abort_locked` 的时刻（245–250/274–276）；该时刻未写入运行器 `events/result`，仅事后通过 `adapter.aborted/abort_reason` 间接可见。

## 4. 对 057 的 223→224/225 同批到达与保护顺序的澄清

- 报告 057 中“seq 223→224 的 0.360 s 空档、224 与 225 同批到达”来自运行器 `accepted` 批量事件（`count`/`latest_seq`）和流时间间隔；结合源码，`accepted.mono` 在整批处理与 `note_feedback()` 调用之后记录（517–520），**不能视为每行各自首次读到或反馈被接受时刻**。
- 仅凭 055/057 已有脱敏字段（`accepted` 批次 mono、`latest_seq`、流 `time_s`、最终 `abort_reason`）**无法排出真实先后**：不知道监控线程触发 250 ms 保护的单调时刻，也不知道 seq 224、225 的 `note_feedback()` 分别是 True 还是 False、各在何时被接受；运行器只保留最终 `adapter_aborted/abort_reason`。因此存在两种都符合源码的路径：①224/225 到达前保护已触发，两行仍被写入 `rows`/批次事件但反馈未刷新，下一轮循环抛 `feedback_timeout`；②224/225 先成功刷新反馈但因其他并发/下一轮原因最终仍呈 `feedback_timeout`（后者与阈值关系需具体时刻，现有字段不可证）。**057/059/REVIEW 指出的“是否刷新保护计时仍未知”成立；不能据同批字段断言磁盘延迟或保护触发顺序。**
- 报告 055 实际记录到 seq 0–225（24.400 s）并以 `feedback_timeout` 结束；055/057 没有逐次轮询/写入完成/反馈接受/监控触发时间戳，故本批无法进一步定位 055 的实际先后，只能据源码列出可能路径。

## 5. 最少需补的计时字段（仅建议，不实施）

1. 每行接受阶段：读环形开始/结束（`perf_counter_ns`）、首次读到新字节、完整解析完成、通过 seq 校验、写入 `rows`/批次事件的时间；明确 `accepted` 事件是批内首行还是末行时间。
2. 每行反馈阶段：调用 `note_feedback()` 前后的本机单调时刻、返回值布尔、`_last_feedback` 旧/新值；记录 `adapter.aborted` 在调用前/后的值。
3. 保护阶段：监控线程触发 `_abort_locked("feedback_timeout")` 的单调时刻、当时 `_last_feedback`、距上次反馈的纳秒差、`held_keys` 释放结果；主循环顶部每次 `adapter.aborted` 检查的时刻。
4. 批次/触发阶段：每次 `parse_stream()` 轮询起止与是否读到部分/完整文件、`stream_gap`/拒绝计数、触发前检查与 `apply` 起止时间；以及本次运行器源文件哈希/版本（当前缺失）。

- 以上仅静态源码事实、可能路径与未知；未上传本地源码、绝对路径、原始事件或日志；不启动/不重放、不改核心/探针/适配器/250 ms 保护。报告 060 提交并核实推送后，按用户安排通过 Ego 提醒 Codex 一次并每 2 分钟轮询 30 分钟；本批调查与通知分列。
