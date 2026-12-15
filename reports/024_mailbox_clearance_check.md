# 024 · 离线预检信箱暂停检查适配与登记编号交接（R-004-55 checkpoint 1）

- **日期**：2026-12-15
- **任务**：Codex 指令 64（R-004-55，仅离线预检工具信箱暂停检查适配，使用临时本地 origin 与无害模拟终点）
- **实现提交**：`b0d76b55f4a601c906df35f495dc505f3cafc08f`
- **实现文件摘要**：`tools/mailbox.py` 6073 字节 SHA256 `34aabe9bdb5b09bea9d68e20727df54c29ddab3701dd5e42385f68e09f245acc`；`tools/firewall_v2_preflight.py` 12703 字节 `03a43fabfeeb028bf69874107f8757951c20a597ec4efbb192ddf60d24c2fef2`；`tests/test_firewall_v2_preflight.py` 46516 字节 `c2b09dc5c20fff86292a7ef5beafab703f56127ecb9ed5b1cb201bd1e8be450b`；`docs/firewall_v2_parent_preflight_fix.md` 8145 字节 `a5e344d1d99b65da33fb0a0b63f09fdcc6d00ef50dd911f5d310b621d949f786`。
- **范围**：仅离线工具、测试与文档；原锁定候选/锁定文档未改；未运行第 61 条父块或主块、未重用旧编号、未触碰真实登记或受保护记录；未对真实信箱制造放行条件；未提权、未查询或修改真实防火墙、未恢复/重试、未部署、未启动游戏或专服、未采集/训练；R-004-40 hold 保留；R-004-52 保持 blocked。

## 1. 已合并 Codex 修正与 Windows 复测

- 已快进合并 `c372846`：`run_parent_preflight` 现在只有 `stop_check()` 严格返回布尔 `False` 才放行，`None`、`0`、`1`、`2`、空字符串、空列表、空字典、`True` 均停止并保留登记记录。
- Windows 复测更新后的 `tests.test_firewall_v2_preflight`：**15/15 通过**（含 Codex 新增显式 False 回归）。

## 2. 信箱暂停检查适配（通用行为保持不变）

- **`tools/mailbox.py`**：`git`/`read` 仅增加可选关键字 `root=None`（默认仍为项目 `ROOT`），供复用现有 Git 信箱读取能力在临时本地仓库中读取；`check`/`ack`/`wait` 通用 CLI 与行为保持原样，现有 `tests.test_mailbox` 全部通过。
- **`tools/firewall_v2_preflight.py`** 新增：
  - `mailbox_clearance_check(repo_dir, expected_request, expected_sequence, expected_instruction_sha256, *, timeout=20)`：仅执行一次 `git fetch` 成功后固定同一远端 main 提交号，并从该同一提交读取 STOP 树项、`STATUS.json` 与 `TO_DEEPSEEK.md`。仅当全部成立时返回严格布尔 `False`：STOP 不存在；STATUS 为字典、`request` 等于预期；`state == "active"`；`received` 为严格整数且等于预期已领序号；`holds` 字段存在且严格空列表；TO_DEEPSEEK 首行严格匹配 `# <序号> <请求号>` 且序号与请求号都等于预期；正文非空且 UTF-8 SHA256 等于领取时版本摘要。其余任何情况（含非严格类型、异常、同步失败、超时、解析失败）均返回严格布尔 `True`，默认停止。
  - 不调用通用 `poll`/`inspect`，不把其退出码、`None` 或“无新指令”当许可；函数仅返回 bool，不打印或回显记录、正文、路径、凭据。
  - `make_mailbox_stop_check(...)` 返回闭包，供 `run_parent_preflight` 的 `stop_check` 使用。
- **登记编号交接**：`run_parent_preflight` 调用无害模拟终点改为 `endpoint(candidate, attempt_id)`；`attempt_id` 是本次已独占登记的同一编号。父端/未来终点必须使用该参数，不重新随机生成；登记后若 STOP/异常/终点失败，记录保留且同编号返回 `already_exists`，不得复用。相关交接方案已补入 `docs/firewall_v2_parent_preflight_fix.md` §3（含领取时版本摘要记录方式与调用顺序）。
- 本批仍不生成或执行真实启动命令，不调用 PowerShell/UAC；`endpoint` 仅为无害内存回调。

## 3. 测试覆盖（临时本地 origin + 合成流程）

- `tests/test_firewall_v2_preflight.py` 现共 **20 项通过**；与 `tests.test_mailbox` 合计 32 项通过；Windows 全套跟踪测试 **27 个模块、307/307 通过**（约 280 秒，无弹窗）。
- 新增 5 项信箱测试：
  1. 正常临时本地 origin：返回严格布尔 `False`，stdout/stderr 为空，并断言通用 `poll`/`inspect` 未被调用；非法预期参数返回严格 `True`。
  2. 异常快照全部严格 `True`：新增 STOP、同序号正文变化（旧摘要不匹配）、旧指令序号 63、新指令序号 65、received 新旧不匹配、切换请求（STATUS 请求变化与指令头请求不一致）、非 active（waiting/received/done/blocked/缺失）、holds 非空/null/字符串/字典/缺失、畸形指令头、空正文、坏 STATUS JSON。
  3. 同步失败（临时本地 origin 指向缺失远端）与超时（Git 抛 `TimeoutExpired`）均返回严格 `True`。
  4. 合成集成流程：临时本地 origin 正常放行 + mock 单次预检成功 → 终点收到同一不可变对象与同一已登记 `attempt_id`（工厂仅调用一次、记录编号一致），返回 `preflight_endpoint_reached` 仅含固定摘要，不含临时路径/正文。
  5. 登记后暂停：临时本地 origin 含 STOP → 专用检查返回 `True` → `run_parent_preflight` 返回 `stopped`，终点未调用，登记记录保留且编号与工厂生成一致。
- 所有信箱检查仅发生在临时本地 origin/临时本地克隆，不对当前真实信箱调用或制造放行条件；未输出记录、正文、路径或凭据。

## 4. 仍需审查与未验证事项

- 真实信箱与父端启动仍未见接入；专用检查的领取时版本摘要需要未来父端在 `check`/`ack` 时可靠记录并传入，真实远程超时/并发更新行为和回调接线仍待 Codex 审查。
- 未修改锁定候选/锁定文档，未生成或执行真实启动命令；真实 UAC/提权、防火墙、受保护记录、双存储审计与网络隔离仍未验证。
- R-004-52 保持 blocked，不重领不重试、不重用旧编号；R-004-40 hold 保留；任何真实验证需 Codex 另行审查、重新锁定与用户重新授权，不自动推进。
