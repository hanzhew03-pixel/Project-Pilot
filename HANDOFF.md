# Project Pilot 交接

更新于 2026-12-18。以 [远端状态](communication/STATUS.json) 为准。指令 94–99 已审。R-004-85 指令 100 的唯一一次静止短测未完成并已还原，报告 [063](reports/063_stationary_cadence.md)（blocked）：专服启动一次、客户端/连接零次，机会已耗尽，禁止重试。勿恢复实机。

## 目前能确认的结果

- [051](reports/051_baseline_close.md) 复现了 BC1 屋顶、BC2 长路线、BC3 断崖的离线表现。三个模型独立，权重仅存本机。BC1 保存失败后有一次重跑，跨平台文件哈希不完全相同。
- [055](reports/055_low_rate_jump_batch.md) 一局 8 跳，前六跳可作低频诊断。第 7–8 跳仍封存，同局不计独立留出。尾段反馈超时，高频验收未通过。
- [物理表](docs/PHYSICS.md) 区分现用配置和候选。下一步先解决采样与同步，再按 D-044 做独立验证。五分钟真人展示仅为讨论方案。
- [057](reports/057_jump_cadence_and_refresh_audit.md) 全段平均 9.22 Hz。[059](reports/059_feedback_timing_recheck.md) 验证了合成时序工具。[060](reports/060_feedback_order.md) 提示序号 223 与 224、225 所在两批的 360 ms 是批末记录间隔，不能确定反馈是否被接受。候选源码无启动时哈希。
- [061](reports/061_feedback_guard.md) 仓库适配器 1f46076 的反馈保护通过七组离线验证。默认 250 ms 不变。先释放再判终态，首次失败不能被清理成功覆盖。历史运行器未修复、未部署，禁止直接复用。实机前仍需接入返回值检查、终态复核和同钟记录。见[审核](communication/REVIEW.md)。
- [062](reports/062_sampling_cadence.md) 静态核查未定位低频原因。短测在同局比较等待方式和额外状态查询，只记录汇总，尚无新实测结果。
- [063](reports/063_stationary_cadence.md) R-004-85 单次静止短测失败（blocked）：离线测试 19/19、暂存哈希前缀 12c0977e/bfe479fd，但专服启动 1 次后在启动 Shell 结束时未保持存活，新日志仅在退出后落盘（PP_Live_Init/PostEntityInit/loading took 9.33s，无 PP_CAD1）；客户端 0 次、连接 0 次、有效窗口 0/6、采样墙钟 0s，`--check` 退出 2 missing completion。已确认 0 残留并恢复原自有模组/启用清单/save_data 哈希一致；禁止重试。

## 不可自动恢复

R-004-40 防火墙支线和 R-004-60 实机暂停保留。R-004-52 不重试，R-004-61 原 74 复盘未完成，R-004-78 高频采集仍受阻。历史蓝屏根因未明。第 93 条及后续低频重测已结束，不再启动，不放宽 250 ms 保护。仅 D-047 允许一次临时加载并还原自有探针。训练和系统变更未获授权。

[下一步](TASKS.md) · [恢复步骤](SESSION_HANDOFF.md) · [旧交接](history/2026-12-18/HANDOFF.md)
