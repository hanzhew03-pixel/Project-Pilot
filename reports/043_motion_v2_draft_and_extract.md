# 043 · 动作观测 v2 服务端只读采集草稿与离线提取合成验证（R-004-69 指令 82）

- **日期**：2026-12-17
- **任务**：独立离线任务 R-004-69 指令 82（已领取，来源 `0219bdb`，回执 `b1566b7`）；仅仓库内开发和普通权限离线合成验证；未部署、未触碰游戏进程/安装/现有模组/系统，未启动游戏、专服、控制、宏、实际采集或训练，未重放 A/B；保留 `holds=["R-004-40","R-004-60"]`。

## 1. 信号覆盖与证据

以下公开脚本路径均相对于本机已安装公开 Northstar v1.31.16 模组目录（2026-12-17 只读核对）；`northstar/...` 为仓库草稿。

| 信号/字段 | 可用端、签名与证据路径 | 草稿处理 | 未知/限制 |
|---|---|---|---|
| position、velocity、grounded、wall_running、forward、right | 服务器端实体方法：`player.GetOrigin()`、`player.GetVelocity()`、`player.IsOnGround()`、`player.IsWallRunning()`、`player.GetInputAxisForward()`、`player.GetInputAxisRight()`；v1 服务器采集已调用：`northstar/mods/ProjectPilot.LiveObservation/mod/scripts/vscripts/pp_live_observation.gnut:241-246`；公开服务器调用例：`Northstar.Custom/mod/scripts/vscripts/rodeo/_rodeo_titan.gnut:426-427`（输入轴）、`Northstar.CustomServers/mod/scripts/vscripts/_passives.gnut:1644`（`IsWallRunning`）、`Northstar.CustomServers/mod/scripts/vscripts/_utility.gnut:4242`（`IsOnGround`）。 | 直接采样写入 `position/velocity/grounded/wall_running/forward/right`，沿用 v1 字段含义与单位。 | 普通铁驭服务器端实际返回值、坐标单位、输入轴量程/死区仍待实测；`forward/right` 不解释为原始手柄值。 |
| yaw_deg、pitch_deg（视角） | 服务器可用 `player.EyeAngles()` 返回三分量角度向量：`Northstar.CustomServers/mod/scripts/vscripts/_ping.gnut:104-106`（`EyeAngles()` 与 `AnglesToForward`）；`Northstar.CustomServers/mod/scripts/vscripts/burnmeter/_burnmeter.gnut:226-228` 用 `.y` 保存朝向角；`Northstar.CustomServers/mod/scripts/vscripts/titan/_replacement_titans_drop.gnut:72-76` 将 `playerEyeAngles.y` 记为 `yaw`；`Northstar.Custom/mod/scripts/vscripts/melee/sh_melee.gnut:685-691` 用向量角 `.x` 并注释“pitch”；`Northstar.Custom/mod/scripts/vscripts/rodeo/_rodeo_titan.gnut:993` 使用 `SnapEyeAngles(<89,...>)`。 | 服务器端采样 `player.EyeAngles()`：`yaw_deg = EyeAngles().y` 归一化到 [-180,180]；`pitch_deg = EyeAngles().x`，超出 ±90 或非有限则写 `null`。 | 未实机验证服务器端普通铁驭 `EyeAngles()` 是否等于最终视角、抬头/低头正负号及世界偏航方向；方向/符号需按第 4 节实测确认；未使用 `GetViewVector` 反推。 |
| crouched | `player.IsCrouched()` 返回布尔值：`Northstar.CustomServers/mod/scripts/vscripts/burnmeter/_burnmeter.gnut:230`（服务器端模组脚本）、`Northstar.Custom/mod/scripts/vscripts/melee/sh_melee.gnut:271`。 | 采样写入 `crouched` 布尔值。 | `IsCrouched()` 对普通铁驭的服务器端可用性与蹲姿判定时机待实测；公开可读文本脚本未找到 `IsCrouching` 方法，未使用。 |
| jump_down | `player.IsInputCommandHeld(IN_JUMP)` 返回布尔：`Northstar.Custom/mod/scripts/vscripts/gamemodes/_gamemode_fastball_intro.gnut:221`（该脚本在公开 `mod.json` 中 RunOn 为 `SERVER && MP`）；`Northstar.Custom/mod/scripts/vscripts/rodeo/_rodeo_titan.gnut:869`（该文件 `#if MP` 区块内）；`Northstar.Custom/mod/scripts/vscripts/melee/sh_melee_human.gnut:174`。 | 采样时调用 `player.IsInputCommandHeld(IN_JUMP)` 写入 `jump_down` 布尔值。 | 输入命令是否等价于物理按键保持、是否含菜单/重绑定语义待实测；`IN_DUCK` 无直接保持状态调用证据，见下。 |
| crouch_down | 公开文本中 `IN_DUCK`、`IN_DUCKTOGGLE` 仅见 `Northstar.CustomServers/mod/scripts/vscripts/weapons/_at_turrets.gnut:94-106` 的炮塔取消按键列表；未找到服务器 `IsInputCommandHeld(IN_DUCK)` 的直接依据，且切换蹲与按住蹲语义未分。 | **留 `null`**，不声明任何蹲键事件。 | 需实机确认可用 API、`IN_DUCK`/`IN_DUCKTOGGLE` 语义及按住/切换模式；当前不猜测。 |
| sliding | 公开可读 `.gnut/.nut/.txt/.cfg` 中未找到 `IsSliding` 或滑铲状态方法；`slide` 仅命中 UI 滑块与动画名（如 `Northstar.CustomServers/mod/scripts/vscripts/pilot/_zipline.gnut:269` 的 `pt_zipline_ready2slide`）。 | **留 `null`**；不声明 `slide_start`/`slide_end`，不用蹲键或速度变化推定滑铲。 | 真实滑铲状态/事件源未知；后续只有出现公开 API 或实测证据才接入。 |
| jump（跳跃回调） | `AddPlayerMovementEventCallback( entity player, int playerMovementEvent, void functionref( entity player ) callbackFunc )`：`Northstar.CustomServers/mod/scripts/vscripts/_codecallbacks_common.gnut:767-782`；`ePlayerMovementEvents.JUMP` 分发 `CodeCallback_OnPlayerJump`：同文件 `805-815`。 | 独立回调 `PP_MV2_OnJump` 入队，声明通道 `jump`；与输入边沿分离。 | 服务器端回调实际触发时机/次数/是否覆盖二段跳需实测；不得用回调冒充 `jump_press`。 |
| double_jump（二段跳回调） | `ePlayerMovementEvents.DOUBLE_JUMP` 分发 `CodeCallback_OnPlayerDoubleJump`：`Northstar.CustomServers/mod/scripts/vscripts/_codecallbacks_common.gnut:817-827`。 | 独立回调 `PP_MV2_OnDoubleJump`，声明通道 `double_jump`。 | 实机触发与 `jump` 的先后/是否同帧待验证；不按速度跃升补造。 |
| land（落地回调） | `ePlayerMovementEvents.TOUCH_GROUND` 分发 `CodeCallback_OnPlayerTouchGround`：`Northstar.CustomServers/mod/scripts/vscripts/_codecallbacks_common.gnut:853-865`。 | 独立回调 `PP_MV2_OnTouchGround`，声明通道 `land`；未用 `LEAVE_GROUND` 冒充落地。 | `TOUCH_GROUND` 与“落地”语义、墙跑/滑铲接触时是否触发及重复触发待实测。 |
| wall_start、wall_end（墙跑事件） | `ePlayerMovementEvents.BEGIN_WALLRUN`、`END_WALLRUN` 分发：`Northstar.CustomServers/mod/scripts/vscripts/_codecallbacks_common.gnut:879-901`；状态 `player.IsWallRunning()` 公开服务器调用见 `Northstar.CustomServers/.../_passives.gnut:1644` 与 v1 `pp_live_observation.gnut:244`。 | 独立回调 `PP_MV2_OnBeginWallrun`/`PP_MV2_OnEndWallrun`，声明通道 `wall_start`/`wall_end`；采样同时写 `wall_running`。 | 开始/结束事件顺序、连续墙跑或中断时配对、与状态采样跨帧关系待实测。 |
| jump_press（真实按键按下边沿，独立通道） | `AddButtonPressedPlayerInputCallback( entity player, int buttonEnum, void functionref( entity player ) callbackFunc )`：`Northstar.CustomServers/mod/scripts/vscripts/_codecallbacks_player_input.gnut:162-169`，由 `CodeCallback_OnPlayerInputCommandChanged` 的 `cmdsPressed` 位掩码驱动（同文件 `25-31`）；服务器调用例：`Northstar.CustomServers/mod/scripts/vscripts/mp/_battery_port.gnut:32,37`、`Northstar.CustomServers/mod/scripts/vscripts/rodeo/_rodeo.gnut:355,361`。 | 独立回调 `PP_MV2_OnJumpPressed` 仅入队 `jump_press`；与 `jump`、`double_jump` 分别注册，不互相冒充。 | 该输入回调在普通铁驭服务器端的触发边界（物理键、菜单、重复/释放）待实测；v1 的 `jump_pressed` 实为 JUMP 回调计数（`pp_live_observation.gnut:159,247-251`），v2 不复用该语义。 |
| slide_start、slide_end | 未找到公开的滑铲回调或枚举；`check_motion.py` 虽允许这两个通道名，但草稿不声明。 | 不声明；摘要按未声明通道报 `null`（非 0）。 | 无依据，保持未知，不用状态差分或速度推定事件。 |
| 原始封套与离线提取 | 草稿 `northstar/drafts/motion_v2_0.1.0/pp_motion_v2.gnut.txt`、`mod.json.txt`：独立前缀 `PP_MOTION_V2`、批次 `m2b_<generation>_<startCount>`、`run_id` `m2r_*`、段 `segment` 与会话 `<run_id>_seg<N>`；`batch_start`/`batch_end` 与每段 `segment_start`/`segment_end` 封套；离线 `tools/extract_motion.py:74-198` 校验预期批次、段顺序、首尾计数/末序号、连续 `seq`，逐段复用 `tools/check_motion.py`。 | 服务器只读采样，`printl` 输出 `PP_MOTION_V2 ...`；显式服务器命令 `pp_motion_v2_start`/`pp_motion_v2_stop` 才启动/停止；无文件写入、无输入/控制、无自动启动；重生终止当前运行，回调注册失败则不声明对应通道，待发事件溢出记 `event_overflow` 而非静默 0。 | 草稿为 `.txt` 文本，不编译、不加载、不部署；没有真实游戏日志落盘/轮转实现，日志采集链路和运行时所有回调语义待实测；原始记录仅在本机，不进入仓库。 |

## 2. 测试与验证

- 边界：普通权限、已有 Python、单进程；每条命令限 60 秒；未运行游戏、专服、控制、采集或训练，未改部署/系统/驱动/防火墙；保留 v1 与 `tools/check_motion.py` 原样。
- 测试命令与结果（均退出 0、远低于 60 秒）：
  - `python -m unittest discover -s tests -p "test_motion.py" -v`：**6/6 通过**（动作测试原样，0.004 s 测试耗时，进程 0.126 s）。
  - `python -m unittest discover -s tests -p "test_motion_v2_extract.py" -v`：**8/8 通过**（自有离线合成测试，0.009 s 测试耗时，进程 0.149 s）。
  - 合并 `python -m unittest discover -s tests -p "test_motion*.py" -v`：**14/14 通过**（0.015 s 测试耗时，进程 0.169 s）。
- 自有测试覆盖（均为合成数据/静态检查，不是真实游戏证据）：
  - 同帧多事件（同一 `time_s` 下 `jump_press`、`jump`、`double_jump`、`land` 连续 id）通过，且提取行与 `check_motion` 结果一致；
  - 未知通道被拒绝且错误不回显通道名；未声明通道摘要为 `null` 而非 0；首行事件为空；
  - 跨段事件 id 从 0 重置、通道可独立变化、前段事件不串入后段摘要与输出；
  - 缺少批次起止/段结束、截断 JSON、丢号、计数或末序号不一致、批次/运行/段混入、段标识不连续、前段未结束、错误结束原因（`event_overflow`/`event_loss`）均不通过；
  - 错误信息及 CLI 输出仅含固定说明/汇总，不回显私有原始字段、批次、运行、会话或路径；CLI 支持 BOM/CRLF、退出码 0/1/2；
  - 草稿静态检查：仅 `northstar/drafts/` 下 `.txt` 文本、独立前缀、六类通道的独立注册函数、`EyeAngles`/`IsCrouched`/`IsInputCommandHeld(IN_JUMP)` 调用、`crouch_down`/`sliding` 为 null、无 `IsSliding`/滑铲通道、无控制写入方法、`PP_MV2_Init` 与重生回调不自动启动采样线程。
- 验证状态：**仅静态文本检查与 Python 合成数据通过**；草稿未在 Northstar/Squirrel 编译器或游戏中加载、运行，无真实运行证据。

## 3. 缺口

- 草稿没有编译或加载证据，Squirrel 语法/类型/回调函数签名与服务器 VM 可用性均未在游戏内验证。
- 真实信号缺口：普通铁驭服务器端 `EyeAngles()` 视角来源与 pitch/yaw 正负方向、`IsCrouched()` 蹲姿语义、`IsInputCommandHeld(IN_JUMP)` 是否对应物理按键、`TOUCH_GROUND` 与落地事件语义、`BEGIN/END_WALLRUN` 顺序和重复、`AddButtonPressedPlayerInputCallback` 的真实按键边沿/菜单/释放语义、各回调与 `Time()` 的对齐均未知。
- `crouch_down`、`sliding`、`slide_start`、`slide_end` 无公开依据，保持 `null`/不声明；`IsCrouching` 未在公开文本中找到；不能据此判定真实游戏没有滑铲或蹲键状态，只是本批不猜测。
- 事件队列上限 64 与溢出/丢失结束原因、段切换时待发事件处理、回调注册部分失败行为均只在静态代码层设计，未在游戏内触发验证；真实日志采集、轮转、截断和 `PP_MOTION_V2` 前缀在服务器实际日志中的呈现方式尚未验证；当前草稿只 `printl`，无文件落盘/导出工具。
- 原始记录、批次筛选和真实 `check_motion` 运行效果未测试；本次所有提取/校验结果来自合成记录；未做任何真实游戏采集、部署、系统改动或训练。

## 4. 下次最小验证建议

1. **优先做最小静态加载验证**（需另行获得部署/加载授权，且使用独立暂存副本，不触碰现有模组与游戏进程）：仅在本地专服加载草稿文本，确认可编译、显式 `pp_motion_v2_start`/`pp_motion_v2_stop` 生效、无自动启动；记录加载错误时只保留本机日志，不部署到现有目录。
2. **一次短时真实输入序列**：在同一本地服务器用人工/现有合法操作完成“左右看、抬头/低头、蹲下/站起、单跳、二段跳、落地、墙跑开始/结束”，捕获少量 `PP_MOTION_V2` 原始行，按预期批次运行 `python -m tools.extract_motion <本机原始日志> <批次>`，核对 `check_motion` 摘要、事件 id/时间顺序、空值字段和每段首尾计数；同时确认 `EyeAngles().x` 抬头/低头正负方向及 `jump_down`、`crouched`、`jump`/`double_jump`/`land`/`wall_start`/`wall_end`/`jump_press` 是否按预期出现。
3. **仅补充有证据的缺失信号**：若后续公开源码或实测确认 `IN_DUCK` 保持语义、滑铲状态/回调或 `IsCrouching`，再单独增量接入并重跑合成/真实短测；未确认前继续保持 `crouch_down`/`sliding` 为 `null`、滑铲通道不声明，不改默认物理、不调参、不进入训练或控制。
