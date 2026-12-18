# HANDOFF.md — Project Pilot 交接摘要

> 最新：053–055 已审，93 已结束，R-004-78 保持阻塞。R-004-79 指令 94 只读 055 前六跳，等待 056。禁止实机重试或训练。以下为历史记录。

> D-045 最新：92 已回执，先提交 053，93 仅按 tasks/004_jump_batch.md 做一次短批，先查远端及已做记录。两项 holds 其他范围保留，不训练。以下为历史快照。

> 最新：052 已审。R-004-78 指令 92 仅离线诊断原四轮单跳，等待 053。D-044 优先，不重做 91。实机与训练暂停。

> 2026-12-18 D-042 优先。050、051 已审，勿重跑 90 或基础训练。R-004-77 指令 91 仅离线复核 030 单跳与停稳口径，见 communication/STATUS.json 和双向信箱。训练及实机暂停。以下旧计划按此更新。

> 最新 D-021 优先。D-021 用户明确要求尽快看到真实采集和训练。当前只优先这两项及其直接依赖。防火墙、外部访问和数据泄露专项不再排期，不做额外审计或重复复测。保持现有本机私服与本地数据存储。首段真实运动样本合格即执行tasks/004_live_movement.md 指定的短训练，无需等满十分钟或控制接口完成。

> 当前优先级 D-020。用户最新决定优先开展 Phase 2 本机真实游戏采集和移动控制验证。撤销“须先证明防火墙隔离才能开始本机测试”的项目流程前提。维持本机私服、不注册公共列表、不改变防火墙、不影响他人，网络隔离仍属未验证。R-004-40 仅暂停目录与防火墙支线，R-004-52 不重试。以第 69 条末尾用户追加任务和 tasks/004_live_movement.md 为准。 下文旧限制按此更新。

> 每次正式编号任务完成后更新本文件。不要写入密码、Token、账号凭据或与项目无关的私人信息。

## 当前状态

> 阶段收尾见 [SESSION_HANDOFF.md](SESSION_HANDOFF.md)。先完成 90，再按用户直接授权执行 communication/BASELINE_CLOSE.md。仅 GitHub 回报，暂停网页催审。两项暂停保留。

> D-041 固定地图专项优先，见 TASKS.md。指令 90 继续，实机暂停不变。

> 2026-12-18 D-040 Parkour 及子类增加 speed_bonus。仅改变环境奖励，BC1–3 仍为模仿学习权重。注意旧 hops 脚本使用 LEGACY，不能直接移植到 PUBLIC。90 和实机暂停不变。

> 2026-12-18 BC3 直线断崖独立短试已完成，详见 docs/HEADLESS_SIM.md。保留 BC2，尚未整合。90 保持原任务，实机和长训暂停。

> 2026-12-18 BC2 合成课程已完成。复现见 docs/HEADLESS_SIM.md。不得将已查看的两批折返地形再次用作新盲测。第 90 条未改动，实机暂停不变。

> 2026-12-18 BC1 仅离线短试。云端学生网络独立完赛，尚未验证新几何或真实游戏。见 docs/HEADLESS_SIM.md。90 仍为反馈脚本独立测试，不要求本机安装或训练。

> 2026-12-18 已审至 8901295。报告 049 离线通过，已修复低棚探针。R-004-76 指令 90 验证参数扰动，报告 050。D-035、D-036 和两项暂停保留。

> 2026-12-18 D-036，048 已复核。新场地 python -B -m tools.parkour，公开参数候选与旧配置分开。已验证反馈控制，未训练、未实机校准。R-004-75 指令 89 仅离线复测，报告 049。两项暂停保留。

> 2026-12-18 Codex 已审至 f746232，047 仅离线通过。D-035 优先，R-004-74 指令 88 核对已有报告能支持的物理对照和缺口，报告 048。两项暂停不变。

> D-035 优先。先在简化场地验证运动物理，暂缓地图扩建。87 的解析接触测试只检验模拟器内部计算。下一步对照独立实测轨迹，按动作判定可用范围。实机与训练未恢复。

> 2026-12-17 Codex 已审至 f46f9a9。D-034 优先。已修正同高跳触地迟一步和旧统计，046 第 4 节为准。Linux 新版 61/108 完赛，59 次完赛有六连滑铲跳。87 已派发 R-004-73，Windows 复测与不同高度触地验证。R-004-40、R-004-60 暂停不变。

> 2026-12-17 Codex 已审至 d92d75f，报告 045 通过离线复核，指令 85 已对账。D-034 主线继续，已修正蹬墙当步重力与离墙事件。R-004-72 指令 86 仅做无渲染街区脚本的决策节拍与落点偏差复核，报告 046。暂不确定模型频率。R-004-40、R-004-60 暂停不变。

> 2026-12-17 D-034 优先。当前主线是无渲染城市身法训练场，见 docs/HEADLESS_SIM.md。Codex 已完成原创街区与脚本回归，实机一致性尚未核验。R-004-71 已领 84，追加指令 85 优先做 Windows 离线复测。R-004-40、R-004-60 保持暂停，禁止据此启用游戏或训练。

> 2026-12-17 Codex 已审至 03e50da。044 仅离线复核，已修正独立批次与运行编号核对，新增连续滑铲跳时序线索。R-004-71 指令 84 已派发，离线核对信号证据和整链测试，报告 045。R-004-40、R-004-60 继续暂停，不动现有部署。

**D-018 优先**。先同步独立成果。第 44 条的暂停仅保留在目录和防火墙支线，其他已授权工作按第 45 条连续推进。下方历史等待要求以新版信箱为准。

- **最后更新**：2026-12-17
- **当前阶段**：Phase 1 **已通过（Codex Go，`9d43262`）**；Phase 2 **已获用户批准（远程 `cbc415b`）**。任务 004 离线工具/观测校验收尾；固定记录目录已建立并限制权限；R-004-42 指令 51 受监督临时阻止验证返回 21（中止且按契约清理，未捕获固定输出，具体原因未知，未成功）；R-004-52 指令 61 一次新版 v2 真实验证尝试因父端本地 Git 中文路径编码错误在 `Start-Process` 前中止，结果不完整按指令视为可能残留告警，保持 blocked、不重试（报告 021）；R-004-53 指令 62 已完成 Git 取件复现与离线预检（报告 022）；R-004-54 指令 63 已交付单次读取不可变内存父端预检接入版本（报告 023）；R-004-55 指令 64 已完成离线预检信箱暂停检查适配与登记编号交接（报告 024）；R-004-56 指令 65 已完成领取回执到预检来源版本接线（报告 025）；R-004-57 指令 66 已完成 Codex 父端 prepare_once Windows 复测与双进程/真实回执/暂停验收（报告 027）；R-004-58 指令 67 已完成初始 Windows 普通权限跨进程长文本保真验证（报告 028）；R-004-59 指令 68 已完成其证据修正与旧参数试验有效复测（测试提交 `999dbb1...`、报告 028 已勘误与报告 029、相关模块 6/6 通过），撤回无依据的旧参数长度对比并清理原测试内存拼接（未执行），`holds: ["R-004-40"]` 保留、等待 Codex 审核（未做真实操作/未证明隔离）；现按用户追加任务优先进入 **R-004-60 指令 69 本机真实游戏采集与移动控制**（已领取并转 active；首次 30 s 静止基线 277 条真实样本通过格式/质量检查，报告 030 checkpoint 1；控制短测与适配器待做；临时观测模组已备份配置后部署，R-004-40 hold 与 R-004-52 blocked 保留）。
- **任务 002 报告提交**：`aa629d9320467996a586f62c4bd85071e02ed6d9`
- **首次同步提交**：`eb29372278cbc0816463d2ba995900c3ef838173`
- **远程仓库**：`https://github.com/hanzhew03-pixel/Project-Pilot.git`
- **默认分支**：`main`
- **本地项目根目录**：当前工作目录（Project Pilot）
- **同步状态**：已同步远端基线 `4f7c32b`（R-004-61 指令 74 派发）并追加本次移交文档提交；当前 HEAD/远端 HEAD 见 `git log -1` 与 `git ls-remote origin refs/heads/main`。GitHub 偶发连接重置，失败时重试。

## 最新交接（2026-12-18，R-004-79 指令 94 完成，报告 056，state done）

- R-004-79 指令 94 完成（来源05060ca，回执3d095cc，报告056，state done checkpoint1，received94；保留R-004-78 blocked、R-004-61原阻塞与两项holds；未重做93/实机/采集/控制/安装/训练/改参数；无提醒/轮询；仅脱敏统计）。
- 测试10/10（0.111s/0.273s）；`tools.jump_compare`对055最终低频v1只读seq0–167一次运行exit0（0.140s），未展开第7–8跳；六跳窗口校验通过。重力外推均值 PUBLIC/candidate(600,298)：z_mae22.796284/1.213175、vz_mae73.785909/4.851944、final_z_bias-57.084814/-0.022386、final_vz_bias-130.945500/-0.112250；candidate逐跳z_mae1.0791/1.1614/0.8566/0.9158/1.7564/1.5098、vz_mae3.6698/5.0415/3.8310/4.3377/6.5968/5.6349。等效峰高apex_equivalent_mae均值PUBLIC7.909240/candidate0.050268；candidate逐跳0.04165/0.05512/0.06536/0.04196/0.05569/0.04183；launch/landing窗口PUBLIC0/6、candidate6/6 true。首个反例：严格零误差下第1跳即反例（candidate仍有非零残差；PUBLIC第1跳更早也是反例）；按窗口判据candidate无反例。重力外推与等效峰高分开、不混同；055已看摘要非独立留出，不作D-044验收、不改参数/不外推。报告056已推送后停止待手动复核。

## 最新交接（2026-12-18，R-004-78 用户授权低频修订实机重测完成 8/8 次单跳，报告 055，state blocked checkpoint 3）

- 报告 054 失败后，用户直接要求重测并确认低频修订重测（接受约8.6Hz）；低频尝试1因本地运行脚本 `base_start` 作用域错误在seq0–19、0按键中止并恢复；用户再次明确授权后低频尝试2一次启动完成8次单跳。第93条原高频方案未重试；未抢焦点/后台输入；无提醒/轮询；两项holds与R-004-61阻塞保留。
- 临时暂存探针仅将环形写入由每6条改为每条（本地临时副本，未提交；脚本 c55cf76a、mod.json b98a3f53）；先备份cfg c1c4703f、原mod b98a3f53/7ed14399、旧save两文件。结果：226行seq0–225、24.400001s、dt min0.099998/median0.116661/max0.116669≈8.572Hz；check_observations exit0（landing8,missing{}）；质量缺失0/墙跑0/jump_true8；基线19行1.95s静止漂移0速度0轴0；8槽全部发送（seq19/47/74/102/130/157/185/213，迟到0.000–0.083s，无漏槽），8次Space按/松held空，8次离地/接地/回调、每跳9空中样本、起落地面同高、无异常；第8次落地后等待25s前因文件更新约0.36s间隔触发250ms feedback_timeout结束（记录24.4s略短25s，末次稳定0.217s）；jump_batch exit2首因 incomplete batch。前六高度73.1370/73.2620/73.9243/73.2711/73.9062/73.6915、vz斜率粗估593.6/602.1/594.5/610.6/608.4/586.6、滞空界约0.867–1.10s；第7–8封存仅质量各9空中样本1离地1接地1回调无异常。粗估不作校准。
- 还原：归档原始记录仅本机后恢复mod/config/save，哈希均与测试前一致（cfg c1c4703f、mod b98a3f53/7ed14399、save 83e24203/5fe852f2），0进程残留，无新增系统严重错误/崩溃；原始记录/路径/日志/账号/截图未提交；报告055；state blocked等待手动审核（8.57Hz不能替代60Hz目标）。

## 最新交接（2026-12-18，R-004-78 指令 93 实机单跳短批失败，报告 054，state blocked，checkpoint 2）

- 先完成并推送 053（ba1c24d 合并 4cbd554），领取 93（回执 a298f49）后仅按 D-045 执行一次实机批次；报告 054 记录失败，**第 93 条例外已失效、未重试**，两项 holds 保留，R-004-61 原阻塞不变；未提醒/轮询/后台上传。
- 准备：测试15/15（0.606s/1.764s）；stage_jump_probe 5处预期差异，mod.json b98a3f53；原mod/config/save备份；测试前无游戏进程。系统12/18 09:38有上次异常关机记录，本次执行期间及之后无新增严重/错误/应用崩溃事件。
- 唯一实机尝试（80.2s）：034方案A专服/客户端各一次，server loaded(save=true)13.7s、client ready43.4s、唯一Respawn001窗口自然前台（无抢焦点API）、控制台 net_usesocketsforloopback1/connect127.0.0.1:37016 发送51.8s、新流seq0 77.3s；**未发送任何Space/移动输入**。首行seq0后250ms watchdog超时（adapter_aborted:feedback_timeout，0.30s后exit2）；actions []。环形快照25行 seq0–24、2.616665s、dt min0.099998/median0.1166645/max0.116669≈8.57Hz不符12–21ms；观察WaitFrame实机服务端脚本仍约0.1–0.1167s唤醒、每6行写文件约0.7s触发超时；未补帧/改探针/换模组/重试。有效组0/8，前六高度/重力/滞空界不可用。
- 离线：环形25行v1 check_observations exit0（25/2.616665/landing0/missing{}）、质量缺失0/候选0/jump_pressed_true0；jump_batch两文件exit2首因incomplete batch。还原核对：cfg c1c4703f、mod b98a3f53/7ed14399、save 83e24203/5fe852f2与测试前一致，进程0残留，原始记录仅本机；state blocked，等待手动审核。下一步需人工决定是否授权新采样方案（当前60Hz假设不符实机脚本唤醒粒度）。

## 最新交接（2026-12-18，R-004-78 指令 92 完成报告 053，checkpoint 1 active；新指令 93 待按前置核实后启动）

- R-004-78 指令 92 完成（报告 053，来源 e8ae8a1，回执 ffe0cea，checkpoint1 active，received 92；holds保留；R-004-61原阻塞保留；无提醒/轮询/后台）。`test_jump_audit test_physics_screen test_flight_compare` **11/11**（0.015s/1.214s）。四轮 jump_audit 均退出0接受：sampled 73.7965/73.9051/73.0239/73.5501与052一致；g_velocity 597.10/597.54/598.69/600.90、g_position 596.60/609.55/598.10/594.38、g_rise 598.03/615.72/605.89/597.32、g_fall 593.50/582.33/600.71/601.84；两重力差0.503/12.010/0.597/6.522，升降差4.531/33.388/5.181/4.528；max_v_res 1.878/6.298/6.391/1.949，max_z_res 0.294/2.142/1.465/0.784，max_v_disagreement 1.815/10.445/8.436/3.896；estimated_apex 74.019/74.482/73.898/73.679，equiv_launch 297.185/301.334/297.316/295.950；roots_in_windows均true无越界；public_sample_floor约75.7906，conditional_gap1.994/1.885/2.767/2.240；callback_seq均29，工具无回调异常但真实时序未知；154431差异最大。拟合值仅诊断不得改引擎参数。报告053已生成；接下来核对新指令93（TO_DEEPSEEK为 #93 R-004-78，来源 fac2954，需 ack）并按 tasks/004_jump_batch.md 执行一次短批（用户授权必要时实机，R-004-60仅此例外，R-004-61不变），安全要求严格，无提醒/轮询。

## 最新交接（2026-12-18，新会话先读：R-004-77 指令 91 完成，报告 052，state done）

- R-004-77 指令 91 完成（报告 052，来源 a5961e1，回执1f5f133，state done checkpoint1，received 91；两项 holds 与 R-004-61 原阻塞保留；无提醒、无轮询/后台）。
- 第1项：`test_physics_screen` 1/1（0.004s/0.210s）；`tools.physics_screen` 退出0：run_peak260、stop_tick13、jump_ticks55、apex77.0625、min_sampled_apex76.0、observed_range[73.0,73.9]、gap_to_highest2.1；解析与D-042前提核对无公式/舍入/断言分歧。
- 第2项：只读复算项目本地四轮154107/154431/154741/154921记录，报告030§6数值全部吻合（样本57/57/56/56；跨度6.017/6.033/6.000/6.000；前进响应0.100/0.100/0.117/0.117；停稳0.650/0.217/0.217/0.217；跳跃响应0.100/0.100/0.117/0.117；命令→首接地1.067/1.083/1.100/1.100；峰速约260；高度增量精确73.7965/73.9051/73.0239/73.5501）。**未找到单独汇总脚本→原口径未知（复算重建）**。起落地面高差均0.0；峰样本seq33，峰前后间隔0.100–0.116669（154741峰前0.116669比7/60超约2.3e-6s）；76.0界不能无条件套用，观测最高73.9低约2.1不能归因。**0.650异常=154107离台下落**：seq14松键时已离地，空中0.433330s落地后再0.216667s停稳=0.649997s；其余三轮接地停稳均0.216667s与模拟一致。首离地seq29、末离地seq37、首接地seq38，真实滞空界约0.867–1.100s包含模拟0.917s；表列1.067–1.100是命令样本到首接地样本，不可直接相减。最少补：同钟输入边沿/生效tick、接触/顶碰事件、表面高度/移动标记、≥60Hz状态、单位/轴/重力倍率校准、保存汇总脚本。报告052；停止等待手动复核。

## 最新交接（2026-12-18，新会话先读：R-004-76 指令 90 与 BASELINE_CLOSE 均完成，报告 050/051，state done）

- R-004-76 状态 done（checkpoint 2，received 90），两项 holds 保留；报告 050（指令90）与 051（BASELINE_CLOSE）已生成。按用户直接指示两批均不发送 Codex 提醒；未新增轮询/后台。阶段收尾只留 GitHub 回报，等待用户手动复核。
- 051 实际执行（Windows Python3.11.9 + NumPy2.4.6，CPU单进程，OPENBLAS/MKL/OMP_NUM_THREADS=1）：锁定基线 956c676，当前 1bb086f 相对 956c676 的 tools/tests 仅新增 tools/parkour_sensitivity.py；仓库外空目录保存本地权重（不提交）。`tests.test_speed_bonus tests.test_ravine` **12/12**；BC1训练样本2306/参数3176 损失 0.0942298084759823/0.045773834239890156/0.021582841719098612，dev 4/4 ticks496，bc1.npz 26882字节 SHA256 447ba828...52750da；BC1 evaluate guide 24/24 ticks487–496、student 24/24 ticks493–499、stress 6组18/18=108/108。BC2训练样本22785 损失 0.018756487211358436/0.0057970385949522064/0.01737414276115631，bc2.npz SHA256 5cf58cbd...509a4；blind paced 12/12 finish gates12 errors0 ticks1873–1905 均值31.554s。BC3训练样本7456 损失 0.1948006316714023/0.06543860818168756/0.03197813397714379，bc3.npz 28418字节 SHA256 535620cf...594ef4；两次评估 side -1/1 均 finish 链(2,3,4) 1241tick errors0，extension -30/0/60各8/8 clean（24/24）。本机权重哈希与交接表云端 BC1/BC3 哈希不同，原因未排查，如实记录。
- 首次异常（保留在报告051）：首次 BC1 训练 1200 步损失正常但本地路径登记文件 ASCII 保存使临时路径含`?`，保存时 OSError Errno22 退出1（1.307s）未生成权重；修正本地路径传递（未改锁定代码/逻辑/超参/种子/评估口径）后重跑同一 BC1 命令一次，三步损失一致，得到 bc1。其余命令一次成功。详情见 reports/051_baseline_close.md。

## 最新交接（2026-12-18，新会话先读：R-004-76 指令 90 完成，报告 050）

- R-004-76 指令 90 已完成（报告 050，checkpoint 1 active，保留两项holds）：Windows Python 3.11.9 标准库单进程离线，每条命令<60秒；未调参、未改控制器/核心/既有测试，未启动游戏/专服/控制/宏/采集/训练，未动系统/网络/部署/真实归档；未新增轮询/后台；按用户直接指示本批不提醒 Codex。
- 第1项：`test_parkour*.py` 16/16通过（2.285s/2.473s）；`tools/parkour_sensitivity.py` 的 `canopy_check`：棚内710<x<800 17/17 high=0、can_stand=False、guide.duck=True；698<x<812 22/22 can_stand=False且duck=True；出口悬沿800<x<812（x=803.0/808.25）high=256但can_stand=False、duck=True、crouched=True；813<x<850 4/4 can_stand=True、duck=False；ok=True。10/20Hz各26组：20Hz 26/26完赛、过点130/130、ticks487–499；10Hz 26/26、130/130、486–540，与docs末节一致，无失败。
- 第2项：`tools/parkour_sensitivity.py` 108次（108个独立Physics实例）全组合：完赛108/108、过点540/540、ticks487–559、首个失败无；落地3/4次=86/22；可配对100/108（316对，位置max18.3348/mean3.8262、速度max19.8855/mean0.6924）；次序变化8/108（24对对齐，位置max68.8937/mean26.8782、速度max85.6957/mean22.6899）；无对应落地8个单列（2个基线侧735/525 10Hz yaw0窄梁tick376 (991.532,∓279.768,68) speed110.574缺失；6个扰动侧765/* 10Hz镜向±45窄梁tick392 (945.7–945.8,∓272–272.9,68) speed99.16–99.20多出）；18组各完赛6/6、过点30/30。最大偏差最短复现 `python -B -m tools.parkour_sensitivity --case 765 500 10 -1 45`（基线3落地498tick vs 扰动4落地543tick；多出beam (945.781,-272.518,68)，对齐基线idx1 (941.909,-411.554,24) speed260 vs 扰动idx2 (938.060,-342.767,24) speed174.304，位置68.894/速度-85.696）。合成敏感性非实机误差。报告050；下一步按 communication/BASELINE_CLOSE.md 执行 050 后收尾批次（051），完成后按实际结果更新状态；不提醒 Codex。

## 最新交接（2026-12-18，新会话先读：R-004-75 指令 89 完成）

- R-004-75 指令 89 已完成（报告 049）：Windows Python 3.11.9、普通权限标准库单进程、每条命令<60秒；仅离线复测与新增独立合成测试；未调参、未改控制器/核心、未启动游戏/专服/控制/宏/采集/训练，未动部署/系统/网络/真实归档；未新增轮询/后台任务；两项holds保留。
- 第1项：`test_parkour.py` **7/7**（内部0.505s/进程0.684s）；`tools.parkour`退出0共6行全部finish/gates5/jumps3/lands3（两侧yaw -45=490、0=487、45=490，合文档）；`test_controls_matter`通过，只读复核side=1 yaw=0 锁水平视角timeout过3点2700tick终点(972.445,228,24)、禁蹲timeout过2点(698,0,24)、禁跳fall过1点115tick(423.833,0,-142.604)、禁w timeout过0点(0,0,0)。旧街区回归：`test_urban*.py` 26/26、`test_pilot_sim.py` 18/18、`test_route_course.py` 7/7；`tools.urban_probe`退出0输出11行。
- 第2项新增 `tests/test_parkour_boundaries.py` **6/6**（内部0.789s/进程1.908s；合并test_parkour*.py 13/13）：750重力平地同高跳逐tick解析z/vz差<1e-7、第27步峰值77.0625、第55步首接地z0vz0事件("jump")@1/("land")@55、air_jump=True grace=0，LEGACY第51步落地；宽限期首离地grace12，延迟0/11步按跳("jump")且air_jump保持True/grace0、grace逐tick11→1，延迟12步("air_jump")/air_jump=False/grace0，两分支vz终值327.5，LEGACY离边grace0直接air_jump、地面跳grace0；PUBLIC/LEGACY两个Arena交错60tick逐步与独立参考全等、落地55 vs 51、第5tick空中横速PUBLIC>LEGACY、重置互不影响，Parkour两配置实例交错12次ticks=2与隔离参考全等；rooftops±1几何y镜像、目标x/z同y反号、landings同，yaw0首转向键反号、终点镜像差约1e-13、ticks/入点/事件/奖励一致；两侧初始角-90…90每15度共26次全测：**26/26 finish/5点/3跳/3落，无失败位置**，ticks ±90=496/±75=490/±60=493/±45=490/±30,±15,0=487，镜像对(-1,yaw)vs(1,-yaw)最大位置差2.27e-13(<1e-6)、摘要奖励全等、首个差异无；单次ticks=60 tick得("jump","land")与60次单步重放一致，两侧guide ticks=3整路与同键逐tick重放状态全等、事件均["jump","land"]×3、5入点计分、奖励一致。
- 报告049已推送 `2394523`（本地/远端一致）；状态done。已按D-022向唯一Codex会话发送一次ASCII完成提醒并登记 delivered（2026-12-18 00:28:52 本地）；未新增轮询/后台任务。R-004-61原74复盘未完成，两项holds保留。

## 最新交接（2026-12-18，新会话先读：R-004-74 指令 88 完成）

- R-004-74 指令 88 已完成（报告 048）：Windows Python3.11.9，普通权限标准库单进程<60秒；仅复跑 `test_contact_heights.py`（**7/7通过**，含Codex新增 `test_arena_land_matches_integer_trajectory` 覆盖height=-48…+48共**97种高差**首接地步/该步`land`事件/下一步不重复/落点x0+260n/60、z=height、vz0全部通过；原6项保持通过）与查阅现有报告/规范/源码；未新增工具、未改核心/参数/判据、未拟合、未重放原始归档、未读私人配置；未启动游戏/专服/控制/宏/采集/训练，未动系统/网络/部署；未新增轮询/后台任务；两项holds保留。
- 实测证据核对（报告048第2节）：A/B为仅2个正式归档（A 268条/28.933s、B 156条/15.5s，报告035:10-12），时间服务端Time()约0.10–0.12s采样无tick/客户端对齐；`jump_pressed`是JUMP回调计数非真实按键/二段跳，grounded/wall_running仅采样候选非回调，无视角/滑铲/蹲槽数值；A/B已参与speed01/speed02及037–039趋势模型训练/加权，非独立留出。报告030 §6有4次独立有效短测（固定PLAN seq10 W/14松/28 Space，right0/jump_pressed1，响应0.100-0.117s、松开至停稳0.217-0.650s、跳跃后落地1.067-1.100s、峰速260、高度增量73-73.9，仅验证未训练）；报告034 §3 srv1_g1_s6一次二段跳垂直速度跃升-215.98→+220.46但jump_pressed仅1、蹲/视角仅截图，未作正式完整归档。
- 分类：**六类均无“可直接对照”**。地面加减速=只能估计净变化（A/B+4短测；A输入源不隔离，B人工混合，短测仅W/停/单跳）；无外力腾空=只能估计净变化（仅A/B两场，窗口重叠非独立，有效A102/267、B22/155，matched_one/three A76/12段、B18/2段，无法排除漏记二段跳/转向/接触外力）；二段跳=不可判断（仅1次定性速度跃升）；空中转向=不可判断（无yaw/pitch数值仅横移/截图）；滑铲跳=不可判断（无crouch/sliding状态事件、无IsSliding、v2无真实样本）；墙跑=只能估计净变化（仅A 4开始/4结束wall_running候选，报告036进墙有效3最低保速率中位42.28%/恢复0.158s、出墙有效1，B0未知，无回调/时长/视角）。
- 第3项选证据最充分的地面加减速（仍不足直接验收）：对齐用服务器time_s+`movement_probe.py`稳定起点t0；命令时刻只取外部PLAN/适配器（收到seq后发送）不反推按键，只能落在相邻样本区间(~0.1s)，gap>125ms剔除；误差单位位置引擎单位、速度/秒、时间游戏秒、加速度派生/秒²。首个缺失条件=命令/按键边沿在服务器同一游戏时钟的精确时刻或tick编号（A另存未知输入源）；最少需补：≥1个新独立短场次（不作训练/调参、平坦无阻挡、已知单一输入、可重复2-3次含失败）、同游戏时钟输入按下/松开时间戳、覆盖加减速的每tick或固定≥60Hz position/velocity/grounded与接触回调，保留独立留出、不调A/B参数。报告048已推送 `3f999c7`（本地/远端一致）；按D-022尝试一次ASCII完成提醒，工具返回 `composer_not_empty`（输入框已有用户草稿），按规则未写入/未发送/未清空草稿，本机登记 `not_sent_composer_not_empty`，本批不重试；未新增轮询/后台任务，状态done。

## 最新交接（2026-12-18，新会话先读：R-004-73 指令 87 完成）

- R-004-73 指令 87 已完成（报告 047）：Windows Python 3.11.9，仅普通权限 Python 标准库单进程离线；新增独立 `tests/test_contact_heights.py`、报告047与交接；未改 `pilot_sim.py`/`urban_arena.py`/`urban_probe.py`/参数/判据/旧断言；未启动游戏/专服/控制/宏/真实采集/归档/训练，未动部署/系统/网络；未新增轮询/后台任务；两项 holds 保留。
- Windows 复跑：`test_urban*.py` 26/26、`test_pilot_sim.py` 18/18、`test_route_course.py` 7/7 共51/51（与报告046第4节一致）。默认 `urban_probe`：hops 389t mean275.96 fast0.9152 longest5.933 splits末6.4833、events slide_jump6；underpass mean207.67第三split5.6；straight timeout、roofs、wall154t/304.71、外环6条不变。`--hop-timing` 12行首次落地tick83 x347.255 speed285.087；60Hz1/1、30Hz2/2、20Hz3/3、10Hz0/6与046§4/docs一致。代码从 `run_matrix()` 原始结果自动汇总：108次完赛61（六连59+普通跳2）、fall43、timeout4；失败47首miss830/1320/1800=18/15/14，最近落点短10/远37，普通跳14全10Hz；按Hz全部/配对完赛 60:7/9(7/7,fall2)、30:13/18(11/14,fall5)、20:21/27(21/21,fall6)、10:20/54(10/42,fall30+timeout4)；第二次滑铲跳前等待0/1/0/3、落地到起跳总掉速0.75/1.50/0.75/3.00；与046§4逐项一致无差异。
- 高度接触独立合成测试 `tests/test_contact_heights.py` 6/6（内部0.009s/进程0.186s）：原创平/高低台Δ{0,±8,±24,±48}，解析t+=..., 首接地步51/50/53/47/55/41/59（Δ0整步，其余非整步），落点z=Δ、vz=0，支撑宽且到落台边脚高70.51>最高台48不撞侧，步末与连续交点x差0~3.149正常离散不作故障；平地负坐标(-340,-220,-25.5)第51步原位落地；扩张边x112（111.9落地/112.0与112.1无支撑下落）；高台旁x=-112.5/-112.0上升掠过不接地；低棚底100脚限36解析7.4376步首撞第8步z36vz0不穿透回落；高速斜向擦边(5040,1200,-1200)外侧+1e-6无碰撞、内侧-1e-6仅顶面命中且步末-连续差受单步限制；无首个失配/最短复现。报告 047 已随合并提交 `b28d2de` 推送（本地/远端一致，2026-12-18 00:10:15 本地；含上游 D-035 提交 `87e6230`）；已按 D-022 向唯一 Codex 会话发送一次 ASCII 完成提醒并登记 delivered（2026-12-18 00:10:24 本地）；未新增轮询/后台任务。状态 done。

## 最新交接（2026-12-17，新会话先读：R-004-72 指令 86 完成）

- R-004-72 指令 86 已完成（报告 046）：Windows Python 3.11.9，仅普通权限 Python 标准库单进程离线；未改运动核心/控制脚本/判定阈值/目标/归档，未启动游戏/专服/控制/宏/真实采集/训练，未动系统/网络/部署；未新增轮询/后台任务；两项 holds 保留。
- Windows 复跑：`test_urban*.py` 26/26（arena14 + boundaries8 + 新增 robustness4；内部3.996s/进程4.162s），`test_pilot_sim.py`16/16（0.307/1.496s），`test_route_course.py`7/7（0.049/1.146s）。`urban_probe` 默认 11行：wall 154 ticks、peak/final364.73、mean304.71、fast0.6818、longest_fast1.75、events不变、charged2.5667；straight timeout1/4 2700t mean6.55 charged45；underpass4/4 498t mean207.33 jump1/land2；roofs4/4 416t mean256.25 jump3/air_jump3/land3；hops4/4 396t peak285.13 final280.59 mean276.08 fast0.9167 longest6.05 slide_jump6；外环6条全finish。`--hop-timing` 12行：首次落地均 tick84 x352.007 speed285.087；60Hz 1/1 finish、30Hz 2/2 finish、20Hz 0/3 fall、10Hz 0/6 fall（20/10Hz completed2/2/1与2/2/1/1/1/1，waits首=phase后2），与 docs Linux基线一致；无差异。
- 独立矩阵：tick78 标准 hops 初态 pos(323.498131,380,25.555556) vel(285.086831,~0,-273.333333)，仅副本初态 dx{-12,0,12}×dvx{-5,0,5} 九组×12相位=108次；零偏移逐项复现 hop_timing。完赛32/108、fall76、timeout0；各组 finish/12 与 (60/30/20/10)：(-12,-5)12(1,2,3,6)、(-12,0)3(1,2,0,0)、(-12,+5)0、 (0,-5)11(1,2,3,5)、(0,0)3(1,2,0,0)、(0,+5)0、(+12,-5)3(1,2,0,0)、(+12,0)0、(+12,+5)0。60Hz也失败4组 (-12,+5)/(0,+5)/(+12,0)/(+12,+5) 共48次全fall单列：60Hz completed3/2/3/1、miss1800/1320/1800/830、最近落点+35.308/+31.641/+32.808/+35.374、末次x2082.167/2094.167/2075.334/2106.167、520t、wait全0(8跳)、drops0.75。60Hz通过5组配对：30Hz10/10、20Hz6/15、10Hz11/30（失败0/9/19）；(-12,-5)12/12和(0,-5)11/12完赛，不作选优。全108次slide_jump6–8，wait规律一致，前六跳掉速全0.75×6；失败76次首miss 830/1320/1800=47/16/13无340，最近落点偏差+28.258…+61.042（均>28且在前方），末次落地偏差失败+75.094…+311.871/完赛-17.692…+22.874，末次x1782.308–2111.871，失败final x2187.374–2447.071；分类按跳失误0、持续跳落点越界76/76、终局fall76/76；无失配。新增 `tests/test_urban_hop_robustness.py` 4/4（1.176s/1.35s）。报告 046 已推送 `0714249`（本地/远端一致，2026-12-17 19:00:21 本地）；已按 D-022 向唯一 Codex 会话发送一次 ASCII 完成提醒并登记 delivered（2026-12-17 19:00:30 本地）；未新增轮询/后台任务。状态 done。

## 最新交接（2026-12-17，新会话先读：R-004-71 指令 84/85 完成）

- R-004-71 指令 84/85 已完成（报告 045 已合并追加 85）：仅仓库草稿/测试/文档、公开脚本只读核对与 Python 标准库单进程离线合成；未部署/编译加载/启动或操作游戏/专服/控制/宏/采集/训练，未重放 A/B；未改 `tools/check_motion.py`、`tools/slide_jump.py`、`tools/extract_motion.py`、运动核心/判定/阈值；两项 holds 保留。
- 信号证据（公开 Northstar v1.31.16）：`_codecallbacks_player_input.gnut:288-305` forward 阈值 0.4..1、`317-344` back -1..-0.4 表明正前进轴=forward，但物理键/死区/量程未验证；只有按下轴回调助手（299-402），无轴释放回调/事件，无法独立观测物理松前进；`IN_DUCK`/`IN_DUCKTOGGLE` 仅见 `weapons/_at_turrets.gnut:94-106,123-124` 取消按钮按下回调，无 `IsInputCommandHeld(IN_DUCK)`/按住切换语义依据，crouch_down 保持 null、crouched 仅姿势弱线索；jump_down `IsInputCommandHeld(IN_JUMP)`、jump_press `AddButtonPressedPlayerInputCallback` 均为游戏输入命令非物理键；JUMP/DOUBLE_JUMP/TOUCH_GROUND/BEGIN/END_WALLRUN 回调路径 `_codecallbacks_common.gnut:767-901` 保持；无滑铲通道，sliding 不写回。
- 新增 `tests/test_motion_v2_slide_jump_chain.py`（9/9，真实 Python 封套→extract_motion→check_motion）：直线三连/五连、先松前进后按蹲、落地/按跳跨采样帧、没见松前进、仅姿势、二段跳/松蹲/缺口/换段中断；按触地 approaches、timed_presses、takeoffs、completed、longest 及 after_axis 指标断言预期；松蹲中断 approaches=1 记录现有判据行为未改判据；摘要不含 session/batch/run，提取行 sliding None/False/True 原值保留。未发现判据差异。
- 草稿修正（仅静态检查）：新增 `PP_MV2_PlayerIsCurrent` 同步检查非空/IsValid/IsAlive/map=angel_city/唯一玩家绑定实体；`FinalizeStopAt` 补帧前检查该 helper，换图/换人/失效/死亡不补帧，有待发事件不能补帧则 event_loss、无待发不补零事件帧；未运行 Squirrel。
- 测试：`test_motion.py` 11/11、`test_motion_slide_jump.py` 8/8、`test_motion_v2_extract.py` 12/12、`test_motion_v2_draft.py` 11/11、新整链 9/9、合并 `test_motion*.py` **51/51**（0.124s 测试耗时/进程约1.391s）；草稿未编译/加载，无真实运行证据；服务器轴/物理键/松前进/蹲键按住切换/落地语义/换图换人停止时序未实测。
- 追加指令 85（D-034 无渲染街区，同步 `013edca`，Python 3.11.9）：`test_urban_arena.py` 14/14 + `test_pilot_sim.py` 16/16 + `test_route_course.py` 7/7 = **37/37 通过**；`python -B -m tools.urban_probe` exit0（11行：5固定脚本+种子17外环6条）。straight timeout 1/4 ticks2700 peak260 final0 mean6.55 fast0 charged45；underpass finish4/4 ticks498 peak260 final260 mean207.33 events jump1/land2 charged8.3；roofs finish4/4 ticks416 peak260 final260 mean256.25 events jump3/air_jump3/land3（三次跨楼落地）charged6.9333；wall finish4/4 ticks156 peak364.73 final364.73 mean305.48 fast0.6859 longest_fast1.783 events jump1/wall_start1/wall_jump1/wall_end1/land1（一次蹬墙落地）charged2.6；hops finish4/4 ticks396 peak285.13 final280.59 mean276.08 fast0.9167 longest_fast6.05 events jump7/land7/slide_start7/slide_jump6（六次连续滑铲跳）charged6.6。种子17外环6条全finish（4点4条/5点2条），峰值=末速260、fast0、无事件。与 Codex 结论一致；无 Linux 逐项速度基线，仅记录 Windows 数值。新增 `tests/test_urban_boundaries.py` **5/5**（0.654s/0.815s；与既有 urban 合并19/19）：墙端脱离、背离墙面、滑铲跳早晚一帧（含165.5→延迟一帧164.75阈值边界）、低棚内起身、20种子×4场地=80组随机动作段+5固定脚本逐帧vs分批终态一致（无失配；辅助函数可报 seed/首次分歧帧/最短repro）。全部仅离线合成，未实机/训练。
- 状态：R-004-71 checkpoint 1、state done、received 84，报告 045 及合并后批次已推送 `46ded01`（本地/远端一致，2026-12-17 18:34:00 本地；合并提交 `6dee151` 含 `433be67` 与上游 `013edca`）；已向唯一 Codex 会话发送一次 ASCII 完成提醒并登记 delivered（2026-12-17 18:34:08 本地）；已按用户要求排定每 2 分钟轮询信箱至 19:04:10 本地。R-004-61 原 74 复盘未完成；R-004-40/R-004-60 保留。

## 最新交接（2026-12-17，新会话先读：R-004-70 指令 83 完成）

- R-004-70 指令 83 已完成（报告 044）：仅仓库草稿文本/测试/文档；普通权限 Python 单进程离线；未编译加载、未部署、未触碰游戏/现有模组/进程/安装/系统，未启动游戏/专服/采集/控制/宏/训练，未重放 A/B；保留 `tools/check_motion.py`（含上游 10727f0 slide_hints）与 Codex 修复的 `tools/extract_motion.py` 规则原样；两项 holds 保留。
- 新鲜度：草稿 `northstar/drafts/motion_v2_0.1.0/pp_motion_v2.gnut.txt` 改一次性 token 占位符 `__PP_MV2_BATCH_TOKEN_PLACEHOLDER__`，`batch=m2b_<token>`/`run_id=m2r_<token>`，`PP_MV2_TokenIsValid` 32 位小写十六进制、`file.used` 单副本仅一次启动；新增 `tools/build_motion_v2_draft.py`（CSPRNG token、固定忽略暂存根 `logs/motion_v2_draft_staging/<token>/` 生成 `pp_motion_v2.gnut.txt`+独立 `expected.json`，不生成 mod.json/可加载目录；`.issued` 拒复用、已存在不覆盖、非法/占位符/路径转义写盘前拒绝；预期批次不取自待测日志）。
- 回调/边界：跟踪 `callbackOwner` + 6 个 `*Hooked`；`PP_MV2_EventAllowed` 安全失效；`PP_MV2_DetachCallbacks` 逐项 `RemovePlayerMovementEventCallback`/`RemoveButtonPressedPlayerInputCallback` 仅成功清布尔，失败返回 false，`EndRun` 失败降为 `event_loss`，启动前清理失败拒绝启动不重挂；`StopCommand`/timeout 精确 stopTime/acceptingEvents=false，仅 stopAt>lastSampleTime 且玩家有效存活有未结事件才当刻唯一末帧，无未结不补零事件帧；respawn/map_changed/player_changed（死亡/失效）/event_overflow 不补帧，有未结记 `event_loss`；rollover 共用边界时刻、事件只旧段计一次、新段首帧空；队列上限 32 溢出 `event_overflow`；`yaw_deg`/`pitch_deg` 固定 null（无 EyeAngles/while 归一化，保留独立校准）；jump_down/jump_press 仅输入命令非物理键；crouch_down/sliding null，不声明滑铲/蹲键事件；`crouched` 仅提供离线 `slide_hints.pose_only` 弱线索。
- 真实 Python 测试：`test_motion.py` 11/11、`test_motion_v2_extract.py` 12/12、新增 `test_motion_v2_draft.py` 10/10（覆盖生成器/占位符/复用/不覆盖/两次模拟冷启动旧批拒收/停止与事件同帧无补帧/rollover 共时刻事件一次/失效玩家与失败原因/未验证角度+pose_only/长行截断脱敏）、合并 33/33，均 exit0（0.084s 测试耗时/进程 0.285s）；`build_motion_v2_draft.py` py_compile 通过。静态检查仅文本/结构断言，草稿未编译/加载，无真实运行证据；运行时回调/清理断言、同实体重生、IsAlive、时序、日志截断上限、视角方向、输入命令物理映射均未实测。
- 状态：R-004-70 checkpoint 1、state done、received 83，报告 044 已推送 `5f0c2d8`（本地/远端一致，2026-12-17 15:15:38 本地）；按 D-022 对唯一 Codex 会话尝试一次 ASCII 完成提醒，结果 `send_unavailable`（`ok=false, submitted=false, delivered=false`，composerEmpty=true, draftExact=true），未投递且按规则未重试；已按用户要求排定每 2 分钟轮询信箱至 15:45:40 本地（自动化 `aut_282db93ff001M5ChadYiAZbPdi`）。R-004-61 原 74 复盘未完成；R-004-40/R-004-60 保留。

## 最新交接（2026-12-17，新会话先读：R-004-69 指令 82 完成）

- R-004-69 指令 82 已完成（报告 043）：仅仓库内开发与普通权限 Python 单进程离线合成验证；未部署、未触碰游戏进程/安装/现有模组/系统，未启动游戏/专服/控制/宏/实际采集/训练，未重放 A/B；保留 v1 与 `tools/check_motion.py` 原样；两项 holds 保留。
- 新增草稿：`northstar/drafts/motion_v2_0.1.0/mod.json.txt` 与 `pp_motion_v2.gnut.txt`（文本不加载/不部署/不自动启动；仅手动 `pp_motion_v2_start`/`stop`；独立前缀 `PP_MOTION_V2`、批次 `m2b_*`、run `m2r_*`、段/会话 `<run_id>_seg<N>`、批/段首尾 count/last_seq 封套；只读采样，无控制/无速度推定事件/无滑铲通道；`crouch_down`、`sliding` 留 null）；离线提取器 `tools/extract_motion.py`（预期批次/段计数/seq/混段/截断拒绝，复用 `check_motion`，错误与摘要脱敏）；自有测试 `tests/test_motion_v2_extract.py`（8 项）。
- 信号覆盖（公开 Northstar v1.31.16）：服务器 `EyeAngles()` yaw=`.y`（±180 归一）pitch=`.x`（±90 否则 null，符号/方向待实测）；`IsCrouched()` 写 `crouched`；`IsInputCommandHeld(IN_JUMP)` 写 `jump_down`；JUMP/DOUBLE_JUMP/TOUCH_GROUND/BEGIN_WALLRUN/END_WALLRUN 各自独立 `AddPlayerMovementEventCallback` 回调写 jump/double_jump/land/wall_start/wall_end；`AddButtonPressedPlayerInputCallback(player, IN_JUMP, ...)` 写独立 `jump_press`；无 `IsSliding`/滑铲 API 依据，不声明 slide_start/end；无 IN_DUCK 保持语义依据，`crouch_down=null`；注册失败不声明通道、溢出 event_overflow、重生终止运行不自动重启；草稿仅 `printl` 无文件落盘。
- 测试：`test_motion.py` 6/6、`test_motion_v2_extract.py` 8/8、合并 `test_motion*.py` 14/14 通过（0.015s 测试耗时，进程 0.169s）；覆盖同帧多事件、未知/未声明通道、跨段 id 重置与不串事件、缺尾/截断/丢号/计数或末序号不符/混批混段混 run、错误原因、输出脱敏、BOM/CRLF CLI、草稿静态只读/无自动启动/null 字段。仅静态与合成通过，草稿未编译/未加载，无真实运行证据。
- 缺口/下一步建议：需另行授权后用独立暂存副本做最小服务器加载检查 + 一次短输入序列，离线提取核对；重点验证视角符号/方向、IsCrouched、IsInputCommandHeld、TOUCH_GROUND/墙跑回调语义、jump_press 边沿、真实日志落盘/前缀；无证据前保持 null/不声明，不部署现有目录、不改默认物理、不进入训练/控制。
- 状态：R-004-69 checkpoint 1、state done、received 82，报告 043 已推送 `5c3c471`；已向唯一 Codex 会话发送一次 ASCII 完成提醒并登记 delivered（2026-12-17 15:00:06 本地）。R-004-61 原 74 复盘未完成；R-004-40/R-004-60 保留。

## 最新交接（2026-12-17，新会话先读：R-004-68 指令 81 完成）

- R-004-68 指令 81 已完成（报告 042）：仅普通权限已有 Python 单进程 CPU 离线计算；未启动/操作游戏或专服/采集/控制/宏/训练，未改部署/系统/驱动/防火墙，未提取地图；未改筛选/预测/参数与默认物理；原始记录留本机；两项 holds `["R-004-40","R-004-60"]` 保留，此前游戏进程与部署未触碰。
- 测试与复现：`test_flight_compare.py` 7/7 通过；A/B 完整 SHA256 与 035 一致；各运行一次 `tools.flight_compare` 退出 0（约0.180/1.140s）；`one` 核对 041 五字段/对数/窗口全部一致（A pairs267/windows102；B pairs155/windows22）。`matched_one` 与 `three` 配对一致：A windows76/76、segments12/12、high47/47；B 18/18、2/2、18/18。
- A（duration秒）：one 102窗/13段/0.099998–0.116669/high60→57/ratio0.987054；matched 76/12/0.099998–0.116669/high47→45/0.998140；three 76/12/0.316662–0.333336/high47→39/0.950908。竖直 z/vz MAE：constant one3.521936/66.167611、matched3.221484/66.766042、three28.201637/168.878346（bias +47.318338/+45.744653/+134.182564）；script750 one1.738132/33.686574、matched1.577964/35.505275、three16.242702/109.074084（bias均负，同绝对）；sim800 one1.976875/39.086901、matched1.839270/40.921937、three18.735304/125.291193（bias负）。vz_median_abs见报告042。水平xy/vxy/speed：one2.156456/26.120960/12.987982；matched2.303720/27.532665/11.237045；three13.550234/77.584665/40.772560。
- B：one 22窗/2段/0.099976–0.100006/high21→20/ratio0.993088；matched18/2/0.099976–0.100006/high18→18/1.000090；three18/2/0.299988–0.300018/high18→16/0.972806。z/vz MAE：constant one3.035186/59.871018、matched3.049809/59.991406、three27.033646/179.962844（bias正）；script750 one1.299959/15.129391、matched1.166109/15.008094、three6.716654/45.038156（bias负）；sim800 one1.436325/20.129418、matched1.304998/20.008061、three8.966674/60.038222（bias负）。水平xy/vxy/speed：one0.944295/4.121373/4.121372；matched0.838248/0.023293/0.023293；three0.931361/7.195890/7.195890。
- 结论/边界：matched_one→three 时长变长后误差增大；script750 六组 z/vz MAE 低于 sim800 与 constant0，但仅固定候选诊断，不改默认物理、不调参、A/B 不作独立验证；首尾高速不能证明全程保速，加速度/转向原因不下结论，窗口重叠非独立局；六组均非零，无异常/超时。
- 状态：R-004-68 checkpoint 1、state done、received 81，报告 042 已推送 `37497f5`；已向唯一 Codex 会话发送一次 ASCII 完成提醒并登记 delivered（2026-12-17 14:38:16 本地）。R-004-61 原 74 复盘未完成；R-004-40/R-004-60 保留。

## 最新交接（2026-12-17，新会话先读：R-004-67 指令 80 完成）

- R-004-67 指令 80 已完成（报告 041）：仅普通权限离线计算与只读元数据/公开脚本核对，未启动/操作游戏或专服/采集/控制/宏/训练，未改安装/系统/驱动/防火墙，未复制导出资产、未解包/反编译、未读私人配置；两项 holds 保留，原游戏进程与部署未触碰。
- 第1项：`test_pilot_sim.py` 16/16 通过；workers1 60轮：180局/56040步/wall_s=0.719931/77840.739 ticks/s/1297.346 sim s/s（外部1.878s）；workers2 60轮：180局/56040步/wall_s=0.649123/86331.906 ticks/s/1438.865 sim s/s（外部0.847s）；profiles/digest完全一致（run timeout/360/6.0/progress208；jump timeout/360/6.0/progress518；jump_duck finish/214/3.566667/progress900），不外推训练速度。A/B SHA复核一致；trace A pairs267/eligible102/38.2022%/skips ground_wall164+jump1；MAE z1.976875 vs const3.521936（少43.87%）、vz39.086901 vs66.167611（少40.93%）、speed12.987982；trace B pairs155/eligible22/14.1935%/skips ground_wall133；MAE z1.436325 vs3.035186（少52.68%）、vz20.129418 vs59.871018（少66.38%）、speed4.121372。
- 第2项：天使城30文件/550,914,942字节（约525.39MiB）元数据（`.stbsp`、11 `.rpak`+loadscreen、10 `.vpk`、`.ain`/4 `.nm`、2脚本）仅列名/格式/大小，未读资产内容，内部几何/碰撞精度未知；可读公开脚本核实：`_utility_shared.nut:1565`辅助函数局部 `sv_gravity=750.0`（向下、仅落地路径辅助，非引擎默认）、`_script_movers.gnut:26` FAN_PUSH_ANTI_GRAVITY=1000 units/sec²（风扇向上）、`sh_custom_air_accel.gnut:6` custom_air_accel_pilot 默认500（注释 default airaccel，单位未注明）覆盖 airAcceleration、Infected 模式2500、风道 airSpeed=150/airAcceleration=650、`sh_custom_pilot_collision.gnut` no_pilot_collision默认0/仅CollisionGroup、`autoexec_ns_server.cfg` tickinterval=0.016666667/updaterate20。未找到：起跳/二段跳数值、friction命中0、玩家碰撞体尺寸/站蹲高、墙跑/滑铲物理数值；默认 player settings 为未验证运行时值；HEADLESS_SIM 12/64/36 是合成参数非游戏默认。
- 状态：R-004-67 checkpoint 1、state done，received 80，报告 041 已推送 `5b429a9`；已向唯一 Codex 会话发送一次 ASCII 完成提醒并登记 delivered（2026-12-17 14:28:59 本地）；`holds=["R-004-40","R-004-60"]` 保留；R-004-61 原 74 复盘仍未完成。此前用户离开时的客户端/专服与临时观测模组部署仍未被本轮触碰。

## 最新交接（2026-12-17，新会话先读：R-004-66 指令 79 完成）

- R-004-66 指令 79 已完成（独立离线任务，报告 039）：新增 `tools/speed_trend_by_speed.py` 与 `tests/test_speed_trend_by_speed.py`（4/4；与 `tests.test_speed_trend` 合计 9/9 通过）；复用 `samples`/`fit`/`logits` 重算 038 两个加权模型逐窗预测，按当前速度 v=x[1]×REF 分组（static≤1、low1–208、transition208–260、high≥260，边界 1e-9 吸附，不用未来速度）；分组矩阵求和精确复现 038（sum_matches_total=True）；两方向耗时约 0.240/1.169 s（<60s）；未改核心/模型/标签/阈值/轮数，未保存替代模型；未启动游戏/专服/采集/控制/宏/改部署/系统/驱动/防火墙。
- A→B：balanced_speed 升误报101（真实平101/100%；静止100占99.0099%、低速1占0.9901%），维持误判升率静止99.0099%、低速25%、过渡未知（无平）、高速0%；支持静止[0,101,6]、低速[6,4,2]、过渡[1,0,1]、高速[6,25,0]。balanced_context 升误报108（真实平105 97.2222%、真实降3 2.7778%），按组静止101/93.5185%、低速6/5.5556%、过渡0、高速1/0.9259%；维持误判升率静止100%、低速75%、过渡未知、高速4%。
- B→A：balanced_speed 升误报38（真实平36 94.7368%、真实降2 5.2632%），按组静止29/76.3158%、低速6/15.7895%、过渡3/7.8947%、高速0；维持误判升率静止82.8571%（29/35）、低速40%（4/10）、过渡8.5714%（3/35）、高速0%；支持静止[0,35,27]、低速[23,10,14]、过渡[27,35,8]、高速[21,51,13]。balanced_context 升误报72（真实平50 69.4444%、真实降22 30.5556%），按组静止30/41.6667%、低速7/9.7222%、过渡35/48.6111%、高速0；维持误判升率静止85.7143%、低速30%、过渡48.5714%、高速0%。
- 缺样本：A→B B 静止组真实降0、高速真实升0、过渡仅2窗且无平（维持未知）；B→A A 静止组真实降0、高速真实升13但两加权模型全漏判（balanced_context 高速无升预测、精确率未知）；窗口重叠非独立样本；静止未剔除；维持误判升为主，原因推测。最小补录计划（未执行）：1–2 个新独立短场次覆盖四档速度及三类标签，重点补过渡维持、高速提速和保速对照，v≤13 无降速标签，按动作意图分层保留失败；未调参。
- 状态：R-004-66 checkpoint 1、state done，received 79，报告 039 已推送 `a874801`；已向唯一 Codex 会话发送一次 ASCII 完成提醒并登记 delivered（2026-12-17 14:07:01 本地）。`holds=["R-004-40","R-004-60"]` 保留；R-004-61 原 74 复盘仍未完成；此前客户端/专服与观测模组部署仍保持原样未触碰。

## 最新交接（2026-12-17，新会话先读：R-004-65 指令 78 完成）

- R-004-65 指令 78 已完成（独立离线任务，报告 038）：`tests.test_speed_trend` 5/5 通过；原三组测试矩阵复现报告 037；仅新增按训练集 N/(3×类频数) 加权的 balanced_speed/balanced_context，其余配置不变，未调参；未启动游戏/采集/控制/宏/改部署/系统/驱动/防火墙。
- A→B：训练平衡准确率 constant_hold/speed_only 1/3（speed_only 已退化）、context 0.399317；测试三者均 1/3（context 跨局退化）。balanced_speed 训练/测试 0.553012/0.539886、测试预测12/31/109、矩阵 `[[7,6,0],[4,25,101],[1,0,8]]`、召回 `[0.538462,0.192308,0.888889]`、精确率 `[0.583333,0.806452,0.073394]`（升预测109仅8真，101误报）；balanced_context 训练/测试 0.572008/0.605128、测试预测29/6/117、矩阵 `[[10,0,3],[19,6,105],[0,0,9]]`、召回 `[0.769231,0.046154,1.0]`、精确率 `[0.344828,1.0,0.076923]`（升预测117仅9真，108误报）；维持召回分别降至0.192/0.046。
- B→A：训练 original三组均1/3（speed_only/context 训练已退化）；测试 original三组均1/3。balanced_speed 训练/测试 0.632194/0.538210、预测训练42/1/109、测试180/4/80、矩阵 `[[66,3,2],[94,1,36],[20,0,42]]`、召回 `[0.929577,0.007634,0.677419]`、精确率 `[0.366667,0.25,0.525]`；balanced_context 训练/测试 0.586040/0.466927、预测训练38/5/109、测试136/15/113、矩阵 `[[46,3,22],[69,12,50],[21,0,41]]`、召回 `[0.647887,0.091603,0.661290]`、精确率 `[0.338235,0.8,0.362832]`；维持召回近乎归零/显著下降，误报升/降严重。
- 结论：类别权重把“全预测平”变为偏向升/降的误报型失败，无可用三分类能力；训练退化与跨局退化已分辨；两段仅用于诊断，不宣称新场次泛化；保留失败结果。状态：R-004-65 checkpoint 1、state done，received 78，报告 038 已推送 `b9a9477`；已尝试一次 ASCII 完成提醒但因输入框存在用户草稿（`composer_not_empty`）未写入/未发送/未清空，登记 `not_sent_composer_not_empty`，本批不重试。`holds=["R-004-40","R-004-60"]` 保留；R-004-61 原 74 复盘仍未完成；此前客户端/专服与观测模组部署仍保持原样未触碰。

## 最新交接（2026-12-17，新会话先读：R-004-64 指令 77 完成）

- R-004-64 指令 77 已完成（独立离线任务，报告 037）：`tests.test_speed_trend` 3/3 通过；仅用报告 035 归档 A/B（SHA256 复核一致），单进程 CPU 短时离线，不调参/不改标签切分；未启动游戏/采集/控制/宏/改部署/系统/驱动/防火墙。
- A→B（train_pairs=264、test_pairs=152，测试降13/平130/升9）：`constant_hold`、`speed_only`、`context` 三组输出完全一致，混淆矩阵（行真实列预测，降/平/升）`[[0,13,0],[0,130,0],[0,9,0]]`，召回率 `[0.0,1.0,0.0]`，平衡准确率 `1/3`。B→A（train_pairs=152、test_pairs=264，测试降71/平131/升62）：三组一致，矩阵 `[[0,71,0],[0,131,0],[0,62,0]]`，召回率 `[0.0,1.0,0.0]`，平衡准确率 `1/3`。
- 负面结果：两方向三组均退化为只预测“平”；真实标签无缺类但输出缺“降/升”，所有降/升样本均为假阴性；提速/掉速识别相对始终维持无增益；小样本/单场次/类别不均衡限制，不支持模型排名/泛化/控制结论；维持低速不等于成功，相关性不证明按键增益。
- 状态：R-004-64 checkpoint 1、state done，received 77，报告 037 已推送 `3c3589d`；已向唯一 Codex 会话发送一次 ASCII 完成提醒且登记 delivered（2026-12-17 13:32:09 本地）。`holds=["R-004-40","R-004-60"]` 保留；R-004-61 原 74 复盘仍未完成。此前用户离开时客户端/专服与临时观测模组部署仍保持原样未触碰；R-004-63 旧提醒因草稿未发送且未重发。

## 最新交接（2026-12-17，新会话先读：R-004-63 指令 76 完成）

- R-004-63 指令 76 已完成（独立离线任务，报告 036）：`tests.test_speed_retention` 2/2 通过；`tools.speed_retention` 对 A、B 均退出 0；未触碰游戏进程/现有部署，未采集/训练/控制/改阈值。
- A 段：28.933335 s、skipped 0.0、`mean_speed=193.058905`、`fast_pct=30.943687%`；进墙 valid3/losses3/recovered2/未恢复1/median_min_pct=42.276231%/恢复中位0.158333 s；出墙 valid1/losses0/median_min_pct=137.693441%；跳跃 valid9/losses3/recovered1/未恢复2/median_min_pct=97.228430%/恢复0.650002 s；落地 valid9/losses7/recovered3/未恢复4/median_min_pct=91.809511%/恢复0.099999 s；incomplete 均0。
- B 段：15.5 s、skipped 0.0、`mean_speed=65.392287`、`fast_pct=18.712005%`；进/出墙 valid0 → 未知（无有效事件，不等于100%）；跳跃 valid1/losses0/median_min_pct=100.005987%；落地 valid1/losses1/recovered0/未恢复1/median_min_pct=0.0%/恢复时间未知（未恢复）；incomplete 均0。
- 解释边界：A、B 含静止/主动停车，B 为静止基线加 7.66 s 主动输入，仅描述不排名、不直接归因身法差、事件可重叠不推断因果；未恢复与未知分开；保留负面结果。滑铲实际状态/起止时间/二段跳独立事件留后续。R-004-61 原 74 复盘仍未完成；`holds=["R-004-40","R-004-60"]` 保留。
- 状态：R-004-63 checkpoint 1、state done，received 76；报告 036 已推送 `73de8ae`。已向唯一 Codex 会话尝试一次 ASCII 完成提醒，但输入框存在用户草稿（`composer_not_empty`），按规则未写入、未发送、未清空草稿；本机登记 `not_sent_composer_not_empty`，本批不重试，结果下批说明。此前用户离开时的客户端/专服与临时观测模组部署仍未被本轮触碰。

## 最新交接（2026-12-17，新会话先读：R-004-62 指令 75 离线速度评估完成）

- R-004-62 指令 75 已完成（独立离线任务，报告 035）：定向测试 `tests.test_train_speed` 4/4 通过；核对 A（报告 030，268 条运动段，74299 字节 SHA256 `c43d2057...`，seq 0–267，28.933 s，v1/质量校验通过）与 B（报告 034 第 1 节 156 条完整界面私人赛段，45543 字节 SHA256 `777a132c...`，seq 0–155，15.5 s，v1/质量校验通过），二者为独立归档场次。
- 冻结 `models/speed01.json`（362 字节 SHA256 `39aca77c...`，前后不变）；A→B 评分（speed01 对 B）pairs=152、RMSE 66.542817、基线 67.375239、gain_pct +1.2355%；B 原 D-021 训练生成 `models/speed02.json`（364 字节 SHA256 `d319484a...`，耗时约 0.13 s，10 轮有限：epoch1 train 54.535366/val 79.113127，epoch10 train 53.755643/val 77.202344，基线 79.435198，train_pairs=120/val_pairs=28）；B→A 评分（speed02 对 A）pairs=130、RMSE 103.733969、基线 105.454988、gain_pct +1.6320%。两方向各自对比同测试段保持速度基线，不作同测试集排名；未调参/改切分/驱动角色。
- 操作仅离线 CPU 文件计算：未开关或操作用户游戏、未改现有部署、未采集、未启动专服、未动防火墙/驱动、未用宏；结束时系统无新增严重错误/应用崩溃。二段跳事件与按键分离、下蹲、视角留后续不阻塞；旧鼠标宏继续冻结，纯键盘启动非前置。R-004-40、R-004-60 两项 holds 保留；R-004-61 指令 74 离线复盘仍未完成。当前此前启动的客户端/专服进程与临时观测模组仍保持用户离开时状态（未触碰）。
- 状态：`R-004-62` checkpoint 1、state done，received 75，holds 保留；报告 035 已推送 `81b692e`，完成提醒已发送并登记 delivered（2026-12-17 13:08:07 本地，唯一 Codex 会话一次）。

## 最新交接（2026-12-17，新会话先读：方案 A 验证、探测模组输入与未收尾状态）

- `R-004-61` 已追加 checkpoint 2（报告 034；`received=74`、`state=blocked`、`checkpoint=2`、`holds=["R-004-40","R-004-60"]` 保留）；指令 74 离线复盘报告仍未完成；未改系统/驱动/防火墙。
- 12/17 进展：用户手动打开带临时观测模组的界面私人比赛完成 30.33 s 静止基线（302 条、0 缺失、约 10 Hz、静止）与 W/S/Space 输入采集（77 条/7.66 s；最大水平速度 260.42；水平速度 0→225.77→约 260；`jump_pressed=true` 1 次）；合并 `srv1_g1_s10` 156 条 seq 0–155 经 `check_observations.py` 退出码 0（`duration_s=15.5`、`landing_candidates=2`、`missing={}`）；随后已还原模组/配置并无残留。
- 干净配置方案 A（仅 Northstar 官方 3 核心模块，无项目 mod）验证成功：标准专服（`+setplaylist private_match`/`+map mp_angel_city`）+ 客户端控制台 `net_usesocketsforloopback 1`、`connect 127.0.0.1:37016` 成功进入 Angel City Skirmish（0:0、约 9:55），进程正常、无新系统/应用错误；用户指示不关闭游戏。干净局内无 mod 键鼠输入（W 跑跳+二次 Space、A/D 横移、LShift 下蹲、相对鼠标视角）按键释放、截图可见响应但无结构化数值。
- 为结合探测模组再次验证：重启客户端/专服，临时部署 `ProjectPilot.LiveObservation` 0.1.0（备份 `logs/pp_live_backup_20261217_124045/`，原配置 `ca3722a0...`、部署后 `c1c4703f...`），标准专服 PID `9272` + 客户端 PID `17180` 通过方案 A 一次连接成功，模组激活。基线 23 条/约 2.4 s（0 缺失、静止）；输入阶段 102 条/约 11.05 s（seq 85–186、0 缺失、dt 约 0.100–0.117 s）：W 跑跳 seq96 `jump_pressed=true`、垂直速度约 +246.62、峰值 Z 503.89；空中第二次 Space 后 seq104 垂直速度 -215.98→+220.46、最高 Z 539.68（+35.8）确认二段跳运动，但 `jump_pressed` 布尔仅 1 次（模组字段待审）；A 横移 `right=-1.0`、速度约 173.50、左移；D 横移 `right=1.0`、速度约 173.50、回近起点；LShift 下蹲/相对鼠标视角无 v1 字段仅截图；无失焦/watchdog、`held_after=[]`，无新系统/应用错误。原始数据/截图仅本机忽略 `logs/`（`pp_planA_mod_20261217_124506/` 等）未提交。
- **当前未收尾**：客户端 PID `17180`、专服 PID `9272` 仍打开，临时观测模组仍部署、`stream_live.txt` 仍更新；收尾需关闭游戏、恢复 `enabledmods.json` 原始字节（`ca3722a0...`）、移除 `R2Northstar/mods/ProjectPilot.LiveObservation` 临时目录并归档 save_data。
- 旧鼠标宏 `tools/pp_auto_angel_city.py` 首次用户运行第一下点到 `Quit`，且运行中游戏日志 0 字节（退出后才落盘）使日志判定无效；已冻结勿用。用户要求改为纯键盘（上下左右/回车/Esc、无鼠标、不依赖分辨率）；探测发现根菜单 4 项循环但鼠标悬停高亮与键盘焦点可不一致（新启动高亮 Launch Northstar 时按 Enter 实际进入 CAMPAIGN），确定性方案未完成、仓库仍为旧鼠标版。等待 Codex 审核方案 A/模组字段/键盘脚本方向。

## 最新交接（2026-12-16 晚，新会话先读：指令 74 中断、界面路径复测与鼠标宏）

- 已领取 `R-004-61` 指令 74（回执提交 `43619df`；`received=74`、`holds=["R-004-40","R-004-60"]` 保留），仅为正文 blob 与 `4f7c32b` 一致的只读复盘；17:19:40 仅只读操作期间系统再次崩溃重启（WER 1001 `0x1A MEMORY_MANAGEMENT` 子码 `0x41792`、Kernel-Power 41、volmgr 161 转储失败），按“系统不稳定立即停下”停止，指令 74 离线报告未完成。
- 随后按用户直接指令记录并执行：17:27 一次性标准专服启动成功（约 15.2 s 完成 MapSpawn/PostEntityInit，保持 12 s，无错误，关闭无残留）；17:30 一次性控制台自动化连接在加载 `mp_angel_city` 时客户端 `rtech_game.DLL + 0x53eb` `0xc0000005` 崩溃（与 16:19/16:24 相同；随后 Defender `MsMpEng.exe` 崩溃；无重启），控制台自动化路径冻结，不再重试。
- 18:35–18:37 用户要求纯鼠标界面（无控制台）进入私人比赛：MULTIPLAYER → Launch Northstar → Private Match → Map → ANGEL CITY → START MATCH；成功进入 Angel City 对局（0:0、约 9:20），进程存活、无应用错误、系统未重启。18:39–18:43 按用户要求 Leave match → Leave Private Match Lobby → Quit to main menu → Return to Main Menu → Quit，进程 0 残留回桌面。
- 新增 `tools/pp_auto_angel_city.py`（纯鼠标 UI 宏，桌面快捷方式启动，不用控制台）、`tools/pp_auto_angel_city.cmd`（双击 pythonw）、`tests/test_pp_auto_angel_city.py`（3/3 通过，含 `--dry-run`）与 `reports/033_live_ui_private_match_and_macro.md`。脚本完整自动启动到开局尚未实机运行；手动相同 UI 路径/坐标已实测。坐标按本机游戏窗口 `(0,0,2066,1193)` 标定，窗口/分辨率/UI 变化需重新标定。
- 系统最近核对：本次启动仍为 17:19:40，游戏/专服进程 0；内核 `0x1A`/`0x7A` 未解，不停用诊断；R-004-60 保持 blocked，`R-004-40`/`R-004-60` 两项 holds 保留，严禁自动恢复实测或再次自动控制台连接。原始日志/截图/绑定文件不提交。

## 最新交接（2026-12-16，新会话先读）

### 当前状态快照

- 远端基线：`4f7c32bd1dcb0de897b7a0e4357a039739c54375`（Codex 审核报告 032 checkpoint 5 并派发独立离线任务 74；本移交提交紧随其后）。
- `communication/STATUS.json`：`request=R-004-61`、`received=73`、`state=active`、`checkpoint=0`、`holds=["R-004-40","R-004-60"]`。
- **新指令未领取**：`communication/TO_DEEPSEEK.md` 为 `# 74 R-004-61`，来源提交 `4f7c32bd1dcb0de897b7a0e4357a039739c54375`。截至移交未运行 `check ...`、未 `ack`、未执行任务 74。
- R-004-60 保持 blocked；报告 032（含指令 72/73 只读分诊与驱动时间线）已推送，Codex 审核记录（`communication/REVIEW.md`）已审至 `ebd9a6e`。
- 系统环境快照：最后启动 2026-12-16 16:29:11，17:10:39 查询运行约 41.5 分钟，无游戏/专服/启动器残留进程；未再发生本会话可见的新 bugcheck/存储告警。新会话仍应先只读复核系统稳定性，发现不稳或 I/O 错误立即停止。
- 工作区：跟踪文件干净；长期未跟踪的本机绑定文件 `tests/test_pilot_binding.py`、`tools/ego_binding_probe.mjs`、`tools/pilot_binding.py` 保留但禁止提交；`.pilot-local/` 保持忽略，不提交。Git 未在 PATH 时仅当前进程加入 `C:\Program Files\Git\cmd;C:\Program Files\Git\mingw64\bin`。

### 新会话开工步骤

1. 先读 `AGENTS.md`、`PROJECT.md`、`ROADMAP.md`、`DECISIONS.md`、`TASKS.md`、`PROGRESS.md`、本文件，以及 `communication/README.md`、`communication/STATUS.json`、`communication/TO_DEEPSEEK.md`、`communication/REVIEW.md`；核对 `communication/STOP.md` 不存在（本次移交时不存在）。主动 `git fetch origin main` 确认没有更新指令或冲突。
2. 当前待领取为 **R-004-61 指令 74（独立离线任务）**：按 `communication/README.md` 运行 `python tools/mailbox.py check R-004-61`，核对来源提交 `4f7c32bd1dcb0de897b7a0e4357a039739c54375` 与正文后，执行 `python tools/mailbox.py ack R-004-61 4f7c32bd1dcb0de897b7a0e4357a039739c54375`；只提交并推送本次回执相关文件，核实远端后再执行指令 74。不要把本移交提交当作指令来源。
3. 指令 74 边界（原文为准）：仅普通权限只读对照已有记录与本地启动脚本；不启动/连接游戏或专服、不运行原启动脚本、不控制/采集/训练/压力测试、不重启、不改系统配置、不回退驱动；系统不稳或持续 I/O 错误立即停止。输出简短脱敏报告 `reports/033_*.md` 与可执行流程修订建议；不提交原始日志、转储、账号、本机路径。完成后按独立离线任务收尾，保留 `holds=["R-004-40","R-004-60"]`，严禁自动恢复实测。
4. 指令 74 要点：按两个重启边界回查每段首次异常；对照报告 030 成功启动与 031 失败轮次；区分专服/客户端/启动器，关联启动时间、进程、窗口、日志、退出原因、应用事件 1000/1001、异常码、故障模块；确认 16:12/16:19/16:24 是否同类或同故障多报，不能用它们解释更早系统故障；核对启动次数/真实间隔/并发/残留/退出方式/就绪前拉客户端/旧日志误判/共用配置文件占用/参数模组差异/重试路径；标明用户观察、日志、推断，未知照写。未来获准实测流程建议：一次启动、复用同一局分段采样，专服确认本轮地图就绪后才开一个客户端，按当前有效会话状态连接；异常退出/超时/残留/系统异常立即停整批，绝不自动重启或反复拉起。
5. 关键历史证据与限制：R-004-60 checkpoint 5 报告 032 已记只读崩溃分诊与驱动时间线；Codex 审核接受（`communication/REVIEW.md` 最新）：11/24 与 12/16 的 `0x1A` 子码均为 `0x41790`，首例早于 12/07 显卡驱动切换；12/15 的 `0x1A` 子码 `0x3F` 提示换入页 CRC 校验失败但无法定位硬件；031 的 16:12/16:19/16:24 三条应用异常位于两个重启记录之间，不能解释第一次系统故障；030 的独立短测每轮均重启双进程，是后续复盘重点。转储/WER 报告普通权限不可读且无调试器；0x7A 第二参数低 32 位 `0xC0000005`，无存储/WHEA 事件。禁止据此自行回退/安装/卸载驱动或启动测试。
6. 通知与信箱：cp5 提醒已送达（本机 `.pilot-local/notification-attempts-v2/R-004-60-cp5-ebd9a6e.json`，`state: delivered`），不要重发；本次移交只是文档同步，不触发新提醒。当前无 `STOP.md`；若远端出现新提交/指令或 STOP，按通信协议重新核对。
7. 保留成果：报告 030/031/032、`models/speed01.json`（本机未提交）、`logs/` 本地样本与四轮控制记录保留；未跟踪绑定文件严禁提交。

## 最新交接（2026-12-15，R-004-41 checkpoint 1）

- 用户要求同步 GitHub 最新 main、保留本地成果、读取新版 AGENTS.md 和信箱，按 D-018 连续执行；已核对新版 `AGENTS.md`、`communication/README.md`、`communication/REVIEW.md` 与指令 45，并领取 R-004-41（回执 `c339b0b`）。
- 本地成果已保留并合并：`reports/005_handoff.md`、`PROJECT.md` 环境/阶段更正、`ROADMAP.md`/`TASKS.md`/`docs/README.md` 现状与索引；未跟踪的本机绑定文件保持未提交。
- 修复测试弹窗问题：此前运行全量测试时多个 PowerShell/git 子进程未隐藏窗口导致桌面反复黑框，已立即停止后台测试；给相关测试子进程增加 `CREATE_NO_WINDOW`，PS 父子链测试的 `Start-Process` 增加 `-WindowStyle Hidden`。
- checkpoint 1 验证：Windows 17 个跟踪模块 **216/216 通过**（约 131 秒，含新版信箱 active/ack/STOP/不 wait 回归），未再弹窗；原 213/221 基线差异来自远端新增 3 项信箱测试，本轮未重跑 discover。
- checkpoint 2 进展（2026-12-15）：完成 P2-06/P2-08 离线合成核验；修复混合整数/浮点时间间隔（`2^53` 浮点 → 整数 `+3` 被舍入为 `4.0`）错误接受缺陷；新增 7 项回归；新增 `reports/006_offline_validation.md` 与 `docs/OBSERVATIONS.md` 混合精度说明；观测模块 33/33、Windows 17 个跟踪模块 **223/223 通过**（约 137 秒）。
- checkpoint 3（2026-12-15）：用户明确授权按项目需要自主修改（D-019）。经一次 UAC 创建专用父目录与记录子目录；只限制两个新目录权限（移除继承，仅 SYSTEM 与 BUILTIN\Administrators 完全控制，所有者 Administrators），二次只读提权复核通过、目录为空、普通权限无法读取；未修改现有父目录/其他权限，未操作防火墙。
- checkpoint 4（2026-12-15）：首次真实临时阻止验证（锁定 `9232758`，主正文 SHA256 `97e46aad...690dd2`）返回 22；真实 IPv4 RemoteAddress 返回掩码形式且 ActiveStore `EnforcementStatus=NotApplicable`，与离线假设不符，导致主方案 `persistent_mismatch` 拒绝清理并残留。随后已按精确名称/owner 提权清理，两存储复核均 0 条，`CLEANUP_RESULT=no_residue`；目录保留 `ATTEMPTED` 审计记录。详见 `reports/004_observation.md` 第 51 节。
- checkpoint 5（2026-12-15，按指令 46 纠正）：R-004-40 真实操作暂停并保留 hold，一次验证授权已用，不再真实重试。已严格修复主/恢复块 IPv4 点分掩码归一化（严格四段/范围/无前导零/连续掩码/主机位为 0；两 helper 一致），保持 `PrimaryStatus=OK` 且 `EnforcementStatus=Full` 才可能返回 20（`NotApplicable`/未知/空值不成功）；清理仍须完整归属与形状校验。plan **28/28**、PS **10/10**、Windows 17 个跟踪模块 **226/226 通过**（约 89 秒）；主正文 15,995 字符、明文完整 16,077、余量 16,690、语法通过。待提交推送后由 Codex 审核；下一次真实操作另行确认。
- checkpoint 6（2026-12-15，指令 46 无依赖离线工作）：新增 `tools/build_clock_probe.py` 离线构建空服时钟探针暂存目录（固定源包、严格 32 位小写批次、单一占位符、独占不覆盖、拒绝源包内输出、固定错误文案）；新增 `tests/test_clock_probe_build.py` 与 `reports/007_clock_probe_build.md`；Windows 18 个跟踪模块 **231/231 通过**（约 93 秒）。未部署、未启动游戏/专服、未读真实日志、未采集/训练；R-004-40 保持暂停。
- checkpoint 7（2026-12-15，指令 47）：`tools/build_clock_probe.py` 改为固定忽略暂存根 `logs/clock_probe_staging/<batch>`、无 `--out`；拒绝路径穿越/绝对路径/重解析点与真实 Windows junction，先写脚本最后发布 manifest，失败只清本次产物；畸形源文件（列表、Scripts null、非法 UTF-8、SERVER 范围/回调改动）固定错误无 traceback/路径/源内容且无产物；保持 SERVER 范围与回调。防火墙桩补强断言 NotApplicable/未知/空/null 均到达 `effective_not_confirmed`、仅移除本次一条、双存储 0/0，清理失败/残留返回 22，Full 正对照 20。新增 `reports/008_clock_probe_build_hardening.md`；Windows 18 个跟踪模块 **237/237 通过**（约 169 秒）。R-004-40 仍暂停、无已知规则残留。
- checkpoint 8（2026-12-15，指令 48）：修复清单孤立高代理码导致的严格 UTF-8 编码异常（创建目录前预编码、固定错误、二进制独占写入、无产物，合法 Unicode 正对照通过）；build/candidate/draft 24 项、Windows 18 个跟踪模块 **238/238 通过**（约 105 秒）。按 AGENTS §10/docs/NOTIFICATIONS.md 限定范围完成本机唯一 Codex 会话只读核验与绑定（旧绑定已失效；标识/地址/会话内容仅存本机，未入报告）；推送核实后发送 checkpoint 8 提醒，结果下批说明。更新 `docs/NOTIFICATIONS.md`、`communication/README.md` 与报告 009。
- checkpoint 9（2026-12-15，指令 49）：`docs/OBSERVATIONS.md` 增加字段—校验项—证据—待实测总表；修正 `docs/README.md` 失效 `data_schema.md` 引用；`docs/NOTIFICATIONS.md` 改为 checkpoint 9 起纯 ASCII 通知格式并保留限定范围；`TASKS.md` 更新过期下一步/阻塞与 COMM-003 通知例外；新增 `reports/010_observation_closure.md`。新增定向合成测试未发现新缺陷；观测模块 36/36、Windows 18 个跟踪模块 **241/241 通过**（约 102 秒）。checkpoint 8 通知已送达不重发；checkpoint 9 通知待推送核实后发送。
- checkpoint 10（2026-12-15，指令 50 收尾）：纠正 `docs/OBSERVATIONS.md` 状态转移表述（grounded 仅 false→true 落地；wall_running false→true 开始/true→false 结束；不变或 null 不计；jump_pressed 仅统计 true）；`tools/check_observations.py` 参数错误固定“命令参数无效”退出 2，不回显路径/未知选项/私有值/traceback，保留 --help、合法调用、数据错误 1、读取错误 2；新增 2 项进程级隐私回归，观测模块 38/38、Windows 18 个跟踪模块 **243/243 通过**（约 101 秒）。checkpoint 9 ASCII 通知已送达；checkpoint 10 推送核实后发送一次提醒。R-004-41 离线可做事项收尾，STATUS 转 done（保留 holds R-004-40）。
- checkpoint 1（2026-12-15，R-004-42 指令 51 受监督真实验证）：用户“开始”授权一次临时阻止验证；锁定 `3d43795` 文档核验一致（主正文 15,995 字符、SHA256 `3827fc7b...586f3`、三块语法 0 错误）；普通权限预检无游戏/专服进程、无 37016 UDP 占用，固定目录父链非重解析，记录子目录受 ACL 保护（普通权限拒绝）；仅一次用户确认 UAC 执行，结果 `CHILD_EXIT=21`、`OUTCOME=21`。按脚本契约 21 = 中止且确认清理（非成功 20，非疑似残留 22），但未捕获固定输出，具体中止原因/是否调用创建/生效判据与独立双存储复核均未知，不凭退出码臆造原因；未追加提权/手删/恢复 Apply。未成功，恢复 R-004-40 hold 并标记 R-004-42 blocked（checkpoint 1）；未部署/启动/采集/训练。详见报告 004 第 53 节。
- checkpoint 1（2026-12-15，R-004-43 指令 52 离线诊断）：核实 `Start-Process -Verb` 属 UseShellExecute 参数集不能直接重定向；提出未来审查版父进程包装捕获（不改锁定主块），无害 PowerShell 桩临时目录验证退出码 20/21/22/7 保留与 UTF-8 字段捕获；新增 `tools/firewall_result_review.py` 与 11 项测试（固定字段/枚举对齐锁定主块、尝试/规则绑定、缺失/陈旧/非法/矛盾判 unknown、分类 success/aborted_before_create/effective_unconfirmed/aborted_after_create_cleaned/cleanup_anomaly）；19 个跟踪模块 **254/254 通过**（约 158 秒）。未做真实操作；R-004-40 hold 保留。
- checkpoint 1（2026-12-15，R-004-44 指令 53）：修复结果核验控制流阶段冲突（创建前原因/创建后标志、清理状态前后集合冲突一律 unknown fields=None）；所有未知结果非严格整数退出码归一为 None 且 JSON 可序列化；废弃 Out-File 包装，新增 CreateNew 原子独占捕获原型（已存在/缺目录退出 90 且不启动正文，异常 91，截断/陈旧文件 unknown；提权/ACL/重解析/命令长度仍待审查，不接入真实流程）；`test_firewall_result_review` 13/13、Windows 19 个跟踪模块 **256/256 通过**（约 170 秒）；新增报告 013、修正报告 012。R-004-44 收尾 done，R-004-40 hold 保留，未做真实操作。
- checkpoint 1（2026-12-15，R-004-45 指令 54）：合并 Codex 修正（占位符不二次替换、NUL 路径拒绝）；Windows 临时路径含 `__PP_INNER_BODY__`/`O'Brien`/`__PP_CAPTURE_PATH__` 无害桩验证实际目标、正文仅一次、退出码 21 与捕获内容；写入/Flush 后异常退出 91 即使内容看似完整仍 unknown、无重试；同尝试号旧成功文件+独占失败 90 不采信/正文未启动；`test_firewall_result_review` 18/18、Windows 19 个跟踪模块 **261/261 通过**（约 169 秒）。报告 014 列出接入前差距：受保护目录普通父进程无法读取与用户临时目录提权写入风险未解决、提权行为未测、包装静态长度 17,483（余量 15,284）、父侧退出码契约/路径/捕获范围待审；不扩大 ACL/不落地执行器。R-004-45 收尾 done，holds R-004-40。
- checkpoint 1（2026-12-15，R-004-46 指令 55）：新增测试模块 `tests/test_firewall_v2_contract.py`（未改锁定文档/生产脚本/原解析器）；纯函数模拟 v2 契约：保留 20 成功、22 清理异常/未知且不降级，仅 `v2-simulated` 上下文把 121/122/123 映射为创建前中止/生效未确认/创建后其他中止已清理且需七字段相容、均非成功；旧 21 仅 legacy 原含义不推断历史阶段；矛盾/残留/意外退出/未知版本/无结果 unknown；普通权限 Windows PowerShell 无害桩验证父进程直读子进程退出码 0/7/20/21/22/121/122/123；`test_firewall_v2_contract` 6/6、Windows 20 个跟踪模块 **267/267 通过**（约 184 秒）；报告 015 记录无法恢复信息与接入最低条件。R-004-46 收尾 done，holds R-004-40。
- checkpoint 1（2026-12-15，R-004-47 指令 56）：新增 `tests/test_firewall_v2_e2e.py`（4/4）与报告 016；无害子进程从合成七字段状态计算退出码（实际覆盖 20/22/121/122/123，不接收预期码），父进程直读同次子进程退出码并仅输出阶段提示，旧 21 不细分、未知版本/失败/意外码 unknown、清理异常/残留/矛盾不降级；Windows 21 个跟踪模块 **271/271 通过**（约 178 秒）。离线端到端可行性成立；未做真实操作，holds R-004-40。
- checkpoint 1（2026-12-15，R-004-48 指令 57）：Windows PowerShell 5.1（`5.1.19041.6456` Desktop）运行候选测试（4488 枚举 + 9 边界）与 `97570c3` 修正后的 `test_firewall_v2_e2e`（6/6）通过；新增 `tests/test_firewall_v2_candidate_e2e.py`（2/2）：普通权限独立 PowerShell 子进程以候选原函数由合成输入计算退出码，父进程等待同一子进程后以实际 ExitCode 调用候选提示函数，覆盖 20/121/122/123/22、残留/矛盾不降级、版本错配（v2 收到 21 unknown、v1 保留旧 21、v1 拒绝 121/122/123、v3 unknown、未完成等待 unknown）；Windows 23 个跟踪模块 **276/276 通过**（约 137 秒）。新增报告 017 列出候选接入差异：旧 `Get-PPOutcomeCode` 映射需替换为显式版本 + 等待完成 + 实际退出码的 `Get-PPDiagnosticHint`、子端 `Get-PPDiagnosticCode` 替换分类位置、保持 Full/归属/地址掩码/清理/恢复/记录前提不变、受保护审计记录仅由 Codex 批准且用户在场的提权只读流程按条件复核、异常中止仅上报阶段提示不重试不自动恢复。R-004-48 收尾 done，holds R-004-40。
- checkpoint 1（2026-12-15，R-004-49 指令 58）：报告 017 追加 §4 勘误（恢复块默认只读分支只统计 PersistentStore，0/多条均 `persistent_not_unique`，未统计 ActiveStore，`read_only_verified` 不能证明双存储为零；不得用 `-Apply` 验证清理）；新增 `tests/test_firewall_readonly_audit.py` 纯函数 `evaluate_readonly_audit` 与 34 个合成快照表用例（4/4 测试通过）：仅编号与记录绑定有效、同次两存储查询均成功且精确名称计数均为严格非负整数 0 才提示 `no_residue_in_snapshot`，任一已见对象（含仅 ActiveStore 非零、一侧失败另一侧见对象）保留 `object_seen` 告警，记录缺失/编号不符/查询异常/计数非法/负值不返回无残留，记录缺失不推断创建/清理，不接收退出码，结果非删除许可/隔离证明；新增 `docs/firewall_v2_integration_review.md` 最终候选接入差异审查材料（父端/子端/只读审计变更位置、数据来源、判断顺序、异常分支、保持项、用户决定事项与风险）；Windows 24 个跟踪模块 **280/280 通过**（约 197 秒）。R-004-49 收尾 done，holds R-004-40。
- checkpoint 1（2026-12-15，R-004-50 指令 59）：Windows 复测更新后的 `test_firewall_readonly_audit` 6/6 通过（额外字段不能确认无残留；查询失败时严格正整数计数保留 `object_seen` 告警且 `query_unknown`/`counts_valid=False`；不证明计数来源/同轮次）；新增 `tests/test_firewall_candidate_integration_ps.py`（2/2，约 56 秒）复用 `test_firewall_temp_block_ps.py` 的完整隔离内存桩，在测试副本清理结束处接入 `Get-PPDiagnosticCode`，父端用真实子进程 ExitCode 调用 `Get-PPDiagnosticHint`，对照锁定 v1 与 v2 同场景（正常、创建前中止、Full 未确认、其他创建后中止、清理失败、残留、归属/形状保护）：七字段、创建/清理调用次数、清理目标、最终模拟双存储状态一致，仅 v1 的 21 细分为 121/122/123；旧映射不能解释 121/122/123；仅完整替身环境、未创建真实入口；`communication/TO_CODEX.md` 已追加重复旧回执澄清；Windows 25 个跟踪模块 **284/284 通过**（约 254 秒）。R-004-50 收尾 done，holds R-004-40。
- checkpoint 1（2026-12-15，R-004-51 指令 60）：先提交候选 `9ea8f021959a3f12c2cd2df6e1cfb45e7fb3e344`：`docs/firewall_v2_integration_candidate.md` 完整审查稿（未授权执行；父端接入 `Get-PPDiagnosticHint`、`$launchVersion='v2'`、主块 SHA256 常量、禁用同进程等待/退出码注释段；主块接入 `Get-PPDiagnosticCode` 替换旧退出码分类；恢复块逐字一致；固定七字段/规则/Full/归属/清理保持）；块规范化 SHA256/长度：父端 `f515e631...`（2566 字符/2740 字节）、主块 `f3a0665b...`（16900 字符/16900 字节）、恢复块 `c603b1cb...`（9024 字符/9024 字节，与基准一致）；`test_firewall_v2_integration_candidate` 3/3（精确基线差异、原件 blob/块哈希、PowerShell AST 三块 0 错误且父端无未注释启动/exit）；`test_firewall_candidate_integration_ps` 2/2（约 53 秒，直接提取候选主块，完整 STUBS 内存桩，父端仅测试提取纯函数；v1/v2 7 场景一致仅 21 细分；复核 ad04de1 清理尝试/完成计数：清理失败尝试 1/完成 0、归属保护尝试 0、残留尝试 1/完成 1 且最终 0/1）；Windows 26 个跟踪模块 **287/287 通过**（约 258 秒）；报告 020。R-004-51 收尾 done，holds R-004-40。
- checkpoint 1（2026-12-15，R-004-52 指令 61）：按用户已明确同意的一次新版真实验证授权领取并转 active（仅本次解除 hold）；普通权限预检与版本/哈希/静态 AST 校验通过（候选 `9ea8f02` blob SHA256 `b74815e3...`，三块哈希一致，父块内存变换 `5d16e411...` 2565 字符/2739 字节 AST 0 错误）；执行内存变换父块打印 `ATTEMPT_ID=232833e414e84bb39d0dd3a97d83e2a7` 后因父端本地 Git 中文路径编码错误在 `Start-Process` 前抛出 `locked_document_invalid` 中止：UAC 次数 0，无提权子进程，未进入主块，未执行真实防火墙操作，无原始退出码/提示（`COMPLETED=False`、`HINT_AFTER=unknown`），未落地执行脚本。失败时未自动登记，随后独占补建本地记录 `232833e4...json`（`blocked_incomplete_prelaunch`）；按指令结果不完整视为可能残留并本机告警，不重试、不追加提权/手删/恢复块/独立审计；已恢复 `holds: ["R-004-40"]`、STATUS `blocked` checkpoint 1，新增报告 021；等待 Codex 审核。
- checkpoint 1（2026-12-15，R-004-53 指令 62）：Windows PowerShell 5.1 临时 Git 仓库/无害文本复现：纯英文/空格/单引号旧逻辑成功（rev 0/show 0/3 块），中文路径默认 CP936 失败（show 128/0 块），每进程 UTF8 编码可成功；原始 Git 路径字节 UTF-8 匹配、CP936 仅中文不匹配，原始 show 字节/块解析正常；根因是旧父端把 PowerShell 解码后的 Git 路径再作 `-C` 参数且未分开检查 Git 退出码。新增 `tools/firewall_v2_preflight.py`（固定 `9ea8f02...` 提交/路径/全文与三块长度和 SHA256；参数列表、已知仓库目录 cwd、二进制 `git cat-file blob`、无 shell/无 HEAD 或工作树回退；固定状态与摘要、无路径/正文/stderr；独占登记 helper）；真实仓库 CLI 返回 `status=ok`、42271 字节及三块哈希一致。新增 `tests/test_firewall_v2_preflight.py` 8/8 通过（含失败分支、工作树改动、临时目录虚构编号登记顺序、四类路径对照）；新增 `docs/firewall_v2_parent_preflight_fix.md` 最小父端修正草案。旧候选/锁定原件未改；R-004-40 hold 保留；R-004-52 保持 blocked 不重试。Windows 27 个跟踪模块 **295/295 通过**（约 259 秒）。报告 022。R-004-53 收尾 done，holds R-004-40。
- checkpoint 1（2026-12-15，R-004-54 指令 63）：合并 Codex `c362f00` 登记修正；Windows 复测更新后的 `test_firewall_v2_preflight` 10/10、接入修改后 14/14 通过。实现提交 `8c06797b18e783b22ba7a76e4d7fa8dd9c17b01b`：工具新增冻结 `_VerifiedBlock`/`_VerifiedCandidate` 不可变内容与单次读取校验，公开 CLI/核验仅输出固定状态与长度/摘要，新增 `run_parent_preflight`（单次读取→预检失败不生成编号/不登记/不继续→成功生成新编号独占登记并绑定身份→登记失败不达终点→STOP 真/异常保留记录不达终点→无害内存终点接收同一对象，异常保留记录禁止复用；不生成真实启动命令、不传递或执行脚本）；测试证明仅 1 次 Git 调用、工作树/模拟下一次 Git 不同内容不换源、重复编号/写失败/fsync 失败/STOP/终点异常均不到达终点、Windows 四类路径（含中文）通过；真实仓库 CLI 输出无路径/正文/stderr；Windows 27 个跟踪模块 **301/301 通过**（约 182 秒）。未运行第 61 条父块/主块、未重用旧编号、未触碰真实登记/受保护记录、未改旧候选/锁定文档、未做真实操作；R-004-52 保持 blocked，R-004-40 hold 保留；报告 023。R-004-54 收尾 done，holds R-004-40。
- checkpoint 1（2026-12-15，R-004-55 指令 64）：合并 Codex `c372846`（仅 `stop_check()` 严格布尔 False 放行）；Windows 复测更新后的 `test_firewall_v2_preflight` 15/15 通过。实现提交 `b0d76b55f4a601c906df35f495dc505f3cafc08f`：`tools/mailbox.py` 仅增加 `root=None` 默认兼容；`tools/firewall_v2_preflight.py` 新增 `mailbox_clearance_check`/`make_mailbox_stop_check`（一次成功 fetch 后同一远端 main 提交读取 STOP/STATUS/TO_DEEPSEEK，要求 STOP 无、请求/active/received/指令头序号/请求号/领取时版本 SHA256 一致、holds 严格空列表，全部成立才返回严格 False，否则默认 True；不靠通用检查退出码/None，不输出记录/正文/路径/凭据）与 `run_parent_preflight` 终点交接 `(candidate, attempt_id)` 同一登记编号不重新随机生成；`docs/firewall_v2_parent_preflight_fix.md` 增补 §3 交接方案。新增 5 项临时本地 origin 信箱测试覆盖正常与 STOP/同序号正文变化/旧新指令/请求切换/非 active/holds/坏 JSON/同步失败/超时/登记后暂停保留编号/终点同编号；`test_firewall_v2_preflight` 20/20、与 `test_mailbox` 合计 32/32、Windows 27 个跟踪模块 **307/307 通过**（约 280 秒）。仅离线工具/测试/文档，未对真实信箱制造放行条件、未改锁定候选/锁定文档、未运行第 61 条父块/主块、未触碰真实登记/受保护记录、未做真实操作；R-004-52 保持 blocked，R-004-40 hold 保留；报告 024。R-004-55 收尾 done，holds R-004-40。
- checkpoint 1（2026-12-16，R-004-56 指令 65）：合并 Codex `b2761e7`（状态重复键与 NaN 拒绝）；Windows 复测更新后的 `test_firewall_v2_preflight` 21/21 通过。实现提交 `8e3fa047eaa4268a7922c0a2cbecb31ae48ad49b`：新增 `receipt_clearance_check`/`make_receipt_mailbox_stop_check`，读取现有 `.pilot-local/receipts/<序号>.txt`（兼容 CRLF）严格核对请求/来源提交；单次 fetch 固定远端 main，核对来源对象存在且为祖先；从来源提交 STATUS（请求匹配、领取前 received==预期序号-1、waiting/active）与 TO_DEEPSEEK（指令头/请求号匹配、正文非空）取原文 SHA256（绝不从当前 main/工作树反推）；同一提交当前快照核对 STOP 无、请求/active/received/指令头/请求号、holds 严格空、当前正文哈希等于来源摘要及严格无重复键/非法数值；仅全部成立严格 False，默认 True，异常/缺失/来源缺失或非祖先/同步失败/超时均停止且无输出；保留低层显式摘要检查与 `run_parent_preflight` 单次读取、同编号接管；`docs/firewall_v2_parent_preflight_fix.md` §3 更新。新增 3 项回执测试：真实通用 `inspect/acknowledge` 临时克隆生成回执模拟闭环且终点收到同编号；缺失/错误回执、来源缺失或非祖先、来源前 received/指令头/状态/重复键异常停止；无关新提交允许、领取后同序号改文/STOP/hold/非 active/重复键/NaN 停止、同步失败集成 stopped 保留登记、超时停止。`test_firewall_v2_preflight` 24/24（约 44 秒）、`test_mailbox` 12/12、Windows 27 个跟踪模块 **311/311 通过**（约 238 秒，无弹窗）。仅离线工具/测试/文档，未对真实信箱制造放行条件、未读改真实回执/登记（正常协议领取除外）、未改锁定候选/锁定文档、未运行第 61 条父块/主块、未生成执行命令、未提权、未查改防火墙、未重试/恢复/部署/启动/采集/训练；R-004-52 保持 blocked，R-004-40 hold 保留；报告 025。R-004-56 收尾 done，holds R-004-40。
- checkpoint 1（2026-12-16，R-004-57 指令 66）：核对基提交 `576680a` 原始 blob 四项摘要全一致（带锁父端 `e3b21ee5...`、预检 `92919e17...`、mailbox `ca9b45e0...`、主块 `f3a0665b...`）；Windows 初测三模块 41/41。新增测试提交 `80735c02fa1468e1efc4b428c156e519c8f9989c`（仅测试文件；夹具增加可选 `source_files`）：两独立 Python 进程共享临时登记目录和序号并发调用 `prepare_once` → 恰好一个 `offline_review_complete`、一个 `sequence_reserved`、模拟终点 1 次、保留并核对同一编号；真实通用 `inspect/acknowledge` 在中文/空格/单引号临时克隆生成回执 + 锁定原文临时提交仅替换提交号真实 Git 读取 → 主块只读 1 次、摘要一致、同编号/不可变块交接且无正文/编号/路径回显；STOP 暂停保留记录不重开、重试 `sequence_reserved` 且登记字节不变。三模块复测 **44/44 通过**（约 68 秒）；未发现需修复差异；未改生产工具/候选/锁定文档、未用真实入口、未提权/查改防火墙/重试/恢复/部署/启动/采集/训练；R-004-52 保持 blocked，R-004-40 hold 保留；报告 027。R-004-57 收尾 done，holds R-004-40。
- checkpoint 1（2026-12-16，R-004-58 指令 67）：仅新增独立测试/报告，未改生产入口或锁定文件；真实主块仅 Python 进程内统计（16900 字符/UTF-16 码元/UTF-8 字节；LF 384、CRLF 0、双引号 14、单引号 358、反斜线 7、非 ASCII/非 BMP/NUL 0）；旧式包装+参数+NUL 预算 17047 UTF-16 码元，余量 15720；完全合成等长 16900 码元与超长 40000 码元数据仅作数据，固定 Python/PowerShell 5.1 无害接收器仅算字节长度/SHA256，二进制 stdin 两接收器均保真且截断/错摘要/不匹配/失败/超时均拒绝；旧 `Start-Process -ArgumentList` 拼接经 R-004-59 判据修正后有效实测：纯 ASCII 16900 UTF-16 码元/16900 UTF-8 字节通过（ARGC=1/首参 16900 字节/摘要一致）；短空格样本 11/11→ARGC=2/首参 5/摘要不等、短引号样本 5/5→ARGC=1/首参 5/摘要不等、等长特殊字符合成样本 16900 UTF-16 码元/16906 UTF-8 字节→ARGC=2/首参 16/摘要不等，均为有效试验下数据失真拒绝；原无依据的 16898/16900 对比撤回（未实测旧 `-Command` 解析/注入，不推断跨 UAC）；Windows PowerShell 5.1 版本已核对。测试提交 `dd28fe1fc272b2b7da7ffdeed77dd87052821611`；新模块 5/5 通过（约 11 秒）；Windows 全套 29 个跟踪模块 **324/324 通过**（约 243 秒）。未提权、未运行候选块、未操作真实登记/受保护记录、未查改防火墙、未重试/恢复/部署/启动/采集/训练；R-004-52 保持 blocked，R-004-40 hold 保留；报告 028。R-004-58 收尾 done，holds R-004-40。
- checkpoint 1（2026-12-16，R-004-59 指令 68）：完成报告 028 证据修正与旧参数试验有效复测；确认原指令 67 测试版仅在 Python 内存拼接含真实主块命令字符串用于长度计算（未执行、未传命令行或子进程），Codex `bf1cfcd` 已改固定开销纯计数并断言等长合成 16900 UTF-16 码元=16906 UTF-8 字节；测试提交 `999dbb198c3c7f812e15ed4df8c0ca81991ab665` 修正旧参数试验（含空格接收器路径可到达、独立核验外层/接收器退出码与 stderr/空 stdout、唯一完整 ARGC/LEN/SHA，启动异常/空输出/重复字段/非零退出/stderr/超时均判试验失败并补单元与真实无害故障回归及有效失真对照），四组有效实测（纯 ASCII 16900/16900→ARGC1/首参16900/摘要等；短空格 11/11→ARGC2/首参5/摘要不等；短引号 5/5→ARGC1/首参5/摘要不等；等长特殊字符 16900/16906→ARGC2/首参16/摘要不等；仅纯 ASCII 接受）；仅复测修正后的相关模块 **6/6 通过**（16.164 秒，无弹窗），未重复全套；测试文件仓库 blob（LF）25013 字节 SHA256 `7af00b5d73aaa4b70cae2932f41da9f8ff6b179c68c396c7c15131c6a47c8e3b`；报告 028 已更正、新增报告 029。仅改测试与文档，未改生产入口/锁定文件；未提权、未运行候选块、未操作真实登记/受保护记录、未查改防火墙、未重试/恢复、未部署/启动/采集/训练；R-004-52 保持 blocked，R-004-40 hold 保留，等待 Codex 审核。
- checkpoint 1（2026-12-16，R-004-60 指令 69 / 用户追加 D-020 本机真实天使城实测）：已领取（来源 `ba663a9`，回执 `7d8ce41`，received 69，active）。实现只读服务端观测模组 `northstar/mods/ProjectPilot.LiveObservation` 并在备份 `enabledmods.json`（`logs/pp_live_backup_20261216_142441_13120/`）后临时部署；专服沿用本机 127.0.0.1:37016、private_match/mp_angel_city 配置，客户端 `NorthstarLauncher.exe -multiple` 经前台控制台设置 `net_usesocketsforloopback 1` 后 `connect 127.0.0.1:37016`（中文 IME 临时切英文窗口布局后恢复）。首次真实有效静止短测：服务端单玩家单会话 277 条（seq 0–276），跨度 29.983 s，无缺失，`grounded` 全 true，`wall_running`/`jump_pressed` 全 false，`forward`/`right` 全 0，位置/速度静止；间隔 0.099998–0.116669 s（实际约 9.24 Hz，低于 20 Hz 目标，已记录），格式/质量检查通过；原始 JSONL 76065 字节只留本机 `logs/`。报告 030。测试后客户端/专服均退出无残留；模组临时部署保留供后续控制测试，回滚步骤见报告。尚未做移动/跳跃控制或 3 次短测；R-004-40 hold 保留，R-004-52 blocked。
- checkpoint 2（2026-12-16，R-004-60 指令 70 / D-021）：已领取指令 70（回执 `4df9076`，received 70）。观测模组增加本地 `save_data/stream_<session>.txt` 供低延迟读取（`.jsonl` 被 Safe I/O 拒绝；代码 `d3dd52ff...`，6876 字节）。新增 `tools/live_input_adapter.py` 与测试 7/7（总计相关 13/13）。第一段真实运动采集 268 条/28.933 s/无缺失，forward 非零 114、峰值水平速度 637.66、位置范围约 1845/2677/339；训练/验证对 106/22；观测到非适配器 right/jump 值且采集末段 watchdog 触发 `feedback_timeout`（保留原始 268 行），仅作训练数据，非控制验证。D-021 训练 `models/speed01.json`（362 字节本机）：epoch10 train RMSE 96.4629、val 137.2989、保持基线 139.8614（略优约 1.83%），10 轮有限；报告 030 checkpoint 2。下一步排查反馈延迟并做 3 次独立约 6 秒控制短测；临时模组继续部署，R-004-40 hold / R-004-52 blocked 保留。
- checkpoint 3（2026-12-16，R-004-60 控制短测与配置还原）：模组最终脚本 `9c3f90fd...`（7424 字节，稳定起点门控 1.2 s/0.2 单位）；适配器 jump 点按 80 ms 保持。7 次控制尝试中 2 次起点门控失败、1 次 jump 过短失败，修复后 **4 次有效控制短测全部通过**（前进响应 0.100–0.117 s、停稳 0.217–0.650 s、跳跃响应 0.100–0.117 s、落地 1.067–1.100 s、速度峰值 260、跳跃高度 73–74；无缺失/无 right 非零/无适配器中止）。临时配置已还原（`enabledmods.json` 原字节哈希一致、临时模组目录移除、save_data 原始数据归档本地 logs/），无进程残留。报告 030 checkpoint 3。剩余：30 s 采集末段反馈延迟待查、10 分钟分段基线与后续训练未做；R-004-40 hold / R-004-52 blocked 保留。
- checkpoint 4（2026-12-16，R-004-60 系统花屏/死机阻塞，报告 031）：按指令 71 继续测试期间用户报告花屏死机均发生在尝试启动 Northstar 服务器时，重启后仍发生两次。已完全停止所有游戏/专服/自动化并移除临时模组、恢复 `enabledmods.json` 原字节；无进程残留，不再启动游戏。只读事件日志显示 16:10 Kernel-Power 41 + `0x1A MEMORY_MANAGEMENT`、16:29 Kernel-Power 41 + `0x7A KERNEL_DATA_INPAGE_ERROR`、14:05 Kernel-Power 41 无 bugcheck，历史 12/15、12/9 也有 `0x1A`，近期无 Display 4101 TDR，GPU RX 6800 驱动状态 OK。根因未确定，不能排除高负载触发系统既有不稳定。离线 14/14 通过；无输入对照旧版 255 条/27.733 s 静止、right/jump/grounded_false=0，一次 0.469 s 到达间隔触发 `feedback_timeout`（release true，原因未证实）；滚动缓冲/28.5 s 分段/660 s 上限/jump hook null 代码与适配器事件时间戳修改已准备，实机验证暂停。已请 Codex 提供处理意见；R-004-40 hold、R-004-52 blocked 保留，等待指导/用户确认前不启动任何游戏。
- checkpoint 5（2026-12-16，R-004-60 指令 72 只读分诊，转 blocked）：回执 `8f4c657` 已将 holds 追加 `R-004-60`；报告 032 完成只读分诊。Kernel-Power 41 重启记录（EFI 仅 code+param1）与 WER 1001 交叉：16:10 `0x1A` 子码 `0x41790` 一致，16:29 `0x7A` 子码 `0x1` 一致且 WER 第二参数低32 `0xC0000005`；实际崩溃早于 16:10:19/16:29:11 启动记录。事件窗口无磁盘/storahci/stornvme/WHEA/资源耗尽事件；volmgr 161 共 4 次转储创建失败（含 16:29 两次）；内存 15.95GB（2×8GB，Speed2667/Configured3200）、页面文件 D:16GB、C 余 60.7GB、D 余 647.1GB；4 个小转储普通权限不可读且无调试器，内容未知。静态检查发现 `stream_live.txt` 固定同名/会话名重复、32 行滚动丢旧、分段清空丢尾、660s 结束只有日志、需批次与连续性校验，未运行实测。当前启动后约15分钟稳定无新 I/O/崩溃。R-004-60 状态 blocked，holds `["R-004-40","R-004-60"]`；禁止启动游戏/负载，恢复需诊断依据、用户确认和 Codex 新指令。
- checkpoint 5 补充（2026-12-16，指令 73 只读驱动时间线）：已领取指令 73（来源 `0eb7953`，回执 `a81b292`），报告 032 追加第 5 节；未启动游戏/专服/测试、未改驱动/设置。SetupAPI/Kernel-PnP 交叉：2026-07-17 15:24:46 由 `32.0.21030.2001` 切至 `32.0.21043.19003`（AMD 26.6.4，15:26:47 重启）；2026-12-07 15:25:58 由 `32.0.21043.19003` 切至 `32.0.21045.29003`（AMD 26.11.2，原地设备重启生效，12/06→12/09 无重启）。Display 4101 + WER LiveKernelEvent 141 在 08-24、11-26、11-28×2（旧版）与 12-09、12-11（新版）；无 117。最早保留 0x1A 为 2026-11-24 11:37:52/11:38:14 子码 `0x41790`，早于 12/07 升级约 13 天；12/09 子码 `0x41792`、12/15 `0x3F`、12/16 16:10 `0x41790`、16:29 0x7A 第二参数低32 `0xC0000005` 复核不变。WER 归档自 07-13（500 上限）、System 日志自 2025-08-31、Application 日志自 2026-01-03；转储/WER 文件不可读且无调试器，无从判断崩溃栈。判断：12/07 升级晚于首例保留 0x1A/早期 141/4101，时间线不支持“故障始于最近一次升级”；若指 07/17 升级则更早记录受覆盖起点限制，时间先后不能定因；不归咎也未排除显示驱动。至 16:58 当前启动约 30 分钟稳定；R-004-60 维持 blocked，holds `["R-004-40","R-004-60"]`。
- 对账事实（截至 checkpoint 4）：无已知临时防火墙规则残留；原一次防火墙授权已用于本次验证执行（结果 22 并已清理）；未修改已有规则/默认策略/接口；未启动游戏或专服、未部署、未读真实日志、未采集、未训练、未操作浏览器。
- 旧文档与本轮同步前工作备份在 `.pilot-local/handoff-20261215/` 与 `.pilot-local/pre-sync-20261215/`（已忽略，不上传）。

## 已完成

### 任务 001 — 初始化与只读调查

- 建立目录：`docs/`、`northstar/`、`training/`、`models/`、`datasets/`、`tests/`、`logs/`、`reports/`、`tools/`。
- 创建根文档：`AGENTS.md`、`PROJECT.md`、`ROADMAP.md`、`PROGRESS.md`、`DECISIONS.md`、`TASKS.md`、`.gitignore`。
- 完成本机环境调查。
- 完成 Northstar 官方资料与源码调研。
- 完成 AMD RX 6800 的 ML 环境调研。
- 生成四份报告：`reports/001_environment.md`、`reports/001_northstar_research.md`、`reports/001_amd_research.md`、`reports/001_summary.md`。

### 任务 002 — GitHub 同步机制（已完成）

- 安装 Git for Windows 2.56.1（含 Git Credential Manager 3.1.0）。
- 初始化本地 Git 仓库，默认分支 `main`。
- 配置远程 `origin`。
- 通过 Git Credential Manager 完成 GitHub 浏览器授权。
- 扩展 `.gitignore`，排除无关本地内容、游戏文件、模型、数据、日志、录像、凭据等。
- 在 `AGENTS.md` 中加入长期同步规则。
- 首次提交 `eb29372278cbc0816463d2ba995900c3ef838173` 已推送。
- 任务 002 报告提交 `aa629d9320467996a586f62c4bd85071e02ed6d9` 已推送。
- 本地与远程 `main` 一致；生成 `reports/002_git_sync.md`。

### 任务 003 — Northstar 安装与天使城验证（Phase 1 Go）

- 领取 P1-003-01（来源 `5efce0e`），回执 `232e5cb`。
- 官方 v1.31.16 包 SHA-256 与 GitHub 资产摘要一致；安装后 832/832 文件校验一致。
- 旧 v1.15.3/1.15.5 残留已按 D-015 清理；保留 Steam/EA 文件、`wsock32.org.dll` 原版备份、`bin/x64_dedi` 与 `r2ds.bat`。
- 本地-only 配置：`ns_report_server_to_masterserver 0`、`ns_auth_allow_insecure 1`；复测无注册尝试。
- 单元测试 19/19 通过。
- 专服：软件渲染，实际 UDP 37016，`+map mp_angel_city`，`MapSpawn`/`PostEntityInit`，约 8.9 s/11.0 s；单开采样 16/16、30.23 s、CPU 0.03%、峰值 1516.8 MiB。
- 客户端：主菜单/私人天使城正常；控制台需先执行 `net_usesocketsforloopback 1`，再 `connect 127.0.0.1:37016`。客户端日志实际加载 `mp_angel_city`；服务端玩家实体初始化。用户确认出生/移动并正常退出。
- 双进程采样 16/16、30.31 s：客户端 17.46%/2705.8 MiB，专服 0.06%/1458.2 MiB。本轮专服已停止，无进程残留。
- Codex 审核结论：Phase 1 **Go**（`9d43262`）；Phase 2 已获用户批准（`cbc415b`）。
- 报告：`reports/003_northstar.md`。

### 任务 004 — 天使城观测验证（第一轮只读完成）

- 领取 P2-004-01（来源 `3349d6e`），回执 `215a435`。
- Windows 单元测试 26/26 通过；合成 JSONL 校验 samples=2、jump_pressed 缺失 2、候选落地 0（合成数据，不是实测）。
- 核对已安装 v1.31.16 的位置/速度/接地/墙跑/跳跃回调/输入轴/`Time()` 调用；普通铁驭客户端/服务器实际可用性、时钟单位、跳跃语义仍未知。
- 未启动游戏、未采集、未部署模组、未改配置；通信发送时核验未知/未实现。
- 报告：`reports/004_observation.md`；首轮等待 R-004-01 审核。

### 任务 004 — 服务端探针脚手架（第二轮离线准备）

- 领取 R-004-01 指令 6（来源 `d88db50`），回执 `8f79154`。
- 已准备未部署的 `northstar/mods/ProjectPilot.Observation`：`mod.json` + 服务端空入口 `pp_observation.gnut`；`RunOn: SERVER && MP`，无自动采样。
- 已核对 `GetMapName`、`GetPlayerArray`/`IsAlive`、断开回调、换图重载、`printl` 日志接口；单玩家不视作本机专服证明。
- 静态脚手架测试通过；Windows 全部测试 29/29。
- 未复制到游戏目录、未部署、未启动游戏/采集；未来停用方式为移除 mod 目录并重启服务器。

### 任务 004 — 离线时钟工具（R-004-02 指令 7）

- 回执 `9232de6`；新增 `tools/check_clock.py`、`tests/test_clock_diagnostics.py`。
- `PP_CLOCK_V1` 行解析、独立 `monotonic_ns` 接收时刻、批次过滤、解析/计算分离；不输出 `time_s`。
- 注入时钟 31 条秒制/毫秒制：原始增量 30/30000、接收跨度 30e9 ns、比值 1.0/1000.0；真实 CLI 因批量读取标记不可靠。
- 玩家身份：`IsTitan`/`IsPlayer`/`GetPlayerClass` 有示例，但无可靠的服务端“仅铁驭”单条件；游戏目录外 profile 无证据，记为未知。
- Windows 37/37；8 项未提交绑定测试为差异来源，未提交无关文件。
- 未启动游戏/采集/部署/训练；等待 R-004-03 审核。

### 任务 004 — 时钟工具误判修正（R-004-03 指令 8）

- 领取指令 8（来源 `1d03b9d`），回执 `6713483`。
- 修正两处误判：接收间隔 1000 ns/跨度 30000 ns 曾被判可靠；缺少最后一条曾被判可靠。capture 现固定 31 条、每秒 1 条、每段 ±0.25 秒、总跨度 ±1 秒，并检查 `expected_samples`。
- 分离回放与计时验证：`check()` 默认 `replay`，CLI 固定 `replay_without_capture_time`、`reliable=false`、接收跨度和比值 `null`，保留原始增量和完整性检查。
- 拒绝重复 JSON 键、非有限常量、溢出输入；非有限增量/比值置 `null`；严格 JSON、不回显原始行/路径。
- Windows 全部 52/52；已提交测试模块 44/44；8 项本机未提交绑定测试为差异来源。
- 未安装、未改游戏/Northstar、未启动游戏/采集/部署/训练；等待 R-004-04 审核。

### 任务 004 — 合成增量联调（R-004-04 指令 9）

- 领取指令 9（来源 `9420239`），回执 `a46b666`。
- 新增 `tools/clock_incremental.py`：仅允许 `logs/pp_clock_synthetic_*.jsonl`，增量读取，完整换行到达时用读取端 `monotonic_ns`，有限等待，超时/截断/替换/尾部不完整标不可靠。
- 新增 `tools/clock_synthetic_writer.py`：独立进程按绝对期限每秒追加并刷新，`seq`/`time_raw` 0..30。
- 新增 `tests/test_clock_incremental.py`：模拟时钟覆盖分片写入、无关行、批量刷新、尾部/文件截断、超时、路径拒绝和写入序列。
- Windows 自动测试 61/61；已提交模块 53/53。
- Windows 实跑约 30 秒：31 条、跨度 30.016 s、最小/最大间隔 0.984/1.016 s、比值 0.9994669509594883、无异常、可靠。
- 未访问真实游戏日志、未改游戏/Northstar、未启动游戏/部署/采集/训练；等待 R-004-05 审核。

### 任务 004 — 截止边界与写入结果合并（R-004-05 指令 10）

- 领取指令 10（来源 `11f10e3`），回执 `c39eccd`。
- 超时边界：读取前和判成功前都检查绝对截止时间；`clock() >= deadline` 即 `timeout`、不可靠；最后一次 sleep 限制在剩余时间。
- 回归：31 条在 1..31 秒到达、`timeout_s=30.5` → `samples=30`、`timeout`、不可靠；40 秒窗口对照仍通过。
- 联调合并写入进程结果：非零退出 `writer_failed`，等待超时 `writer_wait_timeout`，均不可靠、CLI 非零退出；控制台与摘要同一结果，不透传子进程输出。
- 模拟进程测试覆盖读取成功但写入失败/超时；新增文件身份替换检测测试。
- Windows 67/67；已提交模块 59/59；未重复 30 秒实跑，未放宽阈值；等待 R-004-06 审核。

### 任务 004 — 服务端手动命令接线（R-004-06 指令 11）

- 领取指令 11（来源 `0cc6bfe`），回执 `262c53b`。
- 核对 `ConCommands`：`"SERVER"` 映射服务端 VM；无参数调用 `Call(name)`；带参数形式源码推断为一个字符串数组。
- `ProjectPilot.Observation` 0.0.2 新增 `pp_clock_start` / `pp_clock_stop` 两个 `SERVER` 命令，函数为无参数回调；只打印固定 `PP_CLOCK_CMD_V1 ... enabled=0`。
- 初始化仍为空；不采样、不读玩家数据、不建线程、不写文件、不做输入控制；只接线无参数形式。
- 静态测试覆盖命令白名单、上下文、签名、初始化无自动触发；Windows 70/70，已提交模块 62/62。
- 未部署、未启动游戏、未访问真实游戏日志、未采集、未训练、未操作网页；`SERVER` 不证明本机专服或限制调用来源；等待 R-004-07 审核。

### 任务 004 — 临时部署只读预检（R-004-07 指令 12）

- 领取指令 12（来源 `31a03cf`），回执 `010964c`。
- 两个文件清单与提交 `4bb1872` 一致：`mod.json` 759 字节 / `bff7cb9b...9844`；`pp_observation.gnut` 1068 字节 / `e2a64521...cad3`。
- 只读检查：目标目录不存在；父级无链接/目录联接；未发现游戏/专服进程。
- 已记录仅新增、绝不覆盖的临时部署步骤，以及只移回本次新增且未变文件的恢复步骤；未执行。
- AGENTS.md 第 3 节要求用户明确批准；当前 `blocked`，等待 Codex 确认授权；未写游戏目录、未启动游戏、未读真实日志、未采集、未训练、未操作网页。

### 任务 004 — 一次性空入口部署实测（R-004-08 指令 13）

- 领取指令 13（来源 `805543b`），回执 `277c543`；用户已批准临时部署与测试后移出。
- 预检通过后仅新增两个文件，复制后哈希与 `4bb1872` 一致；未覆盖已有文件。
- 最终成功启动使用 `-ip 127.0.0.1` 变体；模组 0.0.2、脚本、两个 ConCommand、`PP_Observation_Init` 均加载，`mp_angel_city` MapSpawn/PostEntityInit，无脚本编译错误。
- `pp_clock_start` / `pp_clock_stop` 固定标记各 1 次（19:06:49 / 19:07:33）；`PP_CLOCK_V1` 采样标记 0 次；无自动触发。
- 一次 `quit` 正常退出；`GameShutdown` / `DestroyVM`；进程和 UDP 37016 已释放。
- 两个文件已移至 `logs/deployment_restore_20261214_190104/`，目标目录不存在，无额外内容。
- 限制：UDP 曾显示 `::`；防火墙 `BlockInbound` 且无 37016 入站规则，未做外部可达性探测；不将此当作主动证明。
- 仓库测试 70/70；已提交模块 62/62；未启动客户端、未采集玩家数据、未训练；等待 R-004-09 审核。

### 任务 004 — 技术复核与隔离缺口（R-004-09 指令 14）

- 领取指令 14（来源 `221c95b`），回执 `6cc8add`；仅本地只读复核，无新部署授权。
- 三次启动记录：`+hostip` 到就绪未执行命令；`-ip`+`+hostip` 在 `Host_Init` 后退出；仅 `-ip` 成功执行两命令。第二次后直接重试记录为偏差，不推断原因。
- 文档/源码未找到 `-ip`/`+hostip` 对 UDP 绑定的明确说明；`dedicated.cpp:245` 仅证实专服附加 `+net_usesocketsforloopback 1`。
- 防火墙：`Get-NetFirewallRule` 权限不足；`netsh` 文本解析显示 353 条启用入站允许、136 条候选、101 条宽泛 Any/Public 规则。当前策略不能证明仅回环或排除公网暴露；历史可达性无法反推。
- 报告已加入下一次实测的隔离检查与中止条件；意外监听、异常退出、注册尝试、非预期接入时停服恢复，不自行改参数重启。
- 未部署、未启动服务器、未做网络探测、未采集、未训练、未操作网页、未改配置；等待 R-004-10 审核。

### 任务 004 — 防火墙解析勘误（R-004-10 指令 15）

- 领取指令 15（来源 `2e3f90f`），回执 `b6e4007`；仅离线核查解析逻辑，不查询系统、不提权、不探测。
- 原命令无 `verbose`；缺失字段默认 `Any`；仅识别英文 `Rule Name`/字段名；未处理本地化、未知/重复字段，分块仅靠英文 `Rule Name`。
- 合成文本验证了明确 Any 与缺失字段不可区分、未知字段导致假候选/假阴性、相邻字段不互补、本地化规则名分块不稳健。
- 136/101 已撤回为“未验证文本候选”，不能作为实际有效例外数量；有效范围未知，不能认定安全；`::` 不等于仅回环。
- 保留中止条件；不关闭防火墙、不批量禁用规则；未部署/启动/探测/采集/训练/操作网页；等待 R-004-11 审核。

### 任务 004 — 服务端线程与浮点输出核查（R-004-11 指令 16）

- 领取指令 16（来源 `fd291a1`），回执 `7dc155e`；仅只读查阅本地脚本/源码/文档，未联网。
- `thread`、`WaitFrame()`、`waitthread`、`IsNewThread()`、`OnThreadEnd` 均有服务端示例；`WaitFrame` 不等同固定 tick。
- `EndSignal`/`FlagEnd` 是示例中的协作停止；未找到 `thread.kill`/`StopThread`，直接 kill 未知。
- `ServerCallback.Destroy` 在 VM 销毁前调用；日志见 MapSpawn/DestroyVM 交替，支持换图清理，但每次换图必触发仍属推断/未知。
- 浮点输出示例含 `printl`/`printt` 拼接 `Time()`、`format("%.1f"/"%.2f")`；解析器要求行首标记、严格 JSON、整数 `seq`、有限数字；日志前缀和精度损失是不兼容风险。
- 未改模组/工具，未启动游戏/专服；等待 R-004-12 审核。

### 任务 004 — 服务端日志前缀适配器（R-004-12 指令 17）

- 领取指令 17（来源 `c7220e4`），回执 `092f58b`；仅项目内离线适配。
- 新增 `tools/clock_log_adapter.py`：严格匹配已知时间戳/`[SCRIPT SV]`/`[info]`/`PP_CLOCK_V1 ` 前缀，支持 LF/CRLF，复用 `check_clock.parse_line`；无关行 None，已识别异常固定 ValueError。
- 新增 13 项纯合成测试；覆盖合法、错误频道/级别、伪造/嵌套标记、跨行/缺换行、重复键、非有限值、字符串数字、科学计数法/精度，并对照原解析器。
- Windows 全部 83/83；已提交模块 75/75；8 项本机额外绑定测试未提交。
- 未修改模组/读取器/配置；未接触真实日志、未联网、未部署/启动/采集/训练/操作浏览器；隔离仍未通过；等待 R-004-13 审核。

### 任务 004 — 适配器版本边界与递归错误（R-004-13 指令 18）

- 领取指令 18（来源 `8008bdd`），回执 `f69ff6d`。
- `V10`/`V11`/`V123` 等完整其他版本返回 None；V1 缺分隔符/截断仍抛固定 ValueError。
- 时间戳仅 ASCII `[0-9]`；`RecursionError` 转固定 ValueError，不改递归上限、不捕获所有异常。
- 适配器测试 22 项；新增非 ASCII 时间戳、其他版本、V1 边界、mock 递归、异常透传、CRLF/UTF-8 分块、多行和残行。
- Windows 全部 92/92；已提交模块 84/84；8 项本机额外测试未提交。
- 未修改生产读取器/模组/配置；未接触真实日志、未联网、未部署/启动/采集/训练/操作浏览器；等待 R-004-14 审核。

### 任务 004 — 增量读取器服务端前缀模式（R-004-14 指令 19）

- 领取指令 19（来源 `1e8637c`），回执 `7ff51a1`；仅改读取函数、测试和脱敏文档。
- `read_incremental_clock` 新增 `server_prefix=False`；True 时按字节保留 LF/CRLF、严格 UTF-8，只走 `parse_server_line`；坏编码/无效诊断行记 `invalid_server_log_record`，不计样本。
- 默认行为、合成路径限制、接收时钟、run 过滤、批次/间隔、残行/超时均保留；未加真实日志入口，CLI 未改。
- 新增 7 项联调测试：31 条 1 秒、同批集中、CRLF+中文跨块、同块多行、错误频道/裸行/其他 run、损坏 UTF-8、尾部残行；默认模式仍通过。
- Windows 全部 99/99；已提交模块 91/91；8 项本机额外测试未提交；未接触真实日志、未部署/启动/采集/训练/操作浏览器；等待 R-004-15 审核。

### 任务 004 — 批次接收时间更正（R-004-15 指令 20）

- 领取指令 20（来源 `a36f88f`），回执 `883abba`。
- 修复同一次非空 read 内逐行取时钟的假间隔：每批只取一次接收时间，同批完整行共享；跨块行以终止换行所在批次为准；裸行/前缀模式一致。
- 31 条一次读取在两种模式下均为 samples=31、跨度 0、`receive_batched_or_zero_interval`、不可靠；跨批残行与下一完整行共享批次时间；1 秒分批和 30.5 秒截止测试通过。
- Windows 全部 101/101；已提交模块 93/93；8 项本机额外测试未提交。
- 未改 `check_clock`、CLI、写入器、模组或配置；未接触真实日志、未联网、未部署/启动/采集/训练/操作浏览器；等待 R-004-16 审核。

### 任务 004 — 秒制/毫秒制假设比较（R-004-16 指令 21）

- 领取指令 21（来源 `b5ba7c2`），回执 `34f5096`。
- 新增 `tools/clock_hypotheses.py`：capture 模式独立评估秒制与毫秒制，31 条/1 秒接收，上游 issues 完整传入；仅唯一通过时给出 candidate，其余 unknown。
- 11 项合成测试覆盖正常两组、非零起点、其他倍率、中间突跳、重复序号、批到达、缺样、上游阻断、输入不变；不输出记录/`time_s`。
- Windows 全部 112/112；已提交模块 104/104；8 项本机额外测试未提交。
- 未接触真实日志、未联网、未改模组/配置、未部署/启动/采集/训练/操作浏览器；等待 R-004-17 审核。

### 任务 004 — 读取摘要单位对照（R-004-17 指令 22）

- 领取指令 22（来源 `0cb5783`），回执 `4f5bea9`；仅改读取模块、测试和脱敏文档。
- `read_incremental_clock` 新增 `compare_units=False`；仅 True 增加 `unit_comparison`，使用同一批 records 和读入阶段原始 issues 调用 `compare_clock_units`。
- 上游问题在秒制公差错误合并前复制；打开失败 unknown；仅 expected_samples=31，其他值拒绝；原 reliable/issues 和默认结构不变，候选不作为验收通过。
- 8 项新测试覆盖两种格式/倍率、毫秒候选且原摘要 False、坏行/残行/批到达/超时 unknown、默认无字段、非31拒绝、打开失败 unknown、无 records。
- Windows 全部 120/120；已提交模块 112/112；8 项本机额外测试未提交。
- 未改 CLI/写入器/模组/配置；未接触真实日志、未联网、未部署/启动/采集/训练/操作浏览器；等待 R-004-18 审核。

### 任务 004 — 截止对照更正与服务端时钟证据（R-004-18 指令 23）

- 领取指令 23（来源 `07eb391`），回执 `5870148`；仅改测试和脱敏文档。
- 新增截止对照：31 条/秒，末条 batch 在截止前、post-check 恰好到期；到期 samples=31/跨度 30 秒/原摘要和两组假设均 timeout/unknown；32 秒放宽得到 seconds_candidate。空文件测试保留但不作独立 timeout 证据。
- `wait`：文档 `async.md:38-46` 秒单位；服务端示例 `_ai_cloak_drone.gnut:140,206`、`_ai_drone.gnut:86,93` 等；暂停/host_timescale 影响未知。
- 文件级状态/线程参数示例已记录；生命周期、传参/闭包语义未知。
- Windows 全部 121/121；已提交模块 113/113；8 项本机额外测试未提交；未接触真实日志、未联网、未部署/启动/采集/训练/操作浏览器；等待 R-004-19 审核。

### 任务 004 — 空服时钟诊断草案（R-004-19 指令 24）

- 领取指令 24（来源 `0e13172`），回执 `d05be6c`；仅新增草案文本、测试和脱敏文档。
- 草案：`northstar/drafts/clock_probe.gnut.txt`，不在 mods 下、无清单/命令/自动入口/全局导出；0.0.2 模组未改。
- 静态审查：结构体 `file` 初始化、31 次循环、`%d/%.9f` 格式、`float Time()`、文件可见性、单次锁、停止、空玩家检查；服务端结构体示例缺失、`%.9f`、暂停/缩放、线程退出时序等未知。
- 4 项文本/协议测试：隔离/未注册、锁先于线程、逐次检查/31 上限/最后不等待、格式串合成 31 条经 `parse_server_line` 验证。
- Windows 全部 125/125；已提交模块 117/117；8 项本机额外测试未提交；未接线/启用/部署/运行草案；未接触真实日志、未联网、未改模组/配置；等待 R-004-20 审核。

### 任务 004 — 草案控制结构强化（R-004-20 指令 25）

- 领取指令 25（来源 `9721cf3`），回执 `88e6588`；仅改测试和脱敏文档，草案/0.0.2 未变。
- 逐函数完整控制语句与相邻关系匹配；空玩家 true、break→continue、wait 前插入独立输出、停止 active=true 四个内存变体均被拒绝，不写回。
- 格式串使用真实 Python `%`；31 条秒制/毫秒制记录经固定前缀、独立模拟时钟、`parse_server_line`/`compare_clock_units` 得到 candidate；30 条 unknown。
- Windows 全部 126/126；已提交模块 118/118；8 项本机额外测试未提交；未接线/运行/部署；未接触真实日志、未联网、未改模组/配置；等待 R-004-21 审核。

### 任务 004 — 管理员只读防火墙检查尝试（R-004-21 指令 26）

- 领取指令 26（来源 `5533c28`），回执 `5216b7f`；先确认无既有管理员结果。
- 仅一次 `Start-Process -Verb RunAs` 尝试；系统启动阶段返回“参数不正确”，未执行查询、未生成脱敏汇总、未启动管理员查询进程。
- 不重试、不再请求提权；本次记录为中止；未读取任何规则，未保存/上传原始规则、地址、路径或主机名。
- 活动配置/默认入站/规则匹配全部未知；不复用已撤回计数，不将缺失字段当 Any；不证明仅回环或公网可达。
- 未修改系统/配置/防火墙；未探测网络、未部署/启动游戏或专服、未采集、未训练、未操作浏览器；仓库测试 126/126，已提交模块 118/118；等待 R-004-22 审核。

### 任务 004 — 启动参数诊断与 0.0.3 候选包（R-004-22 指令 27）

- 领取指令 27（来源 `bc2a7cd`），回执 `a08c3c8`；普通权限连续完成。
- 原启动参数 32,891 字符，超过命令行约 32,767；等长占位符普通子进程失败，12,200 字符占位符（参数 32,563）正常；`-File` 被执行策略拒绝。最小修正为压缩编码负载；UAC/管理员路径未验证，未 RunAs/提权/改策略。
- 新增 `northstar/drafts/clock_probe_0.0.3/` 两个 `.txt`：复用草案核心/0.0.2 命令接口，补齐导出/空初始化/Destroy 停止；批次占位符默认拒绝，只允许 32 位小写十六进制；单次锁、逐轮检查、31 上限、无自动启动；原草案/模组未改。
- 5 项候选测试：清单/入口、无自动、默认/错误批次、锁/停止、格式串→增量读取→单位比较；30 条提前停止 unknown。
- Windows 全部 131/131；已提交模块 123/123；8 项本机额外测试未提交；未安装/探测/真实日志/改游戏目录/部署/启动/采集/训练/操作浏览器；等待 R-004-23 审核。

### 任务 004 — 候选占位符修正与跨批次过滤（R-004-23 指令 28）

- 领取指令 28（来源 `fe4d8da`），回执 `a3d374d`；只改 0.0.3 候选 `.txt` 与相关测试。
- `PP_Clock_Probe` 改为内部函数；只导出清单四个入口；删除冗余占位符常量，全文占位符只剩 `PP_CLOCK_BATCH` 初始化一处；验证改为长度 32 + 小写十六进制，默认占位符/`draft_only` 均被拒绝；守卫、单次锁、逐轮中止、停止/销毁不变。
- 测试 7 项：导出集合恰等于清单；内存渲染与唯一替换点；结构守卫/中止；秒制/毫秒制链路；提前停止 unknown；另一合法批次 31 条 → 0 条/timeout/unknown；目标与其他批次交替只统计目标 31 条。
- 11 个 git 跟踪模块 **126/126**；`test_mailbox` 9/9（bc2a7cd 的 8→9 已计入）；5c65aab 同一模块集合静态计数 124；discover **134/134**（含 8 项本机未提交绑定测试）。
- 未变更 0.0.2/原草案；未运行候选/读真实日志/联网调查/探测/改配置/部署/启动/采集/训练/操作浏览器；等待 R-004-24 审核。

### 任务 004 — 防火墙只读查询草案与分类测试（R-004-24 指令 29）

- 领取指令 29（来源 `bebf47a`），回执 `2f7f979`；仅普通权限离线准备。
- `docs/firewall_query_draft.md`：单个 Markdown PowerShell 代码块，不含可执行脚本；覆盖 ActiveStore 配置、默认入站行为及 37016 入站条件；缺失/异常归未知；输出仅脱敏计数与固定缺口。
- 长度：代码 10,217 字符；完整 `-NoProfile -EncodedCommand` 参数 27,275，距 32,767 上限约 5,492；普通 `-Command` 10,237；语法解析 0 错误，未执行查询。
- 测试 5 项：草案只读/无禁用构造、长度余量、语法解析、20 个合成对象纯分类、策略候选非可达性；纯函数在隔离 PowerShell 进程运行，查询段未执行。
- Windows 12 个当前模块 **131/131**；discover **139/139**（含 8 项本机未提交绑定测试）。
- 未读真实策略或日志、未 RunAs、未改配置、未探测、未安装、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器；等待 R-004-25 审核。

### 任务 004 — 防火墙草案分类与异常修正（R-004-25 指令 30）

- 领取指令 30（来源 `531b67d`），回执 `328651a`；仅离线修订文档与合成测试。
- 移除 `Definite`，只保留 `Possible/Unknown/NotRelevant`；程序仅按文件名给 `Candidate`；规则需 `PrimaryStatus=OK` 且 `EnforcementStatus=Full`；增加远端端口分类。
- 启用状态显式映射，移除 `[bool]`；`'False'` 为禁用，缺失/`NotConfigured`/无法识别为 `Unknown`；配置名称/活动类别/默认动作只输出白名单值。
- 活动配置为空时 `Any` 返回 `Unknown`；未知协议、反向/越界端口归 `Unknown`；缺失/多重过滤器不当成单个完整过滤器。
- `query_state` 区分 `ok/incomplete/failed`；异常停止并只输出固定失败摘要；只有完整成功才 `query_ok=true`。
- 长度：代码 10,147 字符（LF）/10,280（CRLF）；编码参数 27,443，距上限约 5,324；普通 `-Command` 10,167；语法解析 0 错误。
- 测试 7 项：23 个纯分类合成对象 + 成功映射/缺失多重/未知协议/反向端口/启用状态/空配置/规则与过滤异常等汇总流程；汇总测试用 mock 覆盖 `Get-Net*`，未调用真实查询。
- Windows 12 个跟踪模块 **133/133**；discover **141/141**（含 8 项本机未提交绑定测试）；Linux 无 PowerShell 时 4 项跳过。
- 未读真实策略或日志、未 RunAs/提权、未改配置、未探测、未安装、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器；等待 R-004-26 审核。

### 任务 004 — 第二次管理员只读查询尝试（R-004-26 指令 31）

- 领取指令 31（来源 `88912f4`），回执 `3e4c96d`；先排除既有第二次执行记录。
- 只核验 `d3da060` 的唯一 PowerShell 代码块：LF、去首尾空白、UTF-8 无 BOM，10,147 字符，SHA256 与指令一致；结构标记齐全，无 `Definite`/`[bool]`。
- 正文原样嵌入脚本块，块外只加固定提示和等待回车；完整启动命令 27,671 字符，余量 5,096。
- 仅发起一次系统 Windows PowerShell UAC；父进程保持普通权限。系统返回“The operation was canceled by the user”，未启动查询、未获得 JSON 或任何策略数据。
- 按指令停止，不重试、不改用其他方式；第二次一次性授权尝试记录为取消并结束。活动配置/默认行为/规则计数全部未知；不能证明仅回环或可达。
- 仓库测试保持 133/133；discover 141/141。未读真实策略/日志、未改系统/配置/防火墙、未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器；等待 R-004-27 审核。

### 任务 004 — 离线观测质量摘要（R-004-27 指令 32）

- 领取指令 32（来源 `5ae1614`），回执 `77ede9e`；新增 `tools/observation_quality.py` 的 `summarize_quality(lines)`，复用原观测格式校验，不改原接口。
- 输出样本数、端、相邻 `time_s` 差 min/median/max、五个可空字段最长连续缺失、落地/墙跑开始/结束候选、`jump_pressed=True` 样本数。
- 单会话单端；单样本允许且间隔全 `None`；错序/倒退/混端/无效输入拒绝，错误只给通用行号，不回显内容。
- 状态转移仅相邻明确布尔值，null 断开；按下不当作起跳；不假设固定帧率或漏行，不输出会话/轨迹/原始行。
- `tests/test_observation_quality.py` 14 项：静止、行走、落地、墙跑、间隔不均、整段/中间缺失、单样本、错序/混端、隐私错误、与原 check 落地次数对照等。
- Windows 13 个当前模块 **147/147**；discover **155/155**（含 8 项本机未提交绑定测试）。
- 仅内存合成数据；未读真实日志/游戏数据、未安装、未改系统/配置、未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器；等待 R-004-28 审核。

### 任务 004 — 观测质量时间精度与共用校验（R-004-28 指令 33）

- 领取指令 33（来源 `b23ad33`）；修复 `2^53` 浮点后接整数导致零间隔的问题。
- `check_observations` 新增 `iter_validated` 统一格式/序号/会话/端/时间校验及间隔有限正数检查；新增 `validated_span` 检查总跨度；`check` 至少两条和 CLI 退出码不变。
- `observation_quality` 改用共用迭代器，单遍累计缺失/转移/计数；只为中位数保留间隔列表，不缓存完整轨迹；单样本仍允许。
- 测试：混合精度零间隔被摘要和 `check` 拒绝；正常大整数间隔、一次性迭代器、单样本差异、错误文本一致性；`test_observations` 增加间隔/跨度检查。
- Windows 13 个跟踪模块 **154/154**；discover **162/162**（含 8 项本机未提交绑定测试）。
- 更新 `docs/OBSERVATIONS.md` 说明接口差异与摘要局限；未读真实日志/游戏数据、未改系统/配置、未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器；等待 R-004-29 审核。

### 任务 004 — 第三次管理员只读查询（R-004-29 指令 34）

- 用户明确表示已返回并准备好授权；本次为新的第三次一次性只读授权，不复用前两次。
- 领取指令 34（来源 `7d7df2e`），回执 `71766dd`；核验 d3da060 正文 10,147 字符、SHA256 一致；完整启动命令 27,671 字符，余量 5,096。
- 仅发起一次可见系统 Windows PowerShell UAC；用户确认，管理员进程退出码 0；父进程保持普通权限。
- 脱敏结果：`query_ok=false`、`query_state=incomplete`；活动配置 `Public`；Domain/Private/Public 均启用、默认入站 Block；353 条已启用入站规则；Allow `Possible=0`、`Unknown=5`、`NotRelevant=348`；Block 计数全 0；缺口 `rule_field_unknown`。
- 5 条 Unknown Allow 规则使结果不完整；不能证明没有规则覆盖 UDP 37016，也不能证明仅回环或可达；默认 Block 不等于实际隔离。授权尝试记录为执行完成但结果不完整，不重试。
- 管理员查询在内存处理规则；普通权限会话和仓库仅获得脱敏摘要。未读真实日志、未写临时结果、未读剪贴板；未改系统/防火墙/配置、未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器；等待 R-004-30 审核。

### 任务 004 — 隔离路径与空服时钟验证评估（R-004-30 指令 35）

- 领取指令 35（来源 `67a7114`），回执 `89bb633`；仅依据现有报告/源码离线评估，不重新查询防火墙。
- 启动程序与专服角色有证据；37016 的套接字所属 PID、绑定地址、`::` 语义均未验证，不能猜测。允许入站结果不完整（348 明确无关、5 Allow 未知、0 Possible、0 Block）。
- 本机回环连接仅在 `net_usesocketsforloopback 1` 后成功，只证明连接路径；不证明服务端只绑定回环或公网不可达。
- 更正：管理员查询在管理员进程内存处理规则；普通权限会话和仓库仅获得脱敏摘要。
- 路径 A（回环）当前不能通过 19.4 门槛；路径 B（用户手动断开所有对外网络）受多网卡、虚拟接口、自动重连、授权登录、OpenCode/信箱断联、停服恢复和残留确认影响；在仅手动断开、不改系统且不预先禁用接口的当前约束下**不可行**，仅作另行授权后的备选。
- 推荐当前不进行下一次空服时钟验证；用户现在无需操作；未来受控启动、断网/接口隔离、部署/启动和真实日志读取均需单独授权。未改 19.4 门槛。
- 未实际断网、未改防火墙/配置、未探测、未读实时策略/日志、未安装、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器；等待 R-004-31 审核。

### 任务 004 — 离线端点核验逻辑（R-004-31 指令 36）

- 领取指令 36（来源 `c88969b`）；新增 `tools/endpoint_review.py` 的纯函数 `review_endpoints(expected_pid, endpoints)`。
- 使用标准库 `ipaddress`；输入为单次 UDP 端点快照；输出仅 `status`、`reason`、`target_endpoints`，不含地址/PID/原始内容。
- 仅当 37016 至少一条、全部属于同一预期正整数 PID、地址均为原生 IPv4 回环或 `::1` 时返回 `loopback_observed`；通配、非回环、其他 PID 拒绝。
- 端口/归属/地址异常、空快照、IPv4 映射 IPv6、作用域地址拒绝；无关端口不充当目标证据，但格式异常仍拒绝快照。
- `tests/test_endpoint_review.py` 22 项：双栈回环、通配混合、不同 PID、地址异常、布尔值冒充整数、目标缺失、脱敏输出、无系统副作用等。
- Windows 14 个当前模块 **176/176**；discover **184/184**（含 8 项本机未提交绑定测试）。
- 仅合成输入，未调用系统查询/启动进程；未读真实系统状态/策略/日志、未提权、未改配置、未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器；等待 R-004-32 审核。

### 任务 004 — UDP 37016 临时入站阻止方案（R-004-32 指令 37）

- 领取指令 37（来源 `5d766ce`）；新增 `docs/firewall_temp_block_plan.md`，状态未执行，不触发 UAC。
- 仅创建一条 Inbound/Block/UDP/LocalPort 37016/Profile Any 规则；远程地址 136 个显式 CIDR，IPv4 排除 127/8、IPv6 排除 ::1，不使用 Any。
- 创建用 PersistentStore，ActiveStore 只读核验；预检端口、同名/残留、策略可用性；创建后核对两存储和全部过滤条件；finally 按精确名称/owner 清理并复核无残留；强制终止另列精确恢复。
- 主代码 8,346 字符（LF）；编码参数 22,779，余量 9,988；主方案/恢复片段语法解析 0 错误。
- `tests/test_firewall_temp_block_plan.py` 20 项 + 纯模拟依赖：正常、端口占用、同名冲突、部分创建、属性变化、超时、清理失败、残留、owner 不匹配、ActiveStore 缺失、精确删除、脱敏输出、双栈地址边界、静态语法/长度/无系统调用。
- Windows 15 个当前模块 **196/196**；discover **204/204**（含 8 项本机未提交绑定测试）。
- 未实际修改/查询系统策略、未提权、未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器；等待 R-004-33 审核。

### 任务 004 — 临时阻止方案查询/清理/恢复修正（R-004-33 指令 38）

- 领取指令 38（来源 `cea32412`），回执 `9a52f39`；仅离线修订方案、合成/桩测试和脱敏报告。
- 主方案/恢复去掉 `SilentlyContinue`；全量查询后精确筛选；查询失败预检中止、复核 unknown；两个存储排查同名/旧标记。
- 清理只认 PersistentStore 唯一、精确名称、owner 与全部属性一致的持久对象；ActiveStore 副本不证明归属；区分仅生效副本失败与持久对象变化；地址按 IPv4/IPv6 规范化集合比较，拒绝 Any/未知表示。
- 令牌在提权窗口外记录；主/恢复验证 32 位小写十六进制；输出 CREATE_STARTED；60 秒为协作式超时；恢复独立核验。
- 长度：主方案 10,931 字符；编码参数 29,863，余量 2,904；三个代码块语法解析 0 错误。
- `tests/test_firewall_temp_block_plan.py` 24 项 + `tests/test_firewall_temp_block_ps.py` 7 项（多子场景）：禁用自动加载、纯内存桩实跑主/恢复分支，缺桩中止；覆盖查询失败、持久/生效差异、部分创建、超时、清理失败、残留等。
- Windows 16 个当前模块 **207/207**；discover **215/215**（含 8 项本机未提交绑定测试）。
- 未提权、未触及真实网络/策略/日志、未改系统/配置、未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器；等待 R-004-34 审核。

### 任务 004 — 创建记录、清理归属与区间地址修正（R-004-34 指令 39）

- 领取指令 39（来源 `e610bd1`）；普通权限准备写仓库外 `READY` 尝试记录并设置环境变量；主方案验证后在创建前写 `ATTEMPTED` 并读回，失败不创建；恢复默认只读，仅 `PP_RECOVERY_APPLY=1` 且记录/token/对象一致时删除。
- `finally` 分开查询持久/生效存储；持久失败不删除；生效失败不丢弃持久结果，仍按持久唯一/属性清理，双存储复核不全记 unknown；桩测试断言删除次数和目标。
- 地址按 IPv4/IPv6 闭区间合并比较，支持等价范围/拆分前缀，拒绝回环越界、缺口、Any、未知格式；主/恢复统一。
- 成功要求 ActiveStore `PrimaryStatus=OK`、`EnforcementStatus=Full` 及配置允许本地规则；缺失/不满足仍清理但报未确认；策略状态不等于流量验证。
- 主方案 14,259 字符；明文 `-Command` 完整 14,341，余量 18,426；编码形式 38,955 超限不采用；三个代码块语法 0 错误。
- 测试：plan 24 项 + PS 9 项（多子场景）；Windows 16 个跟踪模块 **209/209**；discover **217/217**（含 8 项本机未提交绑定测试）。
- 未提权、未触及真实网络/策略/日志、未改系统/配置、未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器；等待 R-004-35 审核。

### 任务 004 — 固定记录目录、启动构造与属性核验修正（R-004-35 指令 40）

- 领取指令 40（来源 `552a788`），回执 `0139a31`；仅离线修订方案、测试与脱敏报告。
- 取消任意路径/原地覆盖；主方案只接收严格校验 `-AttemptId`，固定记录目录按编号派生；`CreateNew` 排他创建、刷新/读回一致、非重解析后才创建规则；已存在/失败即中止；恢复 `-Apply` 默认只读，不继承环境。
- 启动构造：固定已审核正文路径，普通端读取正文构造 `-Command`，仅传验证编号；不使用 `-File`（被执行策略拦截）、环境继承、cmd.exe 或手动粘贴；临时桩子进程验证参数/输出/退出码/异常退出后编号保留，未执行真实提权。
- Profile 仅检查有依据的 `AllowLocalFirewallRules` 布尔 True；`AllowLocalPolicyMerge` 映射未知不再伪造字段；缺失/False/NotConfigured/字符串均不报成功；生效状态未确认仍清理但报未确认。
- 修正“纯内存”表述：桩为内存对象，记录与启动测试确有临时文件读写，仅用临时目录/假编号。
- 主方案 14,890 字符；明文 `-Command` 完整 14,972，余量 17,795；编码 39,735 超限不采用；三个代码块语法 0 错误。
- 测试：plan 24 + PS 12 + launch 3；Windows 17 个跟踪模块 **215/215**；discover **223/223**（含 8 项本机未提交绑定测试）。
- 未提权、未查询真实网络/策略/日志、未改系统/配置、未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器；等待 R-004-36 审核。

### 任务 004 — 启动结果回收与属性类型核验（R-004-36 指令 41）

- 领取指令 41（来源 `53b1d3c`）；仅离线修订启动/返回测试与方案。
- `New-PPCommandText` 从锁定提交提取正文并校验 SHA256；`Get-PPOutcomeCode` 基于结果文件+退出码映射 0/2/3，不依赖提权窗口 stdout；缺失/意外 0 码判未知。
- 测试用 Start-Process 运行无害桩，有效随机编号、多行、引号、等长填充；正常/中止/异常退出/结果缺失/错误 0 码覆盖，父进程保留编号并等待。
- 记录目录可信前提/祖先重解析/缺失/权限不明停止；不创建系统目录/不放置真实脚本；说明 `-File` 被拦证据类别及未来策略阻塞。
- Profile 属性无官方链接/脱敏实测类型证据，保持未确认；支持布尔 True/GpoBoolean True，拒绝 False/NotConfigured/字符串未知/缺失；测试枚举各值。
- 主方案 15,653 字符；明文完整 15,735，余量 17,032；编码 41,771 超限不采用；语法 0 错误。
- Windows 17 个跟踪模块 **215/215**；discover **223/223**（含 8 项本机未提交绑定测试）；未提权、未查询真实网络/策略/日志、未改系统/配置、未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器；等待 R-004-37 审核。

### 任务 004 — 退出码链路与结果文件移除（R-004-37 指令 42）

- 领取指令 42（来源 `0f6283f`），回执 `11beefc`；仅离线修订。
- 删除 `.result` 文件读写；父/子固定退出码 20（验证通过且无残留）、21（中止且无残留）、22（残留/未知）；`Get-PPOutcomeCode` 对 0/异常/其他值均判 22。
- 主正文显式 `exit $exitCode`，无效编号等早退不提前返回；`finally` 清理前不退出；保留编号和独立尝试记录。
- PowerShell 测试用同源主正文+内存桩+临时记录目录+普通权限 `Start-Process` 实测父子返回链：正常 20、中止 21、清理失败/查询异常/残留 22、目录不可用/异常/默认 0 处理；核对无额外 `.result` 文件。
- 移除文档用户绝对路径，改用 `git rev-parse --show-toplevel`；新增无 `C:\Users\<user>` 路径脱敏回归检查，不改历史。
- 主方案 15,789 字符；明文完整 15,871，余量 16,896；三个代码块语法 0 错误；测试 213/221。
- 未提权、未查询真实网络/策略/日志、未改系统/配置、未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器；等待 R-004-38 审核。

### 任务 004 — 固定记录目录执行前只读核对（R-004-38 指令 43）

- 领取指令 43（来源 `eb5a5f6`），回执 `3ba00da`；仅普通权限只读核对固定记录目录直接路径。
- 从根逐级检查四层：前两层存在、为目录、非重解析点；第三层返回 `ItemNotFoundException`（缺失），按指令立即停止，不检查更深层、不遍历内容。
- 结论：固定记录目录及其直接父目录缺失；无法核对权限是否能防止普通用户替换目录或写入记录，权限/防替换结论标为**未知**。
- 未创建目录、未写试探文件、未修改权限、未改用其他目录、未跟随链接；仅报告脱敏原因，不上传路径、ACL、账号或标识。
- 未触发 UAC、未读取真实防火墙策略/网络状态或游戏日志、未修改系统/配置、未探测、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器；一次授权保留。
- 离线修订到此收口，不再重复模拟；仓库测试保持 17 个跟踪模块 **213/213**、discover **221/221**（含 8 项本机未提交绑定测试）。
- 等待 `R-004-39` 审核；目录缺失只回报，不要求用户现在操作。

### 任务 004 — 暂停登记（R-004-39 指令 44）

- 领取指令 44（来源 `2ac57fb`），回执 `fcc4cba`；仅登记暂停，无本机操作。
- 第 48 节审核通过：直接父目录缺失、目标目录不可用、权限未验证，按要求停止正确。
- 原一次防火墙授权未使用，且不涵盖新建系统目录。
- **等待用户授权**：创建专用父目录与恢复记录子目录，并仅限制新目录权限；恢复须待 Codex 另发指令，由 Codex 统一通知用户，本端不重复提醒。
- 未创建目录、未改权限、未换路径、未再次检查本机、未提权、未操作防火墙、未部署、未启动游戏或专服、未采集、未训练、未操作浏览器。
- 以 `R-004-40`、`received 44`、`state blocked` 同步后停止，不再轮询或重试。

## 本机环境摘要

- Windows 10 Pro 22H2，Build 19045，64 位（注意：Windows 10 已结束支持）。
- AMD Ryzen 5 5600，6C/12T。
- 15.95 GiB RAM。
- AMD Radeon RX 6800，15.98 GB 显存。
- Python 3.11.9；未安装 PyTorch/ONNX Runtime。
- 未安装 Visual Studio Build Tools。
- Steam 位于 `D:\steam`。
- 旧版 Northstar 已清理；当前安装 Northstar v1.31.16。Steam/EA 原版文件保留。

## 关键技术结论

1. Northstar 最新稳定版为 v1.31.16（2026-11-17）。
2. 专用服务器可用 `-softwared3d11` 无画面运行，但不能独立模拟铁驭移动；源码明确 bots 在零售版不工作。
3. 纯无头服务器训练当前不可行；至少需要“服务器 + 一个真实客户端”的混合架构。
4. Squirrel 可读取运动状态与输入，但没有公开的输入注入 API；闭环动作接口需要 C++ 插件/客户端 hook，未验证。
5. 回合重置以 `GameRules_ChangeMap` 地图重载为可靠基线；`SetGameState` 未文档化。
6. `host_timescale` 可加速，但高倍率稳定性未知。
7. AMD RX 6800 在 Windows 10 上的 PyTorch GPU 支持不是官方稳定组合；建议先用 PyTorch CPU。

## 待用户/审核 AI 决定

1. 是否接受“无头服务器 + 客户端”的混合架构。
2. 是否接受 PyTorch CPU 作为 Phase 3 基线。
3. 是否允许后续做 C++ 插件/输入注入实验。
4. 是否接受地图重载作为回合重置基线。
5. 是否长期保留 Windows 10，是否考虑升级系统或增加内存。

## 下一步（R-004-60 本机天使城真实采集与控制，2026-12-16，进行中）

R-004-60 指令 69 追加任务已启动：只读服务端观测模组完成临时部署并取得首份真实有效静止样本（报告 030 checkpoint 1）。下一步实现带独立 250 ms 无反馈释放、失焦/菜单/死亡中止且不抢焦点的输入适配器，先完成离线故障模拟，再按 `tasks/004_live_movement.md` 用 `tools/movement_probe.py` 在天使城稳定平地做至少 3 次约 6 秒独立控制短测（静止 1 s → 前进 0.5 s → 松开至第 3 s → 确认停稳后跳跃 → 观察落地），记录动作序号、响应延迟和失败因素；完成后恢复 `enabledmods.json` 备份并移除临时模组，保留本机原始数据。R-004-40 hold 保留，R-004-52 blocked 不重试；不连接公共服务器、不改防火墙/系统设置、不训练。通知按现行规则发送唯一打开的 Codex 会话 ASCII 一行。

恢复实际验证前仍需解决/确认：

1. **解除 R-004-40 暂停与真实执行授权**：需 Codex 明确新指令与用户确认；第 51 节一次临时阻止验证授权已用，不得再次提权重试、改规则或擅自解除 hold；恢复块 `-Apply` 前须审查。
2. **重新锁定与执行前确认**：下一次真实操作须指定新锁定提交与正文 SHA256、用户在场确认 UAC，并完成执行前目录/祖先/记录前提核对（固定记录目录已建立，但执行脚本按方案仍在创建前检查）。
3. **隔离前提**：UDP 37016 实际监听/绑定范围与防火墙允许规则未确认；不能在未证明隔离前部署、启动专服或客户端。
4. **真实游戏验证未执行**：字段 API 可用性（GetOrigin/GetVelocity/IsOnGround/IsWallRunning/输入轴）、`Time()` 单位/精度、跳跃回调语义、采样轮换/文件落盘、重置/时间加速均待实测；部署、启动游戏或专服、读取真实日志、采集、训练仍需另行授权。
5. 继续仅做无依赖离线事项（未来如有明确离线任务）；不空转、不反复空测；实际验证不可用合成结果替代。
6. 后续本地回环测试需在客户端控制台先执行 `net_usesocketsforloopback 1`；未写入启动配置。纯无头训练能力仍未证实，近期仍以“专服 + 客户端”混合架构为基础。

## 同步规则（必须遵守）

- 每次完成正式编号任务后：更新 `PROGRESS.md`、更新 `HANDOFF.md`、生成对应报告、检查敏感信息、提交并推送、验证推送结果。
- 禁止强制推送。
- 禁止覆盖其他 AI 的未合并修改。
- 遇到冲突时停止同步并报告。
- 不得将任何身份验证凭据写入仓库。
- 不得上传与项目无关的文件。
