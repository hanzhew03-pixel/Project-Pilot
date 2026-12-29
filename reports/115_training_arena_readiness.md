# 115 无渲染 RL 训练场架构、加速验证与 `motion-90-v1` 接入就绪报告

- **基准分支 / 提交**：`codex/075-offline-probe-triage` @ `b881c1d8f4d09aab95c525d5e354c7f94097b5fd`
- **日期**：2026-12-30（UTC+8，含 PR #2/#5/#9/#11/#12/#13 Revision 2 全栈复核）
- **边界声明**：本批次全部工作严格离线，未修改 `main` 与 `codex/075-offline-probe-triage`，未操作游戏客户端或私服，未安装任何第三方包，未启动任何正式模型训练，未使用正式留出数据调参。所有大规模训练仍受 `docs/MOTION_GATE.md`（`motion-90-v1` 45/46 独立留出）与人工/Codex 双锁签审约束。

---

## 1. PR 总览与零冲突合并拓扑

所有成果按职责拆分为 **4 条互相零文件冲突的独立分支线（11 个 PR）**，Codex 可按需独立审阅、任意顺序合入：

| PR | 分支 / Base | 远端 SHA | 单测结果 | 核心能力 |
|---|---|---|---|---|
| **#2** | `antigravity/air-steer-wallrun-calibration` → `codex/075-offline-probe-triage` | `c3964a2` | `85/85` + `14/14` | 144 Hz 严格因果空中转向进位子步（`CausalInputSchedule` 墙钟防泄露 + `PlannedInputSchedule` 分离）、站姿 `W→A/D` `standing_air_lurch`（零新拟合参数，`host12.json`+`general12.json` **16/16 全过**）、步内入墙与 `post_idle_vel` 松键瞬态（`release_vz` MAE `4.19→0.13 HU/s`）、同步 `719e27b` 精确帧 `wall_limit` 边界保护 |
| **#5** | `antigravity/headless-arena-speedup` → `codex/075-offline-probe-triage` | `b8cd0f2` | `69/69` | 三角形 SAT 轴预计算/LRU 缓存 + 按格打包 AABB（单射线 **+40%**）+ 共享起点 3-矩阵乘 `trace_rays_batch`（2,962 三角城市扇形 **+129%**，`1e-10` 精确等价） |
| **#9** | `antigravity/motion-gate-extractor` → `codex/075-offline-probe-triage` | `5ad441b` | `69/69` | 实机与模拟共用的 `motion-90-v1` 十项动作提取器 + Rule #3 独立离散方向核验 + 回调倒序/`wall_touch`/缺失按钮时间严格拒收 |
| **#12** | `antigravity/stim-v2-lock-tools` → `antigravity/motion-gate-extractor` | `6e9d5cc` | `74/74` + `2/2` | `stim-motion-v1` 配对兴奋剂连招门控 + `v2_adapter11`（`wall_running=True` 下 `land` 强制归类 `wall_touch`、上报缺失按钮通道）+ 本机 `tools/northstar_lock.py` 互斥锁 |
| **#13** | `antigravity/motion-gate-10-preflight` → `antigravity/stim-v2-lock-tools` | `5a41455` | `77/77` | 60/20/10 Hz 采样量化审计（20 Hz + 引擎回调 10/10 通过）+ 未冻结 46 场清单模板（显式排除 `pr2_development_ab`）+ `reports/116_*.md` |
| **#4** | `antigravity/training-arena-env` → `codex/075-offline-probe-triage` | `51aea2d` | `12/12` | 无渲染 RL 环境（47 维观测、D-025/D-033/D-040/D-055）、Windows `spawn` 安全多进程向量化环境、4 套课程脚本基线 100% 完赛 |
| **#6** | `antigravity/training-policy-eval` → `antigravity/training-arena-env` | `2b06fe9` | `16/16` | 26,006 参数纯 NumPy 因子化 Actor-Critic（D-023 CPU P95 `0.222 ms`）、边界精确 GAE 缓冲区、配对评估记分卡 |
| **#7** | `antigravity/training-ppo-curriculum-guard` → `antigravity/training-policy-eval` | `faba0f9` | `39/39` | 纯 NumPy 精确反传 PPO 内核（`float64` 中心差分 `< 1e-6`）、D-026 五阶段课程、D-054/D-016 双锁门控与熔断器 |
| **#8** | `antigravity/training-bc-runner-speedup` → `antigravity/training-ppo-curriculum-guard` | `dec7b90` | `44/44` | D-037/D-038 纯 NumPy 行为克隆热启动、传感器 14→10 射线零回归去重、双锁受控运行器（默认 `--dry-run-check` 阻断返回码 `2`） |
| **#11** | `antigravity/training-transfer-tactical-metrics` → `antigravity/training-bc-runner-speedup` | `3e8c90e` | `48/48` | D-024/D-026/D-029 速度保持与滑跳指标、D-031 三张盲测路线与遗忘检测、D-043 可选兴奋剂动作位、`sensors.py` 自动接入 `Geometry.trace_rays_batch`（9 条共源射线单批测距，兼容原版回退） |
| **#10** | `antigravity/report-115-readiness` → `codex/075-offline-probe-triage` | 本报告 | — | 全栈零冲突合并校验、端到端基准与交接总览 |

---

## 2. 全栈合并集成验证结果（【已验证】）

在本地临时合入全部 4 条独立分支线（`#2 c3964a2 + #5 b8cd0f2 + #11 3e8c90e + #13 5a41455`）后的端到端验证结果（测试平台：Windows 10 22H2, AMD Ryzen 5 5600, Python 3.11.9, NumPy 2.4.6，零额外依赖）：

1. **零合并冲突**：4 条线自动 `ort` 合并退出码 `0`，无任何文件冲突。
2. **全量单元测试通过（151 / 151）**：
   - `cd tools/headless_arena && python -B -m unittest discover`：**101/101 通过**（耗时 `1.374 s`）。
   - `python -B -m unittest tests.test_training_* tests.test_motion_gate tests.test_northstar_lock`：**50/50 通过**（耗时 `8.039 s`）。
3. **候选物理配置与批量传感器联合兼容性**：
   - 在 `config_candidate_substep11.json` 下，4 套合成课程（`flat_sprint`, `slide_hurdle`, `wall_corridor`, `mixed_five_point`）脚本基线全部 100% 完赛。
   - `LocalGeometrySensor.read()` 在 `trace_rays_batch` 与原版单射线回退路径上的最大浮点差为 **`0.0e+00`**（逐位一致）。
4. **默认门控安全校验**：
   - `python -B -m training.runner --dry-run-check` 返回码 **`2`**，输出 `status: "blocked_pending_motion_90_v1_and_signoff"`、`d023_budget_ok: true`（`26,006` 参数，远低于 D-023 的 100M 预算）。
5. **纯 NumPy 推理与反传开销**：
   - 单步 CPU 推理 P95 延迟：**`0.222 ms`**（D-023）。
   - 全量 26,006 参数网络单次 `batch=256` PPO 前向 + 精确反向传播 + 全局梯度裁剪 + Adam 更新：**`2.50 ms`**（仅合成随机张量测算，未运行实际训练）。
6. **合并后 CPU 物理采样吞吐（`decision_ticks=3`，对应 D-050 的 20 Hz 决策频率）**：

| 场景 / 配置 | 单核吞吐 (phys steps/s) | 6 进程 `SubprocVecEnv` (phys steps/s) | 相对 60 Hz 实时倍率 |
|---|---:|---:|---:|
| 优化前基线（`flat_sprint`，开启 21 维射线） | `1,028` | — | — |
| **合并全栈（`flat_sprint`，开启 21 维射线）** | **`2,815.7`** | **`9,313.4`** | **`155.22×`**（6 核） |
| **合并全栈（`flat_sprint`，关闭射线）** | **`3,926.0`** | **`12,229.5`** | **`203.82×`**（6 核） |
| 2,962 三角多建筑城市场景（单射线回退 + 打包网格） | `1,779.3` | — | `29.65×`（单核） |
| **2,962 三角多建筑城市场景（`trace_rays_batch` 批量传感器）** | **`2,148.6`**（**`+20.8%`**） | — | **`35.81×`**（单核） |
| 纯 2,962 三角 `Arena.step` + 10 射线/步（PR #5 v1 → v2 批量） | `969.3 → 2,218.6`（**`2.29×`**） | — | — |

> 换算：在 6 核 CPU 上开启完整 21 维局部几何传感器时，采集 **100 万物理步（约 4.63 小时实机时长）仅需约 107 秒**；在数千三角复杂多建筑场景下，`trace_rays_batch` 相比单射线回退进一步将端到端环境速度提升 **20.8%**（纯 10 射线扇形提速 **2.29×**），且完全无需安装 PyTorch 或启动游戏渲染器（D-055）。

---

## 3. 距离正式授权首轮短训的剩余前置项

1. **【Codex 主线】完成 `motion-90-v1` 46 场独立留出实测与兴奋剂配对复核**：接入 PR #9/#12/#13 对称提取 10 项动作指标并核查离散方向、`wall_touch` 重分类与回调顺序；结合 PR #2 复核空中大偏角切键与墙跑 1.75 s 末端行为，待达到 `45/46`（单侧 95% 置信下界 ≥ 90%）且 `frozen=true, reviewed=true`。
2. **【用户 + Codex 签审】**：物理门槛通过后，由用户与 Codex 共同确认 `TrainingSignoff`（目标修订号、随机种子、基线、步数与时长上限），再启用 `training/runner.py` 执行首轮小规模对照实验（D-016）。
