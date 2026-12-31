# Headless Arena 28 · 环境接口交付候选

本版用于离线环境集成、动作回放和入场检查。未启动模型训练，未修改正式签审或冻结物理。原第二轮正式结果仍为 43/46 场，456/460 项，基础验收未通过。不要把下列脚本成绩当作模型表现或实机相似度。

## 运行

在包含 training 和 tools 的根目录使用 Python 3.11 和 NumPy。无需客户端、渲染器、Torch 或联网。仅运行脚本动作与断言。

```powershell
python -B -m training.check_arena
python -B -m training.check_arena --city D:/Steam/angel_city_rl/extracted
python -B -m unittest discover -s tests -p test_arena_delivery.py
```

第二条需要本机解包目录，发布包不含地图资产。环境接口示例只执行一步。

```python
from training import PilotArenaEnv, PilotAction

env = PilotArenaEnv("double_wall", decision_ticks=3)
obs, info = env.reset(seed=28)
obs, reward, terminated, truncated, info = env.step(PilotAction(forward=1., sprint=True))
```

默认使用验收候选 config_motion_90_v1_frozen.json，60 Hz 外部物理步，空中和墙跑 144 Hz 子步，默认 20 Hz 决策。位置与速度使用 HU 和 HU/s。可显式传入 config_path 复现旧配置。真实地图默认跟随配置 calibrated 碰撞层，纯结构场只有 off，显式 clip_mode 优先。动作向量须为整数。切换物理配置后应重新创建环境，避免携带旧子步状态；未改变 Arena.reload 的行为。

## 验证结果

- 六个结构场均由无权重脚本完成，含跨墙连续两次蹬跳。每条路线重复 reset 后逐步核对观测、奖励、位置、速度、事件和终止标志。非终止决策另以单物理步重放，核对分组前后位置、速度与事件。终止决策可能提前越线，未做逐步等价断言。
- 默认训练与评估分组的 12 条地图路线均完成 reset 和前 12 次决策检查。smoke.json 的城市 completed=false 表示短测没有跑到终点。路线可达性和全程通关尚未证明。
- 478 个标记中 64 个直接放置时与站姿盒重叠。仅对地图生成的路线沿原 XY 找净空，最多向上一个站姿半宽，再向下扫到首个可行走支撑。校正出生与目标高度，不改源几何、标记顺序或手写路线。含高空标记，属于地面导航投影，不模拟空投。478/478 通过六步静置、支撑与不重叠检查，最大漂移 0 HU。
- 切换默认配置后一度出现兴奋剂脚本越过强制落地点的回归。调整脚本的离墙和入铲方向，持续滑铲只向裁判报告起始边沿。相同结构场使用兴奋剂 3.20 秒，平均 505.58 HU/s，峰值 660.31；无兴奋剂 4.85 秒，平均 337.43，峰值 497.51。未更改速度参数和奖励阈值。
- 离线验收测试 7 项、原训练环境接口 12 项、传感器及战术接口 3 项、运动核心 4 项通过。原混合流水线用例在早期路线断言处失败，未进入训练。修复后独立复核了其脚本速度、通关与动作要求，未运行后续 BC/PPO 更新。
- 第 27 轮的松键末步与上升衰减仍为诊断方案。旧场高度回归未解决，未将离线已知终点写入实时控制。下一步检查可观测松键边沿、长墙跑误差是否传递到跨墙和落地，再决定独立复验时机。
