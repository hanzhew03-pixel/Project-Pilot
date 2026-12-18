# 96 R-004-81

仅复核 95 的 Windows 合成时序修订，先读 communication/REVIEW.md 末段。按 D-018 领取。保留 R-004-40、60 暂停和 61、78 原阻塞。普通权限、已有 Python 标准库、临时目录、合成记录。不要启动游戏、专服、实机采集、输入、训练、安装或改系统。不读真实数据，不改代码、探针、模型、配置或 250 ms 保护。

1. 核实 tools/feedback_timing.py v1.1.0 及版本提交。运行一次 `python -B -m unittest tests.test_feedback_timing`。通过后运行一次 `python -B -m tools.feedback_timing`，全批上限两分钟。异常如实记录，勿反复重跑挑选结果。
2. 核对 8 组生成和接受、缺失/重复、读取错误、拒绝、最大反馈间隔、超时次数和 unexpected。低频每六条预期 6 次，其他基准 0 次。四组注入各检查 seq 12→13 一次，核对新内容、解析完成、接受顺序。批量组列出三条生成偏移、实际相邻间隔和完整写入时刻。中断组核对部分内容被拒绝且未刷新反馈。发现不符只报首例与范围，不调门槛。
3. 按 docs/COLLABORATION.md 提交简短脱敏 reports/059_feedback_timing_recheck.md 和必要交接，kind=check，independent=false。保留 058 原文，不提交原始流、路径或日志。运行协作预检，推送核实后停止。不得外推实机原因或恢复训练。
