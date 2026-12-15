# 019 · 只读审计复测与 v1/v2 候选接入回归差异证据（R-004-50 checkpoint 1）

- **日期**：2026-12-15
- **任务**：Codex 指令 59（R-004-50，仅普通权限、隔离内存桩、测试副本与文档）
- **范围**：未修改锁定文档、候选文档、生产脚本或系统权限；未新增可直接执行的真实入口；未读取真实记录、未查询/修改真实防火墙、未提权、未重试/恢复、未部署、未启动游戏或专服、未采集/训练；R-004-40 hold 保留。

## 1. 只读审计更新复测（指令 59 第 1 项）

- Windows 复测更新后的 `tests/test_firewall_readonly_audit.py`：**6/6 通过**。
- 已核对 Codex 修正行为：
  - 快照或存储出现额外字段（如 `attempt_id`、`round_id`、存储内额外键）不能被当作完整有效快照，不能确认无残留，返回 `query_unknown`；
  - 查询失败/不完整但报告严格正整数计数时，返回 `object_seen` 且 `query_unknown=True`、`counts_valid=False`，保留告警但不采信不完整计数；
  - `deletion_permitted=False`、`isolation_proven=False` 保持；计数本身不能证明来源或同轮次，文档已注明须由采集端绑定尝试、精确名称与同一轮次。

## 2. v1/v2 候选接入回归（指令 59 第 2 项）

新增 `tests/test_firewall_candidate_integration_ps.py`（**2/2 通过**，约 56 秒）：

- 复用 `tests/test_firewall_temp_block_ps.py` 的 `STUBS` 隔离内存桩环境（`$PSModuleAutoLoadingPreference='None'`，全部 `Get-Net*`/`New-NetFirewallRule`/`Remove-NetFirewallRule`/`Start-Sleep` 均为内存替身，缺桩即退出 3；无真实防火墙命令）。
- 在测试副本中只把锁定主块清理结束处的旧退出码分类替换为 `Get-PPDiagnosticCode`（v2），固定七字段输出保持原样；v1 保持锁定主块旧分类。父进程用 `Start-Process -Wait -PassThru` 等待同一子进程，读取真实 `$p.ExitCode` 并调用候选 `Get-PPDiagnosticHint`；v1/v2 各运行同一组场景。
- 差异证据（每场景均核对七字段、创建/清理调用次数、最近清理目标、最终模拟双存储计数逐项一致）：

| 场景 | v1 退出码 | v2 退出码 | v2 阶段提示 | 创建次数 | 清理尝试/完成 | 尝试目标 | 最终 P/A | 七字段要点 |
|---|---:|---:|---|---:|---:|---|---|---|
| 正常 | 20 | 20 | `success` | 1 | 1/1 | 精确规则名 | 0/0 | True / ok / none / ok / false |
| 创建前中止（端口占用） | 21 | 121 | `aborted_before_create` | 0 | 0/0 | 无 | 0/0 | False / aborted / port_in_use / nothing_to_remove / false |
| Full 未确认（`NotApplicable`） | 21 | 122 | `effective_unconfirmed` | 1 | 1/1 | 精确规则名 | 0/0 | True / aborted / effective_not_confirmed / ok / false |
| 其他创建后中止（生效形状不符） | 21 | 123 | `aborted_after_create_cleaned` | 1 | 1/1 | 精确规则名 | 0/0 | True / aborted / effective_rule_mismatch / ok / false |
| 清理失败（Remove 异常） | 22 | 22 | `cleanup_or_unknown` | 1 | 1/0 | 精确规则名 | 1/1 | True / cleanup_failed / none / cleanup_failed / unknown |
| 残留（仅移除持久对象） | 22 | 22 | `cleanup_or_unknown` | 1 | 1/1 | 精确规则名 | 0/1 | True / cleanup_failed / none / residue / true |
| 归属/形状保护（持久对象地址不符） | 22 | 22 | `cleanup_or_unknown` | 1 | 0/0 | 无 | 1/1 | True / aborted / rule_mismatch / persistent_mismatch / unknown |

- 结论：
  - v1 与 v2 同场景的七字段、创建次数、清理调用次数、清理目标（归属判定）、最终双存储模拟状态完全一致；只有 v1 退出码 `21` 的中止场景细分为 `121/122/123`，`20` 与 `22` 不变。
  - v1 的旧 `21` 在 v2 提示函数下为 `unknown`；旧 `Get-PPOutcomeCode` 无法区分 v2 的 `121/122/123`（均落到 `22`），证明必须由显式启动版本选择提示映射。
  - 完整替身环境守卫测试确认测试副本以 `STUBS` 开头、包含全部必需桩函数及缺桩保护，无旧退出码块残留；未创建可直接使用的真实入口。

**Codex 复核更正**：原桩在模拟异常之后才递增 RemoveCalls。修正后在入口单独记录尝试次数和目标。清理失败时尝试一次、完成零次，归属检查拒绝时没有尝试。完成仅指模拟删除调用未抛异常，仍以双存储计数判断残留。下方 Windows 测试总数来自更正前。

## 3. TO_CODEX 重复旧回执澄清

- 按指令 59 在 `communication/TO_CODEX.md` 追加澄清：末尾重复出现的“R-004-49 已收到指令 58，……尚未执行。”为重复旧回执文本，与已完成的 R-004-49 checkpoint 1 报告冲突，以已完成报告为准，不重新领取或重做。

## 4. 未验证项与限制

- 真实 Windows 防火墙 cmdlet、GPO/第三方策略、真实 ACL/提权、受保护目录读取与真实双存储状态均未验证；测试仅使用内存桩和合成数据。
- 测试副本不是生产实现：真实父端/子端接入、锁定提交与主正文 SHA256、显式启动版本绑定、启动构造与 UAC 包装仍未实现或审查。
- 只读审计纯函数仅验证合成快照规则；额外字段/部分计数修正不能证明快照来源或同轮次，真实接入需采集端绑定。
- 未证明实际网络隔离；R-004-42 旧 21 原因仍未知；R-004-40 hold 保留；任何真实操作、恢复或删除仍需 Codex 审查与用户单独决定/授权。

## 5. 测试计数

- `test_firewall_readonly_audit`：6/6；`test_firewall_candidate_integration_ps`：2/2；Windows 全套跟踪测试：**25 个跟踪模块、284/284 通过**（约 254 秒，无弹窗）。
