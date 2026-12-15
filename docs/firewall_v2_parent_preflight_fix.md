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

## 3. 未纳入/未验证条件

- 本草案未修改旧候选原件 `docs/firewall_v2_integration_candidate.md`、锁定文档或真实执行入口；未生成启动命令、未执行任何真实防火墙或 UAC 操作。
- 临时仓库复现仅覆盖普通权限、无害文本与路径形态；真实提权启动、Windows 任务环境、双存储审计与网络隔离仍未验证。
- 后续真实验证须 Codex 另行审查本修正、重新锁定版本/脚本并取得用户新的明确授权；R-004-52 保持 blocked，不重领/不重试，R-004-40 hold 保留。
