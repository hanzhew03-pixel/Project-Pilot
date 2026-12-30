# 115 无渲染 RL 训练场架构、加速验证与 `motion-90-v1` 接入就绪报告

- **基准分支 / 提交**：`codex/075-offline-probe-triage` @ `b881c1d8f4d09aab95c525d5e354c7f94097b5fd`
- **日期**：2026-12-30（UTC+8，Revision 5 零参数截断弦长向量混合律 39/48 全量开发验证与 180° 连续性修复）
- **边界声明**：本批次全部工作严格离线，未修改 `main` 与 `codex/075-offline-probe-triage`，未操作游戏客户端或私服，未安装任何第三方包，未启动任何正式模型训练，未使用正式留出数据调参。所有大规模训练仍受 `docs/MOTION_GATE.md`（`motion-90-v1` 45/46 独立留出）与人工/Codex 双锁签审约束。

---

## 1. PR 总览与零冲突合并拓扑

所有成果按职责拆分为 **4 条互相零文件冲突的独立分支线（12 个 PR）**，Codex 可按需独立审阅、任意顺序合入：

| PR | 分支 / Base | 远端 SHA | 单测结果 | 核心能力 |
|---|---|---|---|---|
| **#2** | `antigravity/air-steer-wallrun-calibration` → `codex/075-offline-probe-triage` | `0b2dce8` | `86/86` + `14/14` | 144 Hz 严格因果空中转向进位子步（`CausalInputSchedule` 墙钟防泄露 + `PlannedInputSchedule` 分离）、零参数**截断弦长向量混合律** `standing_air_lurch`（直接由 `turn_curve` 导出 $\Delta v_{\max}=185.00\text{ HU/s}$ 与 $\phi_{90}(\text{air\_age})$，覆盖全部 10 包 48 趟由 `31/48 → 39/48`，有效 8 组 **`38/40`**，`fixed14` `0/4→4/4`、`opposite14` `2/4→4/4`、`wide14` `0/4→3/4`，并消除 `179.999° vs 180°` 跳变）、步内入墙与 `post_idle_vel` 松键瞬态（`0e5d8e8` `4.19→0.13`、`release13` `4.35→0.51 HU/s`）、同步 `719e27b` 精确帧 `wall_limit` 边界保护 + `wall_substep` 中步超时防次帧重贴/`double_available`/同帧 `jump_offset<0` 附墙优先与主动视角优先锁定 |
| **#14** | `antigravity/open-loop-ab-harness` → `antigravity/air-steer-wallrun-calibration` | `fd00126` | `91/91` | 统一严格因果零反馈开环 A/B CLI（`ab_replay11.py`，含 `--key-yaw-order` 同帧键鼠顺序诊断），直接兼容 Codex `verify_bridge14.py` 与 `bridge14.patch`（零冲突应用），覆盖全部 11 份 Codex 开发脱敏包（10 包空中转向 `step 39/48`、`key 38/48` + `wall12 6/6` + `0e5d8e8/traces.json`） |
| **#5** | `antigravity/headless-arena-speedup` → `codex/075-offline-probe-triage` | `5e3baad` | `69/69` | 三角形 SAT 轴预计算 + **O(1) 有界 32k 热三角槽池**（748,310 三角天使城量级稳态 **+48%**：`1,251.2→1,849.4 phys steps/s`，单 worker 内存硬上限 `≤ 31.5 MB`）+ 按格打包 AABB（单射线 **+40%**）+ 共享起点 3-矩阵乘 `trace_rays_batch`（2,962 三角城市扇形 **+129%**，`1e-10` 精确等价） |
| **#9** | `antigravity/motion-gate-extractor` → `codex/075-offline-probe-triage` | `5ad441b` | `69/69` | 实机与模拟共用的 `motion-90-v1` 十项动作提取器 + Rule #3 独立离散方向核验 + 回调倒序/`wall_touch`/缺失按钮时间严格拒收 |
| **#12** | `antigravity/stim-v2-lock-tools` → `antigravity/motion-gate-extractor` | `5498370` | `77/77` + `2/2` | `stim-motion-v1` 配对兴奋剂连招门控（含多场 `lower95` 汇总、来源去重拦截与 `MOTION_V2` JSONL 命令行入口）+ `v2_adapter11`（`wall_running=True` 下 `land` 强制归类 `wall_touch`、显式 `wall_end+jump` 回调映射为 `kick`、保留 `event_times_rel`、**可选实测墙面 `contact_plane` 精确提取 25° 斜撞并分离首碰 `109.88` vs 持续推墙 `117.13 HU/s`**、上报缺失按钮通道）+ 本机 `tools/northstar_lock.py` 互斥锁 |
| **#13** | `antigravity/motion-gate-10-preflight` → `antigravity/stim-v2-lock-tools` | `e170d92` | `82/82` + `14/14` | 60/20/10 Hz 采样量化审计（20 Hz + 引擎回调 10/10 通过）+ `MOTION_V2.md` 10 项覆盖度审计（默认无平面 9/10 严格拒收，**提供实测 `contact_plane` 后 60 Hz & 20 Hz 均 10/10 端到端就绪，`collision` 精度 `99.97%`**）+ 未冻结 46 场清单模板与合成门控彩排（显式排除 `pr2_development_ab`）+ `reports/116_*.md` |
| **#4** | `antigravity/training-arena-env` → `codex/075-offline-probe-triage` | `51aea2d` | `12/12` | 无渲染 RL 环境（47 维观测、D-025/D-033/D-040/D-055）、Windows `spawn` 安全多进程向量化环境、4 套课程脚本基线 100% 完赛 |
| **#6** | `antigravity/training-policy-eval` → `antigravity/training-arena-env` | `2b06fe9` | `16/16` | 26,006 参数纯 NumPy 因子化 Actor-Critic（D-023 CPU P95 `0.222 ms`）、边界精确 GAE 缓冲区、配对评估记分卡 |
| **#7** | `antigravity/training-ppo-curriculum-guard` → `antigravity/training-policy-eval` | `faba0f9` | `39/39` | 纯 NumPy 精确反传 PPO 内核（`float64` 中心差分 `< 1e-6`）、D-026 五阶段课程、D-054/D-016 双锁门控与熔断器 |
| **#8** | `antigravity/training-bc-runner-speedup` → `antigravity/training-ppo-curriculum-guard` | `dec7b90` | `44/44` | D-037/D-038 纯 NumPy 行为克隆热启动、传感器 14→10 射线零回归去重、双锁受控运行器（默认 `--dry-run-check` 阻断返回码 `2`） |
| **#11** | `antigravity/training-transfer-tactical-metrics` → `antigravity/training-bc-runner-speedup` | `5d47b13` | `43/43`（全 `test_training_*`） | D-024/D-026/D-029 速度保持指标与 `eval_harness` 可选全套保速/滑跳诊断、D-031 三张盲测路线与遗忘检测、D-043 兴奋剂全链路（修复 49 维传感器切片错位 + `stim_combo_lane` 配对路线 + 全链路贯通 `allow_tactical`）、修复 Stage 3 `double_wall` 双墙连跑与高空二段跳误触（**9/9 全部 100% 完赛**）、`sensors.py` 自动接入 `trace_rays_batch`、D-037/D-038 `demo_collector.py` 与 BC→PPO 无损 `.npz` 交接、**`policy.act_batch()` 6.50× 批量采样提速**、`ppo_core` 1-ULP 安全价值截断梯度（`float64` 中心差分 `< 1e-6`）与线性学习率退火、`runner.py` 课程晋级实时重建环境 + **D-016 `*_best.npz` 最优检查点熔断保全** + `config_path` 全链路一致性 |
| **#10** | `antigravity/report-115-readiness` → `codex/075-offline-probe-triage` | 本报告 | — | 全栈零冲突合并校验、跨轨端到端基准与交接总览 |

---

## 2. 全栈合并集成验证结果（【已验证】）

在本地临时合入全部 4 条独立分支线（`#14 fd00126 + #5 5e3baad + #11 5d47b13 + #13 e170d92`）后的端到端验证结果（测试平台：Windows 10 22H2, AMD Ryzen 5 5600, Python 3.11.9, NumPy 2.4.6，零额外依赖）：

1. **零合并冲突**：4 条线自动 `ort` 合并退出码 `0`，无任何文件冲突。
2. **全套测试通过**：
   - `tools/headless_arena/test_*.py`：**112/112 通过**（耗时 `2.036 s`）。
   - `tests/test_training_*.py`：**43/43 通过**（含 `value_clip_eps` `float64` 中心差分 `< 1e-6`、D-016 最优检查点保全、6 套内置课程含 `double_wall` + 3 套盲测路线共 **9/9 100% 完赛**）。
   - `tests/test_motion_gate.py` + `tests/test_northstar_lock.py`：**16/16 通过**（`14 + 2`）；全部存量测试均通过。
3. **跨轨端到端闭环验证（纯合成内存彩排，未启动正式训练）**：
   - `protocol_pack11.run_synthetic_gate_rehearsal()`（PR #13）直接对接 `training.gate_guard.assert_training_authorized()`（PR #11）：`44/46` 严格触发 `TrainingGateError` 阻断；`45/46` + 显式双签通过。
   - 在 `config_candidate_substep11.json`（PR #2）下，`demo_collector` 4/4 合成课程 100% 完赛（458 步）→ `BCUpdater` 热启动 → `.npz` 无损检查点交接 → `GatedExperimentRunner(use_subproc=True, config_path=..., init_checkpoint=...)` 全程通过，脱敏报告仅记录配置基名（不泄露本机绝对路径）。
   - **D-043 兴奋剂连招配对验证（`stim_combo_lane`，`allow_tactical=True` 49 维观测 + 8 头动作）**：无兴奋剂 `6.80 s`（均速 `253.36 HU/s`，峰值 `499.26 HU/s`，高速占比 `57.4%`）vs 兴奋剂 `5.35 s`（**-21.3%**，均速 `395.10 HU/s` **+55.9%**，峰值 `660.25 HU/s` **+32.2%**，高速占比 `89.7%`），均含 1 次墙跑 + 1 次低檐滑铲 100% 完赛，且示范采集 → BC → 多进程 PPO 全链路闭环通过。
   - `LocalGeometrySensor.read()` 在 `trace_rays_batch` 与原版单射线回退路径上的最大浮点差为 **`0.0e+00`**。
4. **默认门控安全校验**：
   - `python -B -m training.runner --dry-run-check` 返回码 **`2`**，输出 `status: "blocked_pending_motion_90_v1_and_signoff"`、`d023_budget_ok: true`（`26,006` 参数，远低于 D-023 的 100M 预算）。
5. **纯 NumPy 推理与批量采样开销**：
   - 单步 CPU 推理 P95 延迟：**`0.222 ms`**（D-023）。
   - `policy.act_batch()` 在 8 并发 × 128 步 rollout 采样下由 `182.72 ms` 降至 **`28.12 ms`（6.50× 提速）**，彻底消除多进程训练时主进程推理瓶颈。
6. **合并后全栈 CPU 吞吐基准（`decision_ticks=3`，对应 D-050 的 20 Hz 决策频率）**：

| 场景 / 配置 | 单核吞吐 (phys steps/s) | 6 进程 `SubprocVecEnv` (phys steps/s) | 相对 60 Hz 实时倍率 |
|---|---:|---:|---:|
| 优化前基线（`flat_sprint`，开启 21 维射线） | `1,028` | — | — |
| **合并全栈（`flat_sprint`，开启 21 维射线）** | **`2,815.7`** | **`9,313.4`** | **`155.22×`**（6 核） |
| **合并全栈（`flat_sprint`，关闭射线）** | **`3,926.0`** | **`12,229.5`** | **`203.82×`**（6 核） |
| **全链路 RL 周期（`mixed_five_point` + `config_candidate_substep11.json` + 21 维射线 + `act_batch` + 4-epoch PPO 反传更新）** | — | **`8,666.7`**（`2,888.9 env steps/s`，总计 `265.85 ms / 768 env steps`：`act_batch 34.1 ms` + `step 182.6 ms` + `PPO 47.2 ms`） | **`144.4×`**（6 核含反传！） |
| **2,962 三角多建筑城市场景（`trace_rays_batch` 批量传感器）** | **`2,148.6`**（相对单射线 **`+20.8%`**） | — | **`35.81×`**（单核） |
| **748,310 三角天使城量级稠密网格（PR #5 v3 O(1) 32k SAT 槽池，稳态）** | **`1,849.4`**（相对 v2 `1,251.2` **`+48%`**，内存上限 `≤ 31.5 MB`） | — | **`30.82×`**（单核） |

> 换算：在 6 核 Ryzen 5 5600 上开启 21 维局部几何传感器、使用候选校准物理配置并**包含完整 4-epoch PPO 反向传播更新**时，端到端吞吐达到 **`144.4×` 实时**（**100 万决策步 / 300 万物理步约 5.8 分钟**）；在 748,310 三角天使城量级稠密网格下，单核稳态物理步速亦达 **`30.82×` 实时**且内存严格有界，全程零 PyTorch、零渲染器（D-055）。

---

## 3. 距离正式授权首轮短训的剩余前置项

1. **【`MOTION_V2` 10/10 已闭环】**：通过 PR #12（`4ad711e`）与 PR #13（`514acc1`），现行 `docs/MOTION_V2.md`（无需修改北极星 v2 采数脚本或 `tools/check_motion.py`）在为 `collision` 显式提供实测墙面 `contact_plane` 后，全部 **10/10** 项动作已于 60 Hz 与 20 Hz 端到端打通（其中 25° 斜撞精度 `99.97%` 且自动分离首碰 `109.88 HU/s` 与持续推墙 `117.13 HU/s`；未提供 `contact_plane` 时仍严格拒收）。
2. **【协作分工与下一里程碑】**：
   - 空中侧键冲量已在全部 10 包 48 趟上由 `31/48` 提升至 `39/48`（8 组有效转向 `38/40`，`fixed14` 4/4、`opposite14` 4/4、`wide14` 3/4），且 `bridge14.patch` 零冲突兼容（仅 `test_bridge14.py:74` 需随 180° 连续性同步更新断言）。待 Codex 完成余步碰撞与十动作短墙高差核查后，合入四条零冲突分支线并冻结 46 场 `motion-90-v1` 清单与 D-043 `stim-motion-v1` 配对实测。
3. **【用户 + Codex 签审】**：物理门槛通过后，由用户与 Codex 共同确认 `TrainingSignoff`（目标修订号、随机种子、基线、步数与时长上限），再启用 `training/runner.py` 执行首轮小规模对照实验（D-016）。
