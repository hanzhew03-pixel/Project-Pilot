# Project Pilot

研究铁驭如何在《泰坦陨落 2》固定地图上高速移动。首张地图为天使城。目标是在相同规则和路线下稳定超越人类高手。实验仅限本机私人环境，禁止公共对战。

**当前处于 Phase 2，优先验证运动物理。** 第 39 轮双通道采样与 43/46 正式留出复核进行中（要求至少 45/46）；`training/` 框架已建但受 D-054 锁定，尚未整合或证实实机迁移，未启动训练。

| 想了解什么 | 入口 |
|---|---|
| 现在做到哪一步 | [交接摘要](HANDOFF.md) · [任务](TASKS.md) · [最新信箱状态](communication/STATUS.json) |
| 模拟器哪些地方可信 | [物理参数与证据](docs/PHYSICS.md) · [训练场与验收方法](docs/HEADLESS_SIM.md) |
| 如何阅读代码 | [工具与依赖](tools/README.md) · [观测格式](docs/OBSERVATIONS.md) · [文档索引](docs/README.md) |
| 为什么这样设计 | [项目](PROJECT.md) · [路线图](ROADMAP.md) · [决策](DECISIONS.md) |
| 如何接手 | [会话入口](SESSION_HANDOFF.md) · [协作规范](AGENTS.md) · [通信协议](communication/README.md) |
| 如何追溯 | [进展](PROGRESS.md) · [报告](reports/) · [历史分卷](history/README.md) |

## 本地离线检查

在仓库根目录使用已有 Python 3.11+ 和 Git。

```sh
python -B -m tools.regression
```

可在命令末尾加 `motion`、`courses`、`observations` 或 `maintenance` 单独检查，`-v` 列出每项。默认只运行已选的离线测试，无需安装、启动游戏、加载真实数据或训练。NumPy 缺失时部分模型测试跳过，以输出为准。部分 Windows 专项需在本机单独运行。

不要提交原始记录、权重、私有路径或凭据。运行目录及权限边界见 [AGENTS.md](AGENTS.md)。

[自动化协作 v2](docs/COLLABORATION.md) 在代码变更时执行核心回归，信箱与报告单独更新时执行轻量检查。[Actions](https://github.com/hanzhew03-pixel/Project-Pilot/actions/workflows/offline.yml) 的 Summary 显示当前进度、误差对照和人工复核项。可用 `python -B -m tools.collaboration` 在本地预检。
