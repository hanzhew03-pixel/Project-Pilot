# 018 · 独立只读审计判定与最终候选接入差异审查材料（R-004-49 checkpoint 1）

- **日期**：2026-12-15
- **任务**：Codex 指令 58（R-004-49，仅合成数据/纯函数/普通权限离线测试与文档）
- **范围**：未修改锁定文档 `docs/firewall_temp_block_plan.md` 或候选文档 `docs/firewall_v2_candidate.md`；未新增真实执行入口；未读取真实记录、未查询/操作真实防火墙、未提权、未重试/恢复、未部署、未启动游戏或专服、未采集/训练；R-004-40 hold 保留。

## 1. 报告 017 勘误

- 已在 `reports/017_v2_candidate_windows_and_integration_diff.md` 追加 §4 勘误：锁定恢复块默认只读分支仅统计 PersistentStore 精确名称数量，0 条与多条同为 `persistent_not_unique`，未统计 ActiveStore 同名项；`read_only_verified` 仅证明一条持久对象通过归属/形状检查，不能证明双存储为零；不得使用 `-Apply` 验证清理。原 §2.4 中将其当作双存储/无残留证明的表述作废。

## 2. 独立只读审计纯函数与表驱动测试

- 新增 `tests/test_firewall_readonly_audit.py`（仅纯函数与合成快照，无系统访问、不读取退出码）：
  - 输入：`attempt_id`（32 位小写十六进制）、受保护记录文本（`None` 表示缺失）、同次两存储只读快照 `{"persistent": {"query": "ok"|其他, "count": ...}, "active": {...}}`。
  - 仅当编号有效、记录精确等于 `PP_TEMP_BLOCK_ATTEMPT_V1|ID=<ID>|STATE=ATTEMPTED`、两次查询均严格为 `"ok"` 且计数均为严格非负整数 0 时，返回 `no_residue_in_snapshot`；返回字段始终含 `deletion_permitted=False`、`isolation_proven=False`。
  - 任一有效观察计数 > 0（含仅 ActiveStore 非零、或一侧查询失败而另一侧见对象）返回 `object_seen` 告警并保留 `query_unknown` 标记；仅一侧查询失败/计数非法返回 `query_unknown`；记录缺失、编号不符、格式/状态错误分别返回 `record_missing`/`record_id_mismatch`/`record_invalid`；编号非法返回 `attempt_invalid`；负数、布尔、浮点、字符串、`None`、缺失计数均视为无效观察，不当 0、不返回无残留。
  - 记录缺失（创建前中止可能无记录）不推断已创建或已清理；函数不接收退出码，不能从阶段提示推断审计输入；结果不是删除许可或隔离证明。
- 测试：`tests.test_firewall_readonly_audit` **4/4 通过**（含 34 个合成快照表驱动用例、无退出码/系统输入检查、仅完整有效快照提示无残留、记录缺失不推断创建/清理）。
- Windows 全套跟踪测试：**24 个跟踪模块、280/280 通过**（约 197 秒，无弹窗）。

## 3. 最终候选差异审查材料

- 新增 `docs/firewall_v2_integration_review.md`（仅文档，不改锁定/候选函数，不新增真实执行入口）：
  - 以锁定 v1 与 v2 候选函数为基准，列出父端 `Get-PPOutcomeCode` → `Get-PPDiagnosticHint`、子端锁定主块旧分类 → `Get-PPDiagnosticCode`、独立只读审计纯函数三处的变更位置、数据来源、判断顺序与异常分支。
  - 明确保持项（Full/AllowLocalFirewallRules、PersistentStore 归属/形状、IPv4 掩码与区间合并、清理/恢复 `-Apply` 前提、受保护记录/目录前提、60 秒截止、固定七字段与独立核验器）。
  - 更正受保护审计复核主体/条件：普通父进程不可读，只能由 Codex 批准且用户在场的提权只读复核流程采集同次记录与两存储精确名称计数快照并交 Codex 审核，不自动删除、不重试。
  - 列出仍需用户决定的真实操作与风险（解除 R-004-40 hold/单独授权与 UAC、锁定新提交/哈希/启动版本、真实防火墙变更/残留风险、审计提权读取、隔离未证明、异常处置策略）。

## 4. 结果与限制

- 离线接入审查材料已完成并推送，等待 Codex 审核；未读取真实记录、未操作真实防火墙、未提权、未重试/恢复、未部署/启动/采集/训练；R-004-40 hold 保留；退出码阶段提示与只读审计提示均不证明隔离，等待用户/Codex 决定任何真实操作。
