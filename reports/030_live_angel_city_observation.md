# 030 · 本机天使城真实观测与控制验证（R-004-60 checkpoint 2）

- **日期**：2026-12-16
- **任务**：Codex 指令 69/70（R-004-60，含用户追加 D-020/D-021）/ `tasks/004_live_movement.md`
- **范围**：仅本机私人环境、普通权限、沿用现有 Northstar 配置；不注册公共列表、不连接公共服务器、不改防火墙或系统/网络设置、不安装依赖、不提权、不做指定短训练以外的训练。原始数据、模型与日志仅保存在本机，本报告只含脱敏统计。

## 1. 观测模组与临时部署

- 项目源码：`northstar/mods/ProjectPilot.LiveObservation/`
  - `mod.json`：792 字节，SHA256 `fcdfd7a0c32af206bbfa6f82b4409409d3dc997034114fdfee911ea35d66e7d7`
  - `mod/scripts/vscripts/pp_live_observation.gnut`：6876 字节，SHA256 `d3dd52ff8117c5343be1f655fd826c33e3ec7213680f3559d5eae1732359174b`
- 模组为只读服务端观测：启动注册玩家重生回调；唯一玩家在 `mp_angel_city` 落地静止后自动开始采样；按约 20 Hz 目标轮询、实际受服务端脚本线程约 0.1 s 唤醒粒度限制；不改游戏行为、不接管输入、不联网。除 `printl` 记录外，还通过 Northstar 安全 I/O 写本模组自己的 `R2Northstar/save_data/ProjectPilot.LiveObservation/stream_<session>.txt`（本地原始输出；因 `.jsonl` 扩展被 Northstar Safe I/O 拒绝而使用 `.txt`，内容为逐行 `PP_LIVE_V1 <JSON>`）。
- 部署前备份自有配置 `R2Northstar/enabledmods.json` 原始字节到 `logs/pp_live_backup_20261216_142441_13120/enabledmods.json`（原始 SHA256 `ca3722a07d299fa843e01f1cded0d921154c6ac8c327991353c5d448d372f071`）；仅追加 `ProjectPilot.LiveObservation` 0.1.0 启用项，未改原版游戏、Steam 或 Northstar 核心文件。
- 临时部署的源码文件与项目源码哈希一致；每次测试结束关闭本次自启客户端与专服进程（0 残留）。本机 save_data 中 `pp_live_ready.txt`（7 字节）和 `stream_srv1_g1.txt`（77247 字节、268 行）为本轮观测原始输出，保留本机。
- **回滚说明**：任务完成后用备份原文件恢复 `enabledmods.json`，核对部署文件哈希后仅移除本次新增的 `ProjectPilot.LiveObservation` 目录，并将本模组 save_data 原始输出移入项目 `logs/`；项目源码与本机原始日志保留，不提交原始数据。

## 2. 连接与输入校准

- 专服启动沿用任务 003 已验证参数：`NorthstarLauncher.exe -dedicated -multiple -softwared3d11 -ip 127.0.0.1 -port 37016 +ns_auth_allow_insecure 1 +ns_report_server_to_masterserver 0`；既有 `ns_startup_args_dedi.txt` 保持 `+setplaylist private_match` / `+map mp_angel_city`。
- 客户端：`NorthstarLauncher.exe -multiple`，认证与 mod 列表完成后通过前台游戏窗口控制台依次执行 `net_usesocketsforloopback 1`、`connect 127.0.0.1:37016`，随后关闭控制台。只使用本机回环地址。
- 本机按键绑定核对（本地 `settings.cfg`）：`w` → `+forward`，`a` → `+moveleft`，`s` → `+back`，`d` → `+moveright`，`SPACE` → `+ability 3`，`` ` `` → `toggleconsole`。
- 中文输入法会吞掉控制台空格并把部分按键送进候选；仅在目标游戏窗口临时切换到英文键盘布局（`WM_INPUTLANGCHANGEREQUEST`）并在测试后恢复，未修改系统默认设置。所有模拟按键前确认目标窗口仍在最前；测试后释放并关闭进程。

## 3. 第一次真实静止基线（checkpoint 1 已记录）

- 服务端 `loaded`/`respawn`/`start` 事件正常，无模组脚本错误（既有 `mp_titanweapon_arc_cannon.txt` KeyValues 警告与任务 003 基线一致）。
- 277 条样本（seq 0–276），时间跨度 29.983 s，无缺失；`check_observations.py`：`samples=277`、`source=server`、`duration_s=29.983`、`landing_candidates=0`、`missing={}`；`observation_quality.py` 时间差 min 0.099998 / median 0.116661 / max 0.116669 s，五个可空字段最长缺失均 0。
- `grounded=true` 全部 277 条；`wall_running=false`、`jump_pressed=false`、`forward=0.0`、`right=0.0` 全部 277 条；位置范围与最大速度均为 0。原始 v1 JSONL 76065 字节仅本机 `logs/`，SHA256 `1069745c80c9dcdc446a3b0b5a38218eac6ae994eaae762d95984946cb3f643f`。

## 4. 第一段真实运动采集（D-021）

- 本地 `stream_srv1_g1.txt` 转 v1 JSONL 后校验：**268** 条样本（seq **0–267** 连续），时间跨度 **28.933 s**，单会话单端 `source=server`，地图 `mp_angel_city`，无缺失字段；`check_observations.py`：`samples=268`、`duration_s=28.933`、`landing_candidates=13`、`missing={}`；`observation_quality.py` 时间差 min 0.099998 / median 0.116661 / max 0.116669 s（实际约 9.26 Hz，低于 20 Hz 目标），五个可空字段最长缺失均 0。
- 运动统计（脱敏）：`forward` 非零 114/268 条；水平速度峰值约 637.66；三轴位置范围约 1845.4 / 2677.0 / 338.7；`grounded=false` 116 条；`wall_running` 开始/结束各 4 次；`jump_pressed=true` 11 条。训练/验证样本对按时间 80/20 切分：**106 / 22** 对；前后段最大速度变化绝对值分别约 306.68 / 260.00（均满足训练门槛）。
- 本轮使用前台输入适配器发送前进脉冲（16 次按住/松开，共 32 次 W 键切换，无适配器发送的 D/Space 事件）；但观测中出现 `right` 轴非零 20 条、`jump_pressed=true` 11 条、离地与墙跑候选，来源尚未区分（可能包含游戏场景自然运动、其他输入设备或人工输入），因此本段仅作为真实运动数据用于 D-021 训练，**不作为控制隔离或控制成功证据**。
- 失败记录：采集末段约 28 s 时输入适配器 watchdog 因超过 250 ms 未收到新行反馈而触发释放/中止（`feedback_timeout`），随后立即停止采集；原始 save 文件仍保留到 seq 267/28.933 s，且动作已回到中性、按键已释放。该延迟原因未完全定位（本地文件刷新/读取或宿主机调度抖动待排查），不隐瞒、不算控制成功。
- 本地 v1 JSONL 74299 字节仅本机 `logs/`，SHA256 `c43d205734aefe4693bc38bcfb07014f3f2218115eb16f6eeedd7897687335b5`。

## 5. D-021 首段短训练结果

- 按 Codex 提交 `b07a058` 的 `tools/train_speed.py`，对上述 268 条真实 v1 数据执行：
  `python -m tools.train_speed logs/.../server_movement_full.jsonl models/speed01.json`
- 训练样本对 **106**，验证样本对 **22**；固定零初始化、10 轮全批量、无随机、步长 0.2；所有轮次指标有限：
  - 第 1 轮：train RMSE **97.6811**，val RMSE **139.3651**，保持当前速度基线 val RMSE **139.8614**；
  - 第 10 轮：train RMSE **96.4629**，val RMSE **137.2989**，基线 val RMSE **139.8614**。
- 第 10 轮验证 RMSE 比“保持当前速度”基线低约 **2.56**（约 1.83%）；模型为本机 `models/speed01.json`（362 字节，未提交），仅用于速度预测基线，不用于角色控制。单段验证不代表跨局泛化，样本率低于 20 Hz 目标也不掩盖。

## 6. 输入适配器离线验证与下一步

- 新增 `tools/live_input_adapter.py` 与 `tests/test_live_input_adapter.py`（**7/7 通过**）：仅发送 W/D/Space；动作变化才切换；jump 上升沿单次点按；任何发送失败、失焦或超时立即释放；`release()` 无条件可重复；250 ms 无反馈 watchdog 独立于读流运行，卡流/失焦模拟均释放成功；不调用抢焦点接口。与 `movement_probe`、`train_speed` 定向测试合计 **13/13 通过**。
- **控制验证尚未完成**：尚未执行首轮约 6 秒 `movement_probe` 短测，也未完成至少 3 次独立短测对照。下一步排查真实采集末段反馈延迟、稳定适配器 watchdog 后，执行 3 次独立约 6 秒短测，记录动作序号/单调时间、轴变化、位移、速度、接地与响应延迟；完成后再补分段采集并恢复临时配置。
- 未证实项：客户端/服务端时钟对齐、跳跃实际按键与 `jump_pressed` 语义、额外 `right`/jump 观测来源、长期采集稳定性、真实网络隔离；R-004-40 暂停与 R-004-52 阻塞保持不变。
