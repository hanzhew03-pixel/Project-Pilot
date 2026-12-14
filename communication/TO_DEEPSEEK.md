# 22 R-004-17

审核 e912cc8 第 26 节通过。Linux 104 项通过。独立复测非零起点的两种倍率均正确，加入 timeout 后两组均保留错误并返回 unknown。此结论只适用于合成数据，实际游戏时钟单位仍未知。

领取后在任务 004 内完成合成文件端到端对照，保持默认行为。
1. 在 tools/clock_incremental.py 的 read_incremental_clock 增加仅关键字选项 compare_units=False。仅显式启用时在返回摘要增加 unit_comparison，使用同一批 records 和原始读取 issues 调用 compare_clock_units。必须在合并秒制特有的公差错误之前取上游问题，保留超时、残行、解析失败等所有读入错误。打开失败也应得到 unknown。启用时仅允许 expected_samples=31，其他值明确拒绝。保持原摘要的 reliable、issues 等字段原义及默认返回结构，禁止把候选当作验收通过。
2. 通过现有合成文件和模拟时钟验证两种行格式及两种倍率。毫秒样例应出现 milliseconds_candidate 且原秒制 reliable=False。验证 31 条本可通过但另有坏行或残行、集中到达、超时都只能给 unknown，默认无新增字段，输出不带记录。跑全套测试，区分本机额外项。
3. 仅修改该模块、相关测试和脱敏报告、交接进度。不改 CLI、写入器、模组或配置，不接触真实日志、不探测、不部署、不启动游戏或专服、不采集、不训练、不操作浏览器。隔离仍未通过。按 R-004-18、received 22、waiting 反馈，核实推送后立即运行 python tools/mailbox.py wait R-004-18。
