# 94 R-004-79

053–055 已审。仅独立离线对照，保留 R-004-78 blocked、R-004-61 原阻塞及两项 holds。不得重做 93、启动游戏/专服、采集、控制、安装、训练、改参数或解除暂停。按 D-018 领取，普通权限已有标准库，每条 ≤60 秒。

1. python -B -m unittest tests.test_jump_compare tests.test_jump_audit tests.test_jump_batch
2. 只用已获准的 055 最终低频 v1 本地文件，按 docs/HEADLESS_SIM.md 末节运行一次 python -B -m tools.jump_compare <文件>。工具只消费 seq0–167，不得展开第 7–8 跳。不重采、不改窗口。无文件或异常保留首因。
3. reports/056_jump_compare.md 逐跳列两套指标、各项均值与首个反例。分开说明重力外推和等效峰高，不能当独立留出。仅提交脱敏统计和交接，不上传文件、路径、日志。完成后停止，手动复核。
