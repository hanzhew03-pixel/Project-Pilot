# 041 · 无渲染试验场 Windows 复核与地图/运动参数元数据核对（R-004-67 指令 80）

- **日期**：2026-12-17
- **任务**：独立离线批次 R-004-67 指令 80（已领取，来源提交 `8b447f5`，回执 `14aecd1`）；普通权限、现有 Python；未启动或操作游戏/专服/采集/控制/宏/训练，未改安装、系统、驱动、防火墙；保持 `holds=["R-004-40","R-004-60"]`。
- **边界**：仅离线文件计算与只读元数据/公开脚本核对；未复制或导出地图资产、未解包或反编译、未读取私人配置；原始记录与游戏资源留在本机。

## 1. 无渲染运动试验场 Windows 复核（docs/HEADLESS_SIM.md）

- **测试**：`python -m unittest discover -s tests -p "test_pilot_sim.py" -v` → **16/16 通过**（含薄墙连续碰撞、切向滑动、低顶、起跳边沿、坠落、进度封顶、重置、三路独立动作、进程间一致性、归档校验及 BOM 兼容等），退出码 0。
- **单/双进程各 60 轮**（每条命令均 <60 秒，退出码 0）：

| 工作进程数 | 局数 | 步数 | 输出内墙钟秒 | 步/秒 | 模拟秒/墙钟秒 | 命令外部耗时（含启动） |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 180 | 56,040 | 0.719931 | 77,840.739 | 1,297.346 | 1.878 s |
| 2 | 180 | 56,040 | 0.649123 | 86,331.906 | 1,438.865 | 0.847 s |

- 两种进程数下三个脚本的终点/profile 完全一致（`profiles` 逐字段含逐帧状态 SHA256 一致）：
  - `run`：终点 `timeout`，360 tick，6.0 模拟秒，最远进度 x=208.0，均速 33.944444，高速占比 0.111111，digest `e9197111...f3527`
  - `jump`：终点 `timeout`，360 tick，6.0 模拟秒，最远进度 x=518.0，均速 85.944444，高速占比 0.311111，digest `e55df59d...987e6`
  - `jump_duck`：终点 `finish`，214 tick，3.566667 模拟秒，最远进度 x=900.0，均速 252.102804，高速占比 0.939252，digest `c539bf01...f54ab`
  - 三种终点（两个 timeout 一个 finish）、180 局、56,040 步核对一致。以上是固定脚本/静态盒微型基准，不代表训练速度或真实游戏加速比，不作外推。

- **归档误差 `--trace`**（先复核报告 035 的 A/B 完整 SHA256 一致：A 74299 字节 `c43d2057...`，B 45543 字节 `777a132c...`；分别执行一次，均退出 0）：

| 归档 | 总对数 | 有效数 | 覆盖率 | gap 跳过 | ground/wall 未知跳过 | jump/未知跳过 |
|---|---:|---:|---:|---:|---:|---:|
| A（268 条记录） | 267 | 102 | 38.2022% | 0 | 164 | 1 |
| B（156 条记录） | 155 | 22 | 14.1935% | 0 | 133 | 0 |

- 五项 MAE 及与恒速基线差别：

| 归档 | z MAE | constant_z | z 差值（降幅） | vz MAE | constant_vz | vz 差值（降幅） | speed MAE（恒速基线） |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 1.976875 | 3.521936 | 少 1.545061（43.87%） | 39.086901 | 66.167611 | 少 27.080710（40.93%） | 12.987982 |
| B | 1.436325 | 3.035186 | 少 1.598861（52.68%） | 20.129418 | 59.871018 | 少 39.741600（66.38%） | 4.121372 |

- 说明：A/B 均有有效对（非未知）；`speed` 是“假设水平速度不变”时的误差，本身即恒速基线项；`z/vz` 与恒速外推（`constant_z/constant_vz`）对比，自由飞行预测误差更低。样本为已用诊断数据，不调参数、不视为独立测试。命令全部正常结束，无超时或异常。

## 2. 地图文件元数据与本机公开脚本运动参数核对

### 2.1 天使城文件元数据（只读目录名/格式/大小，未打开或导出资产内容）

共找到 `mp_angel_city` 名称匹配文件 **30 个，合计 550,914,942 字节（约 525.39 MiB）**：

- `r2/maps/mp_angel_city.stbsp`：56,837,238 字节（`.stbsp`）
- `r2/paks/Win64/mp_angel_city(01)–(11).rpak`：110,167,334 / 513,321 / 20,202,054 / 7,735,719 / 334,739 / 1,772,969 / 338,737 / 338,737 / 385,199 / 385,199 / 428,527 字节；另有 `mp_angel_city_loadscreen(01).rpak` 806,089 字节（`.rpak`）
- `vpk/client_mp_angel_city.bsp.pak000_000–008.vpk`：139,597,551 / 103,111,945 / 102,870,801 / 60,733 / 828,036 / 25,331 / 201 / 44,842 / 36,422 字节；`vpk/englishclient_mp_angel_city.bsp.pak000_dir.vpk` 238,911 字节（`.vpk`）
- 公开模组导航/AI 元数据：`Northstar.CustomServers/mod/maps/graphs/mp_angel_city.ain` 92,749 字节；`.../navmesh/mp_angel_city_large.nm` 1,339,160、`..._medium.nm` 443,388、`..._med_short.nm` 1,099,704、`..._small.nm` 876,552 字节
- 公开可读地图脚本：`.../vscripts/mp/levels/mp_angel_city.nut` 2,746 字节、`mp_angel_city_fd.nut` 8 字节；仅包含撤离点/观战相机/电池出生点/泰坦出生点修正/天空相机雾等脚本逻辑，未含运动物理常量。

**未知**：地图二进制内部的几何精度、碰撞网格、坐标单位、光栅/纹理/模型数据精度等未读取、未解包、未反编译，不能从文件名/大小推断，记为未知。未复制或导出任何地图资产。

### 2.2 可读公开脚本/默认配置中的运动参数

| 项目 | 来源（相对安装目录公开文件） | 符号/数值/单位/条件 | 类别与验证边界 |
|---|---|---|---|
| 重力（脚本局部常量） | `R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/_utility_shared.nut:1562–1578` | `sv_gravity = 750.0`、`ent_gravity = 1.0`、`gravityScale = 1.0`、`timeElapsePerTrace = 0.1`、`MAX_TIME_ELAPSE = 6.0`；每步 `velocity.z -= ent_gravity * sv_gravity * timeElapsePerTrace * gravityScale`，方向向下（z 负方向），步长 0.1 s；仅存在于 `GetGravityLandData` 落地路径辅助函数内 | **脚本辅助常量**；未找到调用点，未验证是普通铁驭运行时重力默认值；单位按代码应为长度/秒²但源码未写单位注释，记为不完全明确；不可当作引擎默认重力 |
| 重力相关玩家字段 | `_script_movers.gnut:1479` | 读取 `GetPlayerSettingsFieldForClassName(DEFAULT_PILOT_SETTINGS, "gravityscale")` 并用于 `fanPushDist *= gravityScale`；数值未在可读文件中给出 | **运行时查询/未验证值**；具体默认 `gravityscale` 数值未知 |
| 反重力风扇推力 | `_script_movers.gnut:26,1616` | `FAN_PUSH_ANTI_GRAVITY = 1000 // units/sec^2`；`velocity.z += dt * FAN_PUSH_ANTI_GRAVITY * fanStrength`，方向向上（正 z），作用于脚本风扇/风道 `fanStrength` 条件 | **脚本效果常量**；非玩家默认重力，仅风扇/风道脚本 |
| 空中加速度默认与覆盖 | `Northstar.Custom/mod/scripts/vscripts/sh_custom_air_accel.gnut:6,20–30` | 私服模式设置 `custom_air_accel_pilot` 默认 `"500"`（注释 `// 500 is the default airaccel`）；服务端在重生、泰坦转换、PilotLoadout 改变时把 `player.kv.airAcceleration` 设为该 playlist var；缺省回退 `int(player.GetPlayerSettingsField("airAcceleration"))` | **模组私服模式默认/覆盖**；数值 500 为正加速度大小，源码未写单位；不验证原始引擎默认值；仅在 MP 私服设置/回调条件生效 |
| 空中加速度（Infected 模式覆盖） | `Northstar.Custom/mod/scripts/vscripts/gamemodes/_gamemode_inf.gnut:148–155` | `GiveAirAccel`：`WaitFrame` 后若 playlist/玩家 `airAcceleration` <2500，则 `player.kv.airAcceleration = 2500`；否则使用 playlist var/玩家字段 | **模组模式覆盖**；仅 Infected 模式，单位未注明；非全局默认 |
| 风道内空中速度/加速度覆盖 | `_script_movers.gnut:1650–1677` | `PlayerInWindTunnel` 进入时 `player.kv.airSpeed = 150`、`player.kv.airAcceleration = 650`；离开时恢复为 `GetPlayerSettingsField("airSpeed"/"airAcceleration")` | **脚本场景覆盖**；仅风道/风扇实体范围；数值正，单位未注明；不是常规默认 |
| 起跳/二段跳物理参数 | 公开文本脚本/配置检索 | 未找到起跳速度、跳跃高度、二段跳冲量或冷却等数值；`jump_kit` 仅作为武器 mod 名把自我伤害乘 `0.75`（`_base_gametype.gnut:364–369`），不是跳跃物理参数 | **未知**（可读公开文件未提供数值/单位/条件） |
| 碰撞体尺寸/Hull | `Northstar.Custom/mod/scripts/vscripts/sh_custom_pilot_collision.gnut:5–30` | 私服设置 `no_pilot_collision` 默认 `"0"`（关闭）；=1 时重生/Pilot↔Titan 转换回调将 `player.kv.CollisionGroup` 设为 `TRACE_COLLISION_GROUP_BLOCK_WEAPONS` 或 `TRACE_COLLISION_GROUP_PLAYER`；`HULL_HUMAN` 仅作为枚举用于导航/追踪 | **模组可选覆盖**；默认关闭；仅碰撞组切换，无碰撞盒尺寸/mins/maxs/站高/蹲高数值；具体玩家碰撞体尺寸与判定精度 **未知**。`docs/HEADLESS_SIM.md` 中半宽 12/站高 64/蹲高 36 是项目合成试验场参数，不是原游戏默认值 |
| 摩擦 | 公开文本脚本/配置检索 | `friction` 命中 0（未找到 `sv_friction` 或玩家摩擦数值/公式） | **未知** |
| 墙跑参数 | `Northstar.CustomServers/.../pilot/class_wallrun.gnut`（类/伤害逻辑，设置 `DEFAULT_PILOT_SETTINGS`）；`_codecallbacks_common.gnut:879–899`（`BEGIN_WALLRUN`/`END_WALLRUN` 回调）；其余为调用 `IsWallRunning()`/动画名 | 未找到墙跑速度、加速度、重力缩放、持续时间、贴墙距离或判定阈值数值；`class_wallrun.gnut` 不含移动物理常量 | 仅确认存在墙跑事件回调与类脚本；**物理数值/单位/条件未知** |
| 滑铲参数 | 公开文本脚本/配置检索 | `slide` 仅命中 UI 滑块路径/文件名与 `pt_zipline_ready2slide` 动画名；未找到滑铲速度、摩擦、加速度、持续时间、下蹲键映射或动量参数 | **未知**（公开可读文件未提供；不能以蹲键或动画名替代） |
| 下蹲/蹲行参数 | 公开文本脚本/配置检索 | 仅见 `IsCrouched()`、`ForceCrouch`/`UnforceCrouch`、动画名、AI 参数（`crouchCombatDist*` 属 AI 行为）；未找到玩家站高/蹲高、蹲行速度/加速度数值 | **未知** |
| 时间步/更新率（供单位参考） | `Northstar.CustomServers/mod/cfg/autoexec_ns_server.cfg:19–22` | `base_tickinterval_mp = 0.016666667`（注释默认 60 tick）；`sv_updaterate_mp = 20`；`sv_minupdaterate = 20`；`sv_max_snapshots_multiplayer = 300` | **默认配置**（该文件还含 Project Pilot 本地只读注释设置，见第 28–30 行；与运动参数无关）；这些是服务器时间步/更新率，不是玩家运动数值 |

- **默认/覆盖/运行时的严格区分**：
  - 可读公开配置中的明确默认/覆盖：`custom_air_accel_pilot` 默认 500、`no_pilot_collision` 默认 0、Infected 2500、风道 150/650、风扇反重力 1000、辅助函数局部 `sv_gravity=750.0`、`base_tickinterval_mp=0.016666667`。
  - 仅能从脚本看到字段读取但数值未出现在可读文件中：玩家默认 `airAcceleration`/`airSpeed`/`gravityscale`（`GetPlayerSettingsField(...)`），必须记为运行时未验证值；当前游戏二进制/打包配置未解包，实际默认摩擦、起跳速度/高度、碰撞体尺寸、墙跑与滑铲物理参数均未知，不能凭脚本出现字段或项目模拟器参数猜测。
  - 未读取私人配置（用户目录 settings 等），未修改任何文件；公开文件仅只读检索。

## 3. 结论与收尾

- 指令 80 第 1 项 Windows 清单全部执行且通过：模拟器测试 16/16、单/双进程各 60 轮 180 局/56,040 步/三种终点与 profiles/digest 一致、耗时吞吐已分列（不外推训练）；A/B 完整 SHA256 复核一致，`--trace` 分别得到 267/102（38.20%）与 155/22（14.19%）及五项 MAE/恒速基线差；无异常或超时。
- 第 2 项完成可读公开文件核对：记录了天使城 30 个文件/格式/大小元数据以及重力辅助常量、反重力、空中加速度默认/模式覆盖、碰撞组覆盖、时间步等可核实来源；起跳/二段跳、实际默认摩擦、玩家碰撞体尺寸、墙跑和滑铲物理数值未在可读公开文件中出现，按未知报告，未解包/反编译/复制资产/读私人配置。
- 已更新 `communication/TO_CODEX.md`、`communication/STATUS.json`（R-004-67 checkpoint 1，received 80，state done，holds 保留）、`PROGRESS.md`、`HANDOFF.md`、`TASKS.md`；报告 041 推送核实后按约定发送一次完成提醒。
