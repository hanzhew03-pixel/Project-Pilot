# PR #2 开发轨迹与 A/B 交叉验证

基准 b881c1d，候选 06a569c。仅开发场，不得放入正式 46 场。8 个匿名场次，23 趟连续 W 转向，5 趟平视直墙。只导出白名单运动字段，删除本机路径、场次原名、绝对时间与地图坐标。未上传原始日志、地图或用户标识。各窗口来自同一批历史实机数据，不能视为 28 场独立采样。

## 读数

运行 `python -B verify.py` 校验结构并复算 MAE。ab.json 的每个指标依次为 [实测, A, B]。A 用 PR 的 physics_config.json，与基准配置校验一致。B 用 config_candidate_substep11.json 原值。两组均用该 PR 的 Arena，重置相同的起点和初速，使用相同地图、输入带和步长，步中无轨迹反馈。不将任何候选合入正式配置。

| 误差 MAE | A | B |
|---|---:|---:|
| 偏转角 ° | 1.8174 | 1.7370 |
| 侧移 HU | 3.2218 | 2.3359 |
| 末速 HU/s | 3.0826 | 3.2312 |
| 入墙相对高度 HU | 1.7283 | 0.7781 |
| 入墙竖速 HU/s | 4.5311 | 2.0290 |
| 持键段高度变化 HU | 0.5197 | 0.5173 |
| 持键段沿墙距离 HU | 7.2435 | 6.9579 |
| 持键段时间 s | 0.0813 | 0.0772 |
| 松键竖速 HU/s | 4.2413 | 4.1887 |

偏转、侧移、末速三项相对误差同时不超过 10% 的转向窗口 A 5/23、B 7/23。持键高度变化 A、B 均仅 2/5。B 仅改 yaw_mode=hold 的附加诊断为 1.7921°、2.4830 HU、2.9668 HU/s。不要据此冻结。转向指标按起跳至落地，回放取落地前一帧速度与落地位置。墙跑以 entry、release 的步内状态计，时间含步内偏移，位置相对放置点。转向偏角带符号，起跳均沿 +X。

## traces.json 字段及时间基准

- trial_id 对应 ab.json。session 只用于聚类。samples 为实机原顺序，seq 从零起。位置 pos_hu 相对于 origin_seq 对应放置点，速度 vel_hu_s 单位 HU/s。墙跑前几行属预备助跑，不能把放置动作计入位移。墙面法线按场地推定为 −X，非引擎逐帧实测。
- host_edges 的 t_host_s 相对本窗口首次 W 按下，input_dir_host 为事件后 [前,右]，seq 为主机发送时最后看见的样本。samples、engine_edges 的 t_engine_s 相对首个脚本样本，后者 seq 指向回调时的下一行。两个零点未做硬件同步，不能直接相减当作端到端延迟。回调与采样时间可能倒序，保留原始顺序。
- 采样记录 input_dir_engine、yaw_engine_deg、on_ground、is_wall_running。视角由服务器脚本 SetAngles 分段更新，yaw_change 表示 samples 中首次看到变化。连续变化跨度 0.717–0.767 s。无主机鼠标发送事件，yaw_host_deg 和未读取的 pitch_engine_deg 留空。command_pitch_deg 是已知平视指令。没有 A 键长窗和独立鼠标到引擎的双时钟序列。请勿将相邻样本反插成实测输入。
- 原回放采用 60 Hz，起点为 origin_seq。主机相对时间扣除 origin_seq 与首帧引擎时间差后就近取步，视角采用就近取步后已可见的最后一个 sample 或 yaw_change；jump/leave/land 等回调不驱动控制。墙跑用 +X 探测。转向的脚本视角是控制输入代理，未使用中途位置或速度修正。
- 墙跑 engine_edges 保留 wall_start、key_release、wall_detach 的 t_event_s、位置、速度、前轴。t_host_release_s 为主机松键。pre_contact_sample 为最近离地事件 leave，早于入墙，不能当作上一物理步。wall_touch 是原有墙面接触回调。切勿把 wall_touch 当作普通落地。事件本身未读到的视角和接地标志只保留在相邻运动样本。
- idle_diagnostic 单独从实测松键状态初始化。对仍贴墙且轴已归零的 10 个样本，按引擎时差、level_wall、target=0 调 wall_step_substep。vz 数组为 [实测, gravity, decay]，MAE 9.80 vs 57.51 HU/s。倾向保留 gravity。排除脱墙回调，避免混入触地归零。仅为分段诊断。自然 1.5 s 超时未覆盖。

## 建议修正

在 PR 目录下用以下反例补充 test_strict_causality_no_future_leak。原测试只改了第二个未来样本，未改相邻右端点。

```python
from substep11 import CausalInputSchedule
def sample(yaw, mode):
    rows = [(0., (1, 0), 0.), (.1, (1, 0), yaw)]
    return CausalInputSchedule(rows, delay=.04, yaw_mode=mode).sample(.07)[1]

assert sample(90, "hold") == sample(-90, "hold")
assert sample(90, "linear") == sample(-90, "linear")  # 当前得到 +27° 和 −27°
```

对带时间戳的观测流，建议仅使用截至有效查询时刻已知的数据。若提前给定整步目标，请与实测流的契约分开。这个反例针对独立调度器，不足以证明 Arena 已访问下一步实测状态。下一轮先核对持键段边界及转向输入，再复跑本批数据。

## 增补实机主机鼠标输入（host12.json）

四场 14 趟匿名开发轨迹，与前述 28 条不同。仅用于重放和排障。实际游戏全程以按键、相对鼠标输入控制，初始放置结束后不注入速度或视角。起点绝对坐标不外发。校准批与其他批地面位置不同，均从平地沿 +X 静止起步。另一次因意外贴墙中止的场次未混入。

- batch=0 两趟灵敏度标定，±1200 counts 对应 ∓38.0052°。batch=1 四趟，W 起跳后换 A/D 并转约 ±90°，或持续 W 转 ±120°。batch=2 四趟，换侧键但不动鼠标，含立即和延迟换键。batch=3 四趟，额外等待约 140/270 ms 后才切 A/D 和转视角。使用实际按键时间，勿把计划等待当实测。
- keys 每行 [t_host_s, key, pressed]，mouse 每行 [t_host_s, dx_counts, yaw_host_estimate_deg]。主机时钟从 W 按下起，记录调用返回时刻。最后一列只用事先标定的 −38.0052/1200 乘累计计数。绝非从结果反推每一步视角。
- samples 每行 [seq, event_kind, t_engine_s, t_host_observed_s, yaw_engine_deg, pitch_engine_deg, forward, right, on_ground, wall_running, x, y, z, vx, vy, vz]。位置 HU 相对本趟首帧，速度 HU/s。引擎时间相对首帧，主机时间相对 W 按下。t_host_observed_s 仅主机真正收到该行反馈时填写，其余为 null。它含反馈轮询和写盘时间，不能当输入生效时间。引擎回调可能早于前一行，按原始 seq 阅读。
- baseline 是 b881c1d 默认模型的 [实测, 模拟]。从同一初态开始，每个 60 Hz 步起点只应用已经发送的键和鼠标。角度与末速取实机 land、模拟落地前一帧，侧移取起跳到落地。只读初态和主机输入，不反馈实测轨迹。
- 关键复现：batch 2 的前两趟单独切键，偏转角实测 ±44.5°，模拟 ±13°。batch 1 的 W ±120° 两趟三项都在 10% 内，A/D 两趟偏转角绝对值实测约 96°，模拟 72–74°。请先复核站姿侧键边沿的冲量，再评估采样或转向延迟。

## 增补持键跑墙（wall12.json）

5 场 15 趟，全部保持 W 穿过脱墙事件。起始位置只在准备阶段设置，真实运动阶段无轨迹反馈。以 wall_start 到首个 wall_detach 的引擎回调间隔测量。保留所有场次，按几何和事件分类。

| batch | 场景 | 判读 |
|---|---|---|
| 0 | 低位 | 脱墙接近地面，排除触地干扰 |
| 1 | 直墙转角 | 同时 end / begin，不能当作单墙超时 |
| 2 | 长墙第一段 | 脱离前已有侧向偏移或重复贴墙 |
| 3、4 | 长墙开阔段，正反方向 | 3 种入墙初始竖速，两向均持续按 W，法线方向位移小于 2 HU，下一采样悬空且已脱墙 |

每个窗口 samples 前九列为 [seq, t_engine_s, forward, x, y, z, vx, vy, vz]，再接 [event, yaw_deg, on_ground, wall_running]。events 前九列相同，最后为事件名。位置和时间相对准备阶段的放置点，HU 与秒。t_host_hold_s 为实际按键时长，t_engine_setup_s 为放置点相对首条准备样本的时间。batch 3、4 的 duration_s 是 [实测, 1.50 配置, 1.75 配置]，两配置均已做 60 Hz 累加浮点边界修正。

六趟自然脱墙 1.75139–1.75680 s，均值 1.75344 s。未修正浮点边界时，默认模型实际累计 91 帧、候选 106 帧；修正后分别为 90、105 帧，时长 MAE 从 253.44 降至 3.44 ms。仅调整 wall_limit 和对应的临界判定，保留旧值作为备选。PR #2 的独立子步路径仍需同步核查。该结果只覆盖持续按键的直墙超时，不能代替松键段、高度或多墙验收。

## 新角度复测 general12.json

与 host12 相同字段，batch 4 为独立开发场次，未重新标定灵敏度。持续 W 的 ±105°、±130° 四趟均满足偏角、侧移和末速各自相对误差 ≤10%。加上前次 ±120° 共 6/6，仅支持这种输入方式。A/D 换键冲量仍未闭环，不能计入正式验收。

## lead13 先转后换键，开发验证
host12 相同字段，batch 5，baseline 代表 #2 c3964a2 + 顶层 wall_limit=1.75。四趟均先按 W 起跳，开始转动鼠标，约 95/187 ms 后松 W 改同向 A 或 D，持续转到 ±90°。请以 keys 和 mouse 实际记录为准，切键时的累计鼠标输入不等于引擎生效角。反馈间隔为 92–125 ms，禁止从未来反馈回填起跳或切键时刻。

原 16 趟 air_turn 三分量各自相对误差 ≤10%，新增 0/4。实测末速 233–245 HU/s，预测 116–143。请核查 standing_air_lurch 在先转后切键时的方向及冲量，不据此冻结。原六趟直墙时长复现 1.75 s，仅复核时长。
