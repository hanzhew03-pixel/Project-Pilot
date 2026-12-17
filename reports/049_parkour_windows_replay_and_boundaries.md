# 049 · 屋顶跑酷 Windows 复测与独立合成边界检查（R-004-75 指令 89）

- **日期**：2026-12-18
- **任务**：独立离线任务 R-004-75 指令 89（已领取，来源 `8fa8b4a`，回执 `057bdd9`）；Phase 2 / D-036。仅 Windows 普通权限 Python 3.11.9 标准库、单进程、每条命令 <60 秒；仅离线复测与合成测试，**未启动游戏、专服、控制、宏、采集或训练，未动部署、系统、网络或真实归档；未调参、未改控制器或核心**；保留 `holds=["R-004-40","R-004-60"]`。

## 1. 按 docs/HEADLESS_SIM.md 末节复测

| 检查 | 命令 | 结果 | 测试内部 / 进程耗时 |
|---|---|---|---:|
| 跑酷测试 | `python -B -m unittest discover -s tests -p "test_parkour.py" -v` | 退出 0，**7/7 通过** | 0.505 s / 0.684 s |
| 跑酷脚本 | `python -B -m tools.parkour` | 退出 0，6 行全部 finish | — / 0.234 s |
| 新增边界测试 | `python -B -m unittest discover -s tests -p "test_parkour_boundaries.py" -v` | 退出 0，**6/6 通过** | 0.789 s / 1.908 s |
| 合并跑酷测试 | `python -B -m unittest discover -s tests -p "test_parkour*.py" -v` | 退出 0，**13/13 通过** | 1.294 s / 1.410 s |
| 旧街区回归 | `python -B -m unittest discover -s tests -p "test_urban*.py" -v` | 退出 0，**26/26 通过**（arena 14、boundaries 8、hop_robustness 4） | 4.160 s / 4.281 s |
| 无渲染基础回归 | `python -B -m unittest discover -s tests -p "test_pilot_sim.py" -v` | 退出 0，**18/18 通过** | 0.209 s / 0.402 s |
| 路线评估回归 | `python -B -m unittest discover -s tests -p "test_route_course.py" -v` | 退出 0，**7/7 通过** | 0.051 s / 0.158 s |

- **6 次 `tools.parkour` 输出**（均 `end=finish`、`gates=5`、`jumps=3`、`lands=3`）：

| side | yaw | ticks | 终点/过点 | 跳跃/落地 |
|---:|---:|---:|---|---|
| -1 | -45 | 490 | finish / 5 | 3 / 3 |
| -1 | 0 | 487 | finish / 5 | 3 / 3 |
| -1 | 45 | 490 | finish / 5 | 3 / 3 |
| 1 | -45 | 490 | finish / 5 | 3 / 3 |
| 1 | 0 | 487 | finish / 5 | 3 / 3 |
| 1 | 45 | 490 | finish / 5 | 3 / 3 |

  与 `docs/HEADLESS_SIM.md` 末节记录一致（两侧各 -45°、0°、45° 全过，487 至 490 步）。

- **防御性对照**（`test_controls_matter` 通过；另只读复核 side=1、yaw=0 的实际终止状态）：

| 对照 | 过点数 | 终止 | ticks | 终止位置（引擎单位） |
|---|---:|---|---:|---|
| 锁水平视角（yaw 速率置 0） | 3 | timeout | 2700 | (972.445, 228.0, 24.0) |
| 禁蹲（duck 置 False） | 2 | timeout | 2700 | (698.0, 0.0, 24.0) |
| 禁跳（jump 置 False） | 1 | fall | 115 | (423.833, 0.0, -142.604) |
| 禁前进（w 置 False） | 0 | timeout | 2700 | (0.0, 0.0, 0.0) |

  四组均未完赛，过点数依次为 3/2/1/0，与测试断言一致。

- **旧街区脚本补充**：`python -B -m tools.urban_probe` 退出 0，输出 11 行（5 条固定脚本加 6 条种子 17 外环），无异常；未修改旧场地或基线。旧街区测试 26/26、基础模拟 18/18、路线评估 7/7 全部通过。

## 2. 独立合成边界检查（`tests/test_parkour_boundaries.py`，新增）

该文件只新增测试，不修改 `tools/parkour.py`、`tools/urban_arena.py`、`tools/pilot_sim.py`、控制器、阈值或任何参数；使用自建平地/平台 Course 与现有公开接口。

1. **750 重力平地同高跳（解析对照）**：`PUBLIC=(gravity=750, air_accel=500, grace_ticks=12)`，`LEGACY=(800, 400, 0)`。PUBLIC 平地起跳（`v0=340`、`dt=1/60`）逐 tick 1–54 核对 `z(n)=340·n/60 − 0.5·750·(n/60)²`、`vz(n)=340−750·n/60` 与解析值差 <1e-7，全部离地；离散最高点第 27 步 `z=77.0625`；第 55 步（`ceil(2·340/(750·dt))=ceil(54.4)`）首次接地，`z=0, vz=0`，事件仅 `("jump",)`@1 与 `("land",)`@55，落地后 `air_jump=True, grace=0`。同场地 LEGACY 第 51 步整步接地（`z=0, vz=0`）。无首个失配。
2. **12 步宽限末端及过期**：平台步行离开边缘后首个离地 tick `grace=12`、无事件、`air_jump=True`。随后延迟 0/11 步按跳：事件 `("jump",)`、`air_jump` 保持 True、`grace=0`；等待期间 grace 逐 tick 11→1，第 11 步仍为 1。延迟 12 步后按跳：grace 已为 0，事件 `("air_jump",)`、`air_jump=False`、`grace=0`，两种分支起跳后 `vz=340−750/60=327.5`。LEGACY 离边后 `grace=0`，下一步按跳直接 `("air_jump",)`；平地地面起跳 `grace=0`。无首个失配。
3. **两配置交错实例不串状态**：PUBLIC 与 LEGACY 两个平地 `Arena` 交替推进 60 tick，同时与各自独立参考实例逐步比较，状态完全相等；落地 tick 分别 55 与 51，第 5 tick PUBLIC 空中横向速度高于 LEGACY（500 与 400 空中加速度独立生效）；重置 PUBLIC 后 LEGACY 状态不变。另建 `Parkour(side=1, physics=PUBLIC)` 与 `Parkour(side=-1, physics=LEGACY)` 交错 `step(..., ticks=2)` 12 次，逐步 `(obs, reward, done, info)` 与各自隔离实例完全相等。无串状态。
4. **镜像几何与镜像转向**：`rooftops(-1)` 与 `rooftops(1)` 的碰撞盒 y 轴镜像、x/z 相同，目标点名称与 x/z 相同、y 反号，`landings` 相同。yaw=0 两侧 guide 运行中首个非零转向键等值反号（左右镜像），终点位置 x/z 相同、y 反号（容差 1e-4，实测 ~1e-13），ticks/入点数/事件 `["jump","land"]×3`/累计奖励一致。
5. **两侧初始角全测（-90° 至 90°，每 15°）**：共 **26 次**运行（2 侧 × 13 角）全部结束于 `finish`，每次 `gates=5`、`jumps=3`、`lands=3`；**26/26 通过，无失败位置**。tick 分布与文档及脚本一致：±90° 为 496、±75° 为 490、±60° 为 493、±45° 为 490、±30°/±15°/0° 为 487；左右同角结果摘要与奖励相同。镜像对 `(side=-1, yaw)` 与 `(side=1, -yaw)` 的终点位置差最大 `2.27e-13`（<1e-6）、ticks/过点/跳跃/落地/奖励全等，**首个差异：无**。
6. **多步事件完整性**：`Parkour(side=-1)` 单次调用 `Keys(w=True, jump=True)`、`ticks=60` 返回 `info["ticks"]=60`、`events=("jump","land")`，与 60 次 `ticks=1` 相同按键重放的状态、逐次事件拼接、累计奖励（1e-12 内）一致。两侧完整 guide 路线按 `ticks=3` 运行，再用同按键序列逐 tick `ticks=1` 重放：结束状态完全相同、事件序列均为 `["jump","land"]×3`、5 个入点均计分、累计奖励一致，无事件或入点丢失。

## 3. 结论与边界

- 指令 89 两项均已完成：Windows 复测 7/7、`tools.parkour` 6 次全完赛、防御性对照与旧街区回归通过；新增独立合成边界 **6/6 通过**（合并跑酷 13/13）。
- 以上全部为离线模拟器与合成测试结果，不代表真实游戏物理、输入或实机一致性；D-036 公开参数候选仅为工程假设。未调参、未改控制器、未训练、未操作游戏/部署/网络/系统/真实归档；两项 holds 保留；未新增轮询或后台任务。报告 049 已推送核实（本地/远端 `2394523`）；按 D-022 向唯一 Codex 会话发送一次 ASCII 完成提醒并确认送达（delivered，2026-12-18 00:28:52 本地）；未新增轮询或后台任务。
