# 114 连续空中转向与跑墙动力学离线校准分析（候选子步与因果输入时序）

- **基准分支 / 提交**：`codex/075-offline-probe-triage` @ `b881c1d8f4d09aab95c525d5e354c7f94097b5fd`
- **独立开发分支**：`antigravity/air-steer-wallrun-calibration`
- **范围与边界**：仅离线分析、候选代码实现与单元测试；未修改 `main` 与 `codex/075-offline-probe-triage`；未启动游戏客户端、未启动训练、未使用正式验收数据调参、未读取实测轨迹反向修正模拟器运行状态；**全部已验证物理常量保持原值，未做无依据重新拟合**。

---

## 1. 交付清单

| 文件 | 性质 | 说明 |
|---|---|---|
| `tools/headless_arena/substep11.py` | 新增候选模块 | 因果输入时序 `CausalInputSchedule`、144 Hz 进位相延续空中转向积分 `air_steer_substep` / `simulate_air_turn`、延迟敏感度包络 `delay_envelope`、144 Hz 墙跑切向/竖直精确跨阈值积分 `wall_step_substep` / `wall_vertical_exact_step`、三段墙跑事件分析 `analyze_wall_segments` |
| `tools/headless_arena/motion.py` | 最小可选挂钩 | 保持默认 `physics_config.json` 行为 100% 不变；仅在配置显式启用 `air_substep` / `wall_substep` 时接入 144 Hz 子步与步内入墙碰撞转换；新增 `Arena.wall_transition` 记录入墙/松键/超时/离墙/蹬墙子步事件 |
| `tools/headless_arena/config_candidate_substep11.json` | 候选配置 | 与 `physics_config.json` 保留完全一致的已验证参数，仅追加 `air_substep` 与 `wall_substep` 开关块，便于 Codex 通过 `Arena.reload()` 做 A/B 对照 |
| `tools/headless_arena/test_substep11.py` | 新增单元测试 | 18 项单测（配置守恒与拒绝、严格因果性、跨 $\pm 180^\circ$ 视角插值、60 Hz 驱动与原生 144 Hz 机器精度等价、延迟敏感度包络、步内入墙与 `rise_cutoff` 跨步、同墙蹬出排重、三段事件分析与蹬墙方向修正无回归） |
| `reports/114_air_steer_wallrun_substep.md` | 本报告 | 误差分解、候选修正原理、复测结果与后续实测字段需求 |

---

## 2. 任务一：连续空中转向误差分析与因果修正方案

### 2.1 误差来源分解（`air_accel = 500 HU/s²`, `projection = 60 HU/s`）

【已验证（离线解析 + 数值对照）】在保持 113 已确认的空中加速度 `500 HU/s²` 与投影上限 `60 HU/s` 不变的前提下，连续视角转向的侧向位移偏差由三个独立机制叠加产生：

1. **主机输入到运动响应的波动延迟 $\tau \in [14, 56]\text{ ms}$（主因）**：
   - 当转向达到投影饱和（$t_{\text{sat}} = 60/500 = 0.12\text{ s}$）后，侧向速度恒为 $60\text{ HU/s}$，故延迟灵敏度为 $\partial y / \partial \tau = -60\text{ HU/s}$。
   - 在实测延迟波动范围 `14–56 ms`（中值 `35 ms`，半宽 $\pm 21\text{ ms}$）下，单延迟抖动即引入 $\pm 1.26\text{ HU}$ 的开环侧移不确定区间。
   - **死区放大效应（按住 W 连续转视角）**：当初始速度 $v_0 = 260\text{ HU/s}$ 且按住 `W` 匀速转动视角时，在 $\Delta\psi \le \arccos(60/260) \approx 76.66^\circ$ 之前 $\mathbf{v}\cdot\hat{\mathbf{w}} \ge 60$，空中加速度恒为 0；全部侧向位移集中在跨越 $76.66^\circ$ 后的短窗口内，导致 `14–56 ms` 延迟使相对半宽放大至 **39.1%**。
   - **短窗效应（类似 112 `return9` 的 3.904 vs 6.438 HU）**：在 `0.16 s` 垂直转向窗中，无延迟 60 Hz 回放为 `6.489 HU`，而 144 Hz + `14–56 ms` 延迟区间为 `[2.546, 4.956] HU`（中值 `3.706 HU`），相对半宽高达 **32.5%**——从物理上解释了无延迟 60 Hz 回放为何显著偏大。
2. **60 Hz 步末视角保持的相位超前（等效 $-8.33\text{ ms}$ 负延迟）**：
   - 基线 `Arena.step(..., view_yaw=y_end)` 在整个 `16.67 ms` 步内保持步末视角 `y_end`，对连续转动视角等效于将输入波形整体提前半步（`+8.33 ms`）。在 `W` 连续转弯（`0 -> 120° / 0.40 s`）中，仅步末保持与步首保持一项即产生 `6.124` vs `4.924 HU`（**+1.200 HU**）的系统偏差。
3. **60 Hz 与 144 Hz 后步积分及投影截断离散误差**：
   - 后步积分（先更新速度再积分位移）在 60 Hz 与 144 Hz 之间存在 $\Delta y \approx a T \left(\frac{1}{120}-\frac{1}{288}\right)$ 的系统过估，叠加连续转向中每步仅检查一次 `60 - v·w` 截断，在长程连续转向（`A + 0->90° / 0.50 s`）产生 **`+1.225 HU`** 偏差。

### 2.2 定量对照表（`v0 = (260, 0) HU/s`，`air_accel = 500`，`projection = 60`）

| 场景 | 60 Hz 无延迟侧移 (HU) | 144 Hz 无延迟侧移 (HU) | 离散偏差 60−144 (HU) | 144 Hz + 14–56 ms 区间 [min, 35ms, max] (HU) | 延迟相对半宽 | 35 ms 偏转角 / 末速 |
|---|---:|---:|---:|---|---:|---|
| W + 连续转向 0→120° (0.40 s) | 4.924 | 5.058 | −0.134 | [1.862, 2.885, 4.120] | **39.1%** | 11.61° / 262.42 HU/s |
| A + 连续转向 0→60° (0.35 s) | 29.391 | 28.537 | +0.854 | [19.808, 22.522, 25.501] | **12.6%** | 35.04° / 233.07 HU/s |
| A + 连续转向 0→90° (0.50 s) | 52.756 | 51.531 | +1.225 | [41.123, 44.360, 48.053] | **7.8%** | 52.49° / 197.16 HU/s |
| 垂直 A 阶跃短窗 (0.16 s) | 6.489 | 6.206 | +0.283 | [2.546, 3.706, 4.956] | **32.5%** | 12.99° / 266.83 HU/s |
| 垂直 A 阶跃长窗 (0.40 s) | 20.889 | 20.606 | +0.283 | [16.856, 18.106, 19.356] | **6.9%** | 12.99° / 266.83 HU/s |

> 注：表中“60 Hz 无延迟”使用因果步首采样；若直接传入步末视角，W 连续转向 0→120° 会进一步抬高至 `6.124 HU`。

### 2.3 可泛化因果输入时序与积分修正方案（`substep11.py`）

- **严格因果输入流 `CausalInputSchedule`**：仅接收带单调时间戳的外部输入 `(t, direction, view_yaw)` 和非负配置延迟 `delay >= 0`，在任意时刻 $t$ 仅查询 $t_{\text{eff}} = t - \tau$ 之前的输入（单元测试已验证修改未来样本对输出零影响），**完全禁止读取实测位置/速度轨迹**。支持连续鼠标扫掠的最短弧线性插值（`yaw_mode="linear"`，安全跨 $\pm 180^\circ$ 跳变）与阶跃保持（`yaw_mode="hold"`）。
- **无相位漂移的 144 Hz 进位子步 `air_steer_substep`**：因为 $144 / 60 = 2.4$ 非整数，简单取整会退化为 120 Hz 或 180 Hz。方案在跨 60 Hz 粗步时维护余量状态 `AirSubstepState(v_sub, rem, t_grid)`，在每个严格因果的 $k/144\text{ s}$ 网格点执行一次 `dynamics5.steer` 并按后步位移积分（与已验证的 `brake_distance` / `distance_at_speed` 同一 144 Hz 机制）。在任意 5 个 60 Hz 步（`1/12 s` = 12 个 144 Hz 步）上，与原生 144 Hz 误差 $< 10^{-11}\text{ HU}$。
- **开环延迟包络评估 `delay_envelope`**：在离线校准阶段显式输出 `14–56 ms` 下的 `[min, nominal, max]` 区间与相对半宽。由上表可得直接工程结论：**按 `motion-90-v1` 的 10% 门槛，若直接用主机发键时间对齐，短窗（0.16 s）和 W 死区转向无法仅靠物理模型消除 32–39% 的主机抖动；必须（a）在采集侧以引擎端视角/输入生效边沿对齐零点，且（b）验收窗口具备足够幅值（如 `A` 连续转向 $\ge 0.45\text{ s}$ 或侧移 $\ge 25\text{ HU}$）**。

---

## 3. 任务二：跑墙动力学时序与 60 Hz vs 144 Hz 差异分析

### 3.1 四项结构性差异与 112 实测现象的对应关系

【已验证（源码审查 + 数值对照）】在不改变任何已验证墙跑指数参数（`wall_speed=380`, `wall_decay=3.57142857`, `wall_idle_decay=4`, `wall_vertical_decay=4`, `wall_down_speed=60`, `level_wall={rise_cutoff:120, rise_decay:5.3, sink:58}`, `wall_down_curve`, `wall_pitch`, `kick_up/out/along/inward`）的前提下，核查出 60 Hz 基线与 ~144 Hz 引擎运动步之间的四个定量差异：

1. **入墙碰撞时刻量化（步内碰撞漏检导致 `0–16.67 ms` 自由落体延迟）**：
   - 基线 `motion.py` 仅在 60 Hz 步首执行 `attach()`。若铁驭在步内 $t_{\text{hit}} \in (0, 1/60)$ 扫掠撞墙，基线在剩余 $(1 - t_{\text{hit}})\Delta t$ 内虽移除法向速度，但仍按自由落体（`g = 600`）滑行且不触发 `'wall'`、不启动墙面竖直衰减（$v_z = 210$ 时墙面减速度达 `-1420 HU/s²`，超过重力两倍）与切向加速，直到下一 60 Hz 步才记为入墙。
   - 当 $v_z = 200\text{ HU/s}$、步内中点（`t_hit = 8.79 ms`）撞墙时，基线入墙高度偏高 **`+1.535 HU`**——直接复现并解释了报告 112 中“回溯 1/144 s 使四场入墙高度误差由 `1.32–1.61 HU` 降至 `0.002–0.24 HU`”的现象，且**无需任何实测轨迹回溯**。
2. **竖直速度衰减积分方式（60 Hz 梯形 vs 144 Hz 后步，叠加 `rise_cutoff = 120` 跨步误差）**：
   - 基线 `motion.py:412-420` 将墙面竖直指数衰减拆为扫掠前后两个半冲量（等效 60 Hz 梯形积分），而地面起步/制动已验证引擎为 144 Hz 后步积分（先更新速度再位移）。
   - 因为墙面竖直速度单调递减，60 Hz 梯形相对 144 Hz 后步系统性**高估高度** `+0.362 至 +0.546 HU`（$v_{z0} \in [60, 120]\text{ HU/s}$），与报告 112“沿墙位置插值后回放高度偏高 `0.31–0.46 HU`”高度吻合。
   - 此外，当 $v_z$ 在 60 Hz 步内跨越 `rise_cutoff = 120 HU/s` 时，基线整步维持较陡的 `rise_decay = 5.3`，导致末竖速产生最高 `0.46 HU/s` 的相位相关误差；候选 `wall_vertical_exact_step` 在跨越 `120 HU/s` 处精确分段切换至 `4.0`。
3. **切向速度积分（60 Hz 后步 vs 144 Hz 后步）**：
   - 加速段（`240 -> 380 HU/s`, `0.50 s`）：60 Hz 后步比 144 Hz 后步多走 **`+0.558 HU`**。
   - 松键滑行段（`360 -> 0 HU/s`, `wall_idle_decay = 4.0`, `0.50 s`）：60 Hz 后步比 144 Hz 后步少走 **`-1.489 HU`**。
4. **松键、超时与离墙事件时序**：
   - 基线 `motion.py:412` 仅在 `abs(target) > 1e-6` 时应用墙面竖直衰减；一旦在墙上松开 `W`（`target = 0`），水平按 `wall_idle_decay = 4` 衰减，而竖直立刻切回自由落体 `g = 600`（候选代码保留该默认行为 `idle_vertical="gravity"`，同时提供可切换对照分支 `idle_vertical="decay"` 供实测判定，**不做无依据拟合**）。
   - 若 `wall_age` 在 60 Hz 步内达到 `wall_limit = 1.5 s`（例如步内入墙后累计到 1.5 s），基线会额外多跑最多 16.67 ms 才脱墙；候选 `wall_step_substep` 在精确 `wall_limit - wall_age` 处切分并转入自由落体，记录 `wall_transition['kind'] == 'limit'`。

### 3.2 定量对照表（保持全部已验证墙跑参数不变）

#### 表 2A：纯墙跑 0.50 s（30 步 @ 60 Hz = 72 步 @ 144 Hz，`v_tan0 = 240 -> 380 HU/s`，平视 `level_wall`）

| 入墙竖速 $v_{z0}$ (HU/s) | 60 Hz 梯形高度变化 (HU) | 144 Hz 候选高度变化 (HU) | 高度差 60−144 (HU) | 沿墙位移差 60−144 (HU) | 末竖速 60 Hz / 144 Hz (HU/s) |
|---:|---:|---:|---:|---:|---|
| 0.0 | −16.458 | −16.636 | +0.178 | +0.558 | −50.151 / −50.151 |
| 60.0 | −3.483 | −3.845 | **+0.362** | +0.558 | −42.030 / −42.030 |
| 80.0 | +0.842 | +0.419 | **+0.423** | +0.558 | −39.324 / −39.324 |
| 120.0 | +9.492 | +8.946 | +0.546 | +0.558 | −33.910 / −33.910 |
| 150.0 | +14.213 | +13.763 | +0.451 | +0.558 | −31.044 / −30.905 |
| 180.0 | +18.793 | +18.604 | +0.189 | +0.558 | −28.464 / −28.005 |
| 210.0 | +24.021 | +23.468 | +0.553 | +0.558 | −25.454 / −25.194 |
| 240.0 | +29.157 | +28.350 | +0.807 | +0.558 | −22.586 / −22.459 |

#### 表 2B：斜向逼近步内撞墙对照（墙面 $x=100$，$v_x=140$，$v_y=220$，共 0.50 s）

| 初始 $x_0$ / $v_{z0}$ | 候选精确入墙 $t_{\text{hit}}$ | 基线入墙高度 (HU) | 候选入墙高度 (HU) | 入墙高度滞后 (HU) | 墙跑段高度变化 基线 / 候选 (HU) |
|---|---:|---:|---:|---:|---|
| 83.5 / 200.0 | 3.79 ms | 63.250 | 60.740 | **+2.510** | 21.238 / 21.575 |
| 82.8 / 200.0 | 8.79 ms | 63.250 | 61.715 | **+1.535** | 21.238 / 21.222 |
| 82.1 / 200.0 | 13.79 ms | 63.250 | 62.690 | **+0.560** | 21.238 / 20.868 |
| 82.8 / 120.0 | 8.79 ms | 61.917 | 61.011 | **+0.905** | 7.904 / 8.124 |
| 82.8 / 80.0 | 8.79 ms | 61.250 | 60.660 | **+0.590** | −0.652 / −0.355 |

### 3.3 保留项验证

- 所有已验证墙跑指数参数及蹬墙方向修正（`kick_up=230`, `kick_out=205`, `kick_along=80`, `kick_inward={normal:320, along:74, degrees:33}`）原样保留。
- 单元测试 `test_verified_wall_kick_and_inward_direction_preserved` 在 `yaw = 90° / 75° / 60°` 三组朝向下验证候选配置与基线在同起跳态下蹬墙后三维速度逐分量一致（`atol = 1e-10`）。

---

## 4. 缺失实测轨迹与后续实测需求（供 Codex 提供）

本分支仅做离线分析与候选实现，**尚未获得以下实测逐帧/边沿轨迹以完成候选方案的实机交叉验证**。建议 Codex 后续在开发场次（不计入 `motion-90-v1` 46 场正式留出）中提供脱敏后的如下字段：

### 4.1 连续空中转向所需字段

| 字段 | 单位 / 格式 | 用途 |
|---|---|---|
| `trial_id`, `seq`, `t_host_s`, `t_engine_s` | 整数 / 秒 | 区分主机发送时刻与引擎生效时刻，分离延迟波动与物理积分 |
| `input_dir_host`, `yaw_host_deg` | `(f, r)` / 度 | 主机发出的按键轴与连续鼠标视角序列（供 `CausalInputSchedule` 开环回放） |
| `input_dir_engine`, `yaw_engine_deg`, `pitch_engine_deg` | `(f, r)` / 度 | 引擎端首次观测到的视角/轴变化时刻，用于核实 `14–56 ms` 波动是来自主机注入管线还是客户端渲染帧排队 |
| `pos_hu`, `vel_hu_s`, `on_ground` | 3-向量 HU、HU/s、bool | 独立对照 `60 Hz` vs `144 Hz`、`linear` vs `hold` 在侧移、偏转角与末速上的真实残差 |
| `event_kind` | `jump` / `yaw_change` / `double` / `land` | 按运动起跳与首次视角生效边沿对齐零点 |

**推荐对照实验设计**：
1. 固定起跳初速（260 HU/s），做两组长窗转向（`A` 保持 + 0→90° 连续转 0.50 s；`W` 保持 + 0→120° 连续转 0.55 s），各做正反方向配对。
2. 分别用 `t_host_s`（配 `delay_envelope(14–56 ms)`）和 `t_engine_s`（`delay=0`）驱动 `substep11.simulate_air_turn`，直接验证：对齐引擎生效边沿后，144 Hz 候选回放的侧移、偏转角与末速误差是否均落入 `motion-90-v1` 90% 门槛内。

### 4.2 跑墙动力学所需字段

| 字段 | 单位 / 格式 | 用途 |
|---|---|---|
| `event_kind` | `jump`, `wall_start`, `key_release`, `wall_detach`, `wall_kick`, `land` | 对应 `analyze_wall_segments` 的三段切分，避免末帧采样混入松键后段 |
| `t_event_s`, `t_host_release_s` | 秒 | 量化松键指令到游戏内轴归零及离墙的真实时间差 |
| `pos_hu`, `vel_hu_s`, `wall_normal` | 3-向量 | 检验步内入墙 `wall_transition['entry']` 高度与初竖速，核对 `1.32–1.61 HU` 误差是否彻底消除 |
| `is_wall_running`, `on_ground`, `input_dir_engine`, `view_yaw_deg`, `view_pitch_deg` | bool / 2-向量 / 度 | 区分平视 `level_wall` 与俯仰 `wall_down_curve` / `wall_pitch` 分支 |
| `pre_contact_sample`（入墙前最近空中样本） | `(t, pos, vel)` | 用于离线复核入墙步是否跨越 `rise_cutoff = 120 HU/s`，无需向模拟器注入实测态 |

**关键待实测判定点**：
1. **松键后至离墙段（`key_release -> wall_detach`）竖直规律**：实测保持贴墙但松开 `W`（0.10–0.25 s）的竖直速度变化，直接对照候选 `idle_vertical="gravity"`（当前默认，自由落体 `-600 HU/s²`）与 `idle_vertical="decay"`（墙面指数衰减），以实测数据二选一，避免主观猜测。
2. **自然超时脱墙（`wall_age = 1.5 s`）**：核对自然脱墙时刻是否存在 60 Hz 步末滞后，以及候选步内 `limit` 切分是否降低末段高度误差。
3. **高入墙竖速跨越 `120 HU/s` 对照**：选取 $v_{z0} \in [150, 220]\text{ HU/s}$ 与 $v_{z0} \in [40, 100]\text{ HU/s}$ 两组平视直墙样本，验证 144 Hz 后步 + 精确 `rise_cutoff` 切换能否将全组墙跑高度变化相对误差稳定压至 10% 以内。

---

## 5. 验证结果

- `cd tools/headless_arena && python -B -m unittest discover -v`：**84/84 通过**（原 65 项全通过无回归 + 新增/扩充 `test_substep11.py` 19 项全通过，耗时 0.387 s）。
- `python -B -m unittest tests.test_motion_gate`：**14/14 通过**。
- 限制声明：以上全部为离线确定性单测与开发批开环对照，未包含 `motion-90-v1` 46 场正式留出验收，不构成训练放行依据。

---

## 6. Revision 2：响应 Codex `0e5d8e8` / `78a2571` 交叉验证与机制核查

根据 Codex 发布的 `0e5d8e8`（28 趟开发轨迹与 `ab.json`）及 `78a2571`（`host12.json`，4 场 14 趟真实主机键盘/鼠标流），本轮仅保留全部已验证物理常量、**不做任何参数拟合**，完成四项定位与修正：

### 6.1 严格因果契约修复与预给定整步目标分离（`substep11.py` / `motion.py`）

- 【已验证】复现并修复了 Codex 指出的 `CausalInputSchedule` 相邻右端点泄露（`rows=[(0.,(1,0),0.),(.1,(1,0),yaw)]`, `delay=0.04`, `t=0.07` 原先返回 `±27°`）：
  - `CausalInputSchedule` 默认改为 `yaw_mode="hold"`，严格仅使用 $t_k \le t - \text{delay}$ 的历史样本。
  - `CausalInputSchedule(..., yaw_mode="linear")` 增加墙钟因果闸门 `t1 <= t`：仅当区间两端点在当前时刻 $t$ 均已观测到时才允许插值；凡 $t_1 > t$（含 Codex 反例与 `delay=0`）一律保持 `y0`，彻底消除未来泄露。
  - 新增独立类 `PlannedInputSchedule` 承载预先给定的整步指令斜坡（如 `Arena.step(..., view_yaw=y_end, view_yaw_start=y_start)`），与严格观测流契约分离。
  - `config_candidate_substep11.json` 的 `air_substep.yaw_mode` 切换为 `"hold"`：在 `0e5d8e8` 23 趟 `SetAngles` 阶跃轨迹上直接还原每段真实 $\Delta\mathbf{v}$ 方向（0.00°），且在 `host12.json` 留出批上三项指标均优于 `"linear"`。

### 6.2 站姿 `W -> A/D` 侧键冲量（`standing_air_lurch`）定位与未调参交叉验证

- 【已验证（源码 + `host12.json` batch 2 诊断 + batch 1/3 留出交叉验证）】
  - **根因**：`motion.py` 原在 `view_yaw is not None` 分支仅检查蹲姿 `dynamics6.slide_lurch`，完全绕过了 `dynamics4.air_velocity`（已验证的 `air_response.turn_curve`），导致站姿 `W -> A/D` 退化为纯 `500 HU/s²` 空中加速（`±13°` vs 实测 `±44.5°`）。此外，`batch 1/3` 中有 3 趟在切键同 60 Hz 步已收到首包鼠标（`yaw = ±2.41°`，`|\mathbf{v}\cdot\hat{\mathbf{w}}|/|\mathbf{v}| = 0.0420 > alignment_margin = 0.025`）。
  - **修正**：在 `substep11.py` 新增 `standing_air_lurch()`，**零新增拟合参数**，原样复用已验证的 `air_response.turn_curve`、`speed_margin`、`minimum_cos`（0.2 ≈ 11.5°）及 `dynamics4` 冲量公式，并在 `motion.py` 中仅于 `air_substep.standing_lurch=True` 且站姿纯侧键上升沿 `side_edge` 时触发（默认 `physics_config.json` 保持 100% 不变）。
  - **开环对照结果（`host12.json`，仅读初态与主机键鼠，无轨迹反馈）**：

| 数据子集 | 模型 | 三项同时 ≤10% | 偏转角 MAE (°) | 侧移 MAE (HU) | 末速 MAE (HU/s) |
|---|---|---:|---:|---:|---:|
| `batch=2`（诊断集，4 趟无鼠标切键） | A (`physics_config.json`) | 0 / 4 | 28.3576 | 78.3346 | 25.7596 |
| `batch=2`（诊断集，4 趟无鼠标切键） | B2 (`config_candidate_substep11.json`) | **4 / 4** | **1.7116** | **6.1109** | **1.0273** |
| `batch=1+3`（未触碰交叉验证，8 趟） | A (`physics_config.json`) | 2 / 8 | 13.1122 | 41.0422 | 47.5016 |
| `batch=1+3`（未触碰交叉验证，8 趟） | B2 (`config_candidate_substep11.json`) | **8 / 8** | **0.8611** | **2.8044** | **1.6988** |
| 全部转向 `batch=1+2+3`（12 趟） | A (`physics_config.json`) | 2 / 12 | 18.1940 | 53.4730 | 40.2542 |
| 全部转向 `batch=1+2+3`（12 趟） | B2 (`config_candidate_substep11.json`) | **12 / 12** | **1.1446** | **3.9066** | **1.4750** |

- 【未知 / 未覆盖边界】`host12.json` 在切键步的视角偏角仅覆盖 `0°` 与 `±2.41°`；若起跳后先大幅转视角（如 `15°–45°`）再按侧键，真实游戏冲量锥角边界与是否按 `wish` 或 `perp` 施力仍需后续实测确认。

### 6.3 `0e5d8e8` 5 趟平视直墙 `held_z` 与 `release_vz` 独立复核

- 【已验证】**`held_z` 与积分方式复核**：在脱离时钟偏移的纯空间曲线 $z(y)$ 对照中，保持全部已验证 `level_wall` 常量不变，144 Hz 后步积分取得 `MAE z(y) = 0.335 HU`、`MAE peak_z = 0.318 HU`（仅占 `+28.5 HU` 爬升幅度的 **1.1%**），显著优于 144 Hz 中点积分（`0.527 HU`）和前步积分（`1.238 HU`）。`ab.json` 中 `held_z` 仅 2/5 落入 10% 的主因并非墙跑积分公式错误，而是两项边界效应叠加：
  1. **净变化近零抵消**：`T5/T7/T10` 先爬升 `+28.7 HU`（`19 → 47.7 HU`）再回落 `-25.8 HU` 至 `21.9 HU`，净 `held_z` 仅 `2.77–3.09 HU`，10% 容差仅 `±0.28 HU`（等效松键时刻 `±4.8 ms`，小于单个 60 Hz 半步 `±8.33 ms`）。
  2. **双时钟与入墙预接触边界**：`wall_start` 记录在撞墙前 `0.31–1.53 HU`（`1.4–7.0 ms` 弹道过渡），导致 `entry_z` 偏高 `0.37–1.65 HU`；同时 `key_release` 属于服务端周期轴回调，相对物理时钟存在 `+45–62 ms` 时滞（直接解释了 `held_time` 的 `77 ms` 差值），主机松键量化则提前 `11–35 ms`。建议正式 46 场 `wall_run` 窗避开“爬升与下落相互抵消（净 `|dz| < 5 HU`）”的临界时长。
- 【已验证】**`release_vz` 的 `+4.17 HU/s` 恒定偏移**：`key_release` 回调记录的是进入松键态并执行首个 144 Hz 空转步（$v_z - 600/144 = -4.167\text{ HU/s}$，$v_y e^{-4/144}$）后的速度。`motion.py` 保留 `wall_transition['release']` 原有 `contact_feet`/`contact_vel`（步首松键瞬态，不破坏既有对照），同时追加 `post_idle_time`、`post_idle_feet`、`post_idle_vel`；5 趟实测对比 `post_idle_vel[2]` 使 `release_vz` MAE 由 **`4.1898 → 0.1341 HU/s`**（31× 下降）。
- 【已验证 / 待实测机制线索】
  - **23 趟 `W` 连续转向（`0e5d8e8`）**：按重力反推物理时钟，19 趟未饱和首步的视角生效相对时滞全部量化为 $1/144\text{ s}$ 的整数倍（`{2, 3, 5, 6, 7} / 144 s` = `13.9–48.6 ms`），分成 20 Hz 服务端快照相位簇（`2/144 s` 簇全过、`5–7/144 s` 簇全败），而非物理模型误差。
  - **松键后空转竖速（10 样本）**：候选配置按 Codex 建议保持 `idle_vertical="gravity"`（MAE `9.80` vs `decay` `57.51 HU/s`）；离线反演观察到按切向速度时钟对齐时实测更贴近线性阻力 $dv_z/dt = -600 - k v_z$（$k \approx 1.25\text{ s}^{-1}$，时钟无关 MAE 由 `14.15 → 0.23 HU/s`），该项记为待 Codex 独立验证线索，**未写入候选配置**。

---

## 7. Revision 3：响应 Codex `cf78c0a..17bcae9` 三项专项任务（侧键冲量投影、主动视角优先与子步超时边界）

围绕 Codex 在 `codex/pr2-development-ab` 新增的 `lead13`/`cone13`/`slow13`/`rate13`/`span13`/`release13` 开发包及 `e33d66c`/`0e45ad4`/`17bcae9` 补丁，本轮**零新增拟合参数、零轨迹反馈**，完成以下三项修复与审计：

### 7.1 先转后换键 `W -> A/D` 零参数边界一致投影律（`standing_air_lurch`）

- 【已验证】**根因定位**：`c3964a2` 中的 `standing_air_lurch()` 沿用了 `abs(aligned) > minimum_cos (0.2)`（$\arcsin(0.2) = 11.54^\circ$）硬截断，在 `lead13`/`cone13`/`slow13` 中 8/12 趟预转角达到 `12.5°–32.6°` 时直接抑制侧键冲量（导致 12 趟仅 4/12 通过）；而若简单移除阈值并沿用 `v_hat * along + wish * across`，在预转角较大时会多扣反向分量 `-\text{across}\sin\theta`（例如 `lead13[2]` 预测 `vx=84` vs 实测 `160.1 HU/s`）。
- 【已验证】**零参数边界一致投影公式**：令 $\hat{\mathbf{v}} = \mathbf{v}/\|\mathbf{v}\|$，$\hat{\mathbf{w}} = \mathbf{w}/\|\mathbf{w}\|$，内积 $c = \hat{\mathbf{v}}\cdot\hat{\mathbf{w}}$，垂向分量 $\mathbf{w}_\perp = \hat{\mathbf{w}} - c\hat{\mathbf{v}}$，仅复用已验证的 `air_response.turn_curve`（`along`, `across`）与 `speed_margin`：
  $$v_{\text{along}} = \|\mathbf{v}\| - (\|\mathbf{v}\| - \text{along})(1 - c), \qquad \mathbf{v}_{\text{new}} = v_{\text{along}}\hat{\mathbf{v}} + \text{across}\,\mathbf{w}_\perp$$
  - 精确满足全部边界恒等式：$\hat{\mathbf{w}} = +\hat{\mathbf{v}}$（$c=+1,\mathbf{w}_\perp=0$）返回 `None` 零阻力；$\hat{\mathbf{w}} = -\hat{\mathbf{v}}$（$c=-1,\mathbf{w}_\perp=0$）返回 `None` 排除纯反向；$\hat{\mathbf{w}} \perp \hat{\mathbf{v}}$（$c=0,\mathbf{w}_\perp=\hat{\mathbf{w}}$）退化为已验证 `dynamics4` 精确公式 `along * v_hat + across * w_hat`；全圆域连续平滑无截断悬崖。
- 【已验证】**严格因果开环对照结果（全部 7 个开发包 36 趟，仅读初态与主机键鼠流，无轨迹反馈）**：

| 数据包 | 趟数 | `c3964a2` (旧) 通过 | Revision 3 (步首鼠标) 通过 | 偏转角 MAE (°) | 侧移 MAE (HU) | 末速 MAE (HU/s) | 同帧切键前鼠标排序诊断 MAE (° / HU / HU/s) |
|---|---:|---:|---:|---:|---:|---:|---|
| `host12.json` | 12 | 12/12 | **12/12** | 1.013 | 4.059 | 1.554 | 0.981 / 4.299 / 1.577 |
| `general12.json` | 4 | 4/4 | **4/4** | 0.267 | 0.818 | 1.924 | 0.267 / 0.818 / 1.924 |
| `lead13.json` (`15°–33°`) | 4 | 0/4 | **4/4** | 2.835 | 4.879 | 7.834 | **1.733 / 3.961 / 5.534** |
| `cone13.json` (`5°–13°`) | 4 | 2/4 | **4/4** | 0.576 | 3.027 | 3.969 | 0.899 / 4.757 / 3.918 |
| `slow13.json` (`8°–16°`) | 4 | 2/4 | **4/4** | 0.205 | 2.240 | 3.928 | **0.123 / 3.052 / 2.235** |
| **核心 5 包合计** | **28** | **20/28** | **28/28** | — | — | — | **28/28** |
| `rate13.json`（0.56 s 极小角） | 4 | 0/4 | 0/4 | 0.158 | 0.348 | 0.258 | 同左（实测 `0.16°`，不自动豁免） |
| `span13.json`（0.80 s 纯 W） | 4 | 1/4 | 1/4 | 0.173 | 2.737 | 0.527 | 同左（方向/末速 4/4，侧移受落地高度差影响） |

### 7.2 `e33d66c`（`passive_wall_yaw`）主动输入优先审计

- 【已验证】核查 `e33d66c` 与 PR #2 `motion.py` / `substep11.py`：`Arena.step()` 始终严格服从调用方传入的主动 `view_yaw`，`CausalInputSchedule` 仅消费外部输入样本，**绝不**在有主动鼠标/实测视角样本时隐式叠加或覆盖被动回正视角。新增单测 `test_wall_substep_exact_timeout_pre_step_jump_and_active_yaw_precedence` 锁定该行为。

### 7.3 `0e45ad4`/`17bcae9`（`wall_detach`）子步超时边界与 `release13` 审计

- 【已验证】**定位并修复两项 `wall_substep` 超时边界缺陷（不重复实现 Codex 的 `wall_detach` 状态机）**：
  1. **中步超时后次帧误重贴与 `double_available` 遗漏**：当 `midstep_entry=True` 在步内非零时刻上墙（形成分数 `wall_age`）时，`wall_limit` 会在第 105 步的步内由 `wall_step_substep` 触发 `hit_limit=True`。旧版在重置 `wall_normal=None, wall_age=0` 时未写入 `kicked_from` 与 `double_available=True`，导致持续按 `W` + `wall_side` 时第 106 步立刻重新贴回同一面墙。现已在 `wall_substep` 启用路径下于精确帧超时与步内超时统一写入 `kicked_from = normal`、`double_available = True` 并在 `wall_transition['limit']` 显式暴露 `post_dt`（剩余步内下落时间），同时默认 `physics_config.json` 保持 0 改动。
  2. **同帧 `jump_offset < 0` 附墙优先**：在 `wall_substep` 启用路径下，若精确到达 `wall_limit` 帧出现 `pressed and (jump_offset or 0) < 0`，判定该起跳边沿发生在超时之前并执行附墙蹬跳（与 Codex `test_grace13.test_pre_step` 一致）。
  3. **合并 `0e45ad4`/`17bcae9` 时的显式接口注意**：当 `wall_substep` 与 `wall_detach` 合并后，因 `midstep_entry` 会产生分数 `wall_age`，步顶 `wall_expired` 不会触发，必须在 `hit_limit` 分支同步接入 `wall_detach`（施加 `outward` 推力与 `-drop_speed`，并以 `detach_state = (post_dt, normal)` 启动 0.20 s 宽限窗计时）。
- 【已验证】**`release13.json`（8 趟正反直墙松键）复核**：`wall_transition['release']['post_idle_vel'][2]`（首 144 Hz 空转步 `-600/144 = -4.167 HU/s`）使 8 趟 `release_vz` MAE 由 **`4.3485 → 0.5105 HU/s`**（8.5× 下降），在独立批次上再次验证了 `post_idle_vel` 机制。
- 【已验证】**单测复跑**：`tools/headless_arena` **86/86 PASS**（新增 `standing_air_lurch` 预转角/对称性单测及 `wall_substep` 超时/同帧排序/主动视角优先单测），`tests/test_motion_gate` **14/14 PASS**。仍未进入正式 46 场验收与训练。

---

## 8. Revision 4：响应 Codex `d3ce8be` / `d2873e8` 反例（`wide14`/`opposite14`/`fixed14`）的截断弦长向量混合律

针对 Codex 在 `d3ce8be` 发布的 3 组大偏角/反向/停鼠反例（`wide14` 0/4、`opposite14` 2/4、`fixed14` 0/4）以及 `179.999°` vs `180°` 反向不连续审查意见，本轮通过拆解全部 36 趟无/去 `air_accel` 实测首步冲量 $\Delta\mathbf{v} = \mathbf{v}_1 - \mathbf{v}_0$，**不引入任何新拟合参数**，定位到真实引擎的两段式几何机制并完成修正：

### 8.1 实测机制发现与零参数截断弦长向量混合律（`standing_air_lurch`）

- 【已验证】**双区特征（全部 25 趟零 `air_accel` 污染样本无一例外）**：
  1. **早段/大偏角截断区**（`host12 b2t0/1`、`cone13`、`slow13`、`lead13`、`fixed14`）：$|\Delta\mathbf{v}|$ 恒定钳位在 **`185.0–185.8 HU/s`**（即 `turn_curve[0]` 自身给出的 $\|(158.7 - 260,\,154.8)\| = 185.00\text{ HU/s}$），此时 $|\mathbf{v}_1| < 260\text{ HU/s}$。
  2. **晚段/小偏角保速区**（`host12 b2t2/3`、`host12 b3t2/3`、`opposite14 b11t2/3`）：$|\Delta\mathbf{v}| < 185.0\text{ HU/s}$ 未触发钳位，此时 $|\mathbf{v}_1| = 260.2\text{ HU/s}$ 严格保速。
  3. **大偏角方向检验（`wide14 b10t3`）**：纯等比例球面旋转 SLERP 在 `b10t3` 给出 `-78.4° / -109.8 HU / 165.1 HU/s`（误差超 20°），而向量混合律直接给出 `-54.5° / -71.0 HU / 123.4 HU/s`，贴合实测 `-57.7° / -68.2 HU / 116.0 HU/s`。
- 【已验证】**零参数公式（全部量直接由已验证 `air_response.turn_curve` 与 `sprint` 导出）**：
  $$\Delta v_{\max} = \sqrt{(\text{along}_0 - v_{\text{sprint}})^2 + \text{across}_0^2} \approx 185.00\text{ HU/s}$$
  $$\phi_{90,k} = \begin{cases} 2\operatorname{atan2}(v_{\text{sprint}} - \text{along}_k,\,\text{across}_k), & \sqrt{\text{along}_k^2 + \text{across}_k^2} < v_{\text{sprint}} - 1 \\ \operatorname{atan2}(\text{across}_k,\,\text{along}_k), & \text{否则} \end{cases}$$
  $$k = \tan\phi_{90}(\text{air\_age}),\quad f = \frac{k}{1 + k},\quad \mathbf{v}_{\text{target}} = \|\mathbf{v}\|\frac{(1-f)\hat{\mathbf{v}} + f\hat{\mathbf{w}}}{\|(1-f)\hat{\mathbf{v}} + f\hat{\mathbf{w}}\|},\quad \mathbf{v}_{\text{new}} = \mathbf{v} + \operatorname{clamp}(\mathbf{v}_{\text{target}} - \mathbf{v},\,\Delta v_{\max})$$
- 【已验证】**`179.999°` vs `180°` 连续性**：移除旧版 `norm(perp) <= 1e-9 -> return None` 的 202.6 HU/s 跳变分支后，在 `f > 0.5`（如 `age=0.15 s`：`75.001` 对 `75.001 HU/s`，差 `0.0029 HU/s`）与 `f < 0.5`（如 `age=0.302/0.363/0.40 s`：`260.000` 对 `260.000 HU/s`，差 `≤ 0.032 HU/s`）均连续。
- 【未知 / 未实测边界】在单点 `f == 0.5`（约 `air_age ≈ 0.285 s`）且严格反向 `180°` 时，$(1-f)\hat{\mathbf{v}} + f\hat{\mathbf{w}} = \mathbf{0}$ 为反平行零向量抵消奇点（当前按 `-v_arr` 安全回退，无 NaN）；180° 反向冲量尚无实机样本实证。

### 8.2 全量 10 包 48 趟严格因果开环对照（保留全部旧包与失败，不择优）

| 数据包 | 趟数 | `27a746b` (step) | **Revision 4 (step)** | **Revision 4 MAE (° / HU / HU/s)** | Revision 4 (key) | 失败趟说明（全部保留） |
|---|---:|---:|---:|---|---:|---|
| `host12.json` | 12 | 12/12 | 11/12 | `1.016 / 4.217 / 1.186` | 11/12 | `b2t3` 侧移 `10.5%`（`sim_age=0.3167` 较 `h_age=0.3254` 量化早 `8.7 ms`） |
| `general12.json` | 4 | 4/4 | **4/4** | `0.267 / 0.818 / 1.924` | 4/4 | — |
| `lead13.json` | 4 | 4/4 | **4/4** | **`0.558 / 2.755 / 2.633`** | 4/4 | 较旧版 `2.84° / 4.88 / 7.83` 大幅收敛 |
| `cone13.json` | 4 | 4/4 | **4/4** | `0.788 / 3.218 / 3.702` | 4/4 | — |
| `slow13.json` | 4 | 4/4 | **4/4** | **`0.095 / 3.550 / 1.132`** | 4/4 | — |
| `wide14.json` | 4 | 0/4 | **3/4** | **`3.966 / 6.077 / 8.015`** | 3/4 | `b10t2` 超差（`t_eng(jump)-t_host(jump)=-15.7 ms`，落于陡坡段） |
| `opposite14.json` | 4 | 2/4 | **4/4** | **`1.301 / 6.329 / 0.244`** | 3/4 | step 全过；key 下 `b11t2` 侧移 `13.6%` |
| `fixed14.json` | 4 | 0/4 | **4/4** | **`0.916 / 2.769 / 2.999`** | 4/4 | 停鼠 `74–80 ms` 45° 末速由 `205/210` 修正至 `254.4/266.2`（实测 `255.4/261.4`） |
| **8 组有效转向合计** | **40** | **30/40** | **38/40** | — | **37/40** | — |
| `rate13.json` | 4 | 0/4 | 0/4 | `0.158 / 0.348 / 0.258` | 0/4 | 0.56 s 极小角 `0.16°`，不自动豁免 |
| `span13.json` | 4 | 1/4 | 1/4 | `0.173 / 2.737 / 0.527` | 1/4 | 方向/末速 4/4，侧移受落地高度差影响 |
| **全部 10 包合计** | **48** | **31/48** | **39/48** | — | **38/48** | **未冻结、未进入正式留出或训练** |

- 【已验证】`tools/headless_arena` **86/86 PASS**，`tests/test_motion_gate` **14/14 PASS**；未改动 `motion.py`，与 Codex `d2873e8` `bridge14.patch` 零冲突兼容。
