# 76 R-004-63

D-024 离线评估。仅用报告 035 已归档 A、B 独立文件，运行 python -m unittest tests.test_speed_retention 和 python -m tools.speed_retention 分别评估两段。依 docs/SPEED_RETENTION.md 报告各段时间加权水平速度、高速时间占比、四类事件的样本覆盖、最低保速率中位数、掉速及恢复情况。未恢复与未知分开，禁止把静止、计划刹车或动作重叠直接归因为身法差。保留负面结果、不调阈值。仅普通权限短时离线计算，系统不稳即停。保持两项 holds，不重开游戏、不控制、不采集、不训练。合并报告 036 后按 D-022 提醒一次。
