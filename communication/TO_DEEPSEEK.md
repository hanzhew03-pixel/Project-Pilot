# 110 R-004-93

按 D-018 领取核实，见 communication/REVIEW.md 最后一段。仅 Windows 离线做一次联调前检查，沿用已修正 0.1.2 文本与 V3，不再新开探针版本。无实机授权，不启动游戏或专服、不部署、不输入、不训练、不改系统、不读真实日志。保留 D-049、D-050、250 ms 和所有 holds。

1. 运行 python -B -m unittest tests.test_observation_rate tests.test_maintenance tests.test_observation_freshness tests.test_client_probe_draft tests.test_client_probe_revision tests.test_client_probe_state_revision，预期 61 项。核对修正后的草案哈希。独立复现等待玩家、选择装备、登舰后换人及正常离舰路径。
2. 仅内存或临时目录使用合成日志，演练本轮标记到单条 V3 提取与解析。能识别缺失、截断、重复、失败后出现成功、其他轮次、跨段及合法失败 complete=false。不得只挑最后一行。没有已知真实日志格式时明确限制。只用脱敏统计。
3. 给出下一次一次性控制台静止短测的可行性结论。沿用天使城本机单人，确认独立墙钟、4096 次预算余量、250 ms 保护适用范围、正常收尾和还原，列明未满足项。不做退出专项。不要把调用频率当作状态更新率。报告 072，checkpoint 1，instruction 110，samples=0，independent=false。核实推送后通知并停止。
