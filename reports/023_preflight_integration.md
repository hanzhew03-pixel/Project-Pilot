# 023 · 普通权限父端预检单次读取接入版本与不可变内存交接（R-004-54 checkpoint 1）

- **日期**：2026-12-15
- **任务**：Codex 指令 63（R-004-54，仅普通权限离线父端预检接入版本；不执行真实操作）
- **实现提交**：`8c06797b18e783b22ba7a76e4d7fa8dd9c17b01b`
- **实现文件摘要**：`tools/firewall_v2_preflight.py` 9507 字节 SHA256 `d5ccbbbdd894ce1a074106437e6c630f796b22a260ab76b9ce8fd5ca9e88ce02`；`tests/test_firewall_v2_preflight.py` 33994 字节 SHA256 `6ed54c8fe25364c0d071b462f196fc0221694748164db06f376e1ec64bfec64e`。
- **范围**：仅离线工具、代数测试与文档；原锁定候选 `docs/firewall_v2_integration_candidate.md` 与锁定文档未改；未运行第 61 条父块或主块、未重用旧编号、未触碰真实登记或受保护记录；未提权、未查询或修改真实防火墙、未恢复/重试、未部署、未启动游戏或专服、未采集/训练；R-004-40 hold 保留；R-004-52 保持 blocked。

## 1. 已合并 Codex 修正与 Windows 复测

- 已快进合并 `c362f00`（登记编号/锁定提交冲突校验、编码后才创建文件、`xb` 写入/flush/fsync、同步失败保留已占编号测试）。
- Windows 实际仓库复测更新后的 `tests.test_firewall_v2_preflight`：**10/10 通过**（含 Codex 新增 2 项登记身份/同步失败测试，以及 Windows 中文路径旧逻辑对照）。
- 在本次接入修改后复测：**14/14 通过**（约 5 秒）。
- Windows 全套跟踪测试：**27 个跟踪模块、301/301 通过**（约 182 秒，无弹窗）。

## 2. 本次变更（内部单次读取与不可变内容）

`tools/firewall_v2_preflight.py` 在保留公开 CLI 固定摘要输出的前提下：

1. **不可变内部内容对象**：新增冻结 dataclass `_VerifiedBlock` / `_VerifiedCandidate`（`raw_blob` bytes、`blocks` tuple、固定摘要；repr 不包含正文）。`_verify_raw_candidate` 单次完成全文/编码/三块校验并构造该对象；`verify_candidate_blob` 与公开 `verify_locked_candidate` 仍只返回固定状态与长度/摘要，CLI 不输出正文或路径。
2. **内部单次读取流程**：`_load_verified_candidate` 只调用一次 `_read_locked_blob`（固定 `git cat-file blob`、已知仓库 cwd、二进制 stdout），返回 `(immutable candidate, summary)` 或固定失败；不会为后续再次取第二份正文。
3. **父端接入版本 `run_parent_preflight(repo_dir, attempts_dir, endpoint, *, stop_check, attempt_id_factory=None)`**：
   - 顺序：校验回调 → 单次读取并校验 → 预检失败立即返回固定状态（不生成编号、不登记、不检查 STOP、不调用终点）→ 生成全新 32 位小写十六进制编号 → `register_attempt_exclusive` 独占登记（绑定 `attempt_id`、`locked_commit`、`full_sha256` 与流程标记；登记失败返回 `already_exists`/`write_failed` 等且不调用终点）→ 调用 `stop_check`（真值或异常均返回 `stopped`，保留已登记记录，不调用终点）→ 调用无害 `endpoint(candidate)`，传入**同一份不可变内存对象**；`endpoint` 异常返回 `endpoint_failed`，保留记录并阻止同编号复用；成功仅返回固定状态 `preflight_endpoint_reached` 与总长度/摘要/块长度与摘要。
   - 本批仅以无害 Python 回调终点替代实际启动；**不生成任何真实启动命令、不向子进程传递或执行脚本、不调用 PowerShell/UAC**；后续真实接入仍需单独审查。

## 3. 测试覆盖（`tests/test_firewall_v2_preflight.py`）

新增 4 项父端接入测试（总 14 项全通过）：

- **单次读取与不可变同源**：包装 `subprocess.run` 计数，整个流程从读取到终点仅调用 1 次 Git；终点收到的 `_VerifiedCandidate` 与原始锁定字节/主块哈希一致；在验证后由 `stop_check`/`endpoint` 回调修改临时仓库工作树，终点仍为原始内容；对象属性/块不可赋值且 repr 不含正文；登记记录绑定编号/锁定提交/尝试状态。
- **模拟下一次 Git 不同内容不换源**：mock 第一次返回锁定正文、第二次返回不同内容，流程只消费第一次（调用计数 1），终点仍为锁定内容与主块哈希。
- **预检失败禁止继续**：Git 非零退出与哈希不符时返回相应固定状态；编号生成器、STOP 检查与终点均未被调用，临时 attempts 目录为空且无敏感泄露。
- **重复编号、落盘失败、STOP 与终点失败**：
  - 既有重复编号哨兵文件保持不变，终点未调用；
  - STOP 为真与 STOP 检查异常均返回 `stopped`，保留记录且终点未调用；
  - 缺失 attempts 目录返回 `write_failed`，不创建目录、终点未调用；
  - fsync 失败返回 `write_failed`，已占编号文件保留，同编号再次调用返回 `already_exists` 且终点未调用；
  - 模拟终点异常返回 `endpoint_failed`，记录保留且同编号复用被拒绝。
- **路径复测**：既有四类路径（纯英文/中文/空格/单引号）临时仓库测试同时验证旧 PowerShell 取件对照、新 `verify_locked_candidate` 与 `run_parent_preflight` 接入流程，全部通过（Windows 中文路径已复测）；真实仓库 CLI 输出保持固定摘要（`status=ok`、42271 字节、三块哈希一致），无路径/正文/stderr。

## 4. 仍需审查事项与限制

- 本批只是可审查的离线父端预检接入版本；尚未修改锁定候选的父端块，也未接入真实 PowerShell/UAC 启动；`endpoint` 仅为无害模拟终点，真实启动构造、STOP/信箱检查回调的实际远程实现、单次读取内容向真实命令构造的交接均待 Codex 审查。
- R-004-52 仍保持 blocked，不重新领取、不重试、不重用旧编号；旧候选原件与锁定文档未改；真实登记与受保护记录未触碰。
- 真实提权、真实防火墙查询/改动、受保护记录读取、双存储审计与网络隔离仍未验证；后续真实验证须 Codex 重新审查、锁定与用户重新授权，R-004-40 hold 保留。
- 未部署、未启动游戏或专服、未读取真实游戏日志、未采集/训练。
