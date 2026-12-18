# Project Pilot 交接

更新于 2026-12-18。以 [远端状态](communication/STATUS.json) 为准。已审至 [067](reports/067_stationary_result.md)。R-004-88 已停。采样诊断通过，控制台正常退出未通过。优先离线排查，见[审核](communication/REVIEW.md)。

## 目前能确认的结果

- [051](reports/051_baseline_close.md) 复现了 BC1 屋顶、BC2 长路线、BC3 断崖的离线表现。三个模型独立，权重仅存本机。BC1 保存失败后有一次重跑，跨平台文件哈希不完全相同。
- [055](reports/055_low_rate_jump_batch.md) 一局 8 跳，前六跳可作低频诊断。第 7–8 跳仍封存，同局不计独立留出。尾段反馈超时，高频验收未通过。
- [067](reports/067_stationary_result.md) R-004-88 指令 105 控制台 0.1.3 实测：GO 后 47 s DONE、前 55 s 内完成六窗（A B C C B A，各 3 s），每窗 28 wakes/generated/distinct、最大间隔 116.669 ms，分组约 9.155/9.180/9.155 次/游戏时间单位；终态 617 字节与日志 window=3 校验一致。清理异常：自动 console quit 未退出客户端，后因后台工具 600 s 超时终止客户端/专服（退出码未知），已手动还原哈希全部一致、0 残留；无新蓝屏/应用崩溃。保留全部暂停与阻塞。
- [物理表](docs/PHYSICS.md) 区分现用配置和候选。下一步先解决采样与同步，再按 D-044 做独立验证。五分钟真人展示仅为讨论方案。
- [057](reports/057_jump_cadence_and_refresh_audit.md) 全段平均 9.22 Hz。[059](reports/059_feedback_timing_recheck.md) 验证了合成时序工具。[060](reports/060_feedback_order.md) 提示序号 223 与 224、225 所在两批的 360 ms 是批末记录间隔，不能确定反馈是否被接受。候选源码无启动时哈希。
- [061](reports/061_feedback_guard.md) 仓库适配器 1f46076 的反馈保护通过七组离线验证。默认 250 ms 不变。先释放再判终态，首次失败不能被清理成功覆盖。历史运行器未修复、未部署，禁止直接复用。实机前仍需接入返回值检查、终态复核和同钟记录。见[审核](communication/REVIEW.md)。
- [062](reports/062_sampling_cadence.md) 静态核查未定位低频原因。短测在同局比较等待方式和额外状态查询，结果见 067。
- [063](reports/063_stationary_cadence.md) 专服启动一次，连接前退出，退出原因未明。客户端和连接均零次，采样 0 秒、0/6 窗。按本机报告，已还原且无进程残留。探针首条标记在玩家出生后，不能作为连接前就绪条件。见[审核](communication/REVIEW.md)。
- [064](reports/064_supervision_check.md) 四组离线模拟支持同一进程保留句柄和记录退出码。连接前判据已做[内存原型](tools/cadence_preflight.py)，不启动进程、不访问网络、不代表已连接。实际初始化标记、端点归属和无自动按键收尾仍未验证。
- [065](reports/065_preflight_review.md) Windows 离线通过。独立专服真实绑定和无模拟键鼠正常退出仍未证实。以用户现场确认的控制台流程为准，按环境分列。
- [066](reports/066_stationary_series.md) R-004-88 五轮实机阶段对账（blocked）：轮 1–3/5 为 UI/监督脚本/DPI/焦点/提前正常退出等失败，均还原；轮 4 按用户确认的控制台方案 A 成功进入本机专服对局 1 次且初始化记录完整，但 0.1.2 探针 12 秒初始稳定上限早于约 15 秒降落舱开场，写出 `STOP not_ready`，无 READY/WIN、有效六窗 0/6；客户端与专服均正常控制台退出（退出码 0），全部哈希还原、0 残留。本批 `samples=0`，见审核。

## 不可自动恢复

R-004-40 防火墙支线和 R-004-60 实机暂停保留。R-004-52 不重试，R-004-61 原 74 复盘未完成，R-004-78 高频采集仍受阻。历史蓝屏根因未明。第 93 条及后续低频重测已结束，不再启动，不放宽 250 ms 保护。第 100 条不得重试。D-048 连续测试已达停止条件，D-049 控制台唯一进出方式继续生效。训练和系统变更未获授权。

[下一步](TASKS.md) · [恢复步骤](SESSION_HANDOFF.md) · [旧交接](history/2026-12-18/HANDOFF.md)
