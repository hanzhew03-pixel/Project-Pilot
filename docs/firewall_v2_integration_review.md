# Phase 2 临时阻止 v2 候选最终接入差异审查材料

- **状态**：仅离线审查文档，**未接入真实流程、未新增真实执行入口**。
- **基准**：锁定 v1 为 `docs/firewall_temp_block_plan.md`（保持不修改）；v2 诊断函数为 `docs/firewall_v2_candidate.md`（Codex 第 57 条已审核）；独立只读审计为 `tests/test_firewall_readonly_audit.py` 中的纯函数与合成快照测试（仅设计/测试，无系统访问）。
- **限制**：R-004-40 hold 保留；未读真实记录、未查询/操作防火墙、未提权、未重试/恢复、未部署、未启动游戏或专服、未采集/训练；未证明实际隔离。

## 1. 基准与差异总览

| 部分 | 锁定 v1 基准 | v2 候选变更 | 变更形态 |
|---|---|---|---|
| 父端退出码映射 | `docs/firewall_temp_block_plan.md` 第 33–37 行 `Get-PPOutcomeCode`（仅识别 20/21/22，其余归 22）与第 42–43 行输出 | `docs/firewall_v2_candidate.md` 第 32–48 行 `Get-PPDiagnosticHint`（显式版本 + 等待完成 + 实际退出码 → 阶段提示字符串） | 仅文档设计，待审查后替换 |
| 子端退出码分类 | 锁定主块第 433–445 行（20/21/22 与固定七字段输出） | `docs/firewall_v2_candidate.md` 第 10–30 行 `Get-PPDiagnosticCode`（20/22/121/122/123，不产生 21） | 仅文档设计，未改锁定主块 |
| 独立只读审计 | 锁定恢复块第 637–675 行（默认只读分支只验证 PersistentStore 唯一且形状通过，返回 `read_only_verified`；不证明双存储为零） | `tests/test_firewall_readonly_audit.py::evaluate_readonly_audit` 纯函数 + 合成快照表驱动测试 | 仅测试/设计，无系统访问、无执行入口 |

## 2. 父端变更（v1 `Get-PPOutcomeCode` → v2 `Get-PPDiagnosticHint`）

- **变更位置**：未来接入时替换锁定启动构造第 33–37 行旧映射，并对第 42–43 行的 `$outcome` 使用 `Get-PPDiagnosticHint`；锁定文档第 20–30 行的提交/正文提取与 SHA256 校验保持不变。当前锁定文档未修改。
- **数据来源**：
  1. 锁定提交与主正文 SHA256 对应的**显式启动版本**（仅 `v1` 或 `v2`；v2 流程固定传 `v2`）；版本不得从退出码、字段或输出猜测。
  2. 启动/等待结果：必须是同一次启动的子进程，`WaitForExit()` 正常完成后才可令 `$Completed=$true`；启动失败、等待异常、超时、取消等一律 `$false` 或直接停止。
  3. 同一子进程的实际 `$p.ExitCode`（整数）。不读取 stdout/stderr、文件、样例或预设预期值。
- **判断顺序**（与候选文档第 32–48 行一致）：
  1. 若版本不是严格字符串 `v1`/`v2`（大小写敏感）、等待未确认完成、或退出码不是严格整数 → `unknown`。
  2. 退出码 `20` → `success`；`22` → `cleanup_or_unknown`。
  3. 若版本为 `v1`：退出码 `21` → `legacy_aborted_cleaned`，其余 → `unknown`。
  4. 若版本为 `v2`：`121 → aborted_before_create`、`122 → effective_unconfirmed`、`123 → aborted_after_create_cleaned`；其余 → `unknown`，包括旧码 `21`（版本不符）。
- **输出与边界**：只输出阶段提示字符串，不还原七字段，不证明实际清理或隔离；阶段提示不是删除许可。
- **异常分支**：未知/大小写不符版本、非严格类型、启动失败/超时/取消、非整数或意外退出码（0、7、90、91、120、124、255、负数等）、v1 收到 121/122/123、v2 收到 21 → 全部 `unknown`；停止并上报，不重试、不自动恢复。

## 3. 子端变更（锁定主块旧分类 → v2 `Get-PPDiagnosticCode`）

- **变更位置**：锁定主块第 433–445 行，在 `finally` 清理与双存储复核结束后、固定七字段 `Write-Output`（第 440–444 行）与 `exit $exitCode` 之前，未来接入时改为调用 `Get-PPDiagnosticCode $createStarted $planResult $reason $cleanup $residue`；固定七字段输出及其值域保持不变。候选说明要求只在本次尝试身份与规则名已核对、清理流程已结束后调用。当前锁定主块未修改。
- **数据来源**：仅子端本地内部状态（`$createStarted` 布尔值，`$planResult`、`$reason`、`$cleanup`、`$residue` 四个字符串）；不接收退出码、外部文件或父端提示作为输入。
- **判断顺序**（与候选文档第 10–30 行一致）：
  1. 类型/值检查：`$Started` 非 `[bool]`、四个字符串参数类型不符、或 `$Residue -cne 'false'` → `22`。
  2. 未开始创建：仅当 `PLAN_RESULT=aborted`、`CLEANUP_STATUS=nothing_to_remove`、原因属于创建前/两阶段共有列表（`rule_query_failed`、`timeout`、`unexpected_failure`、`port_check_failed`、`port_in_use`、`address_list_invalid`、`policy_unavailable`、`name_conflict`、`residue_found`、`attempt_record_failed`）→ `121`；其他 → `22`。
  3. 已开始创建：`CLEANUP_STATUS -cne 'ok'` → `22`；`PLAN_RESULT=ok` 且 `PLAN_REASON=none` → `20`；`PLAN_RESULT -cne 'aborted'` → `22`；原因为 `effective_not_confirmed` → `122`；原因属于创建后/两阶段共有列表（`rule_query_failed`、`timeout`、`unexpected_failure`、`create_failed`、`store_mismatch`、`rule_mismatch`、`effective_rule_mismatch`）→ `123`；其他 → `22`。
- **与 v1 退出码差异**：`20` 与清理异常/未知的 `22` 保留原义；旧 `21` 中仅在字段相容且确认清理/无需清理时细分：创建前中止 → `121`、创建后生效未确认 → `122`、创建后其他中止且已清理 → `123`；`121/122/123` 均非成功，且要求 `RESIDUE=false`。v2 不产生 `21`；`invalid_attempt_id` 仍归 `22`。
- **保持项**：不改变 Full/AllowLocalFirewallRules 判据、PersistentStore 归属与 `Test-PPRuleShape`/`Test-PPRecoveryRule`、IPv4 点分掩码规范化与区间合并、清理/残留判定及恢复块 `-Apply` 前提、固定记录目录与 `CreateNew` 记录前提、60 秒协作截止时间、固定七字段输出且不回显路径/异常原文。`tools/firewall_result_review.py` 原七字段核验器保持独立，不被阶段提示取代。
- **异常分支**：清理查询失败、残留 `true`/未知、`persistent_missing`/`duplicate`/`mismatch`、字段矛盾/类型异常/未知原因均 `22`，不得降级成已清理或成功。

## 4. 独立只读审计（与恢复块 `-Apply` 分离）

### 4.1 报告 017 §2.4 勘误要点

- 锁定恢复块第 638–639 行虽查询两个存储，但默认只读分支第 644–648 行**只统计 PersistentStore** 中精确名称规则数量：0 条与多条都返回 `persistent_not_unique`；未统计 ActiveStore 同名项。第 649–656 行在持久规则恰好 1 条且 `Test-PPRecoveryRule` 通过时返回 `read_only_verified`，这只能证明一条持久对象通过归属/形状检查，**不能证明双存储为零，也不能证明 ActiveStore 无残留**。
- **不得使用 `-Apply` 验证清理**；`-Apply` 是删除动作，只在明确授权且全部核验通过时另行考虑。

### 4.2 纯函数设计位置与数据来源

- **位置**：`tests/test_firewall_readonly_audit.py` 中 `evaluate_readonly_audit(attempt_id, record_text, snapshot)`；仅接受合成参数，无文件/进程/网络/系统访问，不从退出码推断任何输入；目前不接入真实流程。
- **数据来源（未来只读审计快照）**：
  1. `attempt_id`：来自锁定启动构造的 32 位小写十六进制编号。
  2. `record_text`：由授权、用户在场的提权只读复核流程读取受保护目录 `C:\ProgramData\ProjectPilot\TempBlockAttempts\<ID>.attempt` 得到的记录文本快照（普通父进程不可读取，本任务未读取真实记录）；缺失用 `None` 表示。
  3. `snapshot`：**同一次只读轮次**中两个存储的精确名称计数快照：`{"persistent": {"query": "ok"|其他, "count": 值}, "active": {...}}`；名称必须为精确规则名 `ProjectPilot.TempBlock.37016.<ID>`，不能是前缀/通配；每次查询成功状态与精确计数必须同次取得，不能拼接不同运行结果。

### 4.3 判断顺序

1. 解析 `attempt_id`：非严格字符串或不匹配 `\A[0-9a-f]{32}\Z` → 记录为 attempt 无效。
2. 解析记录：`None` → `record_missing`；精确等于 `PP_TEMP_BLOCK_ATTEMPT_V1|ID=<ID>|STATE=ATTEMPTED` 且编号有效 → `bound`；符合记录格式但编号不同 → `record_id_mismatch`；其余（多余换行、错误状态、空串、非字符串等）→ `record_invalid`。
3. 观察两存储：只有快照为字典且仅含 `persistent` 和 `active`、对应存储为字典且仅含 `query` 和 `count`、`query` 严格等于 `"ok"`、`count` 为严格整数（拒绝 `bool`、浮点、字符串、`None`、缺失）且 `count >= 0` 时才算有效观察；任一存储报告严格整数 `count > 0` 即 `object_seen=True`（即使另一侧查询失败或记录无效也保留告警）；任一存储查询未确认成功或计数非法 → `query_unknown=True`。
4. 状态优先级：
   - 任一严格整数 `count > 0` → `object_seen`（保留告警）；
   - 否则编号无效 → `attempt_invalid`；
   - 记录缺失 → `record_missing`；编号不符 → `record_id_mismatch`；记录无效 → `record_invalid`；
   - 查询失败/计数非法 → `query_unknown`；
   - **仅当**编号有效、记录精确绑定、两次查询均确认成功且同次精确名称计数均为 0 → `no_residue_in_snapshot`（仅提示该编号在该快照无残留）。
5. 返回值始终包含 `deletion_permitted=False`、`isolation_proven=False`；结果不是删除许可、不是隔离证明，也不推断是否曾创建或已清理。

### 4.4 异常分支

- 记录缺失（创建前中止可能没有记录）：返回 `record_missing`，不得据此推测已创建或已清理，不得返回无残留提示。
- 记录编号不符、格式/状态错误、非字符串：分别返回 `record_id_mismatch`/`record_invalid`，不返回无残留。
- 未知字段、查询异常/未确认成功、快照或存储缺失、查询状态非严格 `"ok"`：返回 `query_unknown`（若任一侧报告正整数，即使查询中途失败，也只保留告警，不采信不完整计数，返回 `object_seen` 且 `query_unknown=True`）。
- 计数为负、布尔、浮点、字符串、`None` 或缺失：视为无效观察，不得当作 0，也不得返回无残留；若另一侧有效计数 > 0，则保留 `object_seen` 告警。
- 仅 ActiveStore 非零、或一侧查询失败而另一侧仍见对象：必须保留 `object_seen` 告警。
- 退出码/阶段提示（20/21/22/121/122/123/unknown）不能作为上述任何输入；旧 21 与 R-004-42 原因仍未知。

### 4.5 受保护审计记录的复核主体与条件（更正版）

- 普通权限父进程无法读取固定记录目录（报告 014 已确认）；受保护记录与两存储只读快照只能由**用户在场、经 Codex 明确审查授权后的管理员/提权只读复核流程**采集，并把固定结果/脱敏摘要交 Codex 审核；本任务未执行提权或真实读取。
- 复核条件：新的 Codex 明确指令与锁定提交/主哈希；精确尝试编号；仅在一次执行出现异常中止/未知/`cleanup_or_unknown`/旧 21 或授权运行结束后审计闭环时；先确认目录/祖先非重解析与可信前提；记录必须精确绑定；只读结果不得作为自动删除依据；记录无效、缺失、不一致、查询失败或任一存储见对象时停止并保留现场，上报 Codex，不重试、不使用通配删除。

快照结构严格校验只能拒绝不合约的数据。计数本身不携带来源，不能识别结构正确但跨轮次拼接的快照。实际接入前须由采集端绑定本次尝试、精确名称与同一轮次。

## 5. 仍需用户决定的真实操作与风险

1. **解除 R-004-40 hold 与真实执行授权**：任何真实防火墙操作仍需 Codex 明确新指令、用户确认及单独一次 UAC 授权；当前保持暂停，不得重试或使用 `-Apply`。
2. **锁定新版本与启动构造**：需审查并锁定实现 v2 的新提交/主正文 SHA256、显式启动版本绑定、父端脚本与（如采用）包装器；不得从退出码猜版本，不得用旧 20/21/22 映射处理 v2。
3. **真实防火墙变更/残留风险**：真实创建/查询/清理可能受策略、GPO、Windows 版本表示（此前已见 IPv4 点分掩码与 `EnforcementStatus=NotApplicable` 差异）、权限、超时与强制终止影响；可能部分创建或清理失败；未知/22 一律停止并由授权流程处理，不自动恢复。
4. **受保护审计读取与权限**：真实记录读取/两存储快照需要提权与用户在场；当前只以合成快照验证纯函数，未验证真实读取工具、ACL/重解析/竞争或与恢复块整合。
5. **隔离与后续阶段**：退出码阶段提示与只读审计提示都不能证明实际网络隔离；在独立证明隔离前不得部署、启动游戏/专服、采集或训练。
6. **异常处置策略**：121/122/123 为非成功阶段提示，22/unknown 为清理风险/未知；发生任何异常时由用户/Codex 决定是否授权只读审计、恢复或终止，不自动重试、不自动删除。

## 6. 离线验证证据

- `tests/test_firewall_readonly_audit.py`：6 项测试（含补充的未知字段和部分查询告警回归、原 34 个合成快照表驱动用例、无退出码/系统输入检查、仅完整有效快照提示无残留、记录缺失不推断创建/清理）全部通过。
- 既有：`tests/test_firewall_v2_candidate.py`（1/1）、`tests/test_firewall_v2_candidate_e2e.py`（2/2）、`tests/test_firewall_v2_e2e.py`（6/6）、`tests/test_firewall_v2_contract.py`（6/6）保持通过；Windows 全套跟踪测试结果见报告 018。
