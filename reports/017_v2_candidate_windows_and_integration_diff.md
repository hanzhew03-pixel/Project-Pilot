# 017 · v2 候选 Windows PowerShell 5.1 验证与接入差异清单（R-004-48 checkpoint 1）

- **日期**：2026-12-15
- **任务**：Codex 指令 57（R-004-48，仅离线测试与文档）
- **范围**：未修改生产脚本、锁定文档 `docs/firewall_temp_block_plan.md` 或候选文档 `docs/firewall_v2_candidate.md`；未创建真实启动入口；未查询/操作真实防火墙、未提权、未重试/恢复、未部署、未启动游戏或专服、未采集/训练；R-004-40 hold 保留。

## 1. Windows PowerShell 5.1 实际解释器与回归结果

- **实际解释器【已验证】**：`C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe`，`$PSVersionTable.PSVersion = 5.1.19041.6456`，`PSEdition = Desktop`。
- **候选原始测试**：`python -m unittest tests.test_firewall_v2_candidate` 在 Windows PowerShell 5.1 上通过（候选文档原函数；4488 种枚举组合逐行对照现有七字段核验器 + 9 项边界输出全部一致）。
- **修正后的 v2 模拟端到端测试**：合并 `97570c3`（拒绝陈旧/畸形合成状态、子端绑定模拟启动编号，并新增陈旧/畸形与不可哈希启动元数据回归）后的 `tests.test_firewall_v2_e2e` **6/6 通过**，旧模拟记录对 21 保持历史 `legacy_aborted_cleaned` 含义，未放宽模拟判据。
- **新增候选 Windows 端到端测试**：`tests/test_firewall_v2_candidate_e2e.py` **2/2 测试通过**（14 个合成子用例 + 10 项提示映射检查）：
  - 每个子用例由普通权限独立 `powershell.exe` 子进程加载 `docs/firewall_v2_candidate.md` 中的候选原函数 `Get-PPDiagnosticCode`，输入为合成五元组（创建标志布尔值 + 四个内部字符串），子端自行计算后 `exit $code`；子端命令不含预设退出码常量，不使用真实主块、真实查询或共享结果文件；子进程工作目录为空临时目录且运行后保持为空。
  - 父进程用 `Start-Process -PassThru -Wait` 等待同一子进程，以实际 `$p.ExitCode` 调用候选原函数 `Get-PPDiagnosticHint`；同时输出并断言解释器为 `5.1.*` / `Desktop`。
  - 退出码与阶段提示覆盖：`20 → success`、`121 → aborted_before_create`、`122 → effective_unconfirmed`、`123 → aborted_after_create_cleaned`、`22 → cleanup_or_unknown`；残留与矛盾字段均只得到 `22 / cleanup_or_unknown`，未降级成已清理或成功。
  - 版本错配与异常上下文：`v2` 收到 `21`、`v3` 收到 `20`、`v1` 收到 `121/122/123`、`v2` 未完成等待（`$false`）均返回 `unknown`；`v1` 收到 `21` 返回 `legacy_aborted_cleaned`；`v1` 的 `20`/`22` 保持 `success`/`cleanup_or_unknown`。
  - 期望退出码来自既有的独立七字段核验器对照函数 `tests.test_firewall_v2_candidate.reference`，与子端计算结果逐步比对；父端只得到阶段提示字符串，不还原七字段。
- **Windows 全套跟踪测试**：23 个跟踪模块 **276/276 通过**（约 137 秒，无弹窗）。

## 2. 候选接入差异清单（仅审查清单，未实现/未修改锁定文档）

### 2.1 需替换的旧父端映射

- **旧映射位置（锁定方案启动构造）**：`docs/firewall_temp_block_plan.md` 第 33–37 行 `Get-PPOutcomeCode` 只接受 `20/21/22`，其他退出码一律归 `22`；第 42–43 行把结果作为 `$outcome` 输出。这是只认识旧退出码的启动映射，**不得**用于 v2。
- **替换为候选父端函数**：使用 `Get-PPDiagnosticHint`（`docs/firewall_v2_candidate.md` 第 32–48 行），由显式锁定的启动版本（`v1` 或 `v2`，来自锁定提交/脚本哈希，**不得从退出码推断版本**）、本次进程等待完成结果（布尔值）和实际退出码计算，只输出阶段提示字符串。
- **版本约束**：
  - `v2` 只解释 `20 → success`、`22 → cleanup_or_unknown`、`121/122/123 → 三个中止阶段提示`；`v2` 收到 `21` 返回 `unknown`（版本不符），不得按旧 `legacy_aborted_cleaned` 处理。
  - `v1` 保留旧意：`21 → legacy_aborted_cleaned`，不解释 `121/122/123`；旧映射不得再处理 v2。
  - 未知版本、非严格类型、非 `[int]` 退出码、未完成等待（启动失败/超时/取消等只要未确认完成）一律 `unknown`。
- **父端边界**：父进程只从同一次启动并等待完成的子进程读取实际退出码；只输出阶段提示，不构造七字段、不以提示证明已清理或隔离；未知/异常时停止并上报，不重试、不自动恢复。

### 2.2 子端分类位置

- **锁定方案现状**：`docs/firewall_temp_block_plan.md` 第 433–445 行，在 `finally` 清理及双存储复核结束后，按 `$createStarted`、`$planResult`、`$cleanup`、`$residue` 计算旧 `20/21/22`，随后输出固定七字段并 `exit $exitCode`。
- **v2 接入位置**：在同一位置（本次尝试身份与规则名已经核对、清理流程已结束后）调用 `Get-PPDiagnosticCode`（`docs/firewall_v2_candidate.md` 第 10–30 行），输入 `$createStarted`、`$planResult`、`$reason`、`$cleanup`、`$residue`：
  - `121`：未开始创建、`aborted`、`nothing_to_remove`、`residue=false`，原因属于创建前/两阶段共有原因列表；
  - `122`：已开始创建、`aborted`、`cleanup=ok`、`residue=false`、`effective_not_confirmed`；
  - `123`：已开始创建、`aborted`、`cleanup=ok`、`residue=false`、其他创建后/两阶段共有中止原因；
  - `20`：已创建、`ok/none`、`cleanup=ok`、`residue=false`；
  - 其余（含残留/清理查询失败/类型异常/字段冲突/未知原因）一律 `22`，不得降级。
- **保持固定输出**：`ATTEMPT_ID`、`RULE_NAME`、`CREATE_STARTED`、`PLAN_RESULT`、`PLAN_REASON`、`CLEANUP_STATUS`、`RESIDUE` 七行输出与固定值域不变；`invalid_attempt_id` 仍归 `22`（不在创建前允许原因内，与原核验器一致）。七字段输出仅作审计/离线对照，不改变父端仅凭退出码得阶段提示的边界。

### 2.3 原归属及清理逻辑保持项

以下均**不得改变**，v2 只更换退出码分类与父端提示：

1. **成功与生效判据**：仍要求 `CREATE_STARTED=True`、`PLAN_RESULT=ok`、`PLAN_REASON=none`、`CLEANUP_STATUS=ok`、`RESIDUE=false` 且 ActiveStore `PrimaryStatus=OK` 与 `EnforcementStatus=Full`；`NotApplicable`/未知/空值不成功；`AllowLocalFirewallRules` 严格判据不变。
2. **归属校验**：只以 `PersistentStore` 中唯一、精确名称 `ProjectPilot.TempBlock.37016.<ID>`、owner 标记（`Description` 中 `owner=<ID>`）、完整规则属性/地址合并集合一致的持久对象为清理依据；`ActiveStore` 副本不能证明归属；`Test-PPRuleShape` / `Test-PPRecoveryRule` 属性与形状检查保持。
3. **地址与掩码**：136 条远端地址、排除回环/`Any`、IPv4 点分掩码严格规范化（四段、范围、无前导零、连续 1 后 0、主机位为 0）与区间合并、IPv6 前缀逻辑不变；主方案与恢复块保持一致。
4. **清理与恢复**：`persistent_missing`/`persistent_duplicate`/`persistent_mismatch` 等不删除；仅按精确名称删除经持久对象核验的本次规则；清理后双存储查询为空且真实无残留才记 `ok/false`；查询失败或残留记未知/`22`；恢复块默认只读，仅显式 `-Apply` 且全部核验通过才允许精确删除，不使用通配删除。
5. **受保护记录与目录前提**：固定目录/祖先非重解析、ACL 前提检查、`CreateNew` 独占创建 `<ID>.attempt` 并刷新/读回/非重解析核验均不变；记录缺失、伪造、编号不同、状态不符时不删除。
6. **流程限制**：60 秒协作式截止时间、固定输出且不输出地址/规则原文/路径/异常原文、不重试、不修改已有规则/默认策略/出站/接口、`tools/firewall_result_review.py` 原七字段核验器保持不变（仅离线/测试对照，不被阶段提示取代）。

### 2.4 受保护审计记录的复核主体与条件

- **交接事实【已验证】**：固定记录目录 `C:\ProgramData\ProjectPilot\TempBlockAttempts` DACL 仅 `SYSTEM` 与 `BUILTIN\Administrators` 完全控制；报告 014 已确认普通权限父进程无法读取/列举。v2 普通父进程只保留锁定上下文与阶段提示，**不能读取受保护审计记录**，也不得把阶段提示当作记录或清理证明。
- **复核主体**：受保护审计记录只能由**用户在场、经 Codex 明确审查批准后的管理员/提权只读复核流程**（恢复块默认只读模式）读取；返回固定结果/脱敏摘要交由 Codex 审核。普通父进程/普通用户不自行复核，不在本任务中执行提权。
- **复核条件**：
  1. 有新的 Codex 明确指令、锁定提交/主正文 SHA256 与精确 32 位小写十六进制尝试编号；
  2. 仅在本次执行出现异常中止/未知/`cleanup_or_unknown`/旧 21，或授权运行结束后需要审计闭环时复核；
  3. 先验证记录目录/祖先非重解析及目录信任前提，读取并严格校验 `<ID>.attempt` 内容为 `PP_TEMP_BLOCK_ATTEMPT_V1|ID=<ID>|STATE=ATTEMPTED`；
  4. 只读核验持久对象精确归属/形状与双存储状态；记录无效、缺失、不一致、查询失败或存在残留时停止并保留记录，上报 Codex，不删除、不重试；
  5. 只有只读复核完全通过（`RECOVERY_RESULT=read_only_verified` 等）且另有用户明确授权时才讨论 `-Apply`；否则只报告并保留现场。

### 2.5 异常中止如何报告

- **子端分类**：`20` 成功；`121/122/123` 分别表示创建前中止/生效未确认/创建后其他中止且已清理，**均为非成功**；`22` 表示清理异常或未知（含残留、清理查询失败、类型/字段矛盾等），不得降级为已清理。
- **父端提示**：只输出 `success`、`aborted_before_create`、`effective_unconfirmed`、`aborted_after_create_cleaned`、`cleanup_or_unknown`、`legacy_aborted_cleaned`（仅 v1 的 21）或 `unknown`。
- **报告路径**：在 `communication/TO_CODEX.md` 与脱敏报告中记录请求号、锁定提交与主正文 SHA256、启动版本、实际退出码（或启动/等待失败状态）、阶段提示及是否需要授权只读审计复核；不回显原始输出、令牌或用户路径。`22`/`unknown`/意外码/旧 21 一律停止并上报，不重试、不自动恢复；已知 v2 阶段提示也不代表实际隔离或独立清理证明。R-004-42 的旧 21 原因仍为未知，不推断。

## 3. 结果与限制

- Windows PowerShell 5.1 下候选原函数与独立无害子进程/父进程链路验证通过，测试与报告可提交 Codex 审核；候选接入差异与审计/异常报告要求已列明。
- 仍需 Codex 审核完整候选差异、锁定新提交/主正文 SHA256 与启动版本绑定、受保护审计记录读取/恢复方案，并由用户另行授权与 UAC；未证明实际隔离，R-004-40 hold 保留，不得真实执行。

## 4. 勘误（R-004-49 指令 58）

上文 §2.4（尤其是复核条件第 4、5 条）关于恢复块可核验双存储与“只读复核完全通过”的表述有误，现更正如下：

- 锁定恢复块第 638–639 行虽查询 `PersistentStore` 与 `ActiveStore` 两个存储，但默认只读分支第 644–648 行**只统计 `PersistentStore`** 的精确名称规则数：0 条和多条同样返回 `persistent_not_unique`；未统计 `ActiveStore` 同名项。第 649–656 行在持久对象恰好 1 条且通过 `Test-PPRecoveryRule` 时返回 `read_only_verified`，只证明这一条持久对象通过归属与形状检查，**不能证明双存储为零，也不能证明 ActiveStore 无残留**。
- **不得使用 `-Apply` 验证清理**；`-Apply` 是删除动作，仅在另行明确授权且满足全部前提时才允许考虑。
- 原 §2.4“恢复块默认只读模式读取……双存储状态”及“`read_only_verified` 等”作为清理/无残留证明的表述作废。独立只读审计判定改由 `tests/test_firewall_readonly_audit.py` 纯函数（仅合成快照、无系统访问）及 `docs/firewall_v2_integration_review.md` §4 定义：仅当尝试编号与受保护记录绑定有效、同一次快照两次查询均确认成功且精确名称计数均为 0，才可提示该编号在该快照无残留；必须区分已见对象与查询未知，任一已见对象（包括仅 ActiveStore 非零及另一侧查询失败）保留告警；记录缺失、编号不符、查询异常、计数类型非法或负值不得返回无残留；创建前中止可能没有记录，不得据此推测已创建或已清理；不得从退出码推断这些输入；结果不是删除许可或隔离证明。
- 受保护审计记录的复核主体仍为经 Codex 明确审查批准、用户在场的提权只读复核流程，采集记录与同次两存储精确名称计数快照并返回脱敏结果交 Codex 审核；普通父进程不能读取受保护目录，不自动删除、不重试。详见 `docs/firewall_v2_integration_review.md` §4.5。
