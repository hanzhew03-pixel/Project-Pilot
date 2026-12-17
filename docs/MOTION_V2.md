# 动作观测 v2 · Phase 2 离线接口

D-032。验证器为 `python -m tools.check_motion <本地 v2.jsonl>`，测试用 `python -m unittest discover -s tests -p "test_motion.py" -v`。只读 UTF-8，接受 BOM 和 CRLF。退出码 0 表示格式合格，1 表示内容无效，2 表示参数或读取错误。合格不等于接口已在游戏内可用。

## 依据

- v1 [采集脚本](../northstar/mods/ProjectPilot.LiveObservation/mod/scripts/vscripts/pp_live_observation.gnut#L159) 注册 JUMP，第 247 行以回调计数变化生成 `jump_pressed`。报告 034 观察到第二次竖直速度跃升但只记一次跳跃，缺少同步视角。不得用速度跃升倒填二段跳或用 v1 推断真实按键。
- 报告 042 的预测竖直速度偏差为 B(g) = mean(vz₀ − vz₁ − g Δt)。同组平均时长可用 (B(0) − B(800)) / 800 复核。三间隔下 A、B 平均时长约 0.32434、0.30000 秒，B(0) 除以平均时长约 413.71、599.87。这是重叠窗口的竖直速度净下降量与时长之比，包含未分离的动作和接触。不能据此推断引擎重力或更改模拟参数。

## 单段数据

每行一个完整 JSON 对象，字段固定，示例仅为合成数据。每次运行使用新匿名 run_id，每段文件仅一个 run_id、session、source、地图和角色，至少两行。重生、换端或回调可用性改变时另开段。上游必须核对预期批次及段首尾完整性，单文件校验器无法检测整段过期或尾部丢失。

```jsonl
{"version":2,"run_id":"demo","session":"s0","source":"server","map":"mp_angel_city","seq":0,"time_s":1.0,"position":[0,0,20],"velocity":[260,0,0],"grounded":false,"wall_running":false,"forward":1,"right":0,"yaw_deg":179,"pitch_deg":0,"jump_down":null,"crouch_down":null,"crouched":false,"sliding":null,"channels":["jump","double_jump"],"events":[]}
{"version":2,"run_id":"demo","session":"s0","source":"server","map":"mp_angel_city","seq":1,"time_s":1.1,"position":[26,0,28],"velocity":[260,0,145],"grounded":false,"wall_running":false,"forward":1,"right":0,"yaw_deg":-179,"pitch_deg":0,"jump_down":null,"crouch_down":null,"crouched":false,"sliding":null,"channels":["jump","double_jump"],"events":[{"id":0,"kind":"double_jump","time_s":1.05}]}
```

- 共有字段沿用 [v1](OBSERVATIONS.md) 的含义和检查，version 固定为整数 2，去掉 jump_pressed。v2 与 v1 分开存放，不向控制工具传入 v2。seq 从 0 连续，所有时间使用同一端游戏秒，样本时间严格递增。
- yaw_deg 为视角偏航，范围 ±180°，pitch_deg 为俯仰，范围 ±90°。来源、轴或方向未核实时写 null。jump_down、crouch_down 是采样时按键状态，crouched、sliding 是真实角色状态，独立取布尔或 null。不能用蹲键代替滑铲。
- channels 是本段确实启用的事件源名称集合，不得重复。可选 jump_press（游戏输入命令的按下边沿，物理按键对应关系待验证）、jump（引擎跳跃回调）、double_jump、land、wall_start、wall_end、slide_start、slide_end。缺少可用事件源时不声明，汇总为 null。已声明但未发生才记 0。不得用状态差分或同一回调冒充其他事件。
- events 首行为空，后续按回调顺序收集上次采样之后至本次采样时已收到的所有事件。id 为本段从 0 连续递增的整数。time_s 不倒退，处于相邻采样时刻之间。同一 tick 的事件可同时间，包含上次采样后同刻入队的事件，必须只发一次。发生丢失、溢出或注册失效时不能静默继续报告零事件。

## 质量摘要

每个间隔按顺序只计一个原因。先排除超过 125 ms 的间隔、任一端不能确认离地且无墙跑的间隔、任一端明确滑铲、存在已知事件。其余须同时启用 jump、double_jump、land、wall_start、wall_end 才计为 candidate，缺一计 unknown_channels。candidate 仅表示未观察到这些干扰，仍可能有空中控制或其他力。仅对两端均有角度的候选对报告最短圆弧偏航变化绝对值均值，不据此认定转向增速。无可用角度时均值为 null，另列各字段缺失数。

## 原始日志完整性（043 复核修订）

`python -m tools.extract_motion <日志> <预期批次>` 检查单批日志，只打印汇总。仅在完整批次通过后，Python 接口 `extract_motion` 才返回按段分组的 JSON 行。预期批次来自本轮独立记录，不能从待验证日志反取。043 草稿仅有进程内计数器，重启后可能重号，尚不能证明日志新鲜。

- 段号是从 1 连续递增的整数。每段 session 在本批内唯一，段内样本和事件各自从 0 编号。每段至少两帧。只有 rollover 可开启下一段，必须有下一段，下一段无事件首帧与上一段末帧共用一个游戏时刻。按段分别分析，勿将同一边界算成两个时刻。
- 末段与批次结束原因必须相同。stop、timeout、map_changed、player_changed、respawn 都终止本批。event_loss 和 event_overflow 永不视为完整。格式通过仍不能排除回调未触发或事件入队前丢失。
- 2026-12-17 核对 [移动事件注册与移除](https://github.com/R2Northstar/NorthstarMods/blob/426ce10ac4bcd25df9e52442dc77598ec035bce6/Northstar.CustomServers/mod/scripts/vscripts/_codecallbacks_common.gnut#L767-L803) 和 [输入回调注册](https://github.com/R2Northstar/NorthstarMods/blob/426ce10ac4bcd25df9e52442dc77598ec035bce6/Northstar.CustomServers/mod/scripts/vscripts/_codecallbacks_player_input.gnut#L59-L76)。上游对重复注册有断言。尚未核实本机重生时是否沿用实体与回调表，草稿须避免重挂同一回调。

## 高速按蹲线索

用户提出用超过跑速且持续按蹲来识别滑铲。离线摘要 `slide_hints` 按证据分开统计。每类报告可观察采样数 `observed_samples` 和符合条件的连续片段数 `runs`。整段缺少该来源时片段数为 null。零只表示未检出。

- `held` 需要连续采样均有 `crouch_down=true`。按键状态可读但为 false 时，不用蹲姿替代。
- `pose_only` 只在 `crouch_down=null` 且可读取 `crouched` 时统计，连续蹲姿为弱线索。当前 043 草稿只能提供这一类。两类不能拼接或相加作为滑铲次数。
- 每帧均须明确接地、未墙跑，水平速率严格大于报告 030 的暂定跑速参照 260，且无明确的 `sliding=false`。最短跨度暂取 80 ms，以过滤单帧峰值。相邻间隔超过 125 ms、来源切换、跳跃、二段跳、落地、进出墙跑、滑铲结束会断开，允许从当前帧重新累计。连续满足只记一次。
- 采样间仍可能松键，滑铲尾段也可能掉到跑速以下。短滑铲跳或切换蹲姿可能漏检。该统计不能确定起止帧，不回填角色状态或回调，不用来自证保速收益。需用独立滑铲证据实测后再考虑训练用途。

## 连续滑铲跳输入线索

用户描述的动作顺序为高速腾空、松开前进、持续按蹲、每次触地瞬间按跳。滑铲跳的触地可短于采样间隔，不要求满足地面按蹲 80 ms 的独立筛查。

- `slide_jump_hints` 按 held（按蹲命令持续为真）与 pose_only（按蹲未知且持续蹲姿）分开汇总。缺少触地、跳跃命令、起跳、二段跳、进墙或出墙任一事件源，或没有相应输入覆盖时返回 null。零只表示未检出。单个采样点间的持续性仍未知。
- 触地前一帧须离地、水平速率 >260，前进轴为零。仅当高速空中观测到前进轴从正回零且连续保持零，才另计 after_axis_release 子集。一次回零可延续多跳，允许稍后按蹲。轴符号、死区和物理键对应尚待实测。未观察到松前进的中性轴样本不能用来证明松键。
- 按事件时序累计 approaches（触地机会）、timed_presses（触地前后一个 tick 内的跳跃命令）、takeoffs（命令后且触地后两个 tick 内收到跳跃回调）。同一时刻按事件 id 顺序。暂依报告 041 取每 tick 1/60 秒，未校准。须在跳跃回调后 125 ms 内观测到离地，再收到下一次落地才算 completed。一处落地可同时结束上一跳、开始下一跳。末尾未闭合不计，longest 为最长连续完成次数。
- 采样缺口 >125 ms、墙跑、二段跳、同一间隔多次落地、松蹲、证据来源切换、前进轴离开零等中断连续计数。mean_speed_ratio 为完成环节末次落地所在采样帧水平速率除以首次落地前一帧速率的平均值，可能包括下一次起跳，不能反映全程最低速度。
- 这里只统计动作线索，不能确认实际滑铲、奖励或自主技能，不改写 sliding 和运动事件。按 D-026，实测校准和独立滑铲证据仍是正式验收条件。
