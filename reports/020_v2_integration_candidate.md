# 020 · v2 集成候选审查稿、静态/AST 核对与 Windows 隔离回归（R-004-51 checkpoint 1）

- **日期**：2026-12-15
- **任务**：Codex 指令 60（R-004-51，仅离线制作与审查；未执行真实操作）
- **候选提交（完整号）**：`9ea8f021959a3f12c2cd2df6e1cfb45e7fb3e344`
- **候选文件**：`docs/firewall_v2_integration_candidate.md`（独立 Markdown 审查稿，明确标注**未授权执行**）
- **范围**：保留 `docs/firewall_temp_block_plan.md`（blob `125a45d24aff5503bddb4d7da4f1b0786bb34179`）与 `docs/firewall_v2_candidate.md`（blob `334fb6fff0d98a19a442f52aae22ea7c5e95240a`）原件不改；仅离线制作候选、静态/AST 检查、隔离内存桩测试与报告；未新增可运行入口，提权启动部分保持注释禁用；未读真实记录、未查改真实防火墙、未提权、未重试/恢复、未部署、未启动游戏或专服、未采集/训练；R-004-40 hold 保留。

## 1. 输入锁定与原件校验

- 基准提交：`ad04de140d77d37e72d4d31a5fb7a23c0f05e71e`。
- 实际工作树 blob 核对：`docs/firewall_temp_block_plan.md` = `125a45d24aff5503bddb4d7da4f1b0786bb34179`，`docs/firewall_v2_candidate.md` = `334fb6fff0d98a19a442f52aae22ea7c5e95240a`，与指令锁定值一致。
- 基线规范化块 SHA256（对照用）：父端 `52db8b85dbd77e8f7ce00027c4217fb32cb1a2ab4f2f35fc236a5f83c2d0e771`（1631 字符）、主正文 `3827fc7be68965b7b68259e61e63498b625c5faeab79c86b11b77ea0998586f3`（15995 字符）、恢复块 `c603b1cbd88555f2c86aa0dbb38afdc9bac2a1f69247839d64a2ee85fc898464`（9024 字符）。

## 2. 候选提交与各块规范化方法、SHA256、长度

候选提交 `9ea8f021959a3f12c2cd2df6e1cfb45e7fb3e344` 包含候选审查稿及静态/AST、隔离回归测试更新。

- **规范化方法**：从候选 Markdown 中提取 ` ```powershell ` 围栏代码块内容，换行统一为 LF（`\r\n → \n`），去掉首尾空白（与锁定启动块 `.Trim()` 语义一致），对结果 UTF-8 字节计算 SHA-256；长度同时记录规范化字符数与 UTF-8 字节数。
- **块数据**：

| 块 | 作用 | 字符数 | UTF-8 字节数 | SHA256 | 与基准关系 |
|---|---|---:|---:|---|---|
| 1（父端/启动） | 启动构造、候选正文哈希绑定、`Get-PPDiagnosticHint`、注释禁用启动 | 2566 | 2740 | `f515e6314ebad6a45e376d43461b73ea55c89806d42e786305ee88f4a076b423` | 替换路径/哈希、增加 v2 绑定、替换父端函数与注释启动段 |
| 2（主块） | 子端主流程与清理后分类 | 16900 | 16900 | `f3a0665ba9da4ab47743a5d8854d801f8df1e1df300c175399779ce0e94bd4a5` | 增加 `Get-PPDiagnosticCode`、替换旧退出码分类 |
| 3（恢复块） | 精确恢复 | 9024 | 9024 | `c603b1cbd88555f2c86aa0dbb38afdc9bac2a1f69247839d64a2ee85fc898464` | **逐字一致**（原始块文本与规范化哈希均一致） |

- 候选 Markdown 全文（LF）：35295 字符 / 42271 UTF-8 字节，SHA256 `b74815e30e004d04193b31709e61dbcef5069119e762dec2bf9ad7c42ab81a6f`。
- 父端块中 `$expectedBodySha256 = 'f3a0665ba9da4ab47743a5d8854d801f8df1e1df300c175399779ce0e94bd4a5'` 与主块规范化 SHA256 一致；`$lockedCommit` 保持 `<LOCKED_COMMIT>` 占位符（未自引用候选提交号）。

## 3. 相对基准的全部改动

静态差异测试 `tests/test_firewall_v2_integration_candidate.py` 以精确字符串变换校验以下改动，未列内容均与基准一致：

1. **父端块（块 1）**：
   - 候选正文提取路径从 `docs/firewall_temp_block_plan.md` 改为 `docs/firewall_v2_integration_candidate.md`；
   - `$expectedBodySha256` 由 `<MAIN_BODY_SHA256>` 占位符改为候选主块实际 SHA256；
   - 增加 `$launchVersion = 'v2'`；
   - 删除旧 `Get-PPOutcomeCode`（仅识别 20/21/22），替换为已审 `Get-PPDiagnosticHint` 原函数（逐字来自 `docs/firewall_v2_candidate.md`）；
   - 原注释启动段替换为保持注释禁用的显式绑定 v2 模式：同一 `$p` 执行 `WaitForExit()` 后读取 `$p.ExitCode`，初始 `$hint='unknown'`，启动/等待异常捕获后保持 unknown，只 `Write-Output "HINT=$hint"`，不把提示字符串作为退出码；`Start-Process ... -Verb RunAs` 等行全部保持注释；无未注释 `exit`。
2. **主块（块 2）**：
   - 在原清理结束、固定七字段输出之前的旧退出码分类处，插入已审 `Get-PPDiagnosticCode` 原函数（逐字来自 `docs/firewall_v2_candidate.md`），并将旧 22/20/21 分类块替换为 `$exitCode = Get-PPDiagnosticCode $createStarted $planResult $reason $cleanup $residue`；
   - 原固定七字段 `Write-Output`、规则范围、严格 Full 判据、归属/形状检查、清理逻辑与 `exit $exitCode` 保持；主块其余内容与基准逐字一致。
3. **恢复块（块 3）**：无任何改动，逐字一致。
4. **说明文字改动（审查稿）**：
   - 标题与状态改为“v2 集成候选审查稿；未授权执行”，增加基准/保持项与 R-004-40 hold 声明；
   - 创建前与主方案标题标明候选审查/未授权；
   - 启动说明更新为候选路径、父端常量哈希、显式 v2 绑定、同一进程等待/退出码、失败 unknown、提示不作退出码、提权注释禁用；
   - 固定输出说明增加 v2 退出码 `20/121/122/123/22`（不产生 21，三个中止码均非成功）并保留原固定字段说明；
   - 恢复说明更正为 `read_only_verified` 不能证明双存储为零/ActiveStore 无残留、不得用 `-Apply` 验证清理，独立只读审计不接入恢复块；
   - 限制与后续最小步骤更新为离线候选审查、待 Codex 审核锁定与用户另行授权，不自动推进真实操作。

## 4. 复现检查结果

- **静态差异 + PowerShell AST 解析**：`python -m unittest tests.test_firewall_v2_integration_candidate` **3/3 通过**：
  - 候选三块解析错误数均为 0（Windows PowerShell 5.1 AST；父端函数 `Get-PPDiagnosticHint` 存在且无 `Get-PPOutcomeCode`、无未注释 `Start-Process`/`exit`；主块含 `Get-PPDiagnosticCode`；恢复块含 `Test-PPRecoveryRule`）；
  - 精确基线变换与恢复块逐字一致断言通过；两个原件块哈希校验通过。
- **Windows 隔离内存桩回归**：`python -m unittest tests.test_firewall_candidate_integration_ps` **2/2 通过**（约 53 秒）：
  - 直接提取候选块 2 作为 v2 主块，不再由测试现场替换旧分类；复用 `test_firewall_temp_block_ps.py` 完整 `STUBS` 替身环境，缺桩保护有效；父端仅提取并测试候选块 1 的无害纯函数 `Get-PPDiagnosticHint`；
  - 对照锁定 v1 与候选 v2 同一组 7 场景（正常、创建前中止、Full 未确认、其他创建后中止、清理失败、残留、归属/形状保护）：七字段、创建次数、清理尝试/完成次数、尝试目标、清理目标、最终模拟双存储计数均一致，仅 v1 的 21 细分为 121/122/123；确认 `ad04de1` 的清理尝试/完成计数修正：清理失败尝试 1 次/完成 0 次（目标为精确规则名），归属保护尝试 0 次，残留尝试 1 次/完成 1 次且最终 0/1。
- **Windows 全套跟踪测试**：26 个跟踪模块 **287/287 通过**（约 258 秒，无弹窗）。

## 5. 尚未验证的条件与限制

- 候选审查稿未授权执行、未锁定真实运行版本；`$lockedCommit` 仍为占位符，须 Codex 审核后由新锁定提交/指令固化；候选提交本身不得自动执行。
- 父端块只验证了无害纯函数；完整启动构造中的 git 提取/哈希校验、真实 UAC 提权启动、同进程等待/异常路径未实际运行；提权启动行按要求保持注释禁用。
- 真实 Windows 防火墙命令、GPO/策略、权限/ACL、受保护记录读取、提权包装行为与真实双存储状态均未验证；隔离内存桩结果不能替代真实系统验证。
- 独立只读审计仍为独立设计（`docs/firewall_v2_integration_review.md`、`tests/test_firewall_readonly_audit.py`），未接入候选执行块，也不把旧恢复块或阶段提示当作双存储无残留/删除许可/隔离证明。
- 未证明实际网络隔离；R-004-42 旧 21 原因仍未知；R-004-40 hold 保留；任何真实操作须 Codex 审核、锁定与用户另行授权/UAC，不自动推进。
