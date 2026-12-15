# 普通权限父端 Git 取件与离线预检最小修正差异草案

- **状态**：仅离线文档草案，**不执行真实验证、不生成启动命令**；R-004-40 hold 保留；R-004-52 保持 blocked，不重新领取或重试。
- **范围**：针对第 61 条父端在 `Start-Process`/UAC 前失败的 Git 取件环节；保留 `docs/firewall_v2_integration_candidate.md` 原件及锁定提交 `9ea8f021959a3f12c2cd2df6e1cfb45e7fb3e344` 不变。新增离线预检实现 `tools/firewall_v2_preflight.py`（只读 Git 对象，返回固定状态与长度/摘要）。

## 1. 旧父端取件问题（临时仓库复现）

旧父端逻辑（仅示意，不执行）：

```powershell
$repo = (& git rev-parse --show-toplevel).Trim()
...
$doc = (& git -C $repo show ($lockedCommit + ':docs/firewall_v2_integration_candidate.md')) -join "`n"
```

- Windows PowerShell 5.1 默认控制台输出编码为 CP936 时，Git 以 UTF-8 字节输出的仓库路径被 PowerShell 原生 stdout 解码成错误路径；随后旧逻辑把错误路径再次作为 `git -C $repo` 参数，Git 退出码 128、stdout 为空。
- 旧逻辑未分开检查 Git 退出码；块正则匹配空文本得到 0 块，最终仅抛出 `locked_document_invalid`，掩盖了 Git 取件失败。
- 使用临时 Git 仓库和无害文本（四个路径形态，不输出真实路径）对照结果：

| 路径形态（标签） | 默认 CP936：rev/show 退出码 | 默认块数 | 每进程 UTF8：show 退出码/块数 | 原始 path 字节 UTF-8 解码匹配 | 原始 path 字节 CP936 严格解码匹配 | 原始 `git show` 字节/块数 |
|---|---|---|---|---|---|
| 纯英文 | 0 / 0 | 3 | 0 / 3 | 是 | 是 | 134 / 3 |
| 中文 | 0 / 128 | 0 | 0 / 3 | 是 | 否 | 134 / 3 |
| 空格 | 0 / 0 | 3 | 0 / 3 | 是 | 是 | 134 / 3 |
| 单引号 | 0 / 0 | 3 | 0 / 3 | 是 | 是 | 134 / 3 |

- 结论：故障点是 PowerShell 对 Git 输出路径的**二次解码并回传 `-C` 参数**，不是 Git 对象缺失或无害块内容解析（原始 `git show` 字节与块解析均正常）；原始字节应只按 UTF-8 解码一次，且不得把 Git 输出路径再作为参数。临时仓库已清理；未改用户目录名、系统代码页或全局 Git 设置。

## 2. 最小父端修正差异草案（仅示意，不落地真实入口）

```diff
- $repo = (& git rev-parse --show-toplevel).Trim()
- ...
- $lockedCommit = '<LOCKED_COMMIT>'
- $expectedBodySha256 = '<MAIN_BODY_SHA256>'
- $doc = (& git -C $repo show ($lockedCommit + ':docs/firewall_v2_integration_candidate.md')) -join "`n"
- $blocks = [regex]::Matches($doc, '(?s)```powershell\r?\n(.*?)\r?\n```')
+ # 普通权限父端先调用离线 Python 预检（独立只读，不生成启动命令）：
+ # verify_locked_candidate(repo_root) 使用参数列表与已知仓库目录 cwd：
+ #   ["git", "cat-file", "blob",
+ #    "9ea8f021959a3f12c2cd2df6e1cfb45e7fb3e344:docs/firewall_v2_integration_candidate.md"]
+ # 校验返回码、原始字节全文 SHA256、严格 UTF-8 解码、恰好三块、LF/Trim 后各块 SHA256。
+ # 任何不符返回固定失败状态并停止；仅成功返回状态与长度/摘要。
+ # 预检成功后再生成全新随机 32 位小写十六进制编号并独占登记尝试记录；
+ # 登记失败立即停止、不覆盖既有登记；已登记后失败/取消不删除记录、不复用编号。
+ # 临执行复核 STOP/信箱后再请求用户本人在场确认一次 UAC；
+ # 父端等待同一子进程并使用实际退出码得到 v2 提示，不重试。
```

- 实际离线实现位于 `tools/firewall_v2_preflight.py`；双解码/换源防护要点：
  1. Git 只通过 Python `subprocess.run` 参数列表调用，`cwd` 使用已知仓库根目录，二进制 `stdout` 直接取原始字节；不使用 `git rev-parse` 输出路径再作 `-C`，不让 PowerShell 原生 stdout 再次解码路径或正文。
  2. 原始字节先核对返回码与全文 SHA256，再严格 UTF-8 解码一次（拒绝 BOM），再核对恰好三块并归一 LF/Trim 后逐块校验 SHA256/长度；错误只返回固定状态，不回显正文、路径、stderr，不退回 HEAD 或工作树。
  3. 校验后不得换源：未来父端若需要主块文本构造执行内容，必须从**同一份已校验原始字节**在内存中提取并只解码一次，不再次调用 `git show`、不读取工作树/HEAD 覆盖；若任何环节失败或重试，禁止复用原尝试编号。
  4. 尝试登记顺序：锁定 Git 对象预检通过 → 全新随机编号 → 独占创建本地记录（`open(..., "x")`/`CreateNew` 语义；失败即停止且不触碰既有文件）→ 临执行复核 STOP/信箱 → 一次用户在场 UAC → 等待同一进程。已登记后任何失败/取消/不确定均保留记录且不复用编号。

## 3. 信箱暂停检查适配与登记编号交接方案（R-004-55 补充）

- **通用信箱行为保持不变**：`tools/mailbox.py` 的 `git`/`read` 仅增加可选 `root=None` 关键字参数（默认仍为项目 `ROOT`），`check`/`ack`/`wait` 行为与输出保持原样；专用检查复用其 Git 命令封装与信箱文件路径常量，不调用、也不把通用检查退出码/`None`/无新指令当作许可。
- **专用检查**：`mailbox_clearance_check(repo_dir, expected_request, expected_sequence, expected_instruction_sha256, *, timeout=20)` 与 `make_mailbox_stop_check(...)`：
  1. 仅执行一次成功 `git fetch` 更新 `refs/remotes/origin/main`，记录该次远端 main 提交号，并只从该同一提交读取 `communication/STOP.md` 树项、`communication/STATUS.json` 与 `communication/TO_DEEPSEEK.md`；不做真实轮询。
  2. 仅当以下全部成立时返回严格布尔 `False`（允许继续）：STOP 不存在；STATUS 为字典且 `request` 等于预期；`state == "active"`；`received` 为严格整数且等于本次预期已领序号；`holds` 字段存在且为严格空列表 `[]`；TO_DEEPSEEK 首行匹配 `# <序号> <请求号>` 且序号与请求号都精确等于预期；正文非空且 UTF-8 内容 SHA256 等于领取时版本摘要。任意条件不成立、解析异常、同步失败或超时均返回严格布尔 `True`（默认停止）。
  3. **领取时版本摘要与回执接线（R-004-56）**：沿用现有通用 `acknowledge` 生成的本机回执 `<repo_dir>/.pilot-local/receipts/<序号>.txt`（内容 `<请求号> <来源提交号>\n`，兼容 Windows 换行），不改通用 `check`/`ack` 协议。`receipt_clearance_check(repo_dir, expected_request, expected_sequence, *, timeout=20)`（及闭包 `make_receipt_mailbox_stop_check(...)`）读取该回执并按预期序号/请求严格校验格式；仅执行一次成功 `git fetch` 得到本次远端 main 提交，再校验回执来源提交对象存在且属于该 main 历史（`merge-base --is-ancestor`），随后从**来源提交**读取 `STATUS.json` 与 `TO_DEEPSEEK.md`：要求来源 STATUS 请求号匹配、领取前 `received` 严格为 `expected_sequence - 1`、状态为 `waiting`/`active`、对应指令头序号与请求号匹配且正文非空，并从该来源提交的指令原文计算 SHA256；不得从当前 main 或工作树反推预期摘要。同一远端 main 快照继续按原规则核对 STOP 不存在、`request` 匹配、`state == "active"`、`received == expected_sequence`、`holds` 严格空列表、指令头序号/请求号匹配，且当前正文 SHA256 等于来源提交摘要；任一条件失败、回执缺失/格式错误、来源对象缺失/非祖先、重复键/非法 JSON 数值、同步失败或超时均返回严格布尔 `True`（默认停止），仅全部成立返回严格 `False`。低层 `mailbox_clearance_check(... expected_instruction_sha256)` 保留供显式摘要核对与既有回归使用；实际父端接线应使用回执来源版检查，确保预期摘要来自领取来源提交。
- **登记编号交接**：`run_parent_preflight` 单一流程为：预检单次读取校验成功 → 生成全新编号并独占登记 → 调用专用信箱 `stop_check`（只有严格 `False` 放行；任意真值、`None`/数字/空值/异常均停止且保留已登记记录）→ 调用无害模拟终点 `endpoint(candidate, attempt_id)`。终点收到的 `attempt_id` 就是同一次已登记编号，记录文件、未来规则名/命令构造等必须使用该参数，**不得重新调用 `new_attempt_id()`**；若后续阶段失败，记录保留且该编号不可复用。本批仍不生成或执行真实启动命令，终点仅是无害内存回调。
- **测试隔离**：仅在临时本地 origin + 临时本地克隆 + 虚构回执 + 合成终点中验证正常/新增 STOP/同序号正文变化/旧指令/新指令/切换请求/非 active/hold/重复键/非法数值/同步失败/超时/缺失或错误回执/来源对象缺失或非祖先/无关新提交/登记后暂停；并用真实通用 `acknowledge` 在临时克隆生成的回执跑通模拟闭环。绝不对当前真实信箱制造放行条件、不输出记录/正文/路径/凭据。

## 4. 未纳入/未验证条件

- 本草案未修改旧候选原件 `docs/firewall_v2_integration_candidate.md`、锁定文档或真实执行入口；未生成启动命令、未执行任何真实防火墙或 UAC 操作。
- 临时仓库复现仅覆盖普通权限、无害文本与路径形态；真实提权启动、Windows 任务环境、双存储审计与网络隔离仍未验证。
- 后续真实验证须 Codex 另行审查本修正、重新锁定版本/脚本并取得用户新的明确授权；R-004-52 保持 blocked，不重领/不重试，R-004-40 hold 保留。
