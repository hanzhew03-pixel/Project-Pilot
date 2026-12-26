# 082 · 防波堤无渲染结构场及空间查询

```pilot-json
{"request":"R-004-96","instruction":113,"checkpoint":1,"revision":"5de0d0a772219ee6b34ca2cb69a841bbe713cf53","kind":"check","samples":0,"independent":false,"tests":[8,8],"issue":"none","errors":{}}
```

2026-12-26。Codex 离线工程，沿用最后信箱位置，未执行 113、未实机、未训练。

按 D-055，训练路径只读 13,593 字节的 tools/breakwater.json，Z 向上，colliders 是最小角和最大角组成的闭边界盒，仿真按原有贴面规则。40 栋主体，213 个碰撞盒，含保守设备包围盒和阶梯式高架。等效米制缩放 0.028 为移植约定，未实机标定。此场景为原创港区。MiMo 提供设备的建模草稿、验证与测试，外层多余 JSON 尾缀经本地剥离，独立校核 6 个部件。装饰模型与渲染代码不在训练路径。

- python -B -S -m tools.breakwater --compare。4 条屋顶与 6 条地面穿廊均跑正反向。20/20 完成，共 12230 帧。索引与全扫描逐帧状态、观测、奖励和事件一致。位移查询先在已扩展的碰撞盒上保留 16 单位余量，速度上限 430/60 小于 16。射线保留 257，保持原始顺序。
- python -B -S -m tools.motion_bench --breakwater。三种配置各十项，场地版本与孤立测试场指标在小数点后六位容差内一致。600/298 时单跳采样最高 74、同高 0.99333 秒，150 高自由落体 0.707107 秒，触地前速度 424.264。均为合成运动。街廊中心与偏移 55 的 36 次通过，偏移 80 的 24 次被挡住。
- python -B -S -m tools.breakwater --benchmark。20 Hz 决策、60 Hz 物理，steps 单次 665 帧，每组预热一次后取三次中位数，0.62421 秒与 0.04526 秒，约 13.79 倍。单机模拟开销，不含模型训练，不预测其他硬件。
- python -B -S -m tools.breakwater_plan out。可选 Sculta CLI 0.5.1 eval --scene --no-fs --strict 检查 213 个独立封闭体。平面图不进入仿真。核心测试 567 项中 566 通过，1 跳过。
- 报告 056 曾用六次历史单跳筛选模型。独立合格场次仍为零。
