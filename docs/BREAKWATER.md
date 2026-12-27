# Project Pilot · 防波堤无渲染测试包

这是原创结构场地的本地工程测试包。仅用于离线模拟和对照。运行时只需 Python 3.11 标准库，不访问游戏、网络、显卡或模型权重。解压后在包含 tools 的目录中执行。

```powershell
python -B -S -m tools.breakwater
python -B -S -m tools.breakwater --benchmark
python -B -S -m tools.motion_bench --breakwater
python -B -S -m tools.wall_approach
python -B -S -m tools.momentum_lab
python -B -S -m tools.momentum_lab --pulse
python -B -S -m unittest discover -s tests
```

默认路线回归输出路线名、是否反向、结束原因、物理步数和已到达目标数。--compare 逐步对比全扫描和空间索引，耗时较长。--benchmark 在同一条短线上比较两种查询的运行时间，仅统计场地与规则控制器开销。

## 数据和动作

tools/breakwater.json 中 colliders 是成对的三维最小角与最大角。Z 向上，地面 Z=0，最后 proxy_count 个为设备的保守包围盒。routes 存放屋顶路线，streets 存放地面通道。每条序列的第一点是出生位置，其余是依次到达的目标。屋顶线路降至 141 及以下判坠落，街道线路阈值为 −50。坐标每单位折算 0.028 米是导出约定。程序会对角色尺寸做碰撞扩展，导入其他引擎时避免重复扩展。可选运行 python -B -S -m tools.breakwater_plan out 生成独立的平面图和 Sculta 几何源。训练循环不使用它们。

```python
from tools.breakwater import Map
from tools.parkour import Keys

scene = Map()
env, yaw = scene.runner("spiral")
obs = env.reset(yaw)
obs, reward, done, info = env.step(Keys(w=True), ticks=3)
```

60 Hz 固定物理步。每次动作保持 3 步即 20 Hz 决策。w、a、s、d、jump、duck 为布尔值，yaw 和 pitch 是范围 −1 至 1 的转向速率。重复按住跳跃不会产生第二次按下。回合结束后须 reset。可重用 Map 的空间索引。目标相对向量、速度、射线以及接触状态由 observe 生成，无需图像输入。

## 加减速假设

默认 PUBLIC 使用重力 750、地面起跳 340。单跳候选 600/298 对历史六跳的空中速度与落地时序更合适，不能外推为已标定其他动作。墙跑按切向速度判定，从 180 起可触发，沿墙加速度 360，目标速度 320，持续最多 54 帧，较高入速保持。正撞会丢失法向速度。平地普通跑速 260 未达到入铲门槛 265。入铲按阻力前判定，后续每步损失 0.75，低于 165 退出。

momentum_lab 从静止起跑，delay 是从落地到按下跳跃之间的完整等待帧数。repeat 表示每跳重复侧移。--pulse 为独立假设，门槛 260、入铲增量 20、冷却 120 帧。默认不加脉冲。wall_approach 中角度以墙的切线为零度。上述程序仅复现实验，不能决定真实参数。合成结果不得计入实机验证，90% 门槛尚未满足，大规模训练保持关闭。

## 可变决策频率

运行 python -B -S -m tools.breakwater --hz 10，以 60 Hz 物理步和 10 Hz 控制频率跑完整场地。也支持 15、20、30 和 60 Hz。规则控制器 controller(obs, hz) 根据每个动作保持的时间换算转向量，调用 env.step 时使用 ticks=60//hz。单独的 --benchmark 和 --compare 保持 20 Hz。

python -B -S -m tools.decision_sweep 对同一组屋顶路线比较固定 20 Hz 转向公式和适配公式。--profile 可选 public、legacy 或 single_jump_candidate。phase 是起步前静止的帧数，这些重复相位不构成独立样本。python -B -S -m tools.contact_sampling 显示不同观测频率下首次接触与加速的漏判。所有数据仅限合成诊断。

## 落地时钟与保速

运行 python -B -S -m tools.hop_clock > hops.csv。起跑至第 69 帧统一回放，之后每隔 60/hz 帧观察一次，phase 为从起跑时算起的采样余数。land 和 jump 是已完成的物理帧数，wait = jump - land - 1。miss 表示每次落地都漏掉首条地面指令，延续旧动作。全程不再侧移。guard 是仅用于开阔直道的实验策略，空中速度低于 265 时提前松蹲并按前进，保持到下一次起跳。run_in 表示实际使用了该动作。不要在低棚或墙面直接套用。共 288 条合成轨迹、1152 条转移记录，含未蹲对照组。

## 屋顶路线的指令延迟

运行 python -B -S -m tools.roof_channel --hz 10 --profile public --retain，随后改用 20 Hz、legacy 或 single_jump_candidate。省略 --retain 可单独观察转向补偿。每行 JSON 对应一种延迟模式。cases 顺序为路线、是否反向、初始偏角、原策略、候选策略。两者共用物理和队列规则，先发的指令晚到时丢弃。每次请求只使用当时观测，接收端按已执行转角修正余量，转向到一个动作周期即停止。--retain 在角色仍着地且目标在正前方 15 度以内时延续跳跃意图。没有额外读取未来状态。候选只在本实验中启用。

理想、固定 3 帧、(1,5,2,4,3) 和 (9,0,0,3,3) 周期延迟均按 60 Hz 物理帧计。每种组合测试 4 条屋顶路线、双向、偏角 -45/0/+45 度。仅可评价合成路线完成情况，无法据此估计实际网络延迟或实机物理相似度。

## 精确撞角与斜擦

python -B -S -m tools.corner_contact > corners.csv。在 40 栋主楼的四个外角做离地的单步碰撞诊断，脚高 24，初速两轴各 180，站蹲各一次。offset 为 Y 方向距角的额外距离，正值表示 Y 轴更晚进入。brake 为 none 时完全松开方向键，为 x 或 y 时在碰撞步反向输入对应轴。vx 和 vy 为接触后有符号的水平分量。escape 仅在双轴停止时测量下一步同时反向的水平速率。该对照使用已知角点，不提供自动识别功能，不将精确命中次数当作自由行走时的发生概率。

## 可选的撞角检测

python -B -S -m tools.corner_guard > guard.csv。baseline 是无输入的碰撞后速率，speed 用三条既有视线和低位射线，assisted 增加两条相对当前速度方向横移 ±0.04 的短探针，检测本步角色碰撞盒。trigger 表示精确方案是否按右移，unchanged 比较完整碰撞后状态。只针对空中两轴等速、视角与速度接近、预测同时触及不同轴的单步对照。探针需额外的模拟器几何权限，不属于原策略观测。未接入训练接口，不处理常规跑墙或地面转向。

## 扩展屋顶对照

在解压目录用 Python 3.11 运行以下命令。三次完整运行各含 3840 次离线模拟，可能需数十分钟。单独复查第 1033 组可以追加 --start 1033 --count 1。用于配对的三个文件都需要全量，重定向时使用 UTF-8。

```
python -B -S -m tools.roof_challenge --mode baseline > baseline.jsonl
python -B -S -m tools.roof_challenge --mode candidate > candidate.jsonl
python -B -S -m tools.roof_challenge --mode aligned > aligned.jsonl
python -B -S -m tools.roof_pairs baseline.jsonl candidate.jsonl aligned.jsonl > pairs.csv
```

baseline 使用原策略。candidate 增加按转向记录修正指令、延续跳跃意图。aligned 额外检查目标方向与实际水平速度方向的夹角，超过 30 度时暂缓发出跳跃请求。只处理有水平速度的情况。所有策略均使用相同的起步偏角、指令延迟序列及物理配置。报告同时保留通过、失败、步数、检查点和误跳相关事件。固定合成场景可用于回归，不能当作独立实机样本。

指定 --audit 可在每条结果的 air_events 中查看二段跳指令的发送帧、执行区间起点及两刻是否接地。例子为 python -B -S -m tools.roof_challenge --mode baseline --start 12 --count 1 --audit。外层时刻为已完成的物理步数，在下一物理步施加动作。此例第 1677 帧后发出请求，到第 1683 帧后才施加，角色已离开屋顶。

可选实验 python -B -S -m tools.roof_challenge --mode pivot --wide，只运行原编号中初始偏角为 ±135 度的 960 条。pivot 在 aligned 基础上，角色接地且完全静止、目标偏角至少 15 度时暂缓移动并转身。不会强制刹停运动中的角色。第 1910 组可追加 --start 1910 --count 1 单独复现。--wide 输出为子集，不能直接交给全量三路配对程序。

## 落地支撑与多进程吞吐

运行 python -B -S -m tools.landing_panel --workers 4 --compare > support.csv。默认单进程，可选 2 或 4。--compare 额外串行复跑并逐条核对。统计标准输出包含 3 套参数、4 条屋顶路线、双向及 10/20/30 Hz 下的落地事件。initial 为落地帧末 24×24 模拟脚底与同高度所有支撑矩形交集的并集面积占比。after3 和 after6 分别为之后 50 和 100 毫秒的支撑占比。离地取 0，回合提前结束则留空。该指标不衡量接触瞬间或后续连续稳定性。吞吐包含进程启动与结果汇集，不含 CSV 写出时间，仅作本机离线诊断。

## 变延迟下的连续落地支撑

用 Python 3.11 在解压目录运行，重定向采用 UTF-8。默认安排 baseline 与 aligned 全量、pivot 仅 ±135 度，一共 8640 回合，耗时数分钟。可以用 --start 59 --count 1 单独诊断原始事件，汇总工具只接受完整面板。

```
python -B -S -m tools.support_window --workers 4 > windows.jsonl
python -B -S -m tools.support_report windows.jsonl > windows.csv
```

每次落地记录当帧和后续 6 帧的支撑面积占比，最长 100 毫秒。complete 表示一直着地，jump 为触发跳跃事件离开地面，edge 为无跳跃事件离开地面，censored 表示回合先结束。后三种都不会补零或填满。low_start 为落地时支撑不足一半的次数，low_any 统计窗口内任意时刻不足一半，low_later 统计落地时不少于一半但随后低于一半的次数。partial_final 和 low_final 只统计完整记录的最后一帧，分别使用 1-1e-6 和 0.5 阈值。无跳跃离开地面不一定是失误，支撑阈值只用于风险排查。

运行 python -B -S -m tools.support_audit windows.jsonl > contacts.csv。对 low_any 或 edge 命中的接触重新运行整个回合，直至离地或回合结束，核对结果、计数与触地帧。gate_gains 统计本次连续站立期间新增的检查点，first_full 为第一次脚底完全获得支撑的相对帧，空值表示未观察到。departure 和 return_tick 是绝对帧，height_change 是下一次触地高度减去本次高度。没有下次触地则留空。只对筛选出的子集做长窗口检查。

## 首个屋顶目标与起步方向

python -B -S -m tools.launch_panel --workers 4 > starts.csv。加 --extra 改用另一批延迟、偏角和决策频率。8 个有方向的屋顶路线起点按出发点与第一目标的位置组合去重，得到 5 种首段。aligned 检查起跳速度朝向。pivot 在静止且目标偏角至少 15 度时先转身。rear 只在起步观测中目标位于侧面或身后时选 pivot，选定后不在转身中切换。三版对同一条延迟序列运行，首个检查点、坠落或 300 帧即止，outcome 分别为 gate、fall 或 cutoff。height_error 是首次落地相对第一目标的高度差，没落地时为空。高度相同不足以证明站在同一个平台上。只做首段分析。

## 完整路线复跑

python -B -S -m tools.route_confirmation --workers 4 > rear.csv。使用首次观测的目标朝向选定策略，实际运行完整的 3840 个回合。运行 python -B -S -m tools.route_confirmation --check rear.csv windows.csv，对照之前独立运行的完整支撑记录。该组偏角为 ±10、±30、±75、±135 度，所以参考表只需在 ±135 度提供 pivot 行，其他角度使用 aligned。检测每一行的场景、计数、时间和离地记录。该面板用于复现已有策略的选择逻辑，不构成新的独立样本。

## 非周期输入延迟

python -B -S -m tools.stream_panel --workers 4 > streamed.jsonl。追加 --modes turn local combined 可跑另三组对照。--index 42 只复查一个场景。2304 个固定场景，每条决策命令重新取样一次。short 范围 0 至 3 帧，wide 范围 0 至 10 帧，burst 平时 0 至 2 帧，以 4% 概率进入持续 2 至 5 条指令的高延迟段，期间延迟 7 至 12 帧。各策略按指令序号共享延迟前缀，离线对照不代表真实网络分布。

aligned 与 rear 延用已验证的速度方向策略和按初始朝向转身策略。ground 在 rear 上用接收时的地面状态拒收已过期的跳跃。turn 在 rear 上用最后收到的目标转角完成未转完的部分。local 在 rear 上将跳跃判定放在本地决策时钟，水平移动和转向仍延迟。combined 结合 turn 和 local。两个本地跳跃方案需要低延迟控制通路，不能等同于所有按键同延迟的实验。默认训练接口不启用这些实验。

python -B -S -m tools.air_delivery streamed.jsonl --mode rear 会重放报告出现空中跳跃的回合，核对地面请求、实际离地、指令执行和下一物理步的时间顺序。departure 和 step 表示完成的物理帧数。issued 和 applied 为输入前的帧数。对没有顶棚碰撞的起跳帧，用独立竖直速度与位置公式检查冲量和按键上升沿。异常时先检查几何碰撞。该工具面向这些只从地面请求跳跃的策略，不适用于主动二段跳或未知日志。

## 蹬墙合速度上限与探地距离

python -B -S -m tools.kick_limits > kicks.csv。沿 b21 四面墙做双向高速测试。蹬墙当帧切向加速，然后叠加 175 单位的法向速度，最后将水平合速度限制在 430。诊断用起始条件独立计算期望，输出限速后切向、法向、纵向速度。below_entry 和 left_face 分别指未达入墙速度、指定起跳时已离开墙面，不能按零冲量统计。

python -B -S -m tools.floor_offsets --workers 4 > offsets.jsonl。仅改变角色前方竖直探地射线的距离，采用 combined 模式复跑各个场景，其他观测和物理规则不变。默认对照 42、46、50、54 单位；原模拟器的默认距离依然为 54。可用 --distances 提供 1 到 64 之间的整数。前视距离只控制探地观测，不修改脚底碰撞体。

python -B -S -m tools.spawn_offset --workers 2 > shifted.csv。沿出发点到第一目标向量的垂线平移起点 ±12 或 ±36 单位，保留原目标和朝向基准，检查起点足底全支撑且无碰撞。另取随机初始视角，使用 10、15、20、30 和 60 Hz 决策频率、新的延迟种子，逐条对照 42、54 单位两种探地距离。此批含 960 个额外合成扰动，重复使用同一套场地和物理，不是独立实机验证。

## 多路结构化观测

运行 python -B -S -m tools.field_batch。该示例用同一份空间索引对 20 路分别执行 10、15、20、30、60 Hz 规则控制器，物理均为 60 Hz。没有权重更新或训练。与多进程吞吐基准不同，这是同步推进的多路接口。

```python
from tools.field_batch import Batch, Lane, COLUMNS, controller

b = Batch([Lane("steps", hz=10), Lane("market", reverse=True, hz=30)])
while not b.finished:
    ids, values = b.inputs()
    assert len(values) == len(ids) * len(COLUMNS)
    actions = [None] * len(b.lanes)
    for i in ids:
        actions[i] = controller(b.frames[i].obs, b.lanes[i].hz)
    for i, frame in enumerate(b.step(actions)):
        if frame.terminal:
            print(i, frame.episode, frame.end, frame.tick)
```

inputs 返回到期通道索引和按行排列的 array('f') 独立副本，列顺序见 COLUMNS。每行 21 个数，采用模拟单位，布尔值为 0、1。目标和速度均为局部坐标；输入不含路线名、全局位置、奖励或未来指令。step 接收与总路数等长的序列，不到期或结束通道传 None，推进到最近的决策边界。不同频率混用时把同一个动作期间的所有 frame.reward 相加，不能只取最后一段。frame.terminal 只在结束的那次 step 为真，之后 frame.end、终帧观测与时刻保留，奖励、步数增量和事件清零。reset([i]) 只复位已结束的通道，返回被复位的初帧，其他通道保持原快照，不能重复计奖。

某个较快通道结束时，较慢通道可能还没到下一次决策。此时 ids 暂时为空，Batch 仍应按总路数传 None 继续。用 b.finished 判断全部结束。

也可使用同模块的 Decisions(lanes, city)。inputs 返回同样的到期索引及观测，只需向 step 传入按索引顺序排列的到期动作。返回本轮完成的 Transition 元组。每条包含通道、回合、物理起止时刻、动作前后观测、动作、累计奖励、期间事件与结束原因。多速率下返回顺序按完成时间和通道编号，不能用提交动作的次序直接配对。该接口自动越过空决策边界。复位只接受已结束通道，不清除其他通道尚未完成的动作。

## 观测精度与传输格式

tools.field_codec.encode(obs, bits=32) 和 decode(raw, bits=32) 按 COLUMNS 以小端浮点编码单条离线观测。外部调用方需记住位宽和版本 breakwater-observation-1。可选 64、32、16 位，每条依次为 168、84、42 字节，不含头部或动作。没有归一化，不能混用位宽。批输入 array 使用本机字节序。

python -B -S -m tools.precision_panel --workers 4 > precision.csv。在相同物理和路线配置上，三种位宽各自执行独立的反馈回合。key_changes 和 jump_changes 比较同一帧量化前后的按键选择，max_yaw_error 表示归一化偏航速率的最大绝对误差。该面板的控制器只用部分字段，回合通过不保证任意策略在低精度下行为相同。临近探地高度 18 的判定边界时，量化可能改变是否跳跃。

## 可移植回放

运行 python -B -S -m tools.field_replay --write replay-demo，目标目录须尚不存在。演示先以混合频率批量模拟，再逐条以独立环境验证，最后保存 20 个 .bwr 文件。用 python -B -S -m tools.field_replay --verify replay-demo/route-00.bwr 复核首条。回放只向本地模拟器发送记录内的按键，不会对真实客户端输入。按相同版本与环境复验，跨平台浮点误差也可能触发差异。

BWR1 为小端二进制。8 字节头依次是 4 字节标记、2 字节元数据长度、2 字节决策条数。紧跟 UTF-8 的 Lane 参数和 84 字节初始观测。每步使用 3 个单字节保存实际帧数、按键位图（W A S D 跳 蹲从低位起）、结局编号；再写两个双精度转速、单精度奖励、单字节事件数、事件编号序列及 84 字节结果观测。结局和事件编号按 tools.field_replay 的 OUTCOMES 与 EVENTS 排列。结尾为 4 字节 CRC32，仅用于发现损坏。验证器还会在当前结构场地重走全部动作，核对观测、奖励、事件和终点。只保存离线合成数据。

## 跑墙至二次触地

运行 python -B -S -m tools.wall_chain > chain.csv，按 profile、side、sign、detach、wait 配对。isolated 仅保留原地面和墙体，city 加回周边结构。第 33 帧起跳，34 帧接墙，detach 帧蹬墙。wait=0 指着地后下一物理帧跳。assist 仅在地面剩单轴且低于入滑速度时尝试顺势跑。kick + gain - drag - collision 应等于 final，均为水平速率变化量，hits 列给出帧号和受阻分量。

运行 python -B -S -m tools.wall_exit --latency > exit.csv。在 city 的地面补速版本上，二次起跳后用局部射线判断是否提前向侧面加速。delay 仅延迟这一个持续侧移指令，单位为 60 Hz 物理帧。issued 与 intervention 分别为发出和首次应用帧，空值表示未发生。stopped 计起跳次帧至二次触地（含）速度为零的帧数。progress 和 lateral 是相对原轨迹的纵、横向位移变化，正向分别为起跑方向和离墙方向。侧移可保留速度，未必增加路线进度。两套诊断均不修改默认控制或物理参数。

## 双门窄巷

python -B -S -m tools.alley_pass --dense > alley.csv 覆盖 52 到 65 帧蹬离、触地等待 0 到 12 帧、三套参数。lag 为空表示不侧移，否则在第一次滑跳后的空中跳过 lag 帧再向正 Y 按至落地。向西跨越 X=520 时线性插值求 Y，要求中心在 (-307.5,-166) 之内，且继续在地面向西滑行 10 帧。gap 为过线时离横向边界的较小距离。

python -B -S -m tools.alley_link > link.csv 沿用第一门过线时的状态，测试继续滑、直线滑跳、滑跳时修正横向速度三类行为。第二门位于 X=135，从 X=165 起收窄到 (-307.5,-224.5)。要求西向速度不中断、跳跃组过门前已落地、过门后再观察 10 帧。此处 gap 取第一门后至结束每帧对指定通道的最小余量，负数代表超出训练通道，未必撞到实体。feedback 控制速度差，predict 与 long 在三个按键中选择使横向位置最接近 -261 的动作，依次假设按满一个 interval 后再惯性漂移 0.25 或 0.60 秒。interval 指空中侧向决策间隔，起跳按物理帧执行。--dense 单独验证 long 在每 6 或 12 帧更新时的表现。该实验针对固定路线，使用已知场地、速度与物理参数，独立于默认训练接口。

## 观测偏差与薄墙回归

python -B -S -m tools.alley_bias > bias.csv。在双门窄巷的长预测分支中，分别对横向位置加 -4、0、4，横向速度加 -8、0、8。每回合偏差固定，仅读取空中侧向决策时叠加，起跳与场地真值保持原样。buffered 表示通过且真实通道余量至少 8，属于附加诊断标准。不要将这九种人为扰动视为设备误差分布。

python -B -S -m unittest discover -s tests -p test_thin_barrier.py 用解析平面校验低层碰撞扫掠。包含超出普通单帧速度的位移用来暴露只检测终点的实现，未放宽运动上限。

## 直线加速实验

用 dataclasses.replace(PUBLIC, straight_accel=3000.) 建立临时参数对象，可传给 tools.motion_bench.maneuver 的第二个参数。只影响直线满幅起步，沿用 260 的平跑目标和原制动。默认值仍为 1200。3000 是根据过去少量起步片段筛选的候选，未做独立实机验证。

## 分开检查空中与墙面冲量

可用 dataclasses.replace 设置 air_takeoff、kick_normal、kick_vertical、horizontal_cap、held_kick_min。部分样本提示空中重置 240、蹬墙向外 205、向上 230 值得测试。水平上限 500 和已贴墙起跳最低速度 150 仅供敏感性检查。初次接墙仍需 180。未开启这些选项时所有命名设置沿用原值。

## 贴墙保持实验

wall_decay 大于零启用贴墙松手衰减与再次前进。可用 wall_limit 和 wall_entry_ticks 分别设置总时限和上升初期的重力窗口。三项默认 0、54、0。它们是针对低频历史运动的假设，不会自动替代原训练参数。

## 墙面接触面积

python -B -S -m tools.wall_margin --guard > margin.csv。原始碰撞盒裁剪到角色侧面，计算同一平面矩形并集面积比例。minimum 仅计步末仍在墙上的帧，kick_area 则取蹬墙前一瞬间，因此首帧蹬墙可以没有 minimum。guard 空白表示原动作，0 表示接触面积不足一半时取消，6、12、24 表示最多等待这些物理帧。如果提前脱离墙面不补发。实际模拟器接触仍按正面积判定。半面积是敏感性观察值，不代表实机门槛。

edge 组合了候选单跳、空中重置、起步、蹬墙与贴墙参数，定义在 tools.wall_margin.EDGE。对照 reference 只有单跳候选。两者都没有独立实机验收。

## 路线与连续滑跳

python -B -S -m tools.profile_transfer --workers 3 > profiles.csv。用同一控制逻辑对比五个运动配置、五种决策频率、两个前向探地偏移和二十条方向路线。peak_observed 为决策末速度峰值，可能低于物理帧峰值。jump、double、wall、kick、slide 统计动作是否真的出现。

python -B -S -m tools.transfer_lab > hops.csv。从静止起步，四次落地接跳，比较控制组、仅改阻力和四种加速间隔。once 的冷却长于本回合，every 在每次合格入滑时可增速，其余两组以 120 或 180 帧为间隔。strafe 和 repeat 分别控制初跳与后续腾空阶段的方向输入。仅作假设对照。

## 强制动作顺序测试

python -B -S -m tools.skill_chain > skill.csv 从静止出发，按顺序要求地面起跳、接墙、蹬墙、空中再跳、首次落地、滑跳、再次落地。随后再观察六帧，检查持续接地、足底覆盖至少一半，且从蹬墙开始没有停速。只检查动作和接触，未设置到达特定目标的额外奖励。

python -B -S -m tools.skill_chain --steer > steer.csv 只在完整城区测试。lag 是蹬墙后等待多少完整帧才发出首条侧向指令，period 是此后两次侧向决策间隔。仅当离墙方向速度超过 20 时向墙侧加速，落地撤销。其他输入仍按 60 Hz 定时。该策略使用已知墙面方向和模拟速度，不能作为未知地图策略的效能证据。

python -B -S -m tools.skill_timing > timing.csv 再检查 24 组与原网格不同的动作时间。每组三套参数、四个方向，对比不修正与等待 5、6、7 帧再修正，侧向指令按 20 Hz 更新。此处每行是开发用模拟轨迹，不代表独立实机样本。
