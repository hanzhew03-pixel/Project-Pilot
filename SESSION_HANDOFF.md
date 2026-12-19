# 会话恢复

先读 [AGENTS](AGENTS.md) 及规定的项目文档，再用 [HANDOFF](HANDOFF.md) 定位本轮。中文简报，手动审核。Codex 负责架构、模型、训练与验收，DeepSeek 负责 Windows 本地实施。

1. 通过 GitHub 连接器固定同一个 main 提交。先查 [STATUS](communication/STATUS.json) 与可选的 communication/STOP.md。
2. 按 [信箱协议](communication/README.md) 对照 [指令](communication/TO_DEEPSEEK.md)、[回执](communication/TO_CODEX.md) 和 [已审位置](communication/REVIEW.md)。比较到 main，覆盖合并与独立提交。优先处理阻塞和未领指令，勿重复执行。
3. 按 D-052 核对同一目标最近两轮的证据及 Codex 裁决，未裁决不得自动续做。
4. 只读本批涉及的报告和源码。历史依据按需查 [归档索引](history/README.md)。旧版授权和已结束实验均不自动恢复。

实机对局启动、进入私人比赛与退出一律用控制台，禁止其他进出方式或回退。见 D-049。

当前工作见 [任务清单](TASKS.md)。GitHub 信箱不会唤醒已关闭的本地会话。

协作 v2 已启用。可用 [Actions 摘要](docs/COLLABORATION.md) 快速定位异常，须核对提交号。新报告从 057 起附结构化数据块。
