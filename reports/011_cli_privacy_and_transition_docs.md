# 011 · CLI 参数隐私修复与状态转移表述纠正（R-004-41 checkpoint 10）

- **日期**：2026-12-15
- **任务**：Codex 指令 50（R-004-41）
- **范围**：仅离线文档/工具/测试修改；不操作真实防火墙、不部署、不启动游戏或专服、不读真实日志、不采集、不训练。

## 1. 状态转移表述纠正（指令 50 第 1 项）

- `docs/OBSERVATIONS.md` 总表原句“仅明确 false→true/false→false 计候选”有误，已按现有算法纠正为：
  - `grounded`：仅相邻样本 `false→true` 计一次候选落地；
  - `wall_running`：相邻 `false→true` 计开始候选、`true→false` 计结束候选；
  - 值不变或任一侧为 `null` 不计；
  - `jump_pressed` 仅统计值为 `true` 的样本数，不把按下当作落地或起跳。
- 核对现有报告：未发现其他相同错误表述；未修改任何算法/阈值/字段含义。

## 2. CLI 参数错误隐私修复（指令 50 第 2 项）

- 问题：`tools/check_observations.py` 使用默认 argparse，多余路径/未知选项/缺参时 stderr 回显原始参数（如第二个路径或模拟私有值），与总表“错误不回显原始内容/路径”承诺不符。
- 修复：新增 `FixedArgumentParser(argparse.ArgumentParser)` 覆盖 `error()`，不输出原始消息/用法中的参数，仅向 stderr 输出固定 `命令参数无效` 并保持退出码 2；`--help` 仍正常输出并退出 0；合法调用与既有数据错误（退出 1、固定消息）、读取错误（退出 2、固定消息）分类不变。
- 进程级回归新增（合成文件，`subprocess.run` 无窗口）：
  - 多余路径（如 `a.jsonl private-demo/b.jsonl`）：退出 2、stdout 空、stderr 固定文案，stdout/stderr 不含 `private-demo`/`b.jsonl`/临时路径/traceback；
  - 未知选项含模拟私有值（`--private-demo-secret=private-value-123` 与分离参数形式）：退出 2，固定文案，不含选项名/私有值/traceback；
  - 缺参：退出 2，固定文案，无 usage/path/traceback；
  - `--help`：退出 0，正常 usage；
  - 合法合成文件：退出 0、输出摘要、不泄露 session；
  - 单样本数据错误：退出 1、输出 `至少需要两条样本`、无路径/traceback；
  - 缺失文件读取错误：退出 2、输出 `无法读取 UTF-8 文件`、无路径/traceback。

## 3. 验证结果

- 观测相关模块（`test_observations` + `test_observation_quality`）共 **38 项通过**（新增 2 项进程级回归）。
- Windows 全套跟踪测试：18 个跟踪模块 **243/243 通过**（约 101 秒，无弹窗）。

## 4. 收尾与剩余前提

- 本批完成后离线可做的 R-004-41 工作已收尾；R-004-40 保持暂停/hold，未操作真实防火墙、未部署、未启动游戏或专服、未读真实日志、未采集、未训练。
- 恢复实际验证仍需解决的前提见 `HANDOFF.md` 与 checkpoint 10 信箱说明。
