# 无渲染运动试验场 v1

D-030，Phase 2 离线验证。仓库根目录执行，Python 3.11+ 标准库。无客户端、专服、渲染、网络或训练依赖。输入与真实记录分开，不向真实归档写入模拟数据。

## 如何运行

```text
python -m unittest discover -s tests -p "test_pilot_sim.py" -v
python -m tools.sim_probe --workers 1 --repeats 60
python -m tools.sim_probe --workers 2 --repeats 60
python -m tools.sim_probe --trace <单个本地归档路径>
```

前三条用原创障碍场。每轮各跑直行、跳栏、跳栏加蹲行一次。前两路应在 x=208 和 518 超时，第三路第 214 tick 完赛。对比相同环境下两种进程数的 profiles 全字段，含逐帧状态 SHA-256。吞吐计入子进程启动、收集与轨迹摘要，不计解释器初始导入。simulated_s_per_s 是各独立回合模拟秒数之和除以墙钟秒数。重复同一脚本只测稳定性和吞吐，不增加独立技能样本。

## 动作和场地接口

```python
from tools.pilot_sim import Action, Batch, TRACK

batch = Batch([TRACK] * 3)
states = batch.step([Action(1), Action(1, jump=True), Action(1, yaw_deg=30)], ticks=6)
```

- Lane.step 每次推进 1/60 秒。Batch 按序接收各路动作，ticks=6 相当于 10 Hz 决策，ticks=1 可逐步控制。某路结束后保留终帧，下一批给它传 None 或先 batch.reset(i)。Batch 是同进程批量接口，性能工具另用独立进程跑整局。不同实例间无碰撞和交互，未接入神经网络。
- 输入 forward、right 各在 [-1,1]，合成幅度上限 1。局部坐标约定 x 向前、y 向右、z 向上，yaw_deg 为从 +x 转向 +y 的绝对角度，范围 [-180,180]。jump 只在接地且出现上升沿时生效，crouch 按住生效，头顶受阻时不能站起。State 返回足底位置、速度、接地、蹲姿、按键保持、tick、最高前进距离和终止原因。speed 只计水平速度，progress 按 +x 历史最远位置封顶，尚未定义策略奖励。
- 地面速度目标 260 参考报告 030。地面加速度上限 1200、重力 800、起跳速度 340、半宽 12、站高 64、蹲高 36 均为试验参数。空中保持水平速度，竖直自由飞行用恒加速度积分。每步按起止点连线与扩张后的轴对齐盒连续检测，碰撞清除法向速度。最多 6 秒，目标为穿过 +x 终点平面。该场地只测动作组合，不能据此评估寻路。
- 自有简化场地可用 `with open(path, encoding="utf-8") as f: lane = Lane(Course.load(f))` 读入，Lane 和 Course 均来自 tools.pilot_sim。盒子提供各轴最小和最大坐标，1–256 个，地板也要显式列出。示例为独立平地测试段。

```json
{"version":1,"spawn":[0,0,0],"finish_x":500,"fall_z":-120,"boxes":[[[-60,-100,-32],[600,100,0]]]}
```

## 归档误差

--trace 复用 v1 严格校验。按顺序互斥跳过间隔超过 125 ms、两端不能确认均离地且无墙跑、区间结束记录有跳跃或跳跃状态未知的相邻样本。输出总数、有效数和逐项排除数。每个有效区间从真实起点独立预测一次，不按终点速度或误差删样本。

| MAE 字段 | 含义 |
| --- | --- |
| z、vz | 自由飞行预测高度及竖直速度的平均绝对误差 |
| constant_z、constant_vz | 竖直速度不变时的高度及竖直速度误差 |
| speed | 假设水平速率不变时的误差，无法反映速度方向变化 |

无合格区间时误差输出 null。采样间可能有未记录的二段跳、触地、外力。缺少逐步视角和精确动作，不能做完整路线回放。A/B 仅作诊断，不调参，不算独立测试。后续须用新场次校验起跳、滞空、落点、水平保速、接触时刻与路线表现，再评估策略迁移。未实现坡面、滑铲动量、空中转向、二段跳、墙跑、天使城几何或同场交互；蹲行不计滑铲。

## Windows 离线复核清单（R-004-67 指令 80）

普通权限、现有 Python，不改游戏、系统或训练配置。运行前述测试和两组脚本，最多两个工作进程，每条命令限 60 秒。最后一条仅对报告 035 已核对的 A、B 分别执行一次，确认相邻对数与记录数减一一致，列出覆盖率、排除原因及各项误差。无合格区间明确报未知。测试失败、轨迹不一致、输入校验失败、异常或超时立即停下对应复测并记录。只提交脱敏摘要，原始轨迹留在本机。不启动游戏、专服、采集、控制或训练，不改变现有暂停项。

## 同起点的腾空误差对照（R-004-68 指令 81）

运行 `python -m tools.flight_compare <本机单个 v1 归档>`。与 041 共用逐对筛选，遇到采样缺口、接地、墙跑、跳跃或相应标记未知时断开。每个窗口只用起点位置和速度，按实际时间差预测，不用中间观测修正。只输出聚合值。

- one 汇总全部合格相邻对，用于复现 041。three 要求连续三对合格。matched_one 只保留 three 同一起点的第一对。比较长度时用 matched_one 和 three，报告时间跨度范围，不能把三对当成精确 300 ms。windows 可重叠，segments 统计能提供相应窗口的连续段，均不代表独立场次。
- 竖直假设为恒速、脚本候选 750、模拟器 800。报告高度和竖直速度的平均绝对误差、竖直速度绝对误差中位数和偏差均值（预测减实测）。不做参数搜索，不按终点误差剔除样本。A/B 不能作独立验证。
- 水平按起点速度向量直线外推。xy、vxy 分别是水平位置和速度向量误差的平均欧氏长度，speed 是水平速率平均绝对误差。即使速率一致，转向仍会造成向量误差。有意操作、漏报动作和接触都可能造成偏差。
- high_entry 仅按起点速率 ≥260 分组，报告窗口数、终点仍 ≥260 的数量、每窗终点/起点速率比的均值。首尾都快不能证明全程保速。无样本时报零计数和 null 指标。这项诊断不测试落地、墙跑或滑铲。

2026-12-17 核对 [NorthstarMods 落点辅助函数](https://github.com/R2Northstar/NorthstarMods/blob/426ce10ac4bcd25df9e52442dc77598ec035bce6/Northstar.CustomServers/mod/scripts/vscripts/_utility_shared.nut#L1552-L1578)、[私服空中加速度选项](https://github.com/R2Northstar/NorthstarMods/blob/426ce10ac4bcd25df9e52442dc77598ec035bce6/Northstar.Custom/mod/scripts/vscripts/sh_custom_air_accel.gnut#L6-L30) 和 [默认时间步](https://github.com/R2Northstar/NorthstarMods/blob/426ce10ac4bcd25df9e52442dc77598ec035bce6/Northstar.CustomServers/mod/cfg/autoexec_ns_server.cfg#L19-L22)。公开快照可佐证报告 041 中的脚本含义，不证明本机运行时取值。

## D-034 首要开发项 · 原创街区

2026-12-17。旧 Lane 和 sim_probe 保留作回归对照。新增 tools/urban_arena.py 与 tools/urban_probe.py。用原创布局研究天使城这类城市地图上的移动需求。未使用游戏资产、真实坐标或源码，未校准实机物理。

```text
python -B -m unittest discover -s tests -p "test_urban_arena.py" -v
python -B -m tools.urban_probe
```

```python
from tools.pilot_sim import Action
from tools.urban_arena import ArenaBatch, UNDERPASS, ROOFS, WALL, BOULEVARD, circuits

batch = ArenaBatch([UNDERPASS, ROOFS, WALL, BOULEVARD, circuits(17, 5)[0]])
states = batch.step([Action(1)] * 5, ticks=6)
```

- 每路状态和时钟独立。每步 1/60 秒，动作可保持多步，脚本使用逐帧动作。事件只属于当前帧，逐帧诊断应使用 ticks=1。结束后传 None 或重置。每路 .target 给出下一个目标中心，.result() 对未完成回合按中断结算，不改变状态。
- 13 个碰撞盒组成街区，含街面、低棚、路障、连桥、错层屋顶、长墙和外环。Trial 可接收自建 Course 和四或五个有序的 (名称, 脚底坐标) 目标。仅首次进入当前三维球形目标区有效，半径 28。landings 内的目标还需着地。越过旧 finish_x 无效。限时 45 秒，坠落、中断和超时均按全额耗时。外环只抽样无障碍直连边，按 D-033 混合长短段。其他路线需另验可达性。
- 平地跑速 260，空中沿输入方向加速，投影上限随幅度缩放。跳跃取上升沿，每次离地允许一次空中追加跳跃。触地按蹲且水平速度至少 265 进入滑行，低于 165 退出，每秒减速 45。滑行时松前进、保持蹲、触地后重新按跳可连续起跳。没有按键奖励或人工保速奖励。
- 空中贴墙且沿墙输入、切向速度至少 180 可进入墙跑，重力乘 0.2，最多 54 帧，可蹬墙脱离。离开后不能立即重用最后一个墙面，接触不同墙面或着地后可再用。水平限速 430。以上数值均为工程假设。未模拟斜坡、攀爬、视角惯性、墙面材质、网络和输入延迟。
- probe 给出到点时刻、动作计数、水平均速、峰值、末速、超过模拟跑速时间占比和最长连续秒数。速度只用于诊断。straight 应在低棚处超时，underpass 应蹲过低棚再跳过路障，roofs 连跨三个缺口，wall 蹬离后落地，hops 先空中转向加速再连续滑铲跳。circuit 用种子 17 跑同点换序。脚本读环境真值，不代表模型成绩。
- 下一步用独立证据按自由飞行、起跳、横向空中加速、滑行、墙跑分项核对轨迹、碰撞时刻和速度变化。没有可信输入与接触标注的段只报偏差，不能据此拟合。后续如用户提供可用几何，单独验证坐标轴、尺度、落点及可达性。当前不接入实机或训练。

### 报告 045 复核后的变化

- 蹬墙冲量在步首生效，当步立即按自由飞行积分。只有仍贴墙时才降低重力。同一步贴墙后又蹬离或越过墙端时同时发出 wall_start 和 wall_end。wall 脚本从 156 步变为 154 步，末速 364.73，均速 304.71。这是模型内部一致性修正，游戏内数据仍待核验。
- 执行 `python -B -m tools.urban_probe --hop-timing`。前 78 步固定为 hops 脚本，之后每隔 1、2、3 或 6 个物理步只根据当前状态更新一次按键，穷举每个周期的全部起始偏移。其余帧延用上一动作。修正后第 83 步首次落地，landings 依序列出落地步号、x、水平速度，wait_ticks 记录从触地到下一次滑铲起跳间完整等待的物理步数。0 表示下一步立刻起跳。默认 probe 输出仍为原有 11 条。
- 046 复核修正步末触地舍入后，标准初态的 Linux 合成基线按通过的偏移数统计，60 Hz 为 1/1，30 Hz 为 2/2，20 Hz 为 3/3，10 Hz 为 0/6。10 Hz 组错过落点后出界。只检验固定路线和这个触地后按跳的脚本。相位间共享起始条件，不能据此推断策略成功率、游戏最低控制频率或模型推理预算。

### 046 复核后的触地规则

平地同高跳的解析飞行时间为 51 步。下降时仅在脚底确有支撑且高度差不超过 1e−9 时消除步末舍入残差。低棚、墙面和平台水平边界不扩大。hops 标准脚本第 389 步完赛，连续滑铲跳 6 次。九种初态共 108 次的当前统计见 reports/046_urban_hop_windows_and_offsets.md 第 4 节。起跳当步掉速与落地到起跳的总掉速分别记录。

## D-035 运动物理与实机对照

先用平地、台阶和单墙分离各类动作。只增加能检验具体物理问题的几何。天使城完整地图留给跨区路线与迁移评估。

1. 先验证公式、碰撞和离散步进。指令 87 属于这一层。脚本完赛率只能描述该脚本在模拟器中的行为。
2. 实机对照前核对游戏版本、运动配置、时间基准、坐标单位、初始位置与速度、输入和接触事件。按独立场次划分校准集和留出验证集。原 A/B 只作历史诊断，不反复拟合。没有可信输入的片段只能验证可辨认的运动量。
3. 从同一初态按时间重放已核实的输入，中途不重置位置或速度。比较逐步误差、完整动作和连续动作后的累计偏移。缺失事件、额外接触和失败尝试单列，不能只统计成功轨迹。

| 动作 | 对照重点 |
|---|---|
| 起跑、松键、制动 | 水平加速曲线、稳定跑速、停止距离 |
| 单跳、二段跳 | 起跳速度、最高点、飞行时间、触地时刻和落点 |
| 空中转向 | 相同输入与视角变化下的速度方向、水平增速和转弯半径 |
| 滑铲与连续滑铲跳 | 进入和退出时机、触地至再起跳总掉速、连续落点漂移 |
| 墙跑与蹬离 | 贴墙条件、持续时间、沿墙速度、离墙方向和下一落点 |

先根据实机重复试验波动、采样分辨率及技能允许的时机和落点误差确定验收范围，再查看留出集。报告样本量、偏差方向、中位绝对误差与尾部误差。证据不足时保持未验证，不能用同一条路线的成功率替代。只将已验证动作及适用条件纳入后续课程，训练仍按既有授权执行。

## D-036 屋顶折线跑酷

运行 `python -B -m tools.parkour`。两条镜像路线共用原创几何，依次经过助跑台、跨楼、低棚、直角转弯、跳栏、第二次跨楼。五个有序目标均要求着地，坠落终止。只使用城市屋顶与狭道的通用特征，不依赖客户端、原地图或渲染。

### 公开参数与假设（2026-12-18 查阅）

- [Northstar 服务器配置](https://github.com/R2Northstar/NorthstarMods/blob/426ce10ac4bcd25df9e52442dc77598ec035bce6/Northstar.CustomServers/mod/cfg/autoexec_ns_server.cfg#L19-L22) 指定 60 Hz 步进。20 Hz 网络更新和本例每三步一次的控制频率彼此独立。
- [Northstar 公开脚本](https://github.com/R2Northstar/NorthstarMods/blob/426ce10ac4bcd25df9e52442dc77598ec035bce6/Northstar.Custom/mod/scripts/vscripts/sh_custom_air_accel.gnut#L6-L25) 的私人比赛设置默认 500，运行时可由模式或玩家配置改变。PUBLIC 将 500 映射为沿输入方向的空中加速度，公式和投影上限仍为模拟假设。
- [社区变量记录](https://github.com/taskinoz/titanfall2-convars-list/blob/b6fa882ec8363aacd2a6e271768e0cf5579a9055/src/data/convars.json#L18575-L18578) 的世界重力为 750，[落地辅助脚本](https://github.com/R2Northstar/NorthstarMods/blob/426ce10ac4bcd25df9e52442dc77598ec035bce6/Northstar.CustomServers/mod/scripts/vscripts/_utility_shared.nut#L1565-L1578) 也使用 750。PUBLIC 暂按角色重力倍率 1 积分。[离台跳跃宽限](https://github.com/taskinoz/titanfall2-convars-list/blob/b6fa882ec8363aacd2a6e271768e0cf5579a9055/src/data/convars.json#L9384-L9387) 0.2 秒映射为走出边缘后 12 步，期间首次起跳保留空中追加跳。社区记录未核实本机版本。未将世界摩擦直接套用到铁驭。
- LEGACY 保留 800、400、无宽限，原有 Arena 默认不变。跑速、起跳、碰撞尺寸、墙跑、滑行仍用简化规则。048 缺少与输入同钟的独立实测，不作策略训练或实机一致性声明。

### 策略接口

```python
from tools.parkour import Parkour, guide
sim = Parkour(side=-1)
obs = sim.reset(yaw=45)
while True:
    obs, reward, done, info = sim.step(guide(obs), ticks=3)
    if done:
        break
```

可将 guide 替换为返回 Keys 的策略。输入含局部前、右、上目标差与速度、水平速度、接触状态、剩余宽限步数、俯仰、三条视线深度、两条水平净空及前方探地距离。射线最远 256。目标方向是导航提示，可穿过遮挡。无图像识别。输出为 WASD、跳跃、下蹲布尔量及 [-1,1] 的水平和俯仰速率，每秒最多 360° 和 240°，右转和抬头为正。按键随水平视角转动。时间扣分按 45 秒上限归一化，每新到一点加 1，失败按全额时间并额外扣 1。info 返回实际步数和本次全部事件。

guide 是无权重反馈对照，只依赖观测，按目标方位转向并侧移，通过探地和净空判断跳蹲。已知场景中的脚本成绩不能外推到模型。Linux 两侧各 −45°、0°、45° 全过，487 至 490 步。右转路线 0° 对照禁跳、禁蹲、锁水平视角分别只过 1、2、3 点。
