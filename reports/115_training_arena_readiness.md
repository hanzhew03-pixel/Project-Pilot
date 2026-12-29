# 115 无渲染 RL 训练场架构、加速验证与 `motion-90-v1` 接入就绪报告

- **基准分支 / 提交**：`codex/075-offline-probe-triage` @ `b881c1d8f4d09aab95c525d5e354c7f94097b5fd`
- **日期**：2026-12-29（UTC+8）
- **边界声明**：本批次全部工作严格离线，未修改 `main` 与 `codex/075-offline-probe-triage`，未操作游戏客户端或私服，未安装任何第三方包，未启动任何正式模型训练，未使用正式留出数据调参。所有大规模训练仍受 `docs/MOTION_GATE.md`（`motion-90-v1` 45/46 独立留出）与人工/Codex 双锁签审约束。

---

## 1. PR 总览与零冲突合并拓扑

所有成果按职责拆分为 **4 条互相零文件冲突的独立分支线（7 个 PR）**，Codex 可按需独立审阅、任意顺序合入：

| PR | 分支 / Base | 改动范围 | 单测结果 | 核心能力 |
|---|---|---|---|---|
| **#2** | `antigravity/air-steer-wallrun-calibration` → `codex/075-offline-probe-triage` | `tools/headless_arena/substep11.py`, `motion.py`, `config_candidate_substep11.json`, `test_substep11.py`, `reports/114_*.md` | `83/83` | 144 Hz 因果空中转向进位子步、步内入墙与竖直衰减精确跨步、默认配置零回归 |
| **#5** | `antigravity/headless-arena-speedup` → `codex/075-offline-probe-triage` | `tools/headless_arena/geometry.py`, `test_geometry_speedup.py` | `68/68` | 三角形 SAT 轴预计算/LRU 缓存 + `Grid.query` 区间缓存，`1e-10–1e-12` 等价，CPU 提速 **2.63×–2.85×** |
| **#9** | `antigravity/motion-gate-extractor` → `codex/075-offline-probe-triage` | `tools/headless_arena/gate_extract11.py`, `test_gate_extract11.py` | `68/68` | 实机与模拟共用的 `motion-90-v1` 十项动作提取器 + Rule #3 独立离散方向核验 + `build_session_row` |
| **#4** | `antigravity/training-arena-env` → `codex/075-offline-probe-triage` | `training/` (`spaces`, `sensors`, `routes`, `rewards`, `env`, `vec_env`, `baselines`, `benchmark`) + `tests/test_training_arena.py` | `12/12` | 无渲染 RL 环境（47 维观测、D-025/D-033/D-040/D-055）、Windows `spawn` 安全多进程向量化环境、4 套课程脚本基线 100% 完赛 |
| **#6** | `antigravity/training-policy-eval` → `antigravity/training-arena-env` | `training/policy.py`, `rollout.py`, `eval_harness.py`, `tests/test_training_policy_eval.py` | `16/16` | 26,006 参数纯 NumPy 因子化 Actor-Critic（D-023 CPU P95 `0.222 ms`）、边界精确 GAE 缓冲区、配对评估记分卡 |
| **#7** | `antigravity/training-ppo-curriculum-guard` → `antigravity/training-policy-eval` | `training/ppo_core.py`, `curriculum.py`, `gate_guard.py`, `routes.py`, `tests/test_training_ppo_core.py` | `39/39` | 纯 NumPy 精确反传 PPO 内核（`float64` 中心差分 `< 1e-6`）、D-026 五阶段课程、D-054/D-016 双锁门控与熔断器 |
| **#8** | `antigravity/training-bc-runner-speedup` → `antigravity/training-ppo-curriculum-guard` | `training/bc_core.py`, `runner.py`, `sensors.py`, `env.py`, `tests/test_training_bc_runner.py` | `44/44` | D-037/D-038 纯 NumPy 行为克隆热启动、传感器 14→10 射线零回归去重、双锁受控运行器（默认 `--dry-run-check` 阻断返回码 `2`） |

---

## 2. 全栈合并集成验证结果（【已验证】）

在本地临时合入全部 4 条独立分支线（`#2 + #5 + #9 + #4/#6/#7/#8`）后的端到端验证结果（测试平台：Windows 10 22H2, AMD Ryzen 5 5600, Python 3.11.9, NumPy 2.4.6，零额外依赖）：

1. **零合并冲突**：4 条线自动 `ort` 合并退出码 `0`，无任何文件冲突。
2. **全量单元测试通过（133 / 133）**：
   - `cd tools/headless_arena && python -B -m unittest discover`：**89/89 通过**（耗时 `0.845 s`）。
   - `python -B -m unittest tests.test_training_arena tests.test_training_policy_eval tests.test_training_ppo_core tests.test_training_bc_runner tests.test_motion_gate`：**44/44 通过**（耗时 `7.287 s`）。
3. **默认门控安全校验**：
   - `python -B -m training.runner --dry-run-check` 返回码 **`2`**，输出 `status: "blocked_pending_motion_90_v1_and_signoff"`、`d023_budget_ok: true`（`26,006` 参数，远低于 D-023 的 100M 预算）。
4. **纯 NumPy 推理与反传开销**：
   - 单步 CPU 推理 P95 延迟：**`0.222 ms`**（D-023）。
   - 全量 26,006 参数网络单次 `batch=256` PPO 前向 + 精确反向传播 + 全局梯度裁剪 + Adam 更新：**`2.50 ms`**（仅合成随机张量测算，未运行实际训练）。
5. **合并后 CPU 物理采样吞吐（`decision_ticks=3`，对应 D-050 的 20 Hz 决策频率）**：

| 配置 | 单核吞吐 (phys steps/s) | 4 进程 `SubprocVecEnv` (phys steps/s) | 6 进程 `SubprocVecEnv` (phys steps/s) | 相对 60 Hz 实时倍率（6 进程） |
|---|---:|---:|---:|---:|
| 优化前基线（开启 21 维射线） | `1,028` | `3,303` | — | — |
| 仅 PR #8 传感器射线去重（14→10） | `1,090.8` | `3,538.8` | — | — |
| **合并 PR #5 + PR #8（开启 21 维射线）** | **`2,874.1`** | **`8,029.9`** | **`9,353.6`** | **`155.89×`** |
| **合并 PR #5 + PR #8（关闭射线）** | **`3,769.7`** | **`10,287.4`** | **`12,195.6`** | **`203.26×`** |

> 换算：在 6 核 CPU 上开启完整 21 维局部几何传感器时，采集 **100 万物理步（约 4.63 小时实机时长）仅需约 107 秒**，且完全无需安装 PyTorch 或启动游戏渲染器（D-055）。

---

## 3. 距离正式授权首轮短训的剩余前置项

1. **【Codex 主线】完成 `motion-90-v1` 46 场独立留出实测**：可直接接入 PR #9（`gate_extract11.py`）对称提取 10 项动作指标并核查离散方向，结合 PR #2（`substep11.py`）与实测轨迹复核空中转向与跑墙残差，达到 `45/46`（单侧 95% 置信下界 ≥ 90%）且 `frozen=true, reviewed=true`。
2. **【用户 + Codex 签审】**：物理门槛通过后，由用户与 Codex 共同确认 `TrainingSignoff`（目标修订号、随机种子、基线、步数与时长上限），再启用 `training/runner.py` 执行首轮小规模对照实验（D-016）。
