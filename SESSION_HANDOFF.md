# Project Pilot 阶段交接 · 2026-12-18

## 下次会话直接发送

> 请通过 GitHub 连接器继续私有仓库 https://github.com/hanzhew03-pixel/Project-Pilot 。先看 SESSION_HANDOFF.md 与 AGENTS.md，按仓库约定恢复上下文。核对 main 的 communication/STATUS.json、STOP.md（若有）、README.md、REVIEW.md、双向信箱和最新报告。从 REVIEW.md 最后已审提交起逐项比较到最新 main，包括独立提交。先审 R-004-76 的 050 和后续基础复现记录，再决定下一项。没有回执先对账，不重复派发。模型和重要调试由 Codex 负责，DeepSeek 负责本地执行。手动审查，中文简报，节约额度。

## 封存状态

代码基线 `956c676caf08ad2691b22bb9ddd78e6ee75eac65`，GitHub main 为准。最后验收的 DeepSeek 报告是 049。封存时 R-004-76 active，received 89，checkpoint 0。第 90 条尚无回执，报告 050 未见。此处是快照，恢复时查实时信箱。自动轮询暂停，关闭的 OpenCode 不会被 GitHub 唤醒。

| 固定模型 | 云端重载复测 | 限制 |
| --- | --- | --- |
| BC1 屋顶 | 测试角 24/24，扰动 108/108 | 同布局 |
| BC2 长路线 | 开启掉速判定，折返 12/12 无失误 | 已见评测组 |
| BC3 断崖 | 左右各 1241 步，跨度和参数扰动 24/24 | 独立模型，依赖墙面提示 |

离线测试子集 89/89。三者均为模仿学习，未整合。D-040 的速度奖励已进环境，尚未训练模型利用它。实机物理、天使城全图和超过高手均未验证。已知 LEGACY 连跳时序不能直接套用 PUBLIC。R-004-40 防火墙、R-004-60 实机暂停继续，R-004-61 原 74 复盘仍未完成。无实机重启、系统变更、安装或长训授权。

## DeepSeek 本地收尾

用户已直接授权定型训练。先在原 OpenCode 会话读取 AGENTS、HANDOFF 和信箱，运行 `python tools/mailbox.py check R-004-76`，按协议核验、领取并完成第 90 条，推送 050 和 checkpoint。90 本身只做脚本测试，原文不变。随后按 [独立收尾计划](communication/BASELINE_CLOSE.md) 执行一次基础复现，留存本地权重与脱敏报告后停止。该计划不占用 91，不代领回执。若已完成则只对账。无需唤醒 Codex 审查，等用户回来手动检查。

## 下次技术决策

先核对 Windows 与 Linux 的样本数、完赛率、速度失误和首个偏差。对真实运动仍缺同步输入与落地证据。按 D-041 先看现有数据能否支持一条天使城双向路线，记录进出速度、墙段、失败率与耗时，逐区扩展至随机四五点跨图。固定地图专项优先。保留未练过的任务组合，最终按同条件多次实机成绩对照高手。新策略优化、融合与参数调整留给 Codex。

复现细节见 [训练场](docs/HEADLESS_SIM.md) 和 [速度奖励](docs/SPEED_RETENTION.md)。仓库不包含权重和原始数据。
