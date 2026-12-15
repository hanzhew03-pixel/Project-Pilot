# 027 · v2 父端 prepare_once Windows 复测与双进程/真实回执验收（R-004-57 checkpoint 1）

- **日期**：2026-12-16
- **任务**：Codex 指令 66（R-004-57；仅 Windows 普通权限离线验证，临时仓库/虚构回执/无害内存回调）
- **基线提交**：`576680a10edcd866e6d631ea8b96a8e54c65fdeb`
- **测试提交**：`80735c02fa1468e1efc4b428c156e519c8f9989c`
- **测试文件摘要**：`tests/test_firewall_v2_parent.py` 13424 字节 SHA256 `661b2a43d9e3806e6d7718e6cbe39b1f0886ff1edd02bbbe2b54ffc2bb290d2f`；`tests/test_firewall_v2_preflight.py` 63199 字节 `38fc2c48771e9c6f1c326c14e2c2f1cfc3fafc61f0fb96f70916c5ec5958900a`。
- **范围**：仅新增/运行离线测试；未改生产工具、锁定候选或锁定文档；未使用真实运行入口；未接入或启动提权流程、未运行第 61 条父块或主块、未读改真实登记或受保护记录、未查改防火墙、未重试/恢复、未部署、未启动游戏或专服、未采集/训练；R-004-40 暂停与 R-004-52 阻塞保留。

## 1. 基准四项摘要核对

按指令所在提交 `576680a...` 的原始 Git blob 计算，四项摘要全部一致：

- `tools/firewall_v2_parent.py`：`e3b21ee5...`
- `tools/firewall_v2_preflight.py`：`92919e17...`
- `tools/mailbox.py`：`ca9b45e0...`
- 已校验主块（LF、Trim、UTF-8）：`f3a0665b...`

## 2. Windows 复测结果

- 初次复测 `test_firewall_v2_parent`、`test_firewall_v2_preflight`、`test_mailbox`：**41/41 通过**。
- 加入本次新增验收测试后复测三模块：**44/44 通过**（约 68 秒，无弹窗）：
  - `test_firewall_v2_parent` 8/8（原 5 + 新 3）；
  - `test_firewall_v2_preflight` 24/24；
  - `test_mailbox` 12/12。
- 按指令未重复其余分类测试；未发现 `tools/firewall_v2_parent.py` 或现有实现需修正的问题。

## 3. 新增验收覆盖与差异

仅修改测试文件，未改生产代码、锁定候选或锁定文档；`tests/test_firewall_v2_preflight.py` 仅给既有测试夹具增加可选 `source_files` 参数（默认行为不变）。新增三项测试：

1. **两个独立 Python 进程共享同一临时登记目录和序号**：启动两个独立 `python` 子进程并发调用 `parent.prepare_once`；结果恰好一个 `offline_review_complete`、一个 `sequence_reserved`，模拟终点仅调用 1 次；登记目录保留全局指令序号文件与同一尝试编号文件且两者编号一致；结果不含编号或路径。
2. **真实通用 ack 回执 + 中文路径临时仓库 + 真实 Git 读取**：在临时远程/临时克隆（路径含中文、空格、单引号）用真实通用 `inspect/acknowledge` 生成回执；以锁定原文的临时提交提供对象，测试中只替换临时提交号为该提交（不模拟 `_read_locked_blob` 返回），仅用包装计数器确认真实 Git 主块只读取 1 次；`prepare_once` 返回 `offline_review_complete` 且摘要与预期主块哈希一致，内存回调收到同一不可变主块与同一登记编号，结果与 stdout/stderr 不回显正文、编号、路径或凭据。
3. **暂停后不重开**：相同真实 ack/中文临时仓库/真实 Git 读取条件下，远端 STOP 使 `prepare_once` 返回 `stopped`，回调未调用但保留同一编号的两份登记记录；再次以同序号调用返回 `sequence_reserved`，回调仍未调用，既有登记文件字节不变。

## 4. 结论与保留边界

- Windows 复测及新增双进程/真实回执验收全部通过，未发现需修复差异，可收尾等待 Codex 审核。
- 旧父端未替换、真实启动/UAC/防火墙/受保护记录/双存储审计/隔离均未验证；R-004-40 hold 保留，R-004-52 保持 blocked、不重领不重试、不重用旧编号；未做任何真实操作。
