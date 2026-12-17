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
