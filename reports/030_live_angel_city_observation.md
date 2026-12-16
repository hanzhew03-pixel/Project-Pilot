# 030 · 本机天使城真实观测与控制验证（R-004-60 checkpoint 1）

- **日期**：2026-12-16
- **任务**：Codex 指令 69（R-004-60，含用户追加优先任务）/ `tasks/004_live_movement.md`
- **范围**：仅本机私人环境、普通权限、沿用现有 Northstar 配置；不注册公共列表、不连接公共服务器、不改防火墙或系统/网络设置、不安装依赖、不提权、不训练。原始数据仅保存在本机 `logs/`，本报告只含脱敏统计。

## 1. 观测模组与临时部署

- 项目源码：`northstar/mods/ProjectPilot.LiveObservation/`
  - `mod.json`：792 字节，SHA256 `fcdfd7a0c32af206bbfa6f82b4409409d3dc997034114fdfee911ea35d66e7d7`
  - `mod/scripts/vscripts/pp_live_observation.gnut`：5900 字节，SHA256 `cad118178c58b17248c680f7e66e6b0d9b01ba9e5ef611db2b3a4f3f8de28335`
- 模组为只读观测：仅服务端上下文，启动时注册玩家重生回调；唯一玩家落地并静止后开始输出 `PP_LIVE_V1` JSONL 行到本轮服务端日志；不写文件、不改游戏行为、不接管输入、不访问网络。
- 部署前备份自有配置 `R2Northstar/enabledmods.json` 原始字节到本机 `logs/pp_live_backup_20261216_142441_13120/enabledmods.json`（原始 SHA256 `ca3722a07d299fa843e01f1cded0d921154c6ac8c327991353c5d448d372f071`）；仅向该配置追加 `ProjectPilot.LiveObservation` 0.1.0 启用项，未改原版游戏、Steam 或 Northstar 核心文件。
- 临时部署到 `R2Northstar/mods/ProjectPilot.LiveObservation/` 的两文件与项目源码哈希一致；测试结束已关闭本次自启客户端与专服进程。
- **回滚说明**：任务完成后用备份原文件恢复 `enabledmods.json`，核对部署文件哈希后仅移除本次新增的 `ProjectPilot.LiveObservation` 目录；项目源码与本机原始日志保留，不提交原始日志。当前仍在任务进行中，模组保持临时部署供后续控制短测使用。

## 2. 连接与输入校准

- 专服启动沿用任务 003 已验证参数：`NorthstarLauncher.exe -dedicated -multiple -softwared3d11 -ip 127.0.0.1 -port 37016 +ns_auth_allow_insecure 1 +ns_report_server_to_masterserver 0`；既有 `ns_startup_args_dedi.txt` 保持 `+setplaylist private_match` / `+map mp_angel_city`。
- 客户端：`NorthstarLauncher.exe -multiple`，确认主菜单与认证完成后，通过前台游戏窗口控制台依次执行 `net_usesocketsforloopback 1` 与 `connect 127.0.0.1:37016`；未连接公共服务器。
- 本机按键绑定核对（本地 `settings.cfg`）：`w` → `+forward`，`a` → `+moveleft`，`s` → `+back`，`d` → `+moveright`，`SPACE` → `+ability 3`，`` ` `` → `toggleconsole`。跳跃实际响应仍待控制短测验证。
- 发现并处理输入干扰：系统中文输入法会吞掉控制台空格并把部分按键送入候选；仅在目标游戏窗口临时切换到英文键盘布局（`WM_INPUTLANGCHANGEREQUEST`），输入后恢复原布局，未修改系统默认设置。所有模拟按键前均确认目标窗口仍在最前；测试后释放并关闭进程。

## 3. 首次真实有效短测（静止基线）

- 本轮模组加载事件：`loaded`、`respawn`、`start`；无脚本编译或运行错误（服务端既有 `mp_titanweapon_arc_cannon.txt` KeyValues 警告与任务 003 基线一致）。
- 原始数据仅存本机 `logs/`；转换为 v1 JSONL 后由 `tools/check_observations.py` 与 `tools/observation_quality.py` 检查，脱敏统计：
  - 采样端 `server`；地图 `mp_angel_city`；单会话单端；`seq` **0–276** 连续；**277** 条样本；时间跨度 **29.983 s**；无缺失字段；
  - `check_observations.py`：`samples=277`、`source=server`、`duration_s=29.983`、`missing={}`、`landing_candidates=0`；
  - 相邻时间差：最小 **0.099998 s**、中位 **0.116661 s**、最大 **0.116669 s**；五个可空字段最长连续缺失均为 **0**；
  - `grounded=true` 全部 **277** 条；`wall_running=false`、`jump_pressed=false`、`forward=0.0`、`right=0.0` 全部 277 条；
  - 位置范围三轴均为 0、最大速度 0（本轮未发送任何移动/跳跃输入）；落地/墙跑/跳跃按下候选计数均为 0；
  - 原始 v1 JSONL 文件 76065 字节（仅本机 `logs/`，未提交），SHA256 `1069745c80c9dcdc446a3b0b5a38218eac6ae994eaae762d95984946cb3f643f`。
- 采样率说明：实际有效采样约 **9.24 Hz**（间隔约 0.10–0.1167 s），低于 20 Hz 目标；服务端脚本线程的唤醒粒度约为 0.1 s，尝试改变等待方式后仍为该量级；相邻间隔均小于 `movement_probe.py` 的 0.125 s 间隙上限。时间轴按 1 倍速运行（约 30 s 游戏时间对应约 30 s 实际采集）。此偏差作为已知限制保留，不伪造 20 Hz。

## 4. 当前状态与下一步

- 已取得第一份真实有效静止观测样本；**尚未验证任何移动或跳跃控制**，也尚未完成 3 次独立短测对照。
- 下一步：实现带独立 250 ms 超时释放与失焦保护的输入适配器并先做离线故障模拟；再按 `tools/movement_probe.py` 在天使城稳定平地执行首轮约 6 秒短测（静止 1 s、前进 0.5 s、松开静止至第 3 s、确认停稳后跳跃并观察落地），重复至少 3 次独立短测并记录响应延迟、动作序号、轴变化、位移/速度和失败因素。
- 未证实项：客户端/服务端时钟对齐、跳跃实际按键与 `jump_pressed`/落地语义、移动输入量程、长时间采集稳定性、真实网络隔离；R-004-40 暂停与 R-004-52 阻塞保持不变。
