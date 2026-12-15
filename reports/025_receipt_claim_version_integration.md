# 025 · 领取回执到离线预检的版本接线（R-004-56 checkpoint 1）

- **日期**：2026-12-16
- **任务**：Codex 指令 65（R-004-56，仅离线预检工具回执来源版本接线；不执行真实操作）
- **实现提交**：`8e3fa047eaa4268a7922c0a2cbecb31ae48ad49b`
- **实现文件摘要**：`tools/firewall_v2_preflight.py` 16406 字节 SHA256 `d182f471da93e26a2969b012d622f968edfa2cca545b53b5a6d4fad1b2848d24`；`tests/test_firewall_v2_preflight.py` 63144 字节 `44b786ab68cb89c382bcb25ec3768ea4ba0bcaf27606761975a830649498a89d`；`docs/firewall_v2_parent_preflight_fix.md` 9660 字节 `cb940877eac2417d075ed7463a434fcd75cb8717f89197aefa60232a11ac8062`。
- **范围**：仅离线工具、测试与文档；仅使用临时本地 Git origin、临时克隆、虚构回执与无害模拟终点；未对真实信箱制造放行条件；未读改真实回执/登记（正常协议领取除外）、未改锁定候选/锁定文档；未运行第 61 条父块或主块、未生成执行命令、未提权、未查询或修改真实防火墙、未重试/恢复、未部署、未启动游戏或专服、未采集/训练；R-004-40 hold 保留；R-004-52 保持 blocked。

## 1. Codex 修正合并与 Windows 复测

- 合并 `b2761e7`：专用状态解析拒绝重复键覆盖（`object_pairs_hook`）与非法 JSON 数值（`parse_constant` 拒绝 `NaN` 等）；新增回归。
- Windows 复测更新后的 `test_firewall_v2_preflight`：**21/21 通过**；本次回执接线完成后复测：**24/24 通过**（约 44 秒）。
- Windows 全套跟踪测试：**27 个模块、311/311 通过**（约 238 秒，无弹窗）。`tests.test_mailbox` 12/12 通过（通用 `check/ack/wait` 行为未变）。

## 2. 本次变更（领取回执到预检版本摘要）

`tools/firewall_v2_preflight.py`：

- 保留既有低层 `mailbox_clearance_check(... expected_instruction_sha256)` 与 `make_mailbox_stop_check(...)` 供显式摘要核对及既有回归；将状态解析/指令头解析/单次 fetch 与快照核对抽成内部共用流程。
- 新增 `receipt_clearance_check(repo_dir, expected_request, expected_sequence, *, timeout=20)` 与 `make_receipt_mailbox_stop_check(...)`：
  1. 读取本机现有回执 `repo_dir/.pilot-local/receipts/<expected_sequence>.txt`，兼容 Windows CRLF 换行；严格核对为 `<expected_request> <40位小写来源提交号>` 单行格式；缺失、格式错误、请求不符、非法提交号均默认停止。
  2. 仅执行一次成功 `git fetch` 得到本次远端 `origin/main` 提交号；核对回执来源提交对象存在且类型为 commit，并且是该次同步 main 提交的祖先（`merge-base --is-ancestor`）；来源对象缺失或非祖先默认停止。
  3. 从**回执来源提交**读取 `communication/STATUS.json` 与 `communication/TO_DEEPSEEK.md`：要求来源 STATUS 请求号匹配、领取前 `received` 严格整数等于 `expected_sequence - 1`、状态为 `waiting`/`active`、对应指令头 `# <序号> <请求号>` 序号与请求号匹配且正文非空；从来源提交的指令原文计算 UTF-8 SHA256 作为领取时版本摘要。**预期摘要不从当前 main 或工作树反推。**
  4. 从同一次 fetch 固定的当前远端 main 提交核对 STOP 不存在、STATUS（严格无重复键/非法数值）请求匹配、`state == "active"`、`received` 严格整数等于预期已领序号、`holds` 存在且严格空列表、指令头序号/请求号匹配、正文非空，且当前正文 SHA256 等于来源提交摘要。
  5. 仅全部成立返回严格布尔 `False`；其余任何情况（包括缺失/错误回执、来源对象缺失/非祖先、领取后同序号改文、STOP、hold、重复键、非法数值、同步失败、超时、异常）均返回严格布尔 `True`（默认停止）；函数不输出原文、路径、记录或凭据。
- 保持 `run_parent_preflight` 的锁定候选单次读取、不可变内容交接与同一已登记编号不变：仍以 `endpoint(candidate, attempt_id)` 传递同一次已登记编号，登记后暂停/失败保留记录且禁止复用。
- `docs/firewall_v2_parent_preflight_fix.md` §3 已更新为回执来源版检查与整合说明。

## 3. 测试覆盖（`tests/test_firewall_v2_preflight.py`）

新增 3 项回执接线测试（总计 24 项通过）：

- **真实通用 ack 模拟闭环**：在临时远程与临时克隆中运行真实 `mailbox.inspect`/`mailbox.acknowledge` 生成回执（不触碰真实工作副本）；随后在临时远程提交 ack 后 active 快照，`receipt_clearance_check` 严格返回 `False` 且无 stdout/stderr；再以模拟预检成功运行 `run_parent_preflight`，终点到达且收到同一已登记编号，记录编号一致，返回摘要不含临时路径/正文。
- **回执与来源校验停止**：缺失回执、请求不符、无结尾换行、多行、双空格、非法十六进制、来源对象缺失、来源提交非祖先（悬空 commit）、来源领取前 received 不符、来源指令头序号不符、来源状态非法、来源 STATUS 重复键均严格返回 `True`。
- **领取后变化与暂停闭环**：正常回执通过；临时远程出现无关新提交后仍通过；领取后同序号指令正文改动后停止；STOP、hold、非 active、当前 STATUS 重复键、NaN 非法数值均停止；来源远端失效时 `run_parent_preflight` 返回 `stopped`，终点未调用、登记记录保留且编号一致；Git 超时严格返回 `True`。

## 4. 仍需审查与未验证事项

- 真实邮箱/真实本机回执到实际父端进程的接线仍需 Codex 审查；通用 `check/ack` 协议未改动，真实网络超时/并发更新与领取时版本摘要语义仍需实测确认。
- 锁定候选父端块真实启动构造、真实 UAC/提权、防火墙、受保护记录、双存储审计与网络隔离仍未验证；本批未生成或执行真实启动命令。
- R-004-52 保持 blocked，不重领不重试、不重用旧编号；R-004-40 hold 保留；任何真实验证须 Codex 另行审查、重新锁定与用户重新授权，不自动推进；未部署、未启动游戏或专服、未采集/训练。
