# 005 · 连续执行对账与交接说明（2026-12-15）

## 1. 背景与当前协作方式

- 用户先告知 Codex 暂不可用、由 OpenCode 独立推进并做好交接；随后告知 Codex 已恢复审查跟进，并要求同步 GitHub 最新 main、保留本地成果、按 D-018 连续执行、每完成一步更新 GitHub 报告。
- 现行协议以远端 `AGENTS.md`、`communication/README.md` 的 **D-018** 为准：Codex 负责总体路线、任务包、验收与纠偏；OpenCode 在批准阶段和授权范围内连续实施、测试、分批汇报与自主推进，不逐步等待审核，不调用阻塞式 `wait`。
- 安全边界不变：系统目录/权限、防火墙、系统/游戏文件、安装、提权、部署、启动游戏或专服、真实日志/策略读取、采集、训练和浏览器操作等仍需用户明确授权；重要内核调试和训练由 Codex 负责。
- 本报告原“独立接管”表述已按现行 D-018 更正；历史过程保留在 `PROGRESS.md`。

## 2. 当前项目状态

| 阶段 | 状态 | 依据 |
|---|---|---|
| Phase 0 | 已完成 | `reports/001_*.md` |
| Phase 1 | 已完成；Codex Go `9d43262`；Phase 2 获用户批准 `cbc415b` | `reports/003_northstar.md` |
| Phase 2 | 已获批准，进行中；任务 004 离线工作连续执行，目录及防火墙支线暂停 | `tasks/004_observation.md`、`reports/004_observation.md` |

### 2.1 已有离线成果

- 观测格式与校验：`docs/OBSERVATIONS.md`、`tools/check_observations.py`、`tools/observation_quality.py`。
- 时钟诊断/增量读取/日志适配/假设比较工具及对应测试。
- 服务端观测脚手架 `northstar/mods/ProjectPilot.Observation`（0.0.2 未部署）。
- 空服时钟探针 0.0.3 候选文本（`northstar/drafts/clock_probe_0.0.3/`，占位符未替换，不是可加载模组）。
- 临时阻止方案 `docs/firewall_temp_block_plan.md`（未执行）与离线/桩测试。

### 2.2 任务 004 保留阻塞与未验证前提

- R-004-40 仅保留目录及防火墙支线阻塞：固定记录目录直接父目录缺失，目标目录不可用，权限/防替换结论未知；不创建目录、不写试探文件、不改权限、不换路径。
- 临时阻止方案**从未执行**；没有创建过任何临时防火墙规则，无已知临时规则残留；原一次防火墙授权未使用且不涵盖新建系统目录。
- 真实 `AllowLocalFirewallRules` 返回类型、真实策略存储/GPO 行为、受限语言模式、UDP 37016 实际绑定范围与防火墙允许规则覆盖关系仍未实测/未确认；不能证明仅回环或公网不可达。
- 因此不部署、不启动游戏或专服、不读取真实日志、不采集、不训练。

## 3. R-004-41 指令 45 checkpoint 1 对账

### 3.1 同步与领取

- 已拉取远端 `28f9cf1`（D-018 连续实施协议与指令 45），核对新版 `AGENTS.md`、`communication/README.md`、`communication/REVIEW.md`、`STATUS.json` 与 `TO_DEEPSEEK.md`。
- 运行 `python tools/mailbox.py check R-004-41` 并 `ack R-004-41 28f9cf122bb42ff6512604ab2c457caeefde22ed`，回执提交 `c339b0b` 已推送并验证远端一致。
- 同步前本地未提交改动已备份到 `.pilot-local/pre-sync-20261215/`，旧快照在 `.pilot-local/handoff-20261215/`（均被忽略，不上传）。

### 3.2 保留的本地成果

- 新增本报告 `reports/005_handoff.md`。
- `PROJECT.md`：按报告 002/003 更正环境（Git 已安装、Titanfall 2 与 Northstar v1.31.16 已安装）与阶段状态。
- `ROADMAP.md`、`TASKS.md`、`HANDOFF.md`、`docs/README.md`：纠正过时的环境/阶段/下一步与报告索引，按 D-018 更新连续执行安排。
- 测试弹窗修复：此前在桌面运行全量测试时，多个 PowerShell/git 子进程未隐藏窗口导致反复弹出黑色控制台窗口；已立即终止后台测试。随后为 `tests/test_firewall_query_draft.py`、`tests/test_firewall_temp_block_launch.py`、`tests/test_firewall_temp_block_plan.py`、`tests/test_firewall_temp_block_ps.py`、`tests/test_mailbox.py` 的 `subprocess.run` 增加 `CREATE_NO_WINDOW`（非 Windows 回退 0），并为 PS 父子链测试中的 `Start-Process` 增加 `-WindowStyle Hidden`。
- 未跟踪的本机绑定文件（`tests/test_pilot_binding.py`、`tools/pilot_binding.py`、`tools/ego_binding_probe.mjs`）继续保留、不提交。

### 3.3 测试证据

- 修复弹窗后定向测试：`test_mailbox`、`test_firewall_temp_block_launch`、`test_firewall_temp_block_plan`、`test_firewall_query_draft` 共 **44 项通过**。
- `test_firewall_temp_block_ps` 曾启动但按用户“先暂停”终止，未完成；本轮同步后重新运行 Windows 全套跟踪测试：**17 个跟踪模块 216/216 通过**（约 131 秒，含新版信箱 `active` / `ack` / `STOP` / 不 `wait` 回归），未再弹出控制台窗口。
- 此前旧基线 213 项（discover 221 项含 8 项未提交绑定测试）与当前 216 项差异来自远端新增的 3 项新版信箱测试；本轮未单独重跑 discover。

### 3.4 本地事实与困难

- 没有已知的临时规则残留或未核实的真实系统操作；所有目录/防火墙/部署/启动/采集/训练操作均未执行。
- GitHub 网络偶发连接重置或超时：`git fetch`、`mailbox.py check/ack` 需要重试；本轮已重试成功并验证远端回执。
- 测试弹窗问题已按上述方式修复，后续测试均在无窗口子进程模式下运行。

## 4. 下一步计划（同一任务包 R-004-41）

1. 完成 Windows 全套跟踪测试与新版信箱（active / check / ack / STOP / 不 wait）验证，更新 checkpoint 2。
2. 按指令 45 并行推进 P2-06、P2-08 离线部分：以 `docs/OBSERVATIONS.md` 和现有工具为准，用合成会话核对解析、质量统计与 CLI 结果，重点覆盖缺失与零、跨端混入、时序与异常输入；复用已有测试，修复可复现缺陷并补回归，不擅改字段含义、核心算法或验收阈值。
3. 整理字段证据与待实测清单；完成后在同阶段已授权范围内继续未完成离线事项；不等待回信，不重复空测。
4. 目录/防火墙支线继续由 R-004-40 保留阻塞，等待用户明确授权创建专用父目录并限制权限；不擅自解除或重做。

## 5. 交接文件索引

- 当前状态与下一步：`HANDOFF.md`
- 过程记录：`PROGRESS.md`
- 任务清单与阻塞：`TASKS.md`
- 路线图：`ROADMAP.md`
- 决策记录：`DECISIONS.md`（D-018 连续实施）
- 任务 004 详细记录：`reports/004_observation.md`、`tasks/004_observation.md`
- 临时阻止方案（未执行）：`docs/firewall_temp_block_plan.md`
- 观测格式：`docs/OBSERVATIONS.md`
- 信箱协议：`communication/README.md`、`communication/REVIEW.md`
