# 013 · 防火墙结果核验控制流修复与独占捕获验证（R-004-44 checkpoint 1）

- **日期**：2026-12-15
- **任务**：Codex 指令 53（R-004-44，仅离线内存桩/无害桩/临时目录）
- **范围**：不查询/修改真实防火墙、不提权、不改规则、不重试、不恢复、不部署、不启动游戏或专服、不采集、不训练；不改锁定主块；保留 R-004-40 hold。

## 1. 按主块控制流区分阶段原因与清理状态（指令 53 第 1 项）

`tools/firewall_result_review.py` 不再仅校验枚举成员，而是按锁定主块实际控制流划分：

- **仅创建前原因**：`port_check_failed`、`port_in_use`、`address_list_invalid`、`policy_unavailable`、`name_conflict`、`residue_found`、`attempt_record_failed`；`invalid_attempt_id` 因无法绑定合法尝试编号不进入有效输出。
- **仅创建后原因**：`create_failed`、`store_mismatch`、`rule_mismatch`、`effective_rule_mismatch`、`effective_not_confirmed`。
- **两阶段均可能原因**：`rule_query_failed`、`timeout`、`unexpected_failure`。
- **创建前允许清理状态**：`nothing_to_remove`（残留 false，退出 21）、`cleanup_query_failed`/`not_created`/`cleanup_failed`（残留 unknown，退出 22）。
- **创建后允许清理状态**：`ok`（false，退出 21）、`residue`（true）、`cleanup_failed`/`cleanup_query_failed`/`residue_query_failed`/`persistent_missing`/`persistent_duplicate`/`persistent_mismatch`（unknown）；`nothing_to_remove`/`not_created`/`not_run` 与 `CREATE_STARTED=True` 冲突。

冲突覆盖：`CREATE_STARTED=True` 配任一仅创建前原因（含 `port_in_use` + `persistent_missing/unknown` 退出 22、`attempt_record_failed` + `residue/true` 退出 22 原始复现）均判 `unknown` 且 `fields=None`；`CREATE_STARTED=False` 配任一仅创建后原因或创建后清理状态同样 `unknown`；两阶段均可能原因在两个阶段均按对应清理/退出码规则正常分类；退出码与字段矛盾仍判 `unknown`。

## 2. 未知结果脱敏与严格整数退出码（指令 53 第 2 项）

- 统一所有 `_unknown` 返回：仅当 `type(exit_code) is int` 时保留整数，否则 `exit_code` 一律 `None`；覆盖 `review_result_text`、`review_result_bytes`、`review_result_file` 的所有提前返回（缺失文件/无效编号/无效预期退出码/非法内容等）。
- `classification`/`reason_code` 始终为固定枚举字符串，`fields` 对未知为 `None`，不字符串化或回显传入对象；测试字符串、布尔、浮点、None、list/dict、普通 object 及 `__str__`/`__repr__` 抛异常对象，所有结果可 `json.dumps` 且无异常/泄露。
- 非法预期尝试编号、文件路径类型异常等入口也统一为脱敏未知结果。

## 3. 独占捕获文件原型验证（指令 53 第 3 项）

- 报告 012 原 `Out-File` 包装不安全（默认覆盖、非独占），已从模块移除并不接入任何真实流程。
- 新原型 `build_exclusive_capture_wrapper(body, attempt_id, capture_path)`（仅无害桩/临时目录验证，未提权、未用于真实执行）：
  1. 包装进程启动子正文前，先以 `[IO.File]::Open(path, CreateNew, Write, None)` **原子独占创建**捕获文件；已存在/父目录缺失等失败直接退出 90，**不启动正文**；
  2. 通过子进程标准输出捕获固定字段至内存（不直接写入共享路径），最后写入已独占持有的流；成功保留子正文退出码；
  3. 写入/启动等异常关闭流并退出 91；中断/截断会留下空或部分文件，父侧按缺失/截断/非法内容判 `unknown`。
- 无害 PowerShell 桩临时目录回归：目标已存在时包装退出 90、原文件字节不变、正文标记文件未生成；目录缺失时退出 90、不写文件、无正文标记、父侧判 `missing_output`；被截断文件判 `missing_field` 且 `unknown`；旧尝试结果对新编号判 `stale_attempt`；正常 20/21/22/7 场景退出码与分类保持。
- **未解决/限制**：提权环境下的包装行为、捕获路径父目录 ACL 与符号链接/重解析防护、包装命令长度（锁定正文 15,995 + 包装，仍需按真实启动构造核对且未应用到锁定启动块）、中断/磁盘写满等异常路径尚未真实验证；报告 012 原方案不能用于真实执行，新原型也须 Codex 审核并另行授权后才能接入；当前仍为离线原型。

## 4. 验证与未做事项

- `tests.test_firewall_result_review` 共 **13 项通过**（新增控制流阶段冲突、退出码脱敏/JSON 可序列化、独占捕获/已存在/缺目录/截断/陈旧文件回归）。
- Windows 全套跟踪测试：19 个跟踪模块 **256/256 通过**（约 170 秒，无弹窗）。
- 未修改锁定主块、未操作真实防火墙/提权/重试/恢复/部署/启动游戏或专服/采集/训练；未推断 R-004-42 退出 21 原因；R-004-40 hold 保留。
