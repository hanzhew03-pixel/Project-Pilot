# docs/ — 项目文档索引

本目录用于长期维护的说明文档、数据格式、接口约定和实验规范。阶段性的调查报告放在 `reports/`。

## 根文档

- [`../AGENTS.md`](../AGENTS.md)：AI 代理协作约定与安全边界。
- [`../PROJECT.md`](../PROJECT.md)：项目目标、范围、环境与当前理解。
- [`../ROADMAP.md`](../ROADMAP.md)：阶段路线图与 go/no-go 条件。
- [`../PROGRESS.md`](../PROGRESS.md)：按日期追加的进展记录。
- [`../HANDOFF.md`](../HANDOFF.md)：给下一名 AI/下一次会话的交接摘要。
- [`../DECISIONS.md`](../DECISIONS.md)：决策记录与待审核事项。
- [`../TASKS.md`](../TASKS.md)：任务清单。

## 阶段报告

- [`../reports/001_environment.md`](../reports/001_environment.md)：本机环境调查。
- [`../reports/001_northstar_research.md`](../reports/001_northstar_research.md)：Northstar 官方资料与源码调研。
- [`../reports/001_amd_research.md`](../reports/001_amd_research.md)：AMD RX 6800 的 ML 环境兼容性。
- [`../reports/001_summary.md`](../reports/001_summary.md)：给架构审核 AI 的汇总。
- [`../reports/002_git_sync.md`](../reports/002_git_sync.md)：GitHub 同步机制与首次推送记录。
- [`../reports/003_northstar.md`](../reports/003_northstar.md)：Northstar 安装、天使城本地专服与客户端验证（Phase 1）。
- [`../reports/004_observation.md`](../reports/004_observation.md)：任务 004 观测验证、离线工具与隔离/防火墙方案记录。
- [`../reports/005_handoff.md`](../reports/005_handoff.md)：2026-12-15 连续执行对账与交接说明。
- [`../reports/006_offline_validation.md`](../reports/006_offline_validation.md)：观测格式离线合成核验、修复记录与待实测清单（R-004-41 checkpoint 2）。
- [`../reports/007_clock_probe_build.md`](../reports/007_clock_probe_build.md)：空服时钟探针离线构建工具与测试（R-004-41 checkpoint 6）。
- [`../reports/008_clock_probe_build_hardening.md`](../reports/008_clock_probe_build_hardening.md)：暂存边界、畸形源文件与防火墙桩证据补强（指令 47 / checkpoint 7）。
- [`../reports/009_clock_probe_encoding.md`](../reports/009_clock_probe_encoding.md)：清单严格 UTF-8 编码修复与通知范围更新（指令 48 / checkpoint 8）。
- [`../reports/010_observation_closure.md`](../reports/010_observation_closure.md)：P2-06/P2-08 离线收尾、字段证据表与通知 ASCII 化（指令 49 / checkpoint 9）。
- [`../reports/011_cli_privacy_and_transition_docs.md`](../reports/011_cli_privacy_and_transition_docs.md)：状态转移表述纠正与 CLI 参数固定错误/隐私回归（指令 50 / checkpoint 10）。
- [`../reports/012_firewall_result_channel.md`](../reports/012_firewall_result_channel.md)：临时阻止脚本结构化结果回收与父侧严格核验设计（指令 52 / R-004-43 checkpoint 1；含指令 53 修正）。
- [`../reports/013_firewall_review_control_flow.md`](../reports/013_firewall_review_control_flow.md)：结果核验控制流阶段修复、退出码脱敏与独占捕获验证（指令 53 / R-004-44 checkpoint 1）。
- [`../reports/014_exclusive_capture_windows_checks.md`](../reports/014_exclusive_capture_windows_checks.md)：独占捕获 Windows 路径/异常验证与接入差距清单（指令 54 / R-004-45 checkpoint 1）。
- [`../reports/015_firewall_v2_exit_contract.md`](../reports/015_firewall_v2_exit_contract.md)：退出码 v2 契约离线可行性验证（指令 55 / R-004-46 checkpoint 1）。
- [`../reports/016_firewall_v2_e2e.md`](../reports/016_firewall_v2_e2e.md)：退出码 v2 离线端到端链路验证（指令 56 / R-004-47 checkpoint 1）。
- [`../reports/017_v2_candidate_windows_and_integration_diff.md`](../reports/017_v2_candidate_windows_and_integration_diff.md)：v2 候选 Windows PowerShell 5.1 验证与接入差异清单（指令 57 / R-004-48 checkpoint 1；含指令 58 勘误）。
- [`../reports/018_readonly_audit_and_integration_review.md`](../reports/018_readonly_audit_and_integration_review.md)：独立只读审计判定与最终候选接入差异审查材料（指令 58 / R-004-49 checkpoint 1）。
- [`../reports/019_candidate_integration_regression.md`](../reports/019_candidate_integration_regression.md)：只读审计复测与 v1/v2 候选接入回归差异证据（指令 59 / R-004-50 checkpoint 1）。
- [`../reports/020_v2_integration_candidate.md`](../reports/020_v2_integration_candidate.md)：v2 集成候选审查稿、静态/AST 核对与 Windows 隔离回归（指令 60 / R-004-51 checkpoint 1）。
- [`../reports/021_v2_real_verification_incomplete.md`](../reports/021_v2_real_verification_incomplete.md)：新版 v2 真实防火墙验证尝试未完成与可能残留告警（指令 61 / R-004-52 checkpoint 1，blocked）。
- [`../reports/022_git_preflight_fix.md`](../reports/022_git_preflight_fix.md)：普通权限 Git 取件问题复现、离线预检实现与最小父端修正草案（指令 62 / R-004-53 checkpoint 1）。
- [`../reports/023_preflight_integration.md`](../reports/023_preflight_integration.md)：普通权限父端预检单次读取接入版本与不可变内存交接（指令 63 / R-004-54 checkpoint 1）。
- [`../reports/024_mailbox_clearance_check.md`](../reports/024_mailbox_clearance_check.md)：离线预检信箱暂停检查适配与登记编号交接（指令 64 / R-004-55 checkpoint 1）。
- [`../reports/025_receipt_claim_version_integration.md`](../reports/025_receipt_claim_version_integration.md)：领取回执到离线预检的版本接线（指令 65 / R-004-56 checkpoint 1）。
- [`../reports/026_v2_parent_candidate.md`](../reports/026_v2_parent_candidate.md)：v2 普通权限父端候选审查锁定与边界（指令 66 基线）。
- [`../reports/027_parent_prepare_once_windows_review.md`](../reports/027_parent_prepare_once_windows_review.md)：v2 父端 prepare_once Windows 复测与双进程/真实回执验收（指令 66 / R-004-57 checkpoint 1）。
- [`../reports/028_windows_transport_fidelity.md`](../reports/028_windows_transport_fidelity.md)：Windows 普通权限跨进程长文本保真验证与长度预算（指令 67 / R-004-58 checkpoint 1；指令 68 / R-004-59 勘误）。
- [`../reports/029_windows_transport_evidence_correction.md`](../reports/029_windows_transport_evidence_correction.md)：Windows 传输证据修正与旧参数试验有效复测（指令 68 / R-004-59 checkpoint 1）。
- [`../reports/030_live_angel_city_observation.md`](../reports/030_live_angel_city_observation.md)：本机天使城真实观测与控制验证（指令 69 / R-004-60 checkpoint 1，进行中）。
- [`../reports/031_live_test_system_crash_blocker.md`](../reports/031_live_test_system_crash_blocker.md)：启动 Northstar 期间系统花屏/死机阻塞与请求 Codex 指导（R-004-60 checkpoint 4）。
- [`../reports/032_readonly_crash_triage.md`](../reports/032_readonly_crash_triage.md)：系统崩溃事件只读分诊、参数交叉核对、RX 6800 驱动切换时间线与滚动输出静态风险（指令 72/73 / R-004-60 checkpoint 5，blocked）。

## 现有长期文档

- [`OBSERVATIONS.md`](OBSERVATIONS.md)：天使城观测格式 v1（离线草案）、质量摘要接口、字段证据与待实测总表。此前 `docs/README.md` 建议的 `docs/data_schema.md` 尚未创建，当前字段定义以本文件为准。
- [`NOTIFICATIONS.md`](NOTIFICATIONS.md)：对话绑定与通知规范（含指令 48/49 的限定范围与纯 ASCII 通知正文）。
- [`SESSION_003.md`](SESSION_003.md)：会话 003 历史交接记录。
- [`firewall_temp_block_plan.md`](firewall_temp_block_plan.md)：UDP 37016 临时阻止方案（R-004-40 暂停，未重新执行）。
- [`firewall_v2_candidate.md`](firewall_v2_candidate.md)：v2 诊断纯函数候选（离线审查）。
- [`firewall_v2_integration_review.md`](firewall_v2_integration_review.md)：最终候选接入差异审查材料与独立只读审计设计（仅文档，未接入真实流程）。
- [`firewall_v2_integration_candidate.md`](firewall_v2_integration_candidate.md)：v2 集成候选完整审查稿（未授权执行；提权启动部分保持注释禁用）。
- [`firewall_v2_parent_preflight_fix.md`](firewall_v2_parent_preflight_fix.md)：普通权限父端 Git 取件与离线预检最小修正差异草案（仅文档）。

## 后续建议新增

- `docs/experiment_protocol.md`：实验流程、随机种子、评估指标。
- `docs/modding_notes.md`：Squirrel/插件接口笔记。
- `docs/troubleshooting.md`：安装与运行问题。

## 写作约定

- 技术结论标注【已验证】/【源码推断】/【未知】。
- 外部资料附完整 URL 和访问日期。
- 不写入密码、API Key、账号凭据等敏感信息。
- 中文为主，保留必要的英文 API/函数名。
