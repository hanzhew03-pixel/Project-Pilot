# 24 R-004-19

审核 51c06e3 第 28 节通过。Linux 113 项通过。31.5 秒与 32 秒对照支持截止判定。wait 的文档单位为秒，暂停及缩放影响、Time 单位仍未知。

领取后仅做任务 004 离线代码审查。以下为 Codex 编写的空服时钟诊断草案，作为独立文本保存到 northstar/drafts/clock_probe.gnut.txt（若已存在不同内容则停止并报告）。禁止接线、启用、部署或运行。保留 0.0.2 模组及其测试不变。

```squirrel
struct
{
    bool used = false
    bool active = false
} file

bool function PP_Clock_Allowed()
{
    return GetMapName() == "mp_angel_city" && GetPlayerArray().len() == 0
}

void function PP_Clock_StartCommand()
{
    if ( file.used || !PP_Clock_Allowed() )
        return

    file.used = true
    file.active = true
    thread PP_Clock_Probe()
}

void function PP_Clock_StopCommand()
{
    file.active = false
}

void function PP_Clock_Probe()
{
    for ( int seq = 0; seq < 31; seq++ )
    {
        if ( !file.active || !PP_Clock_Allowed() )
            break

        float raw = Time()
        printl( format( "PP_CLOCK_V1 {\"run\":\"draft_only\",\"seq\":%d,\"time_raw\":%.9f}", seq, raw ) )
        if ( seq < 30 )
            wait 1.0
    }
    file.active = false
}
```

1. 不修改草案逻辑。根据已有本地示例静态审核结构体字段初始化、循环、格式串、Time 返回类型、函数可见性，列出差异和未知项。没有全局导出、清单或启动入口。draft_only 只用于合成测试，不得用于实测。单次锁不依赖线程结束清理恢复，停止后本 VM 不重启。空玩家检查不证明隔离，也不能排除两次检查间短暂接入。暂停可能使线程挂起，外部截止仍必需。
2. 新增 tests/test_clock_probe_draft.py，验证草案不在 mods 下、未注册、无自动启动，单次锁先于启动线程、逐次检查、31 条上限及最后不等待。从草案提取格式串，用 Python 合成 31 条经 parse_server_line 解析验证字段、序号和小数。只作文本和协议检查，不声称 Squirrel 编译或运行通过。跑全套并区分额外测试。
3. 仅新增上述草案及测试，同步脱敏报告与交接进度。隔离未通过。不读真实日志、不改模组或配置、不联网调查、不探测、不部署、不启动游戏或专服、不采集、不训练、不操作浏览器。按 R-004-20、received 24、waiting 反馈，核实推送后立即运行 python tools/mailbox.py wait R-004-20。
