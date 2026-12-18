# 061 · 适配器超时保护与模拟调用方收尾核对（R-004-83 指令 98）

```pilot-json
{
  "request": "R-004-83", "instruction": 98, "checkpoint": 1,
  "revision": "1f46076f1481b2541c55ca71b120059919cbb5fa",
  "kind": "check", "samples": 7, "independent": false,
  "tests": [23, 23], "issue": "none", "errors": {}
}
```

- **日期**：2026-12-18
- **范围**：仅 Windows 普通权限 Python 3.11.9 标准库、模拟时钟、内存假后端、禁用后台监控线程（`watchdog=False`，确定性模拟监控尚未轮询）；使用实际仓库 `LiveInputAdapter`，未创建真实输入后端/未操作窗口/未发送输入/未启动游戏或专服/未采集/训练/安装/部署；未读原始流/日志/游戏目录/封存数据；未导入/执行/改写历史运行器；未改适配器或 250 ms 保护；保留两项 holds 与 `R-004-61`/`R-004-78` 原阻塞。
- **修订提交**：`1f46076f1481b2541c55ca71b120059919cbb5fa`（`审核 060，防止迟到反馈与动作覆盖超时，派发 98 离线复核`；适配器与测试修订均在该提交）。`python -B -m unittest tests.test_live_input_adapter tests.test_feedback_timing` → 退出 0，**23/23 通过**（4.099 s，仅运行一次）。
- **样本单位**：7 个独立合成模拟场景（每场景若干合成序号行，非游戏/实机样本）；调用方脚本独立放在临时目录，全部依赖注入（可控时钟、内存假后端、禁用 watchdog）。未上传原始输出、本机源码或路径。

## 1. 模拟调用方结果（每场景先取得一条有效反馈）

| 场景 | 每行 `note_feedback` 布尔 | 动作返回 | 批次计数 | 释放结果 | aborted / 原因 | 残留键（释放后） | 最终判定及原因 |
|---|---|---|---|---|---|---|---:|---|
| 正常收尾 | `[true, true]` | `[true, true]` | `[1,1]` | true | false / null | 无 | **成功** |
| 恰好 250 ms | `[true, true]` | `[true]` | `[1,1]` | true | false / null | 无 | **成功**（严格 `>250 ms` 才超时） |
| 260 ms 后才收到下一条 | `[true, false, false]`（含超时后重试） | `[true, false]` | `[1,2]` | true | true / `feedback_timeout` | 无 | **失败**：feedback_rejected、action_failed、aborted；超时后不恢复 |
| 动作不能续期 | `[true]` | `[true, false]` | `[1]` | true | true / `feedback_timeout` | 无 | **失败**：action_failed、aborted |
| 最后一批两条之间超时 | `[true, true, false, false]`（前批1行、本批2行、重试1行） | — | `[1,2,1]` | true | true / `feedback_timeout` | 无 | **失败**：feedback_rejected、aborted |
| 达到结束条件但释放时已超时 | `[true]` | `[true]` | `[1]` | **true** | true / `feedback_timeout` | 无 | **失败**：aborted（结束条件与释放成功均不豁免） |
| 释放失败 | `[true]` | `[true]` | `[1]` | **false** | true / `release_failed` | `{W}`（87） | **失败**：aborted、release_failed、held_keys；清理时后端恢复后再次 release=true 清空据键，但 aborted/release_failed 保留、判定仍失败 |

- 所有场景初始有效反馈返回 true；超时后的 `note_feedback` 均返回 false 且 `apply` 返回 false，不能恢复；`release()` 返回 true 时仍可能已 `aborted=true`（结束/超时收尾场景），必须另查 aborted/原因/残留键；释放失败保留残留键与 `release_failed` 原因。合成预期拒绝与注入一致，无真实异常或非预期成功。

## 2. 已核对的适配器行为（源码/单测层面）

- 到期条件：`_expired_locked` 在 active 且 `_last_feedback is None` 或 `now - _last_feedback > 0.25` 为真；恰好 250 ms 允许，260 ms 拒绝。
- 反馈/动作：`note_feedback` 先查旧期限再更新；`apply` 首次可启动保护，此后动作不延长 deadline；滞留锁内调用后端/回调前后均复查期限，超时中止并释放；`release` 若发现 active 且已过期，会记录 `feedback_timeout` 但 release 仍可成功清空按键，故不能用 release 成功代替运行成功。
- 监控线程独立触发（本轮模拟禁用以保证确定性；单测覆盖后台线程行为与焦点丢失）；后端/监控共用锁；写返回与真实输入/物理落盘无关。

## 3. 供后续运行器使用的最小收尾判定（独立建议，不修改本地运行器）

1. 运行中必须逐行检查 `note_feedback()` 返回值（拒绝即失败）、`apply` 返回值（失败即失败）、捕获异常；记录是否曾 `aborted` 及原因（含 watchdog 超时）；任一失败不得因后续反馈/动作/到达结束条件而恢复或改判成功。
2. 结束或任何停止时先执行一次 `release()`，随后**复核最终状态**：`release_ok == True`、`adapter.held_keys` 为空、`adapter.aborted == False`、`adapter.abort_reason is None`、无曾中止/拒绝/动作失败/异常。
3. 判据：`success = reached_end and no_rejected_feedback and no_failed_action and no_exception and not_ever_aborted and release_ok and not_after_aborted and not_held_keys_after`（建议继续以 `abort_reason is None` 作为附加复核）；任一不满足则失败，达到结束条件不豁免。停止后只允许清理（如再次释放残留键、保留记录），不得继续输入或改变失败判定。
4. 明确区分：上述模拟验证只证明仓库适配器在确定性注入条件下的行为，及独立调用方判据建议；不证明 055 本地运行器已修复或实机发生过某竞态，修复/部署本地运行器需另行授权与复测。

## 4. 收尾

- 仅提交本报告与必要交接；未改代码/适配器/保护阈值；未上传原始输出、本机源码或路径；报告与推送后按用户最新安排通过 Ego 提醒 Codex 一次并每 2 分钟轮询 30 分钟（调查行为与通知安排分列）；完成后等待人工审核。
