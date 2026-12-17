# 045 · 滑铲跳信号证据核对、整链合成测试与停止补帧修正（R-004-71 指令 84）

- **日期**：2026-12-17
- **任务**：独立离线任务 R-004-71 指令 84（已领取，来源 `d99850b`，回执 `dea4cdc`）；仅仓库草稿/测试/文档与公开脚本只读核对、普通权限已有 Python 单进程离线测试（每条命令 <60 秒）；未部署、编译加载、启动或操作游戏/专服，未运行控制、宏、真实采集或训练，未动系统/现有部署，未重放 A/B；保留 `holds=["R-004-40","R-004-60"]`；原始记录仅在本机。
- **边界**：未修改 `tools/check_motion.py`、`tools/slide_jump.py`、`tools/extract_motion.py` 的校验/判定阈值；上游 `c5c89fa` 已加入 `slide_jump_hints` 与 `m2b_/m2r_` 批次绑定核对，本批沿用。

## 1. 服务器端信号证据核对

以下公开脚本路径均相对于本机已安装公开 Northstar v1.31.16 模组目录（2026-12-17 只读核对）。

| 信号 | 公开路径、行号与签名证据 | 已核实/未核实项与草稿处理 |
|---|---|---|
| 前进/右轴及符号 | `Northstar.CustomServers/mod/scripts/vscripts/_codecallbacks_player_input.gnut:288-305` `MakePressedForwardCallbackStruct`：`vertAxisMinThreshold=0.4`、`vertAxisMaxThreshold=1.0`；同文件 `317-344` `MakePressedBackCallbackStruct`：`vertAxisMinThreshold=-1.0`、`vertAxisMaxThreshold=-0.4`；`346-402` 左/右阈值分别为 `horizAxis -1..-0.4` 与 `0.4..1`；`467-485` `ShouldRunPlayerInputAxisCallbackFunc` 按阈值包含判断。服务器/共享脚本取轴：同文件 `546-547` `player.GetInputAxisRight()/GetInputAxisForward()`；`Northstar.CustomServers/mod/scripts/vscripts/rodeo/_rodeo.gnut:408-409`；`Northstar.Custom/mod/scripts/vscripts/rodeo/_rodeo_titan.gnut:424-427,760-763`。 | 公开输入回调阈值表明**正前进轴对应 forward、负值对应 back**（右轴正=右、负=左）；这只是输入轴命令阈值，不证明物理键映射、死区大小、量程/重绑定或实际普通铁驭服务器采样值。草稿 `pp_motion_v2.gnut.txt:411-412` 直接采样 `GetInputAxisForward()/GetInputAxisRight()`；不把轴值改写成物理按键事件。 |
| 按前进/释放（独立观测？） | 输入轴变化回调 `CodeCallback_OnPlayerInputAxisChanged(horizAxis, vertAxis)`：`_codecallbacks_player_input.gnut:49-58`，但公开工具只提供 `AddPlayerPressedForwardCallback`/`Back`/`Left`/`Right`（同文件 `299-402`），未找到对应的轴释放回调（搜索无 `ReleasedForward`/`AddPlayerReleased...Axis` 等公开助手）；按钮级释放回调 `AddButtonReleasedPlayerInputCallback` 同文件 `180-187` 只针对按钮位掩码。 | **没有依据独立观测物理“松前进”**：采样轴从 >0 变为 0 只能说明相邻采样帧间轴值为零（可能是死区、未采样到释放瞬间或非物理释放）；v2 通道表也没有 `forward_release` 事件。草稿仅提供采样 `forward`；`slide_jump` 的 `after_axis_release` 仅统计**相邻采样中 `forward` 从正到零且持续为零**的线索，不声明物理按键释放或滑铲真值。 |
| 按住蹲/切换蹲 | `IN_DUCK`、`IN_DUCKTOGGLE` 仅见 `Northstar.CustomServers/mod/scripts/vscripts/weapons/_at_turrets.gnut:94-106` 取消按钮列表；`123-124` 将列表按钮逐个传给 `AddButtonPressedPlayerInputCallback`，`173` 移除。按钮输入位掩码机制见 `_codecallbacks_player_input.gnut:25-47` `cmdsHeld/cmdsPressed/cmdsReleased`、`98-117` `AddPlayerHeldButtonEventCallback`、`162-196` 按下/释放回调。公开脚本中 `IsInputCommandHeld` 只用于 `IN_JUMP`/`IN_MELEE`/`IN_WEAPON_CYCLE`（同文件；`Northstar.Custom/.../_gamemode_fastball_intro.gnut:221`；`.../sh_melee_human.gnut:174`；客户端 `cl_weapon_status.gnut:401`），未找到 `IsInputCommandHeld(IN_DUCK)` 或 `IN_DUCK` 按住/切换语义的直接依据。 | 不能据此区分**按住蹲 vs 切换蹲**的实际按键状态或持续按住；`AddButtonPressed...` 对 `IN_DUCK`/`IN_DUCKTOGGLE` 的公开使用只证明枚举可出现在炮塔取消按钮中，不证明按下边沿/持续状态。草稿 `crouch_down` 继续 **null**；仅 `crouched` 采样自 `player.IsCrouched()`（公开依据 `burnmeter/_burnmeter.gnut:230`、`melee/sh_melee.gnut:271`），它是角色姿势，不是蹲键或滑铲真值；离线摘要只产生 `pose_only` 弱线索。 |
| 跳跃命令（down/press） | `jump_down` 依据 `player.IsInputCommandHeld(IN_JUMP)`：`Northstar.Custom/mod/scripts/vscripts/gamemodes/_gamemode_fastball_intro.gnut:221`（`mod.json` RunOn `SERVER && MP`）、`rodeo/_rodeo_titan.gnut:869`、`melee/sh_melee_human.gnut:174`；`jump_press` 依据 `AddButtonPressedPlayerInputCallback(player, IN_JUMP, cb)`：`_codecallbacks_player_input.gnut:162-169`，由 `CodeCallback_OnPlayerInputCommandChanged` 的 `cmdsPressed` 位掩码驱动（同文件 `25-31`），服务器调用例 `mp/_battery_port.gnut:32,37`、`rodeo/_rodeo.gnut:355,361`；释放回调同文件 `180-187` 未接入 v2 通道。 | 两者都是**游戏输入命令**信号，不是已验证的物理键盘/手柄边沿；`jump_down`（持续命令）与 `jump_press`（按下边沿命令）分开声明；实际物理按键映射、菜单影响、死区与运行时触发仍未知；草稿未由 `jump` 回调反推按键。 |
| 跳跃/二段跳/落地/墙跑回调 | `AddPlayerMovementEventCallback( entity player, int playerMovementEvent, void functionref(entity) callbackFunc )` 与 `RemovePlayerMovementEventCallback`：`_codecallbacks_common.gnut:767-803`；`JUMP` 包装 `805-815`、`DOUBLE_JUMP` 包装 `817-827`、`TOUCH_GROUND` 包装 `853-865`、`BEGIN/END_WALLRUN` 包装 `879-901`。 | 草稿分别注册独立回调并逐项跟踪/解绑；`land` 对应 `TOUCH_GROUND` 事件（是否覆盖所有落地/接触、触发时序、重复触发未实测）；`jump` 为引擎跳跃回调而非物理按键；`slide_jump` 仅按事件时间与 60 Hz 暂定窗口筛查，不把事件等同于已证实滑铲。 |
| 蹲键/滑铲真值保持未知 | 无 `IsSliding` 或滑铲状态/事件公开依据（仅 UI 滑块与动画名）；`docs/MOTION_V2.md` 与 `tools/slide_jump.py` 仅谓动作线索；`add` 摘要不写回 `sliding`。 | 草稿 `crouched` 为姿势采样、`crouch_down=null`、`sliding=null`，事件通道不含滑铲/蹲键/前进释放；没有把轴归零、蹲姿或推测写成按键或滑铲真值。 |

## 2. 合成封套 → `extract_motion` → `check_motion` 整链测试

- 新增 `tests/test_motion_v2_slide_jump_chain.py`：每条用例先构造 `PP_MOTION_V2` 原始封套日志（`batch=m2b_<token>`、`run_id=m2r_<token>`、segment/seq/事件 id/首尾计数合法），经 `tools.extract_motion.extract_motion` 提取并校验段，再逐段调用 `tools.check_motion.check_motion`，同时核对 `summarize_motion` 的摘要与 `check_motion` 一致；测试全程为真实 Python 执行，不是真实游戏数据。
- 结果：新文件 **9/9 通过**（0.017 s 测试耗时，进程约 0.178 s）。各场景预期与实际一致（未发现判据差异，未改判据或阈值）：

| 场景 | 触地机会 `approaches` | 按跳 `timed_presses` | 起跳 `takeoffs` | 闭合 `completed` | 最长链 `longest` | 其它核对 |
|---|---:|---:|---:|---:|---:|---|
| 直线三连 | 4 | 3 | 3 | 3 | 3 | `held` 完整字段；`completed_after_axis_release=0`；`mean_speed_ratio=1.0` |
| 直线五连 | 6 | 5 | 5 | 5 | 5 | 同上，链长/闭合均为 5 |
| 先松前进后按蹲 | 4 | 3 | 3 | 3 | 3 | `approaches_after_axis_release=4`、`completed_after_axis_release=3`、`longest_after_axis_release=3`、速率比 1.0 |
| 落地/按跳跨采样帧 | 2 | 1 | 1 | 1 | 1 | 触地在 `.195` 采样帧，按跳/起跳在下一帧 `.201/.202`；闭合 1 |
| 没见松前进 | 4 | 3 | 3 | 3 | 3 | `approaches_after_axis_release=0`、`completed_after_axis_release=0`、`longest_after_axis_release=0` |
| 仅姿势（`crouch_down=null`） | — | — | — | — | — | `held=null`；`pose_only`：4/3/3/3/3、速率比 1.0；`crouch_down`/`sliding` 缺失 9 帧 |
| 二段跳中断 | 2 | 1 | 1 | 0 | 0 | 事件中断，速率比 null |
| 松蹲中断 | 1 | 1 | 1 | 0 | 0 | 模式切换分支断开；触地机会为 1（记录现有判据行为，未修改） |
| 缺口 >125 ms 中断 | 2 | 1 | 1 | 0 | 0 | 间隔断开后新触地只计机会，不闭合 |
| 换段中断（rollover） | 段1 1 / 段2 1 | 段1 1 / 段2 0 | 段1 1 / 段2 0 | 两段均 0 | 两段均 0 | 共用边界 `.2`、分段落独立摘要，跨段不闭合 |

- 摘要脱敏与原始状态：换段/滑动值保留用例确认 `summarize_motion` 输出不含 session、`m2b_`/`m2r_` 批次/运行标识；提取后的每行 `sliding` 与输入完全一致（`None/False/True` 分别保留，`missing.sliding` 只统计 null，未写回或生成滑铲状态/事件）；原始短测行与 `check_motion` 未相互改写。
- 说明：所有测试数据是合成封套日志，不代表游戏内真实采样或真实滑铲；`extract_motion` 的 `m2b_/m2r_` 绑定（上游 `c5c89fa`）在整链中实际生效。

## 3. 草稿 `FinalizeStopAt` 失效时不补帧修正（静态核对）

- 修改 `northstar/drafts/motion_v2_0.1.0/pp_motion_v2.gnut.txt`：新增 `PP_MV2_PlayerIsCurrent(entity player)`（`L163-173` 附近），同步检查 `player != null`、`IsValid`、`IsAlive`、`GetMapName()=="mp_angel_city"`、`GetPlayerArray().len()==1 && players[0]==player`。
- `PP_MV2_FinalizeStopAt`（`L499-525` 附近）仅在 `reason` 为 `stop`/`timeout`、`stopAt > lastSampleTime` 且 `PP_MV2_PlayerIsCurrent(file.hookPlayer)` 同时成立时才调用 `PP_MV2_EmitFrame(stopAt)`；手停/超时恰逢换图、换人、玩家失效或死亡时不补帧；若有待发事件，不能补帧则改为 `event_loss` 结束（不静默丢弃），无待发事件不补零事件帧。
- 该修正目前只有**静态结构检查**（`test_draft_finalize_stop_at_rechecks_current_player_and_map_statically` 校验 helper 内容、`FinalizeStopAt` 调用顺序与 `event_loss` 分支），未编译、未加载、未在服务器执行；不能把静态检查当作运行时已验证。`PP_MV2_StopCommand`/`Loop` 的停止收事件与不补帧逻辑保持上一批结构。

## 4. 测试汇总与边界

| 命令 | 结果 | 测试内部耗时 |
|---|---|---:|
| `python -m unittest discover -s tests -p "test_motion.py" -v` | 11/11 通过 | 0.007 s |
| `python -m unittest discover -s tests -p "test_motion_slide_jump.py" -v` | 8/8 通过 | 0.013 s |
| `python -m unittest discover -s tests -p "test_motion_v2_extract.py" -v` | 12/12 通过 | 0.014 s |
| `python -m unittest discover -s tests -p "test_motion_v2_draft.py" -v` | 11/11 通过 | 0.066 s |
| `python -m unittest discover -s tests -p "test_motion_v2_slide_jump_chain.py" -v` | 9/9 通过 | 0.017 s |
| `python -m unittest discover -s tests -p "test_motion*.py" -v` | **51/51 通过** | 0.124 s（进程约 1.391 s） |

- 所有命令均普通权限现有 Python、单进程、退出码 0、每条 <60 秒；未启动游戏/专服/采集/控制/宏/训练，未重放 A/B；未改校验器或判定阈值，未部署现有目录。
- **未实测项（仍未知）**：服务器前进轴实际符号/死区/重绑定与物理键映射；无法独立观测物理松前进；无法独立观测按住蹲/切换蹲或 `IN_DUCK` 持续状态；真实落地 `TOUCH_GROUND` 语义/时序与重复；`jump_press`/`jump` 物理键对应；草稿 Squirrel 语法/加载/运行时回调清理及 `FinalizeStopAt` 在真实换图/换人/死亡时的行为；真实日志截断/落盘和真实 v2 样本；真实动作不是滑铲真值。`slide_jump` 仅是按 60 Hz 暂定窗口和采样轴的离线线索，需独立滑铲证据与实测校准（D-026）。
- **下次最小验证建议**：另行授权后在独立暂存环境做最小服务器加载/短输入序列，核对 forward 轴正负/死区与实际按键、`jump_down`/`jump_press`/落地回调时序，并故意在停止/超时同时换图或换人验证不补帧且待发事件不静默丢失；继续保留 `crouch_down`/`sliding` 为 null，只有获得独立蹲键/滑铲证据后再接入，不改默认物理、不进入训练或控制。
