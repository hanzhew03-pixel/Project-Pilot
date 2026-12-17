# 051 · 基础复现独立收尾（R-004-76，checkpoint 2）

- **日期**：2026-12-18
- **任务**：按 `communication/BASELINE_CLOSE.md`（R-004-76 完成 050 后的独立收尾计划）执行一次；checkpoint 2（active→done），`received` 保持 90，`holds=["R-004-40","R-004-60"]` 保留。
- **边界**：仅仓库外新建本地空目录保存权重/日志（本机临时目录，未提交）；普通权限、已有 Python 3.11.9 + NumPy 2.4.6、CPU 单进程，当前进程环境 `OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=OMP_NUM_THREADS=1`；每条命令 ≤60 秒、每项一次、训练上限 1200 步、不覆盖/不调参/不安装/不重试选优；未启动游戏、专服、控制、宏、采集或真实训练以外的操作；未改系统、网络、部署或真实归档。按用户直接指示，本批不发送 Codex 完成提醒，不新增轮询或后台任务。

## 1. 版本、锁定核对与本地目录

- 当前提交 `1bb086f`（在锁定基线 `956c676caf08ad2691b22bb9ddd78e6ee75eac65` 之后仅新增了 050 的复测代码 `tools/parkour_sensitivity.py`、报告 050/文档与 051 交接；`git diff --name-status 956c676 -- tools tests` 仅显示 `A tools/parkour_sensitivity.py`）。锁定的 BC1/BC2/BC3 代码与对应测试相对 `956c676` 无差异，未回退工作树。
- 新建仓库外空目录（为空，位于本机临时目录）保存 `bc1.npz`、`bc2.npz`、`bc3.npz`；原始训练输出/权重仅本地，不提交仓库。
- 运行前已核对：远端 main 同步、`communication/STOP.md` 不存在、两项 holds 保留、R-004-76 active、报告 050 已推送；未发现新指令。

## 2. 命令与实际结果（均为 Windows 本机实际执行）

| 命令（权重路径为本地绝对路径） | 退出码 | 进程耗时 | 结果摘要 |
|---|---:|---:|---|
| `python -B -m unittest tests.test_speed_bonus tests.test_ravine` | 0 | 1.295 s | **12/12 通过**（测试内部 1.175 s） |
| `python -B -m tools.parkour_bc <dir>/bc1.npz` | 0 | 1.228 s | 样本 **2306**、参数 **3176**；第 400/800/1200 步 batch_loss `0.0942298084759823 / 0.045773834239890156 / 0.021582841719098612`；dev `finished=4/4, gates=20, ticks=[496,496,496,496]`；写 `bc1.npz` 26882 字节 |
| `python -B -m tools.parkour_bc <dir>/bc1.npz --evaluate` | 0 | 4.760 s | `guide`: **24/24** 完赛、gates 120、ticks 487–496；`student`: **24/24** 完赛、gates 120、ticks 493–499；stress 6 组（20/10 Hz × g735/750/765）均 **18/18**，合计 **108/108** |
| `python -B -m tools.parkour_bc2 <dir>/bc1.npz <dir>/bc2.npz` | 0 | 7.110 s | 样本 **22785**；第 400/800/1200 步 loss `0.018756487211358436 / 0.0057970385949522064 / 0.01737414276115631`；写 `bc2.npz` 26882 字节；BC1 权重哈希未变 |
| `python -B -m tools.long_course blind --paced --checkpoint <dir>/bc2.npz` | 0 | 7.185 s | 12 条（seeds 300–303 × 3 起始）全部 `finish`、`gates=12`、`errors=0`；ticks 1873–1905（31.217–31.750 s，均值 31.554 s）；按 seed 范围：300 1893–1899、301 1873–1879、302 1898–1904、303 1902–1905 |
| `python -B -m tools.ravine_bc <dir>/bc3.npz --train` | 0 | 12.793 s | 样本 **7456**；第 400/800/1200 步 loss `0.1948006316714023 / 0.06543860818168756 / 0.03197813397714379`；随后同命令默认评估：side -1/1 均 `('finish',(2,3,4),1241,0)`，extension -30/0/60 各 **8/8 clean**（24/24）；写 `bc3.npz` 28418 字节 |
| `python -B -m tools.ravine_bc <dir>/bc3.npz` | 0 | 7.308 s | side -1/1 均 `('finish',(2,3,4),1241,0)`；extension -30/0/60 各 **8/8 clean**（24/24） |

- 本机生成权重（仅本地，不提交）：

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| `bc1.npz` | 26882 | `447ba828b02b2b3ea4087b35feabe570968affd2326aa6885e46f0e7b52750da` |
| `bc2.npz` | 26882 | `5cf58cbd4ef61d802aa63868d10b2deba5d9f7acfd62d92169fb567c459509a4` |
| `bc3.npz` | 28418 | `535620cf6dc135a47856c263351a71dc0cd553895d3d1a1abe88518e15594ef4` |

- 观察：本机损失、样本数、通过数与 `SESSION_HANDOFF.md`/`docs/HEADLESS_SIM.md` 中的训练记录一致；本机权重哈希与交接表列出的云端 BC1/BC3 哈希（`057ab8d5...`、`68df398e...`）不同，原因未排查（不据此判断正确性或选优）；本机实际字节/哈希已如实记录。

## 3. 首次异常与处理、未做项

- **首次 BC1 保存异常（保留）**：第一次执行 BC1 训练命令时，训练完成 1200 步并打印相同的三步损失，但在保存检查点时因本地编排脚本的目录登记文件以 ASCII 保存，临时目录用户名变成 `?`，Python 报 `OSError: [Errno 22] Invalid argument`，退出码 1（1.307 s），**没有生成权重文件**。修正本地目录传递方式（直接使用实际存在的目录，不修改任何锁定代码/训练逻辑/超参/种子/评估口径）后重新执行同一 BC1 命令一次，得到上表结果；两次打印的 400/800/1200 步损失完全一致。该首次异常保留在此，供审核判断；其余命令均一次成功。
- 未出现非有限损失、超时、样本数不符或“掉速” errors（BC2 blind 全 0、BC3 全 0）；没有覆盖已有权重、没有重试选优、没有安装/修改环境、没有实机、采集、外网对战、系统改动或后台循环。
- 未做项：未在 Linux/云端复跑对照；未重新训练/调参/融合 BC1–BC3；未验证新布局泛化、真实游戏物理或天使城；未发送 Codex 提醒（用户直接指示）；阶段收尾仅留 GitHub 回报，等待用户手动复核。

## 4. 结论与收尾

- R-004-76 的 90 与 BASELINE_CLOSE 两批已完成：050 复测/敏感性通过；051 锁定基线标准库测试 **12/12**，BC1 训练/evaluate、BC2 训练/blind paced、BC3 train/evaluate 全部按计划完成并通过本地验证（BC1 stress 108/108、12/12 blind、24/24 extension、1241 步两侧默认评估）；脚本 guide 与学生差异与记录已列于上表。权重与原始输出留在本机，仓库仅提交脱敏报告 051 和必要交接；两项 holds 保留；R-004-76 状态 done（checkpoint 2）。
