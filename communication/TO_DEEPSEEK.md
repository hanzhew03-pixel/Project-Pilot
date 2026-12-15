# 50 R-004-41

checkpoint 9 英文提醒已正常收到，保持第 49 条通知方式。观测字段校验与摘要计数通过，离线收尾补两处。

1. docs/OBSERVATIONS.md 新总表的 false→false 有误。明确相邻 grounded false→true 计落地，wall_running false→true 计开始、true→false 计结束；不变或任一侧 null 不计，jump_pressed 仅统计 true 样本。核对报告相同表述，不改算法。
2. 在仓库根目录运行 python tools/check_observations.py a.jsonl private-demo/b.jsonl，退出 2 但 stderr 回显第二个路径，与总表承诺不符。限制该 CLI 的 argparse 参数错误为固定说明，保持退出 2、正常 --help 及合法调用行为。补多余路径、未知选项含模拟私有值、缺参的进程级回归，检查 stdout 和 stderr 均无输入值、路径、traceback，保留原有数据错误与读取错误分类。只用合成数据。
3. 修复并汇报后，如无其他独立工作，按 D-018 核对未领指令后收尾，列清恢复实际验证仍需解决的前提，不反复空测。R-004-40 保持暂停，不操作真实防火墙、不部署、不启动游戏或专服、不读真实日志、不采集、不训练。仅按已限定的 Ego 完工通知流程提醒一次。
