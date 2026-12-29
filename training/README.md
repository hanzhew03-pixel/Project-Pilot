# `training/` — Headless Arena RL 训练场接口层

基于 [tools/headless_arena/](../tools/headless_arena/) 构建的**无渲染、纯 Python + NumPy** 强化学习训练场封装（D-055）。不依赖 PyTorch 或 Gymnasium 安装，不操作游戏客户端，**默认不启动任何训练**（大规模训练仍受 [MOTION_GATE.md](../docs/MOTION_GATE.md) 的 `motion-90-v1` 90% 独立留出验收约束）。

## 模块结构

| 模块 | 职责 |
|---|---|
| `training/spaces.py` | 零外部依赖的 `Box`、`Discrete`、`MultiDiscrete` 与合法玩家动作编解码 `PilotAction` / `ActionCodec`（禁止作弊传送或改速） |
| `training/sensors.py` | `LocalGeometrySensor`：局部偏航坐标系下的 7 方向水平墙距/可墙跑法线、低栏杆膝高射线、头顶净空与 `can_stand`、前方探地（21 维归一化向量，旋转不变，支持 D-031 跨图迁移） |
| `training/routes.py` | `Waypoint`（连续线段穿越防隧穿）、`RouteSpec`、D-033 随机换序 4–5 点路线生成器 `sample_ordered_routes`、5 套确定性合成验证课程 `make_course` 及真实天使城解包几何路线加载器 `routes_from_angel_city_geometry` |
| `training/rewards.py` | `RouteReferee`：历史最近距离高水位线防刷分进度奖、D-040 到点结算高速推进奖（总上限 `0.4 < 1.0`）、D-025 排除起步/转弯/强制低棚后的低速停留罚分与 D-024/D-039 完整指标统计 `EpisodeMetrics` |
| `training/env.py` | `PilotArenaEnv`：标准 `reset/step` 单智能体环境，核心观测含局部速度与 D-025 速度趋势、接触状态、两级前瞻航点（26 维）+ 21 维局部几何射线 = 47 维 |
| `training/vec_env.py` | `SyncVecEnv` 与 Windows `spawn` 安全多进程 `SubprocVecEnv`，回合结束自动重置并在 `info["final_info"]` 保留终局指标 |
| `training/baselines.py` | `scripted_pilot_policy`：仅读观测的无权重脚本基线（仅作可达性检查与 D-024 对照，不计模型成绩） |
| `training/policy.py` | `FactorizedMLPPolicy`：26,006 参数纯 NumPy 因子化 Actor-Critic（远低于 D-023 的 100M 预算，CPU 单步 P95 约 `0.22 ms`） |
| `training/rollout.py` | `RolloutBuffer`：向量化 `(T, N)` 缓冲区与按回合边界清零 bootstrap 的精确 GAE 优势计算 |
| `training/eval_harness.py` | `evaluate_policy` / `compare_policies`：D-023/D-024/D-026/D-029/D-033 配对离线评估记分卡（显式区分脚本基线与策略模型） |
| `training/gate_guard.py` | `assert_training_authorized` / `StopMonitor`：双锁校验 `motion-90-v1`（46 场独立留出）与人工+Codex 签审、D-016 运行期熔断与脱敏报告 |
| `training/curriculum.py` | `CurriculumScheduler` / `AngelCityRouteFactory`：D-026 五阶段移动课程、防遗忘回放比例与严格隔离的训练/评估种子工厂 |
| `training/ppo_core.py` | `ppo_loss_and_grads` / `AdamOptimizer` / `PPOUpdater`：纯 NumPy 精确反传 PPO 内核（经浮点中心差分校验，零 PyTorch 依赖，默认不启动训练） |
| `training/bc_core.py` | `bc_loss_and_grads` / `BCUpdater`：D-037/D-038 纯 NumPy 多头交叉熵行为克隆热启动内核（仅更新策略头与隐层，保持价值头不变） |
| `training/runner.py` | `GatedExperimentRunner`：串联双锁门控、课程、Rollout、PPO、D-016 熔断、评估与脱敏报告的受控运行器（默认 `--dry-run-check` 硬阻断返回码 2） |
| `training/movement_metrics.py` | `analyze_movement_episode`：D-024/D-026/D-029 最快连续 1 秒均速、125 ms 缺口分段、逐动作 0.5 s 保速率与 1.0 s 恢复时长、滑铲跳与兔子跳连跳计数 |
| `training/transfer_eval.py` | `make_unseen_course` / `evaluate_transfer_and_forgetting`：D-031 3 套独立盲测几何路线、跨图迁移与原图遗忘差值评估（支持 D-043 可选 `allow_tactical=True` 兴奋剂扩展） |
| `training/benchmark.py` | 离线基线与吞吐基准 CLI |

## 快速离线验证

```powershell
python -B -m unittest tests.test_training_arena tests.test_training_policy_eval tests.test_training_ppo_core tests.test_training_bc_runner tests.test_training_transfer_tactical tests.test_motion_gate -v
python -B -m training.benchmark --workers 4 --steps 200
python -B -m training.eval_harness --seed 0
python -B -m training.runner --dry-run-check
```
