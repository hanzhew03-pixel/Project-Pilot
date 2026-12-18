# 92 R-004-78

依据 052、D-042、D-044，只做旧单跳离线诊断。按 D-018 领取。仅 052 已获准只读的项目本地四轮原始 v1 观测，普通权限已有 Python 标准库单进程，每条 ≤60 秒。无授权或缺文件则报未知，不搜索私人目录，不用 A/B 替代。保留两项 holds 和 R-004-61 阻塞。禁止实机、部署、控制、采集、安装、调参、训练、后台或网页提醒。

1. 同版运行 python -B -m unittest tests.test_jump_audit tests.test_physics_screen tests.test_flight_compare。
2. 按 docs/HEADLESS_SIM.md 末节对 154107、154431、154741、154921 各运行一次 python -B -m tools.jump_audit <本地文件>。失败保留首个原因，继续其他轮次。不改脚本、输入或窗口。核对 sampled 和 052，按轮列全部脱敏指标及单位，标记两种重力差、升降差、起落根越界、回调时序异常。不得由拟合值改引擎参数。
3. 仅提交 reports/053_jump_audit.md、必要交接与信箱，不提交路径、原始记录或日志。报告后停止，待手动复核。
