# 022 · 普通权限 Git 取件问题复现、离线预检实现与最小父端修正草案（R-004-53 checkpoint 1）

- **日期**：2026-12-15
- **任务**：Codex 指令 62（R-004-53，仅普通权限离线修复与预检；不得执行真实验证）
- **状态**：R-004-53 离线完成（done，`holds: ["R-004-40"]` 保留）；原 R-004-52 保持 blocked，不重新领取或重试；未执行真实验证、未生成启动命令、未新增真实执行入口。
- **范围**：保留锁定文档与 `docs/firewall_v2_integration_candidate.md` 原件及候选提交 `9ea8f02` 不变；新增独立离线预检工具 `tools/firewall_v2_preflight.py`、测试 `tests/test_firewall_v2_preflight.py` 与父端修正草案 `docs/firewall_v2_parent_preflight_fix.md`；未提权、未查询/修改真实防火墙、未读取受保护记录、未恢复/重试/部署/启动游戏或专服/采集/训练。

## 1. Windows PowerShell 5.1 下旧取件逻辑复现（临时仓库、无害文本）

- 使用临时 Git 仓库与无害文本，在 `纯英文`、`中文`、`空格`、`单引号` 四类路径标签下复现旧父端取件逻辑（`git rev-parse --show-toplevel` 的 stdout 经 PowerShell 解码后作为 `git -C $repo show ...` 参数）；不输出真实路径，临时目录已清理；未修改用户目录名称、系统代码页或全局 Git 设置。
- 分离检查结果（默认隐藏窗口 PowerShell 5.1，控制台编码 CP936；每进程仅对比设置 `[Console]::OutputEncoding=UTF8`）：

| 路径标签 | Git rev 退出码 | 旧逻辑 show 退出码 | 旧逻辑块数 | 每进程 UTF8 show/块数 | 原始 path 字节 UTF8 解码匹配 | 原始 path 字节 CP936 解码匹配 |
|---|---:|---:|---:|---|---|---|
| 纯英文 | 0 | 0 | 3 | 0 / 3 | 是 | 是 |
| 中文 | 0 | 128 | 0 | 0 / 3 | 是 | 否 |
| 空格 | 0 | 0 | 3 | 0 / 3 | 是 | 是 |
| 单引号 | 0 | 0 | 3 | 0 / 3 | 是 | 是 |

- 原始 `git show` 字节解码与块解析分离：四类路径的无害内容原始字节均为 134 字节、块正则匹配 3 块；旧 PowerShell `-join "\n"` 去除末尾换行后文本长度 133（成功取件时块数仍为 3）。失败时的 0 块来自 Git stdout 为空而非块解析器问题。
- 可复现原因：Git 输出仓库路径为 UTF-8 字节，而 PowerShell 5.1 默认控制台输出编码 CP936 将其解码为错误路径；旧逻辑未检查 Git 退出码，直接把错误路径作为 `git -C` 参数，导致 Git 退出 128、`$doc` 为空、块数 0，最终只暴露 `locked_document_invalid`。每进程设置 UTF-8 输出编码后中文路径可成功，确认根因是路径的二次解码/回传，而非 Git 对象缺失或无害块内容。
- 相同临时路径形态下新 Python 预检（已知仓库目录作为 cwd、参数列表、二进制 blob）四类路径全部返回 `ok`（见第 2 节测试覆盖）。

## 2. 独立离线预检实现

- 新增 `tools/firewall_v2_preflight.py`（仅离线只读，不生成启动命令、不执行提取内容）：
  - 固定锁定提交 `9ea8f021959a3f12c2cd2df6e1cfb45e7fb3e344` 与文件 `docs/firewall_v2_integration_candidate.md`；固定全文长度 42271 字节、SHA256 `b74815e3...`；固定三块长度/哈希（父 2566 字符/2740 字节 `f515e631...`、主 16900/16900 `f3a0665b...`、恢复 9024/9024 `c603b1cb...`）。
  - `verify_locked_candidate(repo_dir)`：仅通过 Python `subprocess.run` 参数列表 `git cat-file blob <commit>:<path>`，以已知仓库目录为 `cwd`、`capture_output=True`、二进制 stdout、`shell=False`、`GIT_TERMINAL_PROMPT=0`；不读取 `git rev-parse` 输出路径，不用 `-C` 回传 Git 输出路径，不退回 HEAD/工作树。
  - 校验顺序：Git 返回码/异常 → 原始字节长度与全文 SHA256 → 严格 UTF-8 解码（拒绝 BOM）→ 恰好 3 个 PowerShell 块 → LF/Trim 后逐块长度与 SHA256。失败仅返回固定状态（`git_failed`/`hash_mismatch`/`invalid_encoding`/`block_count_invalid`/`block_mismatch`），不包含正文、路径、stderr；成功仅返回固定状态、总长度/摘要及各块长度/摘要。
  - `register_attempt_exclusive` 与 `preflight_and_register`：预检通过后才允许独占创建尝试记录（`open(..., "x")` 语义；既有文件返回 `already_exists` 且不触碰；缺失目录/写失败返回 `write_failed`）；预检失败不登记；登记失败停止；已登记编号不会因后续失败而删除，不能复用。
- 真实仓库只读验证：运行 `python tools/firewall_v2_preflight.py` 返回退出码 0，stdout 仅固定 JSON 摘要（`status: ok`、`full_bytes: 42271`、全文 SHA256 与三块长度/SHA256 均与报告 020 一致），不含路径、正文或 stderr；未运行第 61 条父块或主块。

## 3. 测试覆盖（`tests/test_firewall_v2_preflight.py`，8/8 通过）

- 真实仓库锁定对象成功 + CLI 输出脱敏检查；
- Git 非零退出（含虚构敏感 stderr/正文不回显）、子进程 OSError、临时仓库缺对象；
- 截断/哈希不符、乱码/非法 UTF-8、BOM、块数量异常（非恰好三块）、块内容哈希不符；
- 临时仓库工作树被篡改仍读取锁定 Git 对象；提交对象不同则返回 `hash_mismatch`，不退回工作树/HEAD；
- 临时目录 + 虚构编号验证登记顺序（先预检后登记）、预检失败不创建记录、同编号复用返回 `already_exists` 且原记录字节不变、独占失败不覆盖既有哨兵且不继续、全新编号可登记、非法编号/记录/缺失目录固定失败；未触碰真实既有登记；
- Windows PowerShell 5.1 下四类临时路径（中文/空格/单引号/纯英文）的旧逻辑对照与新 Python 预检全通过（通过时仅断言标签与状态，不输出真实路径）。
- Windows 全套跟踪测试：27 个跟踪模块 **295/295 通过**（约 259 秒，无弹窗）。

## 4. 最小父端修正差异草案与双解码/换源防护

- 新增文档 `docs/firewall_v2_parent_preflight_fix.md`（仅草案，未修改旧候选或锁定文档、未落地真实入口）：
  - 将父端 PowerShell 的 `git rev-parse --show-toplevel` + `git -C $repo show` 增加/替换为普通权限 Python 离线预检入口；预检通过后再生成全新随机编号并独占登记，登记失败不继续；临执行复核 STOP/信箱后由用户本人在场确认一次 UAC，父端等待同一进程，失败/取消/不确定不重试、已登记编号不复用。
  - 避免二次解码：Git 原始字节只经 Python 二进制 stdout 获取，按 UTF-8 严格解码一次；路径不由 Git 输出回传为 `-C` 参数；未来若需主块文本，只能从同一份已校验原始字节的内存表示提取，不经过 PowerShell 原生 stdout 再次解码。
  - 避免校验后换源：校验绑定固定提交/路径/字节及块哈希，不退回 HEAD/工作树；不在校验后重新调用 `git show` 或读取工作树切换内容；若必须重新读取则重新完整校验并拒绝不一致，优先单次读取单次使用。
- 旧候选原件 `docs/firewall_v2_integration_candidate.md` 与锁定文档未改动。

## 5. 未验证项与限制

- 本任务仅离线临时仓库、无害文本与合成测试；未执行真实 UAC、未查询/修改真实防火墙、未读取受保护记录、未运行旧父块/主块/恢复块。
- 真实提权启动、有效父端接入构造、双存储只读审计和网络隔离仍未验证；R-004-52 保持 blocked，旧第 61 条授权不重用；任何后续真实验证需 Codex 重新审查、锁定与用户重新授权。
- R-004-40 hold 保留；未部署、未启动游戏或专服、未读取真实游戏日志、未采集/训练。
