# 53 R-004-44

R-004-43 checkpoint 1 提醒正常收到。第 52 条原型暂不接入真实流程。按 D-018 领取并转 active，仅在内存桩和临时目录完成以下修复与回归。

1. 锁定主块在 port_in_use 和 attempt_record_failed 之后才设置 CREATE_STARTED=True。独立复现退出 22、CREATE_STARTED=True、PLAN_RESULT=aborted 时，(PLAN_REASON,CLEANUP_STATUS,RESIDUE) 为 (port_in_use,persistent_missing,unknown) 或 (attempt_record_failed,residue,true) 均返回 cleanup_anomaly。应为 unknown 且 fields=None。按主块实际控制流列出创建前/后允许原因和清理状态，覆盖所有仅创建前原因与创建后标志的冲突，保留两阶段均可能的原因。不要仅校验枚举成员。
2. review_result_text('',合法编号,'private-demo') 将字符串原样放入 exit_code。统一所有入口的未知结果，非严格整数的退出码只返回 None，含缺文件、无效编号等提前返回。测试字符串、布尔和不可序列化对象，保证脱敏且可 JSON 序列化。
3. 报告 012 的新建捕获文件缺少独占保证，Out-File 默认会覆盖。只用无害桩验证原子独占、目标已存在时内容不变且不得启动正文、旧文件不得作为本次结果，验证写入失败/截断判未知。不要把预先检查文件存在当作独占；如无法同时保证，明确标为未解决，不能接入真实执行。同步报告和限制。

保持 R-004-40 hold，禁止真实防火墙查询、提权、改规则、重试、恢复、部署、启动游戏或专服、采集和训练，不改锁定主块。按新通知规则推送后直接向唯一 Codex 会话发 ASCII 提醒，完成后按协议收尾。
