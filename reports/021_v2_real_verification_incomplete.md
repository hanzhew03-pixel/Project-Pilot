# 021 · 新版 v2 真实防火墙验证尝试未完成（R-004-52 checkpoint 1，blocked）

- **日期**：2026-12-15
- **任务**：Codex 指令 61（R-004-52；用户已明确同意一次新版真实验证，仅本次解除 R-004-40 暂停）
- **结果**：**未完成 / 结果不完整；按指令视为可能残留并本机告警；未重试**。
- **状态**：非成功，标记 **blocked**，已恢复 `holds: ["R-004-40"]`；等待 Codex 审核。
- **范围**：失败前仅普通权限只读预检、Git blob 哈希与静态/AST 校验、内存父端副本执行；**未出现 UAC 提示（UAC 次数 0）**，未启动提权子进程，未进入主块，未执行真实防火墙创建/查询/修改/删除，未读取真实受保护记录，未手删/恢复/追加提权/独立审计；未部署、未启动游戏或专服、未读取真实游戏日志、未采集/训练。

## 1. 授权与执行前核对

- 用户已明确同意一次新版真实防火墙验证；第 61 号指令仅本次解除 R-004-40 暂停；旧第 51 条授权已用，未复用。
- 按协议 `check`/`ack` 领取 R-004-52（来源 `130287dbb8461da6279eb343013e23aaba364206`，回执提交 `747cb9f`），推送核实后转 `active`、`holds: []`（提交 `bdeebcf`），记录本次授权。
- 执行前检查：远端 `communication/STOP.md` 不存在；`tools/mailbox.py check R-004-52` 返回无新指令（exit 1）；本地 receipt 与尝试记录检查无重复执行；`.pilot-local/firewall-attempts/` 原有旧记录仅 `76e310c3276244de8b0a9c1bf9f4c49b.json`（旧第 51 条已用），未复用。
- 普通权限预检：
  - 目录父链：`C:\`、`C:\ProgramData` 存在、为目录、非重解析；`C:\ProgramData\ProjectPilot` 元数据为目录、非重解析；`C:\ProgramData\ProjectPilot\TempBlockAttempts` 在普通权限下不可读/不可列举（`Get-Acl`、直接元数据与列举均 `UnauthorizedAccessException` 或不可见，符合既有受保护目录 ACL 限制；未绕过访问控制、未改权限）。
  - 进程：`Titanfall2`、`NorthstarLauncher`、`r2ds` 计数均为 0；`.pilot-local/server.pid` 记录的进程不存在（不存活）。
  - 端口：`Get-NetUDPEndpoint` 查询成功，37016 计数 0；`netstat -ano -p UDP` 匹配 `:37016` 计数 0。
  - 本地 STOP 不存在；预检无冲突，继续按指令核对版本。

## 2. 版本、哈希与静态/AST 核对（均通过）

- 仅使用候选提交 `9ea8f021959a3f12c2cd2df6e1cfb45e7fb3e344` 的 `docs/firewall_v2_integration_candidate.md`，通过 `git cat-file blob` 读取原始 blob：长度 42271 字节、无 BOM，全文 SHA256 **`b74815e30e004d04193b31709e61dbcef5069119e762dec2bf9ad7c42ab81a6f`**，与指令一致。
- 严格提取三个 PowerShell 块，LF、Trim、UTF-8：
  - 父块原始规范化 2566 字符 / 2740 字节，SHA256 `f515e6314ebad6a45e376d43461b73ea55c89806d42e786305ee88f4a076b423`；
  - 主块 16900 字节，SHA256 `f3a0665ba9da4ab47743a5d8854d801f8df1e1df300c175399779ce0e94bd4a5`；
  - 恢复块 9024 字节，SHA256 `c603b1cbd88555f2c86aa0dbb38afdc9bac2a1f69247839d64a2ee85fc898464`，仅核对未运行；
  - 三块与指令锁定值全部一致；主块逐字未改。
- 复测 `14764fe` 修正后的 `tests/test_firewall_v2_integration_candidate.py`：**3/3 通过**（静态差异、原件块哈希、三块 PowerShell AST 0 解析错误；修正后的 `ExitStatementAst` 检查生效）。
- 内存父端副本变换核对：
  - 仅把唯一 `<LOCKED_COMMIT>` 固化为 `9ea8f021959a3f12c2cd2df6e1cfb45e7fb3e344`；
  - 仅启用父块末尾从 `# $exe = ...` 到 `# Write-Output "HINT=$hint"` 的 13 行已审注释代码，保留上方两行说明注释；其余父块文本及主块未改；
  - 变换后父块 2565 字符 / 2739 UTF-8 字节，SHA256 `5d16e4117abfcd22585bcf0e76d9f0e697d4af5a7844b51606d1720081a03788`；Windows PowerShell 5.1 AST 解析 0 错误、无 `exit` 语句，保留显式 `$launchVersion = 'v2'`、主块 SHA256 常量检查及 `Get-PPDiagnosticHint`；
  - 未将变换后的执行脚本写入磁盘，未绕过执行策略。

## 3. 执行尝试事实与结果（仅脱敏证据）

- 在普通权限父进程中调用内存变换后的父块。父块打印：
  - `ATTEMPT_ID=232833e414e84bb39d0dd3a97d83e2a7`
- 随后父块在本地 `git` 调用处因本机父进程路径编码问题失败（Git 报无法切换到含中文的项目路径），抛出 `locked_document_invalid`；父块在进入 `Start-Process` 前中止。
- 实际可核实状态：
  - **未发起 UAC（UAC 次数 0）**；未出现用户确认/取消对话框；未启动提权子进程；
  - 父块未执行到包装的 `Start-Process` 调用，因此本次在失败时未创建本地独占登记文件；失败后已按指令保留/补建本地失败记录 `.pilot-local/firewall-attempts/232833e414e84bb39d0dd3a97d83e2a7.json`（独占创建，状态 `blocked_incomplete_prelaunch`），防止编号复用；
  - `COMPLETED=False`；**原始子进程退出码缺失（无子进程）**；v2 提示未产生（`HINT_AFTER=unknown`）；`RUNNER_ERROR=locked_document_invalid`；
  - 未进入主块，未调用真实防火墙创建/查询/修改/删除；未读取真实受保护记录；未追加提权、未手删、未运行恢复块、未运行独立提权审计。
- 尽管观察到的失败发生在 `Start-Process` 之前的父端本地路径编码阶段、尚无提权子进程，按指令第 4 条“结果不完整视为可能残留”，本次仍**立即作为可能残留告警处理**：不宣称无残留、不猜测七字段、不进行任何自动或手动清理/验证/重试，保留记录等待 Codex 审核。
- 失败后已恢复 `communication/STATUS.json`：`state: "blocked"`、`checkpoint: 1`、`holds: ["R-004-40"]`；未重试。

## 4. 结论与后续限制

- 本次真实验证**非成功且未完成**；不重试，不再提权，不手删规则，不运行恢复块或独立提权审计，不部署/启动游戏或专服、不读取真实日志、不采集/训练。
- 候选提交与静态/AST 检查本身通过；失败原因为普通父进程调用本地 Git 时中文路径编码错误，后续若 Codex 另行安排，需在独立指令中审查并修正父端本地执行环境处理（本轮未修复、未重试）。
- 真实提权、双存储状态、网络隔离均未验证；等待 Codex 审核。
