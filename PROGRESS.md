# Project Pilot 进展

[截至报告 056 的原始进展](history/2026-12-18/PROGRESS.md) · [全部历史卷](history/README.md)。按日期在末尾追加，详细数据仅在报告保存一份。

## 2026-12-19 · R-004-94 指令 111：60 s 独立限时与临时夹具还原演练（报告 073）

仅 Windows 离线：未启动游戏/专服/启动器、未部署、未输入、未训练、未安装/改系统、未触真实安装目录或日志/私密数据、未连接外部；保留 D-049/D-050/250ms/全部 holds 与原阻塞；067退出异常低优先级不专项；未改探针版本/0.1.2/V2/V3。

- 测试：要求七模块 `python -B -m unittest tests.test_observation_rate tests.test_maintenance tests.test_observation_freshness tests.test_client_probe_draft tests.test_client_probe_revision tests.test_client_probe_state_revision tests.test_client_probe_log_extract` **69/69**（退出0，内部0.070s/进程0.249s）；新增 `tests/test_client_probe_trial.py` **16/16**（0.210s/0.360s）；全部 **85/85**（0.260s/0.435s）。复核审核0061a73：提取器以`"".join(lines).count(TOKEN)!=1`检测拆行额外标记但仍只解析完整原行，30例两顺序拒绝；演练中跨CRLF拆分失败+成功送入监督器→summary_state rejected/outcome invalid_output/summary None/success false，混合失败不判成功。
- 新增 `tools/client_probe_trial.py`（commit080eb01，4d776fe补真实junction测试）：复用修正版 extract_summary/V3解析。`TrialSupervisor` 仅注入单调时钟+假进程接口request_console_quit/poll_exit；源码静态检查无subprocess/time.sleep/Popen/kill/terminate/os._exit/signal；构造时在准备前固定单一 deadline=start+DURATION_NS(60_000_000_000)，note_prepare/launch/go仅记相对偏移不重置。offer_output在now>=deadline/关闭后拒收计late_data_rejected；finish幂等，未确认退出时只request_console_quit一次+poll一次，失败/异常不重试（二次finish仍只1次；已提前退出0次）；退出未确认→probe_stop_unconfirmed true、risks=[probe_stop_unconfirmed]、manual_required true、outcome manual_unconfirmed_exit，即使summary complete true也不success。演练结果：成功(stage0/8/12s,data15s,finish15.5s)→success true/cleanup1/exit0/risks[]；准备20+10+5s剩25s，t59.9接受/59.95成功，另组t=60 GO/输出拒收expired deadline_exceeded late_data_rejected/deadline_expired；合法失败→probe_failed success false complete false；无输出(20s收尾退出0)→missing_output；t=60卡住忽略quit→manual_unconfirmed_exit、expired、issues deadline_expired/missing_output/exit_unconfirmed/probe_stop_unconfirmed、二次finish不重试；迟到（恰好60s/超期，先complete后late）→late拒收、success false、outcome deadline_exceeded（先前complete summary保留但被expired覆盖）；重复/失败后成功/成功后失败/跨CRLF拆行失败+成功→summary rejected/invalid_output/summary None/success false；退出无确认+complete汇总→manual_unconfirmed_exit risk；非零退出→manual_nonzero_exit manual true risk false；quit异常→console_quit_error+risk；提前已退出→cleanup0+可success。250ms：FEEDBACK_GUARD_NS=250_000_000仅独立保留，不参与60s期限，结果feedback_250ms_guard_applied=false；无输入静态演练不驱动输入250ms看门狗，输入/反馈250ms保护不放宽，不用客户端Time/帧数/工具超时/强杀替代。
- 临时夹具 `FixtureRehearsal`：仅接受全新空临时根（真实目录无reparse）；只读0.1.2模板（校验Version0.1.2/无ConCommands/ConVars/单脚本RunOn CLIENT&&MP&&!LOBBY/ClientCallback After/Destroy/__ROUND__恰一处含V3前缀），内存替换32位合成轮次，独占写暂存与模拟目标mod.json+mod/scripts/vscripts/pp_client_probe.gnut及LF hash_manifest.json(v1记bytes+sha256)；测试验证5文件哈希一致/输出含轮次无占位符/模板源SHA不变。拒绝已有目标目录或文件(sentinel保留无写入)、父路径/根reparse(patch)、真实Windows junction(_winapi.CreateJunction，夹具外目录未动)；_is_reparse Windows属性单测。零残留：restore(True,0)全树无链接/未知/缺失且期望字节含清单一致后，仅删5个已知文件+rmdir12个已知空目录，夹具根空，status restored_zero_residual/residual false/manual false/risk false。人工保留不删：exit_unconfirmed→manual_preserve exit_unconfirmed/manual true/residual true/risk probe_stop_unconfirmed/所有文件字节不变；exit_code2→exit_nonzero保留；改目标脚本→content_modified保留修改字节与暂存；新增未知文件→unexpected_content全部保留；改清单→manifest_modified保留；目标文件reparse→link_or_reparse保留。
- 与真实运行差异（报告§4）：假进程/注入钟非真实控制台/句柄退出码/067异常；夹具仅模拟路径字节，真实安装ACL/只读/同步/现有mod/enabledmods备份/真实日志格式/端口进程清理/归档移回未演练；实际客户端WaitFrame/4096余量/250ms输入反馈/真实日志适配/正常收尾端到端时效未验证；无Squirrel编译/加载/实机，无新授权。报告073（kind check, samples0, independent false, tests [85,85]）；按通知规范至多提醒一次。

## 2026-12-19 · R-004-93 指令 110：联调前检查与短测可行性（报告 072）

仅 Windows 离线：未启动游戏/专服/启动器、未部署、未输入、未训练、未安装/改系统、未读真实日志或私密数据、未连接公共服务；保留 D-049/D-050/250ms/全部 holds 与原阻塞；067 退出异常暂不专项，仍低优先级。

- 测试：要求六模块 `python -B -m unittest tests.test_observation_rate tests.test_maintenance tests.test_observation_freshness tests.test_client_probe_draft tests.test_client_probe_revision tests.test_client_probe_state_revision` **61/61**（退出0，内部0.065s/进程1.228s）；新增 `tests/test_client_probe_log_extract.py` **7/7**；全部 **68/68**（内部0.071s/进程2.263s）。沿用审核修正版未改：0.1.2 manifest LF459B `f7c53db0ef5d92ec7eea364c0d7a63c3e4699227d741a2e479cb8b744c3aa0e0`；脚本 LF11670B `23a59250e0803c44d9927270de9b0f7e1d1a64d0715812c9d13fb9d9ab182779`（CRLF工作12036B `1068c2f11a62...`）；V3解析器 LF13649B `0bf65e709ec5d13c5c7efa6a79fb8dfdac3ad35bd20bf4cf8cbbd84de7e4a2f8`（CRLF工作13978B `4538cefeccf7...`）；规范化与提交6ec33b9一致。
- 独立复现修正分支：WaitingForPlayers/PickLoadout各40次静止→未进正式、wait_stable0、detached false（新增continue）；Prematch登舰player1后Prematch或Playing换player2/无效→opening_identity_changed、sawDropship1、complete false；初始状态+Prematch船5+Playing船5+Playing脱离32静止→正常进入正式且201读200间隔complete=true、wait_wakes48、wait_stable32、四标志1；wait_wakes32完整被拒`not enough wakes for state sequence`、33接受。
- 新增 `tools/client_probe_log_extract.py`（commit 4b57882；只读stdin/测试内存/临时目录合成日志，不打开真实日志路径；完整换行ASCII≤1MiB、无NUL/孤立CR；逐行全扫描不只看末行；忽略无标记行，允许标记前合成前缀；拒绝V2/其他轮次/未知/拆分标记/同线多标记/多本轮候选/缺失/截断；唯一本轮候选交V3解析；不回显原始行/轮次）。7测试覆盖内存成功（前缀+尾随噪声/CRLF/首行）、临时目录合法失败complete=false、缺失/无换行/截断/空、重复/失败后成功/成功后失败、其他轮次/V2/同行双标记/跨换行汇总或标记/V4/先好后坏拒绝、非ASCII/NUL/孤立CR/超限/错轮次、CLI合法0/失败complete=false/拒绝2不回显。真实客户端日志格式未知；printt前缀/缓冲/颜色/折行/旧轮次残留限制已列；提取器只演练合成完整行。
- 可行性结论：离线准备通过，但**当前不直接启动实机短测（未就绪，需新授权并补齐收尾还原等）**。独立墙钟须外部主机单调钟（不得用客户端Time/唤醒数/日志到达/600s工具超时），D-048单轮≤60s硬期限；4096按更正：覆盖15s开场需平均唤醒周期≥15/4096≈3.66ms（平均频率≤273.07Hz），留32稳定理想上界≈270.93Hz未扣准备/离舰；按1唤醒≈1帧仅假设：60fps 68.3s（外部60s先到）、240fps17.1s扣32稳定后仅约1.9s余量、273fps15.0s无余量、300fps13.65s不足15s；帧率≠唤醒率，9-10Hz则4096>400s；不能保证覆盖，高/未知唤醒率安全wait_budget失败、低唤醒率外部墙钟先停，不拿帧数当墙钟。250ms保护保留不放宽：适用实时输入/反馈看门狗及已校准时钟间隔；本无输入短测不启用输入模块故输入250ms不驱动；客户端Time未校准不能做0.25s判定，V3仅本地唤醒/零停滞/外部墙钟；外部心跳/反馈仍须独立单调钟并保持250ms。正常收尾还原主要缺口：067自动quit有回显客户端未退出、宿主600s超时终止退出码未知，D-050暂不排查，无已验证客户端正常控制台退出+零残留闭环，不得依赖超时/强杀/菜单旧宏；未来新授权部署需备份恢复清单、目标不存在/无链接、哈希/进程/端口核对，本批未读游戏目录/未演练。其余未满足：无实机授权、0.1.2未编译/加载/运行Squirrel、客户端GetGameState/GetParent/IsDropship同步时序/字段可用性/printt格式可见/Destroy/Time单位/经典唯一环境/外部监督器未验证；调用频率≠状态更新率，不能证明约20Hz新状态，067服务端9.16Hz仍唯一实机基线。报告072（kind check, samples0, independent false, tests [68,68]）；按通知规范至多提醒一次。

## 2026-12-19 · R-004-92 指令 109：客户端开场/离舰状态门控与 V3 汇总校验（报告 071）

仅 Windows 离线验证/不可加载文本草案：未启动游戏、专服或启动器，未部署、未发送输入、未训练、未安装/改系统、未读真实日志或私密数据、未连接公共服务；保留 D-049、外部单调时钟与 250 ms 保护要求、全部 holds 及原阻塞；067 退出异常按 D-050 暂不排查。

- 测试：要求复测五模块 `python -B -m unittest tests.test_observation_rate tests.test_maintenance tests.test_observation_freshness tests.test_client_probe_draft tests.test_client_probe_revision` **45/45**（退出0，内部0.034s/进程0.208s）；新增 `tests/test_client_probe_state_revision.py` **13/13**；合并全部相关 **58/58**（内部0.068s/进程0.318s）。复核 070 原始跨度反例：V2 旧 `time_last=21.0` 与198正间隔×0.1上限19.8矛盾，新 `_check_span` 拒绝 `raw span incompatible with interval extrema`；修正20.8接受；45项复测通过。
- v1.31.16 证据（本机6文件与GitHub tag raw字节一致：cl_gamestate `a711102f38bb`、_classic_mp_dropship_intro `854192b4f4c9`、_classic_mp `8f87bcf43bde`、_gamestate_mp `7c1ea7bf02d6`、_utility_shared `58ab70867997`、_anim `85e9378c4caa`）：经典非FFA开场 `DROPSHIP_INTRO_LENGTH=15.0`（_classic_mp42-49/dropship34）；Prematch回调+放入运输舰（dropship44-48,50-72,125-145,147-183），FirstPersonSequence `player.SetParent(ent,...)`（_anim1174-1180）；等待15s→ClassicMP_OnIntroFinished→`intro finished!`+SetGameState(Playing)（dropship138-145、classic_mp97-101）；离舰 `ClearParent`+等待接地（dropship250-277，270/276-277）；SetGameState写server var gameState+signal（gamestate_mp147-155）；非classic直接Playing无Prematch（360-370,381-402）；回合/换边可再次Prematch（576-581,685-688）。客户端 `cl_gamestate85` 注册gameState回调、205-235 GetGameState switch含WaitingForPlayers/PickLoadout/Prematch/Playing、614-624状态回调、491-503 GetParent+IsDropship检查（原无IsValid，草案补上）；`IsDropship` 定义 `_utility_shared3561-3571`（CLIENT先IsNPC再GetClassName/GetSignifierName=="npc_dropship"）；`GetParent` Shared且客户端cl_gamestate500/cl_player143调用；`GetClassicMPMode` 仅服务端 `_classic_mp129-132`，未见客户端依据，未调用；经典限定由观测证据链实现并列同轨迹其他模式/唯一玩家环境无法完全排除限制。均为源码/文档证据，未实机。
- 新草案（保留0.1.0/0.1.1；`northstar/drafts/client_probe_0.1.2/` 仅 `.txt`、未部署、不在mods/无可加载目录；Version0.1.2、RunOn CLIENT&&MP&&!LOBBY、ClientCallback After/Destroy、无命令/ConVars/写）：只复用已核实客户端API并加 GetGameState/eGameState 比较/GetParent/IsDropship，严格先角色与父实体 IsValid 后调用 IsDropship；前缀 `PP_CLIENT_PROBE_V3 __ROUND__` 与V2互不认可。等待阶段4096唤醒上限，地图非天使城→map_mismatch；状态机：Prematch时若已sawPlaying→reentered_prematch否则sawPrematch；Playing未sawPlaying时须已sawPrematch（否则prematch_missing）与sawDropship（否则dropship_not_seen）后sawPlaying；WaitingForPlayers/PickLoadout仅初始允许，见Prematch/Playing→state_regressed；其他/-1→unknown_state。仅有效本地同视角存活普通铁驭进入父检查；Prematch父非空须IsValid（否则parent_invalid），IsDropship才置sawDropship，Prematch静止不计稳定；Playing父无效→parent_invalid，运输舰父且已sawDetached→reboarded，否则延迟离舰继续等待不计稳定；空/有效非运输舰才置sawDetached后计同实体、接地、速度<1、位移<=0.2连续32次稳定（中断清零）才进入正式段。正式段独立512唤醒上限/目标201，逐轮检查地图变化、状态非Playing（Prematch→reentered_prematch，其他→left_playing）、实体无效/身份/上下文、父实体无效/重登舰、运动、Time回退（接受前停止），接受后计字段/正零间隔/zero_run_max/dt极值，连续8零间隔→clock_stalled，最后201→complete；任何停止置emitted/active并返回，不续接；Destroy未发射时Stop destroyed。唯一单行脱敏汇总含round/reason/四证据标志/等待与正式计数/原始Time，无source_update/Hz/写盘。外部单调时钟与250ms保护仍保留，Time仅原始值。
- 离线解析器 `tools/client_probe_state_summary.py`（独立V3，与V2互拒）：校验标志链/证据因果、等待/正式独立预算与最后唤醒、complete=201读/200间隔/stable32/四标志、failed不虚报完成、201读恰200间隔/正+零一致/字段计数=reads/zero分布与提前停滞/跨度极值复用V2修正 `_check_span`、只输出 `_raw` 原始时间；合法失败返回complete=false；CLI合法退出0，错误轮次/截断/V2→V3/V3→V2退出2。新增13测试（静态API/门控/17类篡改拒绝、V2/V3互拒与旧轮次/截断/冲突/伪成功、跨度极值、19种合法失败、参考模型场景：开场静止+延迟离舰完成、只见Playing、Prematch无运输舰、开场静止4097预算耗尽、重入Prematch/状态回退/未知、非铁驭角色门控、正常连续201、正式离开/重登舰/父无效/持续零停滞；CLI）。全部合成/静态，samples=0，未编译/未运行Squirrel、未实机。
- 4096评估（仅假设每WaitFrame≈1帧，非墙钟）：30/60/120/144/200/240/273/300/360/500/1000fps≈136.5/68.3/34.1/28.4/20.5/17.1/15.0/13.7/11.4/8.2/4.1s；仅15s开场要求≤约273fps，加准备余量更低，故4096不能保证不同/高帧率覆盖；超限安全wait_budget失败，低帧率/9Hz侧4096可远超墙钟，外部单调时钟/250ms仍权威；不拿帧数当墙钟。最小实机诊断仅能回答脚本加载/回调/真实状态与父实体序列/唤醒分布/printt可见/201字段计数；仍不能证明20Hz、预测/插值/快照、Time单位、外部同钟或经典模式/唯一玩家环境；状态切换非运动更新标记。报告071（kind check, samples 0, independent false, tests [58,58]）；按通知规范至多提醒一次。

## 2026-12-18 · R-004-91 指令 108：客户端只读探针边界修订与汇总校验（报告 070）

仅 Windows 离线工作：未启动游戏/专服/启动器、未部署、未发送输入、未训练、未安装/改系统、未读真实日志或私密数据、未连接外部服务；保留 D-049、外部单调时钟与 250 ms 保护要求、两项 holds 及原阻塞 R-004-61/R-004-78/R-004-85；067 退出异常按 D-050 仍暂不排查。

- 测试：指令要求四模块 `python -B -m unittest tests.test_observation_rate tests.test_maintenance tests.test_observation_freshness tests.test_client_probe_draft` **33/33**（退出0，内部0.024s/进程0.387s）；新增 `tests/test_client_probe_revision.py` **9/9**；合并 **42/42**（0.033s/退出0）。保留 `northstar/drafts/client_probe_0.1.0/` 原样；修订版仅存 `northstar/drafts/client_probe_0.1.1/mod.json.txt`（436B）与 `pp_client_probe.gnut.txt`（7571B），仅 `.txt`、不在 mods、无可加载目录。清单 Version 0.1.1、RunOn `CLIENT && MP && !LOBBY`、ClientCallback After/Destroy，无 ConCommands/ConVars/Server/UI。
- 修订草案：只复用 069 已核实客户端读取 API（GetLocalClientPlayer/GetLocalViewPlayer/GetMapName/IsValid/IsAlive/Length/IsPlayer/IsTitan/GetPlayerClass/GetOrigin/GetVelocity/IsOnGround/Time/WaitFrame/format/printt；其中 GetMapName/GetLocalViewPlayer/Length 在客户端上游脚本已有调用），无新接口/命令/输入/写盘/状态修改。分等待 `PP_ClientProbe_WaitReady` 与正式 `PP_ClientProbe_Formal`：等待独立有限唤醒上限4096（超限Stop wait_budget），每轮WaitFrame后检查天使城 `mp_angel_city`（否则map_mismatch终止）、本地同一存活普通铁驭（GetLocalClientPlayer有效/IsPlayer/非泰坦/GetPlayerClass=="pilot"/IsAlive/等于GetLocalViewPlayer，不满足清稳定计数与锚点计入wait_resets继续等待）、连续接地静止（IsOnGround、Length(GetVelocity())<1.0、Length(GetOrigin()-anchorPos)<=0.2，失败清稳定计数）；同一锚点连续32次稳定才进入正式段，等待读取不计正式读取。正式段独立唤醒上限512（超限formal_budget）与目标201；每轮检查地图变化/实体失效/身份改变/上下文改变/运动，Time回退（now<timeLast→clock_rollback）在接受读前立即停止；接受读后计formal_reads/四字段读取计数/grounded_true、首条首末、后续intervals/正零间隔/zero_run_max/dt_min/dt_max，连续8个零间隔→clock_stalled立即停止，最后>=201→complete；任何停止Stop置emitted/active并返回，Init不重启、Run不重入，不能续接拼接；Destroy未发射时Stop destroyed。Stop统一只调Emit一次，只输出一条带本轮占位 `PP_CLIENT_PROBE_V2 __ROUND__` 和reason（complete/map_mismatch/wait_budget/entity_invalid/identity_changed/context_changed/map_changed/movement/clock_rollback/clock_stalled/formal_budget/destroyed）的脱敏汇总。脚本不使用Time秒/0.25阈值/Hz换算；外部单调时钟与250ms保护要求保留；开场结束无法仅客户端判定，报告§2.3设计同局服务器日志/intro finished/READY+主机单调时间+客户端汇总到达的外部证据并标明单行汇总无墙钟对齐开始标记的限制（不能证明正式段全在开场后或20Hz）。
- 离线解析器 `tools/client_probe_summary.py`（`--check <32位本轮标记>`，stdin单行）：只接受完整换行单条ASCII/CRLF，拒绝旧轮次/占位符/错误轮次、截断/多行/重复、缺/多/重复字段（含source_update）、非client来源、未知reason、等待/正式预算不一致、计数/字段计数冲突、intervals≠reads-1、正+零≠intervals、zero_run_max冲突、持续零运行≥8未停止、complete不满足wait_stable32/formal_wakes=formal_reads=201/intervals200、失败声称201等伪成功；合法失败汇总接受并 complete=false；time_*/dt_*仅原始六位小数输出为 `_raw`，不换算单位/不计算频率/不填source_update/不混合服务端。CLI合成冒烟 valid exit0、old round exit2(summary round mismatch)、truncated exit2。新增9测试覆盖：0.1.0保留/0.1.1文本布局、静态API与两阶段门控/独立上限/15类篡改拒绝、模板格式与解析器一致、旧轮次/截断/重复/畸形/字段冲突/伪成功拒绝、12类合法失败与零间隔单列、合成序列（201等间隔→200正0零；201含2不连续零→198正2零max1；9同戳→8零max8 stall；201全零拒绝为完成）、CLI、清单/脚本篡改拒绝。更新tools/README、northstar/README、regression observations组、docs/README、HANDOFF/PROGRESS/TASKS。报告070（kind check, samples 0, independent false, tests [42,42]）；无编译/实机/真实日志；仍缺客户端实际可用性/单位/阈值校准、开场外部同钟启动闸门、printt捕获/缓冲、Destroy实际触发、Time单位/精度/重置、独立源更新标记与预测/插值/快照区分。按通知规范至多提醒一次。

## 2026-12-18 · R-004-90 指令 107：客户端状态更新证据与合成对照（报告 069）

仅 Windows 离线验证：未启动游戏/专服/启动器、未部署、未发输入、未改系统、未安装/训练、未读真实日志或私密数据；只读核对本机 Northstar v1.31.16 脚本、GitHub tag v1.31.16 源码与官方文档（访问 2026-12-18）。保留 D-049、250 ms、两项 holds 及原阻塞 R-004-61/R-004-78/R-004-85；067 退出异常按 D-050 保持低优先级。

- 测试：`python -B -m unittest tests.test_observation_rate tests.test_maintenance` **18/18**（退出0，内部0.015s/进程0.265s）。新增 `tools/observation_freshness.py`：离线仅接受调用方单段记录，需 `state_origin` 与独立 `source_update`；只有 server_snapshot 的单调独立标记变化计入 `server_source_updates`，同标记重复读为 holds，同标记异状态/同序号冲突/跨来源或会话拒绝，client/server 分开。新增 `tests/test_observation_freshness.py` 8/8：每50ms读+每100ms源更新/静止同值21读→本地读取21/20.0Hz、源更新11、holds10、读/更新1.9091；每50ms读+每50ms源更新→本地21、源更新21、holds0；静止同值每次标记变化→源更新21；预测2+插值1（标记99忽略）+未知1混入3服务器快照→本地7、源更新仍3；12行重复到达→接受6/重复6/源更新6；跨session/run_id/map/source拒绝；标记回退5→6→5→7→源更新3/rollback1；冲突/非法拒绝。新增 `tests/test_client_probe_draft.py` 4/4（静态）。相关4模块合并 **30/30**（0.019s/0.270s，tests [30,30]）。全部合成/静态，samples=0。
- 证据链（报告 069 §2）：本机关键客户端脚本与 GitHub tag v1.31.16 raw 字节一致（cl_player `ba4a8246f455`、cl_titan_cockpit `d29c24288dab`、cl_damage_indicator `debe110de1ab`、cl_mapspawn `b3b3414f78f4`）。客户端本地铁驭实体：usefulfuncs 明言 GetLocalClientPlayer 仅客户端，cl_player 164-207/386-393、cl_titan_cockpit 1149。位置：cl_damage_indicator 55/788-791/894-922 的 WaitEndFrame 循环读 localViewPlayer.GetOrigin() 是泰坦驾驶舱 HUD 上下文（359仅泰坦分支），非普通铁驭步行。速度/接地：cl_titan_cockpit 1140-1150/1187-1222 EjectAudioThink 在 SettingsChanged 后仅对 `pilot` 职业 WaitFrame 循环读 GetVelocity(1193)/IsOnGround(1198)，调用者 cl_damage_indicator 125/157-161 与 cl_titan_cockpit 1131-1137 用 GetLocalViewPlayer；cl_damage_indicator 677/717 为投射物创建事件回调用途。时间：官方 Time 页写“Get ms since the VM has been started”，但客户端脚本按秒使用（cl_titan_cockpit 1172-1196、cl_player 1818-1826、cl_gamestate 426-428），单位冲突未校准；cl_damage_indicator 205-206 仅调试用 FrameCount/PlatformTime；WaitFrame 单帧且 wait 0 不等游戏帧（async 文档），WaitEndFrame 无官方语义说明。初始化/退出：gettingstarted + launcher mod.cpp 311-343、squirrel.cpp 557-627（CLIENT 自定义回调围绕 ClientCodeCallback_MapSpawn）、squirrel.cpp 223-242/444-460（VMDestroyed 调用 ClientCallback.Destroy）、cl_mapspawn 3-5/24-133/179-209/236-289；AddCallback_OnClientScriptInit 用于 cl_gamestate88/cl_screenfade24/cl_weapon_status26；普通铁驭任意阶段连续可用性/实际回调时机未知。
- 更新证据结论：未找到独立于脚本自增序号和本地读表时间的服务器状态更新标记。文档索引对 GetTick/TickCount/ServerTime/GetServerTime/UpdateCount/NetworkTime/SimTime 无对应状态接口；InPrediction/IsFirstTimePredicted 仅预测上下文（weapons 使用，不能证明玩家运动字段来源）；GetPlayerNet*/GetPlayerNetTime（cl_gamemode_kr127；服务端 _gamemode_kr41-42,51,81 设置 killRaceTime）是游戏专用 netvar 非快照 tick；client/server VM 独立不共享变量，不能合并各自时钟。本地预测/插值/服务器快照对普通铁驭 GetOrigin/GetVelocity/IsOnGround 均为未知/无识别依据，Time 为本地 VM 时钟非源更新标记；不声称 20 Hz 新状态，不虚构接口。
- 只读客户端探针草案（未部署，仅 `.txt`，不在 mods/无可加载目录）：`northstar/drafts/client_probe_0.1.0/mod.json.txt` 与 `pp_client_probe.gnut.txt`；RunOn `CLIENT && MP && !LOBBY`，ClientCallback After/Destroy；仅使用已核实客户端读取 API（GetLocalClientPlayer/IsValid/IsAlive/IsPlayer/IsTitan/GetPlayerClass/GetOrigin/GetVelocity/IsOnGround/Time/WaitFrame/format/printt），无命令/输入/写盘/Set/GetPlayerNet/FrameCount/WaitEndFrame/Hz 宣称；WaitFrame 循环仅对有效普通铁驭读取，累计201次后输出唯一 `PP_CLIENT_PROBE_V1 source=client` 原始计数与 Time 范围/min/max/零/回退汇总，不换算 Hz、不判定源更新；Destroy 仅置 active=false。离线测试为静态检查，未编译/未运行 Squirrel、未实机。下一步仅建议另行授权的极短静止无输入联调准备（客户端与服务端分别汇总，不合并时钟）。报告069（kind check，samples 0，independent false，tests 30/30）；按通知规范至多提醒一次。

## 2026-12-18 · R-004-89 指令 106：约 20 Hz 观测来源离线核查与判读原型（报告 068）

按 D-050 仅离线核查项目/已有公开文档引用；未联网/启动游戏或专服/部署/改探针/改模拟器步长/输入/训练/系统修改；保留 D-049、250ms 与全部暂停/阻塞；067 退出异常暂缓。起点 067 服务端 0.1.3 三循环约 9.16 Hz（168/18.333328=9.16364 Hz、平均 109.127ms、全部 >21ms、门控已 0）；062 的 WaitFrame/wait0 无固定帧长、Time 未校准、逐 tick 回调无直接证据仍成立，配置 60Hz/20Hz 更新率非实测。

- 证据核查：服务端脚本循环已约9.16Hz；事件回调(跳跃/二段跳/触地/墙跑/输入变化)仅离散非周期；客户端侧 Squirrel VM（RunOn支持 CLIENT && MP、ClientCallback；报告004记录 Northstar.Custom/_rodeo_titan.gnut:426-427,619,1414,2294 使用 GetOrigin/GetVelocity/IsOnGround/IsWallRunning/GetInputAxis/Time）只是源码示例，报告004:71 与 OBSERVATIONS:42 明确不证明普通铁驭客户端逐帧可用；客户端 VM 调度/唤醒频率、状态是否为预测/插值/权威值均未知且无标记 API；GetPlayerNet*仅未知项；插件接口存在但无公开 tick/状态 API 且需 C++/hook。**未找到已证实可直接读取位置/速度/接地/时间且稳定约 20 Hz 的新接口**。
- 原型/测试：新增 `tools/observation_rate.py`（纯离线处理调用方记录，不访问游戏）与 `tests/test_observation_rate.py` 8例，加入 regression observations 组与 README；校验 source/seq/time_s/position/velocity/grounded，拒绝混合来源；重复仅按(source,seq)非状态值相等；回退(seq<=last或time减小)计数排除；频率=正间隔数/有效跨度，零时间戳单列zero_intervals，中位/P95(最近秩)/最大只统计正间隔ms，不插值/不补帧。`tests.test_observation_rate tests.test_maintenance` **12/12**（0.067s/0.246s；单模块8/8约0.001s）。合成：50ms静态同值21条→20.0Hz/50ms；109ms10条→9.1743Hz/109ms；重复读8条×3+前3→接受8重复11/20.0Hz；批量3+2重复第二→接受5重复2/20.0Hz；停顿0/50/100/600/650ms→中位50/P95 500/max500ms、6.1538Hz；回退旧seq3/80ms→接受4回退1/20.0Hz；同时间戳→正2零1/20.0Hz；非法/混合拒绝。仅合成判读方法验证，无真实样本(samples=0)。
- 下一次最小建议（未实施需新授权）：同一局极短静止无输入只读客户端侧脚本探针＋现有服务端0.1.3参照，记录唤醒/生成计数、源seq/time与字段可读性，用原型计算频率并验证客户端普通铁驭 GetOrigin/GetVelocity/IsOnGround/Time 可用性；若可用再另行授权同钟运动对照判定预测/插值/权威值；不把配置/合成当20Hz实测。报告068（tests 12/12，independent=false）；按通知规范至多提醒一次。

## 2026-12-18 · R-004-88 指令 105：控制台 0.1.3 首轮合格六窗（报告 067）

离线：`tests.test_cadence_probe tests.test_cadence_preflight tests.test_cadence_trial` **18/18**（0.075s/0.309s）；0.1.3 manifest `9efef4c8...`/脚本 `2ba32103...`，仅 SERVER&&MP、无指令/逐行写，22s开场上限、3s窗口、1.2s稳定、250ms不变；备份并还原核对原 `enabledmods` `c1c4703f...`/模组 `b98a3f53...`/`7ed14399...`/旧save `83e24203...`/`5fe852f2...`。

轮6（仅控制台，独立本机专服 + 客户端）：GO(开始输入 connect)=08:36:57Z；connect 发出 +4.5s；服务器日志 Player connect started +9s、START/开场开始 +11s(16:37:08)、intro finished +26s(16:37:23，约15s)、READY +29s(16:37:26)、WIN0–5 +32/+35/+38/+41/+44/+47s、DONE +47s(16:37:44)；外部终态文件首次/完整可见 +47.1/+48.1s，55s/60s 事件记录 +55.032/+60.032s（采样早于 DONE 停止）；日志时间为本地秒级且受缓冲影响。终态 617 字节 `7e889a35...` `check_result` 退出 0；日志 `summarize(window=3)` 退出 0 且结果一致；6 窗全 wakes=generated=distinct=28、zero=fast=band=0、slow=28、max 116.669ms；span 3.049995/3.050003/3.066666/3.050003/3.049995/3.066666；rates 9.1803/9.1803/9.1304/9.1803/9.1803/9.1304；分组 distinct_per_game_time_unit A 9.1553、B 9.1803、C 9.1553（两窗/模式，差异约0.3%不足以宣称，全部 >21ms 慢档且 <250ms；脚本频率≠引擎物理步长）。

清理异常：GO+48.1s 自动向客户端控制台发送 `quit`（控制台回显执行）但客户端未退出，后续控制台退出尝试未生效（原因未定位）；后台监督宿主 600s 工具超时于 16:45:40 左右终止，客户端/专服随作业终止（约 GO+523s，退出码未取得，非正常控制台退出；采样已于 DONE 停止未延长）。随后 0 进程残留；已复制初始化 59 字节 `6192a6ec...`/终态 617 字节/2份新日志到本机；恢复原模组/启用清单/旧 save 哈希一致；无新应用崩溃/蓝屏，16:37:36 有历史重复 SCM 7016（RT2870 AutoInstall 服务状态 0）非新故障模式。首轮合格即停，未再启动。报告 067（kind check, issue other, samples 6, tests 18/18）；按通知规范至多提醒一次。

## 2026-12-18 · R-004-88 指令 104：连续静止采样阶段对账（报告 066，blocked）

按 D-048 连续授权与用户最新控制台指示（D-049）对账五轮实机尝试；未公共连接/系统改动/训练/角色操作/旧宏/旧运行器，未强杀，保留全部暂停与阻塞。离线：合并 D-049 后 `tests.test_cadence_probe tests.test_cadence_preflight tests.test_cadence_trial` **16/16**（0.067s/0.353s，数字单列）；五轮均 `tools.cadence_trial --stage` 新目录批号（本机），manifest 0.1.2 `e993cc18...`，脚本哈希前缀 `bda1aa33...`/`eb06d721...`/`1dfcba76...`/`e4e167a5...`/`c112a48c...`。无新蓝屏/应用崩溃；系统日志有历史重复 Server 2505 事件，非新崩溃。

- 轮 1（UI）：监督脚本前台空句柄 TypeError，启动约 51s 后进程终止、退出码未取得，0 点击/0 进入/0 窗，手动还原核对哈希。
- 轮 2（UI）：DPI 125% 误触 Quit，正常退出码 0（约 87s），finalize 还原 0 残留。
- 轮 3（UI）：修复 DPI 后菜单点击 MULTIPLAYER 到认证画面，用户要求改控制台并手动正常退出码 0，finalize 还原。
- 轮 4（用户确认覆盖 103 的控制台方案 A）：专服启动 1、客户端启动 1、控制台连接 1、**成功进入对局 1**；初始化记录 59 字节完整于约 9.94s 可见；`net_usesocketsforloopback 1` 后 `connect 127.0.0.1:37016`，计时起点 08:15:03、4.735s 发出；同刻日志 `starting dropship intro!` 与 `START` 16:15:14，12s 后 16:15:26 输出 `STOP not_ready`，`intro finished!` 16:15:29（约 15s>12s 上限）；终态记录 105 字节仅 START/STOP，`--check` 退出 2 `probe stopped`，0/6 窗；客户端 55s 控制台 quit 正常退出码 0，硬上限事件 60.031s，专服控制台 quit 正常退出码 0（GameShutdown/DestroyVM），finalize 通过，2 新日志+探针输出留本机，哈希全还原 0 残留。
- 轮 5（回 UI 路径）：点击 MULTIPLAYER 到多人菜单（Server Browser/Private Match），点击 Private Match 前客户端退出码 0 正常退出（原因未记），0 进入/0 窗，finalize 还原。

汇总：专服启动 1、客户端启动 5、控制台成功进入 1、有效完整六窗 **0 轮**（samples=0）；当前相关进程 0，`enabledmods` `c1c4703f...`/模组 `b98a3f53...`/`7ed14399...`/旧 save `83e24203...`/`5fe852f2...` 均核对一致；未提交日志/批号/路径/输出。剩余阻塞：0.1.2 探针 12s 初始稳定上限早于独立专服约 15s 的降落舱开场，自动 STOP not_ready；D-049 禁止改探针/阈值或回退菜单，等待审核指示，不盲重启。报告 066（kind blocked, issue other, samples 0, tests 16/16）；按通知规范至多提醒一次。

## 2026-12-18 · R-004-87 指令 102：连接前判据与监督/手动连接可行性离线复核（报告 065）

仅离线静态查仓库代码/脱敏文档并用内存合成参数核对 `tools/cadence_preflight.py`；未启动/连接游戏、专服、启动器，未加载/暂存/部署模组，未查询真实端点、访问游戏网络、发送输入、训练、安装或改系统，未读游戏目录/真实日志/凭据/旧采样；未运行或改写启动器，未重复 064 子进程模拟；无新实机授权。

- 测试（数字单列）：`python -B -m unittest tests.test_cadence_preflight tests.test_cadence_probe` 一次退出0 **12/12**（0.030s/0.244s）；候选仅内存生成、旧 `render` 无 `NSSaveFile`、旧暂存路径未变。
- 内存合成 **7** 场景（无子进程、无文件写入）全部符合预期、首个不符 **无**：完整证据前 waiting→集齐 candidate→缺证据回 waiting；candidate 后句柄退出→`process_not_confirmed` 粘滞；旧批号/`PP_CAD1 START`/`READY`/多余后缀均 `marker_mismatch` 粘滞；截断/空前缀 waiting 不候选，完整后 candidate；错 PID/`0.0.0.0`/额外 `::` 均 `binding_conflict` 粘滞；到期前 waiting、`>=deadline` timeout（后到证据/退出仍 timeout）、时钟回退 `clock_error`；candidate 仅内存且旧暂存未变。candidate 仅尝试前证据，不证明握手成功/不授予权限。
- 设计审查：同一前台监督宿主直接以可执行文件启动并保留直接子句柄至退出，不常驻/不脱离宿主/不跨 Shell 调用，不经 `.bat`/`cmd` 中间层（`r2ds.bat` 只是 `NorthstarLauncher.exe -dedicated -multiple`）；进程树与直接句柄可能不一致（启动器可能派生/转交 `Titanfall2.exe`/`r2ds` 后先退出、PID 复用），真实父子关系未实测，不能凭句柄退出断言整树结束，需基线与本轮新增 PID 核对。
- 初始化记录：旧模组 Init 写 ready 文件有先例，但连接前可见性/原子写入/Init 时 `GetMapName()` 未验证；候选仅内存在 Init 地图保护下生成 `PP_INIT1 <batch> mp_angel_city END`，异常置 `file.used=true`，实际实现/实测需新授权；干净标记位置/新批号、读后复查句柄、部分/截断等待、旧批号/错内容/出生后标记失败粘滞。
- 回环绑定：`StartupEvidence` 要求完整端点快照恰为 `((直接 PID,"127.0.0.1"),)`；旧 `endpoint_review.py` 允许 127/8 或 `::1`。报告 004 记载曾观察专服 `::` 通配（即使 `-ip 127.0.0.1`），实际绑定/PID 归属未知，为明确障碍；若未来出现 `::`/额外端点应 `binding_conflict` 停止，不能放宽，需未来授权只读实测完整快照。
- 手动连接与时限：用户须亲自在客户端控制台输入 `net_usesocketsforloopback 1`、`connect 127.0.0.1:37016`，监督不发送键鼠/不自动聚焦/不自动键入；客户端预先启动认证。两段单调时钟：启动/预检期限从监督开始/创建直接子进程起算；采样硬上限从监督发出 GO 提示（或用户确认开始手动连接）起算，不得按日志/START/READY/连接成功重算；最迟 55s 收尾、60s 硬上限。
- 正常关闭障碍：客户端用户手动菜单退出有旧记录但无键鼠定时自动关闭未验证；专服旧报告 004 通过控制台输入 `quit` 正常退出，现禁止模拟键鼠，063 专服无可见主窗口且无退出码；无自动键鼠的专服正常关闭方式尚未建立，不能用强杀冒充（064 terminate 仅假进程、不授权强杀游戏）。其余未证：真实 `NSSaveFile` 启动前可见性/原子性、Init 地图名、端点归属、启动器进程树、手动连接耗时时序、定时收尾、系统稳定性。报告 065；按通知规范至多提醒一次。

## 2026-12-18 · R-004-86 指令 101：进程监督与连接前就绪证据离线核查（报告 064）

仅离线静态核对仓库自有源码/脱敏报告并在全新临时目录运行 4 场景假子进程监督模拟（同解释器假子进程、单一前台监督进程、`time.monotonic`、独立原子 READY 文件；全批 **5.5 s**/进程 5.657 s <60 s；未启动游戏/专服/启动器、未暂存/部署、未输入/网络/系统修改、未读原始日志/游戏目录/凭据；未提交路径/原始输出/批号/源码；未运行仓库单测 tests[0,0]，场景数 4）。全部场景结果符合预期，首个异常 **无**：

- 063 静态核对：仓库 `cadence_probe.py` 仅暂存/校验、`stage_jump_probe.py` 仅渲染、`pp_auto_angel_city.py` 冻结未用；无 063 临时启动/轮询提交源码。报告 063 只写 40 s 轮询新日志文件 0 字节/未见就绪标记，未写具体标记（REVIEW 确认），具体等待/判定条件未知；启动与轮询是否同宿主调用从仓库/报告未知（执行者记忆为同一临时 PowerShell 调用，无提交可审计）；报告明写未取得退出码，无句柄/结束时刻证据，Shell 回收仅推测、退出码/原因未知。`pp_cadence.gnut.txt:14-16/39-56/79` Init 仅注册重生回调，START 在重生后、READY 在稳定门控后，未连接无 PP_CAD1 符合预期，START/READY 不能作连接前就绪；`PP_Live_Init` 仅模组初始化执行证据。
- 模拟：缓冲日志退出0（无就绪、0/41字节、exit0、不误判、判失败）；初始化后提前退出7（0/22字节、exit7）；无就绪2.0s超时（terminate后exit1、清理回收0残留）；独立就绪后正常收尾（就绪早于退出、0/36字节、exit0、completed）；均保留句柄、取退出码、已回收、无残留。仅验证离线监督方法，不外推 Northstar。
- 未来方案（未实施）：同一前台监督进程直接保留子进程句柄至退出并记录退出码/结束时刻，独立 monotonic 期限（启动、55s 收尾、60s 硬上限），句柄退出与独立就绪同时监控，提前退出/超时只清理自有子进程并回收；不以日志或 PID 单独判就绪。证据分级：句柄存活/退出码仅证进程生命周期；未来 Init 原子记录仅证模组初始化；OS只读UDP端点仅证本机绑定；延迟日志非实时，START/READY 依赖出生不可用。现有证据缺连接前独立可连接证明，连接前就绪无可证方案、保持阻塞；未来重测另授权审查。报告 064；按通知规范至多提醒一次。

## 2026-12-18 · R-004-85 指令 100：天使城单次静止采样短测失败（报告 063，blocked）

按 D-047 仅做准备与一次短测尝试。离线：HEAD `b3898cd`，STOP/进程/系统前置检查通过；`tests.test_cadence_probe tests.test_live_input_adapter` **19/19**（0.512s/0.731s，数字单列）；`tools.cadence_probe --stage` 一次生成副本（批号本机未提交），脚本哈希前缀 `12c0977e...`/manifest `bfe479fd...`；静态核查仅 SERVER && MP、无 ConCommands/动作/NSSaveFile/逐条打印、printl 5 处。备份原自有模组 `b98a3f53.../7ed14399...`、enabledmods `c1c4703f...`、旧 save `83e24203.../5fe852f2...`，临时部署暂存 0.1.1 并核对哈希一致。

实际尝试：专服启动 **1 次**、客户端 **0 次**、连接 **0 次**；未发送任何模拟键鼠/连接命令/输入。专服启动后 40s 轮询新日志持续 0 字节（缓冲），当时进程仍存活；随后检查进程已不存在，未重试。退出后日志 50148 字节显示 `PP_Live_Init` 1 次、`CodeCallback_PostEntityInit`、`loading took 9.3309583s`，无 SCRIPT/COMPILE ERROR、无 `PP_CAD1` 行；推断启动 Shell 结束时子进程未保持，非游戏崩溃；无应用崩溃 1000/1001 或新增系统严重错误，未取得退出码。连接未发起，采样墙钟 **0 s**（上限 55s 开始收尾/60s 硬上限），有效窗口 **0/6**，无各窗计数/分布；本轮新日志经 stdin 交 `tools.cadence_probe --check` 退出 **2** `missing completion`。

已确认 0 进程残留并还原：原自有模组 `b98a3f53.../7ed14399...`、enabledmods `c1c4703f...`（字节一致）、旧 save 两文件 `83e24203.../5fe852f2...`；备份与新日志仅留本机，报告不含原始日志/批号/路径/配置。第 100 条唯一机会耗尽，R-004-85 状态 blocked，不自动重试；两项 holds、`R-004-61`/`R-004-78` 原阻塞保留。报告 063；按 NOTIFICATIONS 至多提醒一次。

## 2026-12-18 · R-004-84 指令 99：服务端采样节拍静态核查与无输入对照设计（报告 062）

仅离线静态查看仓库脚本/测试、已脱敏报告与已有公开文档/源码引用；未访问游戏目录/原始流/日志/封存数据，未联网/执行运行器/生成暂存模组/改探针或250ms保护，未运行测试（samples=0）。版本：已安装 Northstar v1.31.16 记录；公开配置 NorthstarMods 提交 426ce10 的 `base_tickinterval_mp=0.016666667`/`sv_updaterate_mp=20` 仅为配置目标；当前脚本 0.1.0 SHA-256 `7ed14399…`，暂存 054/055 哈希前缀 `c8c43626`/`c55cf76a`；030 部署脚本 `9c3f90fd…` 不同，跨版本对照非单因素。

语义：`WaitFrame()` 文档仅称等一帧（`async.md:52,54`），无固定帧长/帧计数/固定 tick 证据；`wait 0` 在已有文档/示例无直接记载（`wait` 文档只给秒单位及正数示例；原脚本行281使用，暂存替换行16），语义未知；`Time()` 存在且按秒使用但官方 time 文档写毫秒，单位/精度/单调性/重置/跨端未校准；`FrameTime/PlatformTime/IntervalPerTick` 仅确认名称；公开回调为跳跃/二段跳/触地/墙跑/输入变化等离散事件，无逐 tick/每帧回调直接证据。报告记录：030 原 wait 0 两段约9.2Hz；054 暂存 WaitFrame+每6条写 25条/2.616665s≈9.17Hz（中位8.57）；055 每条写 226条/24.400001s、225间隔111×0.100000+114×0.116667s平均0.108444s≈9.221Hz（假定60Hz换算1464tick非观测 tick 号）；054/055写频不同速率相近支持写频非主因但样本短/版本差异限制归因。区分引擎tick（配置目标非实测）、脚本恢复（无逐次计数/时间）、观测生成（条件分支/seq为生成数）、批次发布（printl、条件NSSaveFile重写环形、读端批量到达）。

给出最小未来无输入对照设计（未实施）：固定单人静止无输入窗口与循环；内存 wake_count/gen_count 仅窗口末汇总，先区分恢复/生成；C0-W 对比 wait 0；C1 状态查询、C2 格式化、C3 逐行 printl、C4a/C4b 每条/每6条环形写逐项隔离；列测量量/单位/对照/可支持排除与待核实 API（WaitFrame/wait0 调度、Time 单位、其他时钟 API、逐 tick 回调/帧计数、printl 缓冲、NSSaveFile 阻塞/可见性、状态查询耗时）；不外推输入采集/物理步长。报告062；按 NOTIFICATIONS 同批最多提醒一次（结果不明不补发）。

## 2026-12-18 · R-004-83 指令 98：适配器反馈保护与模拟收尾核对（报告 061）

修订提交 `1f46076`。`python -B -m unittest tests.test_live_input_adapter tests.test_feedback_timing` 一次运行 **23/23**（4.099s）。临时目录独立模拟调用方使用仓库 `LiveInputAdapter`、可控时钟、内存假后端、`watchdog=False`，7 个合成场景各先取得一条有效反馈：正常收尾成功；恰好 250 ms 成功（严格 >250 ms 才超时）；260 ms 后才到 feedback/action 均拒绝且 aborted `feedback_timeout` 不恢复；动作不能续期；末批两条间超时；达到结束条件但 release 时已过期仍失败（release=true 不能代替成功）；释放失败残留 `{W}` 且 `release_failed`，清理再 release 清空但 aborted 保留仍失败。建议运行器逐行检查 note_feedback/apply 返回值、捕获异常并记录曾 aborted；停止先 release 再复核 release_ok、held_keys 空、aborted false、abort_reason None；任一拒绝/动作失败/异常/曾中止/释放失败/残留键均失败，达到结束条件不豁免，停止后仅清理。仅验证仓库适配器确定性行为与调用方判据，不证明 055 本地运行器已修复或实机竞态；未读原始流/日志/游戏目录，未改适配器或 250 ms 保护，未创建真实后端/输入/启动游戏。报告 061；调查行为与推送后 Ego 提醒一次 + 每 2 分钟轮询 30 分钟分列。

## 2026-12-18 · R-004-82 指令 97：055 最终运行器反馈顺序静态审查（报告 060）

仅静态查看项目内自有运行器源码、`tools/live_input_adapter.py` 与已脱敏报告；未启动/导入/执行运行器，未读原始流/日志/游戏目录/凭据，未改配置/探针/适配器/250ms保护。最终低频 runner 存在（两低频目录脚本同哈希30173字节 `78e8fee4...2e84fb`、mtime10:34:55；最终目录创建10:35:15晚于首败10:32:56，含 `base_start` nonlocal修复与055叙述一致）；无内嵌版本/提交/启动时哈希清单（版本依据为本地推断，不重建）。

源码顺序：`parse_stream`175–196读整文件/校验行JSON、`valid_row`199–222、`process_file_items`430–521去重（旧seq跳过不刷新、gap/非法抛错），接受写raw/rows/next_seq后515调用`adapter.note_feedback()`但忽略返回值、517–520 flush+accepted事件（mono在整批后）；adapter `note_feedback`132–139在aborted时返回False不更新`_last_feedback`，RLock98、watchdog260–276每~0.05s检查>0.25s并`_abort_locked`245–250；主循环599–602顶部查aborted、`check_trigger`569–570发送前查但525–526槽满先返回、612–616 `t_rel>=END_REL`可stop_ok break、成功路径619–655不复查aborted。流time_s与monotonic不同钟；主线程读/rows/events不在adapter锁内，监控可并发置aborted。源码允许超时后到达仍写入/记录批次但反馈不刷新；之后有槽则check_trigger抛aborted不发键，槽满+END_REL存在成功漏检可能路径（055实际abort_reason=feedback_timeout，未证走该路径）。057/059事项：accepted.mono是批后时间；无watchdog触发时刻/每行反馈真假时刻，不能排出223→224/225同批与保护触发真实先后，057“是否刷新保护计时未知”成立，不能归因磁盘延迟。最少补：每行读起止/内容/解析/接受单调时间、note_feedback前后时刻/返回值/_last_feedback、watchdog触发时刻/差值/held、主循环/触发/apply时刻、运行器源码哈希版本。报告060；调查行为与推送后通知安排分列（推送核实后按用户要求Ego提醒一次并每2分钟轮询30分钟）。

## 2026-12-18 · R-004-81 指令 96：v1.1.0 Windows 离线复测（报告 059）

复核 `communication/REVIEW.md` 末段；核实 `tools/feedback_timing.py` v1.1.0（提交 09e92ce）；仅离线合成，无实机/改代码或250ms保护。`tests.test_feedback_timing` **10/10**（3.601s）；`tools.feedback_timing` 一次运行退出0，**33.438s**<2min。八组合计 **703/703**，缺失0、重复接受0、读取错误0、`unexpected=[]`；`prod_alt_six` 6次超时属预期（首例seq0→1），其余基准0次；四注入各仅seq12→13一次超时（producer_pause 364.574ms、write_interrupted 369.280ms拒绝46、reader_pause 370.069ms、batch_merge 370.163ms）。内容≤解析≤接受顺序成立：producer 364.557/364.572/364.574；interrupted首次部分内容99.874被拒46次未刷新，完整写360.497–360.758后解析/接受369.279/369.280；reader_pause停调0.014→360.475，恢复合并3条seq13–15；batch_merge生成偏移92.312/209.386/309.505ms、相邻间隔117.074/100.119ms、完整写360.043–360.323ms、合并3条。写返回非物理落盘，仅合成结果不外推实机；057/055的360ms仍未定位。报告059；058原文保留。

## 2026-12-18 · R-004-80 指令 95：合成环形文件反馈时序核对（报告 058）

新增独立合成工具 `tools/feedback_timing.py` v1.0.0 与测试 `tests/test_feedback_timing.py`（4/4，约1.24s），全批约34.04s。仅临时目录/合成记录、`perf_counter_ns` 单写单读、32条环形、5ms轮询；未实机/改核心/探针/适配器/250ms保护。

基准矩阵（每条/每六条）：生产100/116.667ms 每条37/37无缺失重复拒绝、间隔中位109.078ms无超时；每六条合并6批、间隔653.852ms、6次超时属预期。60Hz对照每条240/240间隔16.547ms无超时；每六条241/241间隔103.467ms无超时、合并40批。四类注入各37/37无缺失重复接受、无预期外异常、各1个约365–371ms超时：生产停顿 gap367.651ms（生成360.247，写360.258–360.527，首次内容/解析/接受367.635/367.635/367.651，无拒绝）；写入中断 gap367.738ms（部分写92.801–93.062，首次内容100.022，拒绝46次，完整写360.464–360.741，解析/接受367.721/367.738）；读端停调 gap370.744ms（生成/写94.804–95.054，停调0.009–360.894，恢复合并3条，首次内容/解析/接受370.719/370.720/370.744）；批量合并 gap365.356ms（生成92.864，写360.118–360.377，合并3条，接受365.356）。部分数据不误收、旧行不刷新反馈；写返回非物理落盘；合成四类可区分但不归因实机，057缺实机同钟各阶段时间戳。见 [058](reports/058_feedback_timing.md)。

## 2026-12-18 · 用户继续指示：采样与刷新离线核对（报告 057）

用户直接指示“继续”后，按任务清单离线调查 055 低频轮次的脚本唤醒、落盘与读取延迟（无新 Codex 指令，沿用 R-004-79/94 交接字段；未启动游戏/专服、未采集/控制/改核心/参数）。`tools.regression maintenance` 23/23 通过。

055 的 225 个游戏间隔仅两簇：111 个约 0.100 s、114 个约 0.1167 s，平均 0.108444 s≈9.22 Hz（中位换算 8.57 Hz），多为 6/7 tick 交替；054 每 6 条写盘时平均也约 9.17 Hz，说明慢采样来自脚本唤醒而非写盘频率。到达记录中两批合并 2 条，正常到达只比游戏节拍晚约 8 ms；最大空档 seq223→224 为 0.360 s（游戏段差 0.100 s），叠加 250 ms 看门狗触发尾段停止。现有记录不能区分写调用阻塞、非原子覆盖等待与文件刷新，标未知。若后续获授权，应加写入/可见时间戳或改追加/原子替换并确认单条可见低于 250 ms，不得放宽超时。见 [057](reports/057_jump_cadence_and_refresh_audit.md)。

## 2026-12-18 · 审核 056 和专项维护

R-004-79 已结束。复算 [056](reports/056_jump_compare.md) 表格，600/298 保留为单跳候选。建立统一入口，归档前六份文档，保留当前信箱回执。未修改物理、训练、实机权限或模型。

统一回归命令为 `python -B -m tools.regression`。Linux Python 3.12.14，31 个模块 237 项通过。加 -S 禁用站点包时 236 项通过，1 项可选 NumPy 测试跳过。归档六份文件逐字节对照 55941a1 一致。Windows 专项和真实运行未测试。

## 2026-12-18 · D-046 协作 v2

增加只读信箱与报告核对、误差表和人工复核提示。本地 056 复算正常。Linux Python 3.12 核心回归 244 项通过，标准库模式跳过 1 项可选 NumPy。第 94 条已完成，本次不派发新任务。

## 2026-12-18 · Codex 审核 057

确认平均采样率 9.22 Hz 与 360 ms 接收空档。更正 8.3 ms 统计含义，写入、调度与读取耗时仍未分离。详见 communication/REVIEW.md。未启动实机、训练或改动信箱指令。

## 2026-12-18 · Codex · R-004-80

派发 95，Windows 合成流分段计时与异常对照，等待 058。保留 250 ms 保护。未更改信箱轮询或网页提醒规则，无新增实机或训练授权。

## 2026-12-18 · Codex 审核 058

有条件接受合成统计。修正解析时间、批量生成节拍、超时漏检和读写收尾，详见[审核记录](communication/REVIEW.md)。Linux Python 3.12.14 合成复测 703/703，`python -B -m tools.regression` 核心回归 254/254。R-004-81 指令 96 仅复核 Windows 合成工具 v1.1.0。未改变实机、训练或保护设置。

## 2026-12-18 · Codex 审核 059

合成时序工具 Windows 复测通过。独立复算两表，Linux 复跑八组符合预期。按 057，尾段有下一批到达，能否刷新反馈尚不明确。详见[审核](communication/REVIEW.md)。R-004-82 指令 97 只读核对本地运行器源码，不恢复实机或训练。

## 2026-12-18 · Codex 审核 060

确认 360 ms 只能按候选脚本解释为批末记录间隔。模拟时钟复现旧期限被覆盖，修订仓库适配器并补测，Linux 核心回归 259/259。详见[审核](communication/REVIEW.md)。指令 98 仅 Windows 离线复核。未改动本地运行器、部署、启动游戏或训练。

## 2026-12-18 · Codex 审核 061

七组模拟判定一致，Linux 回归 259/259。仅验收离线保护，未修复本地运行器。内存重建 054 和 055 的暂存脚本文本，哈希前缀与报告一致。指令 99 转回采样节拍证据核查，详见[审核](communication/REVIEW.md)。实机和训练保持暂停。

## 2026-12-18 · Codex 审核 062，优先确认实机采样

062 已审，尚不能排除写入对同一循环的影响。用户授权一次天使城静止短测，按 D-047 派发 100。新增独立探针草稿与汇总校验，只在临时目录测试了构建。Linux Python 3.12.14 专项 19/19、核心回归 265/265。尚未验证服务器编译或实际采样。保留原有暂停，无自动按键、训练或重试。

## 2026-12-18 · Codex 审核 063

R-004-85 受阻，唯一专服启动次数已用，0/6 窗。更正上文归因，未取得退出码，Shell 回收和日志缓冲均为假设。Linux 合成对照表明不同退出码可出现相同的空日志现象。离线回归 265/265。按 D-018 仅派发独立离线检查 101，不恢复实机。见[审核](communication/REVIEW.md)。

## 2026-12-18 · Codex 审核 064

四组离线监督路径已复核。新增连接前证据判定原型，Linux 回归 271/271。指令 102 只做 Windows 离线复核。尚无真实握手、退出原因或新采样证据。未部署，D-047 已耗尽。见[审核](communication/REVIEW.md)。

## 2026-12-18 · Codex 审核 065，D-048 连续静止实测

用户要求连续进行实机测验直至取得结果。第 103 条转用 034 已有实测的本机单人私人比赛。新增 0.1.2 初始化和终态标记，避免依赖延迟日志。每窗 4 个游戏时间单位，每轮取样上限 60 秒。Linux 专项 16/16、核心 275/275。Windows 真实编译、采样和恢复待回执。旧专服阻塞不解除。

## 2026-12-18 · D-049 控制台唯一进出方式

用户反馈本机控制台多次正常进入，待核对报告。104 修正 103，沿用同一测量任务。历史操作记录不再作为进出方案。

## 2026-12-18 · Codex 审核 066，继续 R-004-88

控制台已入局，开场未结束探针已停止。第 105 条以 0.1.3 修复开场预算并分开记录环境失效，6 × 3 秒，保留独立墙钟及所有静止判据。仅解除该项等待修复的阻塞。仍缺合格六窗。

## 2026-12-18 · Codex 审核 067

采样诊断完成，复算 168 个间隔，约 9.16 Hz。控制台退出异常独立保留，先离线排查。首轮完整即停止，未启动下一轮或训练。见 [审核](communication/REVIEW.md)。

## 2026-12-18 · D-050 调整观测目标

用户确认约 20 Hz 即可。退出问题降级，106 优先排查新观测来源。067 实测约 9.16 Hz 仍是基线。未恢复实机或训练。

## 2026-12-18 · Codex 审核 068，指令 107

已修正混段与重复序号冲突导致的误判，核心回归 293/293。067 约 9.16 Hz 仍为实测基线。107 只做客户端取数证据和合成对照，不启动实机。详见[审核](communication/REVIEW.md)。

## 2026-12-18 · Codex 审核 069，指令 108

已复现合成 10 次和 20 次更新的差异。修正乱序记录的冲突检查和草案静态测试。Linux 核心 308/308。实测仍以 067 为准，客户端独立更新标记未知。108 仅离线修订草案。见[审核](communication/REVIEW.md)。

## 2026-12-19 · Codex 审核 070，指令 109

修正跨度、零间隔和终止计数的矛盾校验，Linux 核心 320/320。上游经典模式有开场结束后切换 Playing 的源码依据，客户端可检查运输舰父实体。109 仅做离线核对与草案修订，未部署。见[审核](communication/REVIEW.md)。

## 2026-12-19 · Codex 审核 071

已修正等待阶段提前累计、跨实体离舰和不可能的等待计数。Linux 核心 336/336。更正 4096 次等待的周期下界，见[审核](communication/REVIEW.md)。110 仅离线联调前检查。

## 2026-12-19 · Codex 审核 072

修正拆行失败记录被后续成功掩盖的问题。Linux 核心 344/344。111 仅离线补齐限时与还原演练，详见[审核](communication/REVIEW.md)。

## 2026-12-19 · Codex 审核 073

修复收尾跨期限误判、退出查询和计时异常、硬链接及部分还原计数。Linux 核心 365 项，364 通过，1 项 Windows 专属跳过。见[审核](communication/REVIEW.md)。

## 2026-12-19 · D-051 取消旧支线

按用户要求移除 R-004-40 相关工具、测试和方案，撤下任务入口。移出暂停列表表示永久取消。未操作本机系统，未更改 112 指令或 R-004-60 暂停。旧报告对应文件可从[清理前版本](https://github.com/hanzhew03-pixel/Project-Pilot/tree/a8489b3870b30567653c75cbe21560a9781783e5)查阅。

## 2026-12-19 · R-004-95 指令 112：客户端停采路径与独立限时边界（报告 074）

仅 Windows 离线核对与离线代码/测试：未启动游戏/专服/启动器、未部署、未输入、未训练、未安装/改系统、未触真实安装目录或真实日志；保留 D-049/D-050/250 ms 保护、当前 holds `R-004-60` 与原阻塞；067 退出异常仍低优先级不专项；未改探针版本/0.1.2/解析器/提取器。修改前八模块复测 **90/90**（0.354 s/进程 0.553 s）；修改后 **98/98**（0.325 s/进程 0.509 s），其中 `test_client_probe_trial` **29/29**；真实 Windows junction/外部硬链接/部分还原 3/3 未跳过通过。按 v1.31.16 公开源码核对：`script_client`/`script_ui` 注册（squirrel.cpp:844-845），`ConCommand_script`→`ExecuteCode` 同步 `compilebuffer`+`_call`、无线程/超时/锁（257-279,630-633）；现有 0.1.2 全局 `PP_ClientProbe_Destroy`→`Stop("destroyed")`，先置 emitted/active 后 Emit（80-90），等待/正式循环在 WaitFrame 后读取前检查（93-96,238-241），候选停止命令 `script_client PP_ClientProbe_Destroy()`；客户端无 stdin 控制台线程（仅 dedicated.cpp 专服），`OnCommandSubmitted` 仅回显后调原函数，`Call` 警告 VM 运行中调用可崩溃（squirrel.h:296-301），`AsyncCall` 仅主帧 ProcessMessageBuffer（hoststate.cpp:146-169），主线程阻塞时无进程内执行路径；`Time()` 文档称 ms 与脚本按秒用法不一致、实际单位/起点未知，不能作墙钟/停采证明；`reload_mods` 不销毁 VM、`disconnect`/引擎 DestroyVM 时机未知。`TrialSupervisor` 新增可选假 `stop_channel` 与 `request_probe_stop()`（期限前至多一次、不重试、共 60 s 期限）；结果拆为 `stop_request_sent`/`stop_request_count`/`stop_request_error`、`reading_stopped_confirmed`/`reading_stop_evidence`/`probe_stop_unconfirmed`、`exit_confirmed`/`exit_code`/`process_exit_unconfirmed`；请求/回显/拒收日志/4096/Time/quit 回显不作停采证据，仅期限前已接受合法本轮终态汇总或期限前确认进程退出作证据（来源单列）；旧 `probe_stop_unconfirmed` 由 not exit 改为 not reading stopped 并更新 1 项旧断言。8 项新测试覆盖：命令/冻结模板静态；55s 请求无终态不证明停采；destroyed 汇总证明停采但退出未确认分开；已有终态免请求；阻塞跨期限+恢复迟到输出拒收；通道异常不重试+迟到拒收；期限前进程退出独立证据；恰好 60s 无汇总不认停采；无输出/迟到/阻塞恢复均不判成功、人工保留。阻塞主线程/控制台/VM 时无法保证按时停采或恢复后不读；真实 `script_client` 分发线程/栈安全/输出捕获/0.1.2 编译加载未实测，报告列最小实机授权核对需求；无新草案、无新依赖。报告 074（kind check, samples 0, independent false, tests [98,98]）；通知规范至多提醒一次，完成后停止。

## 2026-12-19 · D-052 生效与 074 裁决

073、074 连续两轮缺少真实数据或模型指标。Codex 已停止该线预检，未派发 113。已修复冲突日志仍被采信为停采证据的问题。见[信箱协议](communication/README.md)与[裁决](communication/REVIEW.md)。

## 2026-12-19 · D-053

派发 113，转入一次客户端实机静止验证。等待实际证据，未确认 20 Hz。

## 2026-12-19 · R-004-96 指令 113：唯一一次客户端实机静止短测（报告 075，blocked）

按 D-053 授权实机一次（普通权限；仅本机回环专服+客户端游戏内控制台；未公开登记/外部连接/鼠标/菜单/旧宏/角色输入/训练/安装/改系统/改游戏核心；R-004-60 仅本次例外，其余暂停不变；未改冻结 0.1.2/解析器/提取器；未重试、未重启、未扩项）。前置核对远端无 STOP/STATUS active、无既有游戏进程、最近系统/应用事件无新增蓝屏/崩溃（最新 minidump 仍 12/17，历史根因未知）。离线八模块 **99/99**（内部0.457s/进程0.791s，含 c763698 冲突尾行修复）。**模板/部署/退出/还原闭环一次通过**：核对 072 模板 LF 哈希（manifest `f7c53db0…` 459B、脚本 `23a59250…` 11670B），仅替换唯一 `__ROUND__`；新独占回合/暂存/目标目录（拒绝链接/重解析/覆盖），部署脚本哈希前缀 `02f8f197…`；临时启用条目，备份原 enabledmods `c1c4703f…`/自有模组 `b98a3f53…`/`7ed14399…`/save `83e24203…`/`5fe852f2…`。独立单调钟 t0=06:11:40Z 起于部署准备前，单一60s：0.062s备份、0.093s部署完成、0.109s专服/0.687s客户端启动（日志分秒不同名）、约2s模组加载、约16s专服 loading took、21.656s两端就绪且窗口前台、22.140s截图暗区 0.567→0.803 核验控制台打开、23.500s回环设置回车、24.296s connect回车、约31–32s客户端VM/回调初始化、32.093s首终态行可见并接受；未触发55s停采分支（probe_stop_attempted=false，未发 script_client）；32.406s核验前台/控制台后输入 quit；33.078s客户端退出码0、34.453s专服附加控制台 quit 退出码0（stdin报OSError）；34.484s还原ok（删已核验2文件/新模组目录、enabledmods恢复 `c1c4703f…`、自有模组及save哈希一致、0进程、UDP 37016无监听）；原始新日志/backup/截图仅留本机忽略目录。**首个失败点**：探针编译加载并运行 `PP_ClientProbe_Init` 后，首唤检查 `GetGameState()` 不属允许的 Prematch/Playing/WaitingForPlayers/PickLoadout → `unknown_state`；合法 V3 终态整段提取校验通过 `complete=false`、`wait_wakes=1`、四标志0、formal/间隔/零/字段计数/原始时间全0；在客户端日志14:12:12(约t0+32s，connect后约8s)，专服 `started intro!`/`starting dropship intro!` 日志14:12:13(约+33s，秒级缓冲)，数值状态未打印、具体枚举未知；无有效读数（samples=0），不推断20Hz/频率；067约9.16Hz服务端基线不变。状态 blocked、checkpoint1，报告075（kind blocked, issue other, tests [99,99], samples0, independent false）。按规范核实推送后提醒一次并停止。

## 2026-12-26 · 075 增量复核

复核真实日志，首唤失效，无有效读数。离线诊断和未部署 0.1.3 草稿见[报告 076](reports/076_offline_probe_triage.md)。原实机暂停不变。

## 2026-12-26 · 离线训练场与批量诊断

[077](reports/077_roof_drill.md) 新增双向程序化原创屋顶、单跳参数对照、匿名批处理与回归。重放 075 仍为零样本。D-054 大规模训练门槛未通过。

## 2026-12-26 · 验收和回放

[078](reports/078_motion_gate.md) 新增 90% 验收、原创路线与回放。180 次无偏向模拟通过，不能代表实机相似度。

## 2026-12-26 · 079 固定延迟、碰撞对照与精确阈值

固定延迟补偿完成 660/660，精确碰撞对照与阈值边界通过。实测合格场次仍为零。

## 2026-12-26 · 080 十项模拟测量与港湾四街

原创街区两种策略各通过 24 个组合。十项指标仅为合成自检。

## 2026-12-26 · 081 直角不停步与延迟波动

连续侧移消除了所测弯道的零速帧。未改物理，未通过实机门槛。

## 2026-12-26 · 082 防波堤无渲染结构场及空间查询

20 条无渲染测试路线通过，训练路径只依赖结构数据。

## 2026-12-26 · 083 六次既有单跳与无渲染训练场对照

已在结构场对照历史六跳，600/298 的速度与落地表现更好，中点高度误差并非最低。

## 2026-12-26 · 084 墙跑、滑铲与连续跳跃的速度变化

连续侧移、滑跳延迟与墙跑增速可定量复现，默认未启用起滑脉冲。

## 2026-12-26 · 085 斜向入墙与独立测试包

斜向接触和沿墙加速已分离验证。已验证便携离线包，无需游戏或图形运行时。

## 2026-12-26 · 086 无渲染墙面采样对照与暂停交接

已暂停主动开发，保留 MiMo 隔离暂存队列，禁止直接执行未审稿。

## 2026-12-27 · 087 无渲染场决策频率与六组边界对照

无渲染场已支持可变频率转向。六组 MiMo 输入经独立审查接入回归。

## 2026-12-27 · 088 固定出发的落地采样与直道保速

固定发射相位后，直道保速策略改善 12/96，84/96 持平，物理未变。

## 2026-12-27 · 089 屋顶迟到指令与跳跃重发

屋顶指令延迟配对，原策略 565/576，补偿并延续跳跃 576/576，仅限合成回归。

## 2026-12-27 · 090 双面撞角与额外碰撞探针

40 栋的精确撞角与偏移擦墙可分离；双探针仅为模拟器内实验，未改默认物理。

## 2026-12-27 · 091 屋顶方向、指令过期与起步转身

三版屋顶合成回归完成 3596/3829/3839，各 3840 次。可选转身 960/960 但时间中位数增加 0.35 秒。

## 2026-12-27 · 092 落地支撑面积与并行吞吐

72 次无渲染回合的 918 次落地已记录，4 进程在独立包约 3.19 倍，支撑序列一致。

## 2026-12-27 · 093 变延迟落地支撑与离地复查

8640 次合成回合对齐。六帧内指令与无跳跃离地分开，复查 265 次支撑风险。

## 2026-12-27 · 094 首段几何去重与按初始方向转身

初始方向控制在 10170 组首段测试中都通过，未替换默认控制器。

## 2026-12-27 · 095 完整路线朝向策略与落地核对

3840 次完整路线全部通过，支撑与独立参考表一致；54 次低支撑均在五帧内恢复。

## 2026-12-27 · 096 非周期延迟下的跳跃送达与转向

非周期六策略对照已完成，combined 通过 2304/2304 但需本地跳跃通路且低支撑增加。

## 2026-12-27 · 097 高速蹬墙限速与探地位置

修复 430 高速蹬墙误报。42 单位探地候选在既有和横向起步两批中消除低支撑，保留默认值。

## 2026-12-27 · 098 多路观测与异步动作归集

混合采样 20 路 4309 次决策与逐路终态匹配。支持独立复位、终态去重和按决策归集奖励。

## 2026-12-27 · 099 观测精度与跨目录回放

精度对照 900 个回合已跑完，20 条离线动作记录跨目录复演一致。

## 2026-12-27 · 100 跑墙、滑跳与转角停速的逐帧归因

已区分地面减速与撞两面墙的停速。近距侧移可避免停住，但未增加前进距离。

## 2026-12-27 · 101 连续滑跳过两道窄巷门

已从零速诊断推进到两门连续过线验证，低频漂移预测保留横向余量。

## 2026-12-27 · 102 固定观测偏差与超薄墙碰撞回归

观测有偏时 10 Hz 保住全部 810 条，5 Hz 失去 12 条。已补超薄墙解析检查。

## 2026-12-27 · 103 用两种方法核对单跳有效重力

同局高度和竖速的关系支持单跳候选 600/298。仅凭峰高会漏掉默认模型的初速和时长误差。

## 2026-12-27 · 104 离台下落与飞行时钟误差

四跳与一次下落支持约 600 的有效重力，观察到相邻采样的计时误差。

## 2026-12-27 · 105 平跑起步速度与制动距离分开核查

旧模型低估直线起步，保留制动和转向，加入可选直线加速度。

## 2026-12-27 · 106 区分墙面接触与落地，检查空中再跳重置速度

训练前缀中识别出接墙标记冲突及一次空中重置的偏差。重力与再跳速度需联合检查。

## 2026-12-27 · 107 蹬墙法向代理与水平限速

三次蹬离方向代理较一致，切向速度与脱墙时机仍需检查。保留默认参数。

## 2026-12-27 · 108 贴墙松手、下滑和再加速的分段回放

已实现可选的松键贴墙与再次加速，三段窗口均可保持到末次观测，仍缺独立对照。

## 2026-12-27 · 109 墙端和屋顶边缘的身体接触面积

已验证蹬墙瞬时接触面积。等待可补回部分蹬离，但增加了低接触暴露。

## 2026-12-27 · 110 全路线迁移与连续滑跳的加速歧义

五组物理参数均能完成现有路线，但未触发高级动作。单次增速不支持推断连续滑跳冷却。

## 2026-12-27 · 111 连续动作与离墙修正时机

已补齐高级动作链，原网格与新增时序都对延迟敏感。

## 2026-12-29 · 112 Headless Arena 实机校准

三场输入边沿复核支持现有冲刺起步参数。墙跑高度差仍需按事件对齐。见 [实测与下一步计划](reports/112_arena_edges.md)。训练暂停。

## 2026-12-29 · 113 运动响应

[实测记录与计划](reports/113_input_timing.md) 汇总八场 68 个开发窗口。制动和转向加速度得到交叉验证，输入时序仍需解决。

续测已能在独立场完成蹬离墙面后触发兴奋剂并落地续跳。新增步内事件及碰撞分量，见 [113 续测](reports/113_input_timing.md#续测与模拟器事件)。

## 2026-12-30/31 · Antigravity 接手 `motion-90-v1` 预检、单协程零竞态采集器与 v2 冻结准备

接手 Codex [HANDOFF15](reports/pr2_development_ab/HANDOFF15.md)（Issue #3）后，在独立候选分支 `antigravity/motion-90-v1-candidate` 完成四线融合与实机回环预检（零游戏文件修改，严格本地回环 `127.0.0.1:37016`，`+ns_report_server_to_masterserver 0`）：

- **【已验证】候选模拟器与回归**：四线合入无冲突，`tools/headless_arena/config_motion_90_v1_frozen.json`（保留 `config_candidate_substep11.json` 与 `physics_config.json` 未改，仅固化 `wall_substep.height_rule="trapezoid"`）全部 **224/224** 单元测试通过（`tools/headless_arena` 160 + `tests/test_training_*.py` 43 + `tests/test_motion_gate.py`/`test_northstar_lock.py`/`test_live_gate_runner11.py` 21）。
- **【已验证】首轮中断排查与归档**：首轮 `m90_s01..m90_s03` 在 `m90_s04` 触发 Northstar 1.31.16.0 专服 `0xc0000005`（控制台异步 `script` 线程与游戏主线程争抢 Squirrel VM），已将 `m90_s01..m90_s03`、`aborted_run1`、`dryrun_v2_s01..s03` 永久列入 `EXCLUDED_COHORTS` 禁止进入正式留出评估。
- **【已验证】单协程零竞态采集与对称时钟对齐（排除预检 `--dryrun3`）**：改写本机采集器为"建服空载一次编译批量任务表 + 进局后仅发一次 `script thread PP_M90_EXEC()` + `CONOUT$` 零延迟按键同步 + 退局净断开弹窗护栏"，连续运行 3 局动作（27 试次）+ 1 组兴奋剂对照实现 **0 专服崩溃**；在不改动任何物理参数的前提下，修正 `live_gate_runner11.py` 中 Source 20 Hz 输入回调批时间戳偏移与 `WaitFrame` 对称观测后，`dryrun_v2_s01..s03` 达成 **3/3 联合 10/10 通过（30/30 项动作，92.00%–100.00%）**。
- **【已验证】兴奋剂预检（D-043）**：`dryrun_v2_stim01` 测得 `no_stim` 离墙 `479.1 vs 480.8 HU/s`（99.66%，落在 `[470, 495]` 区间），`with_stim` 离墙 `755.5 vs 753.6 HU/s`（99.75%）与落地续跳 `736.9 vs 726.6 HU/s`（98.60%）；已收紧 `+Y`/`-Y` 落点至天使城已测平地 `z = 120.00`（避开 `y = +200` 坡道与 `y = -871` 路缘）。
- **当前状态**：已按 `docs/MOTION_GATE.md` 在采集前重新冻结 46 局新留出清单（`m90v2_s01..m90v2_s46`）与 12 组兴奋剂清单（`stim_s01..stim_s12`）；**正式留出实机采集 0/46（尚未开始），大规模 RL 训练继续锁定**。

## 2026-12-31 · 协同复核 Codex `5cc875c`、制动停步边界修复与采集器失焦/完整日志护栏

- **【已验证】独立审查 `codex/calibration16-audit`（`5cc875c`）**：
  - 审阅 `reports/calibration17/projection17.patch`：12 行 opt-in（`kick_projection_min`），默认关闭零回归，在 `|wish·tangent| >= 0.93`（≤ 21.6°）内方向/符号逻辑准确，认可作为后门控独立候选跟踪，暂不合入 `motion-90-v1` 冻结基线，且不与 `entry17.patch` 捆绑。
  - 认同将 12 组兴奋剂诊断与 46 局基础 10 项 `motion-90-v1` 正式验收彻底拆线（12/12 单侧 95% 下限仅 0.7791，且早开兴奋剂越过 600 HU/s 保护上限）。
- **【已验证】22 条完整服务端日志制动停步审计与零回退修复**：
  - 复核全部 22 条完整服务端 `nslog` 制动试次：旧法（`round` + `sim_stop`）16/22；纯线性插值（去 `sim_stop`）16/22（3 改善 3 回退）；**因果 `floor/ceil` 线性插值 + 保留 `sim_stop` 跨帧护栏** 达成 **19/22（+3 改善、0 回退，在 6 条洁净 `dryrun_v2` 试次中 6/6=100%）**，完整服务端日志 `14:39:28`（27 试次 475 连续帧）重算恢复 **30/30（3/3 联合 10/10）**。已合入 `live_gate_runner11.py` 并新增专项单测，全部 **225/225** 测试通过（物理引擎与冻结参数零改动）。
- **【已验证】本机采集器失焦保护与完整日志直读切分**：
  - 新增 `FocusLostError` / 10 ms 连续前台窗口校验（失焦即刻释放全部按键并中止当前试次、不写入残缺日志）以及“专服退出刷盘后从完整 `nslog` 提取并强校验 `start`/`end` 与 `1..N` 连续帧号”的验证器（专项离线单测 3/3 通过，已在真实 `14:39:28` 475 帧日志及注入缺帧/缺 `end` 用例上验证）。
- **当前状态**：基础 10 项正式留出采集 `0/46`、兴奋剂 `0/12`、训练锁定；客户端与专服均已退出（双锁空闲），待用户确认开启游戏客户端后即可开始无中断 46 局基础验收。

## 2027-01-01 · NEXT_TRAINING_PLAN Batch 0：失败复盘、物理步贴墙核对与盲集冻结（报告 119）

在分支 `antigravity/basic-pilot-v1`（基线 `649637b`）执行 Batch 0，仅只读回放/审计：未训练模型，未修改奖励、超参数、训练循环、评估口径、冻结物理配置（SHA256 `21e1b975...`）、`training/runner.py` 或 `tools/motion_gate.py`；模型 `.npz`、原始轨迹与 `logs/batch0_*` 只留本机忽略目录，未上传 GitHub。

- **【已验证】失败复盘（东区第 3/9 条，1-based）**：
  - 第 3 条 `ac_blind_east_long_02`：long `4/4 completed 12.90 s`（4 段 sustained `[83.58,113.47,132.29,51.68]` HU；2 次跳跃 d13/d182）；wall `3/4 stalled 16.05 s`，卡点 `[1884.72,-2072.0,128]` 距 wp4 水平 `374.15 HU`，loiter `d240–320`（`12.05–16.05 s`，max `4.05 s`），3 次跳跃 d13/d181/d225（d225 为蹲跳+auto，在卡点短暂贴墙零位移后失败）。
  - 第 9 条 `ac_blind_east_long_08`：long `2/4 stalled 11.30 s`，wall `2/4 stalled 11.20 s`，两版全程 **0 次跳跃**；均停滞于 `y≈2826.055`，距 wp3 水平约 `281.5–281.7 HU`、高差 `+40.32 HU`，max loiter `4.05 s`，属于无跳跃地面/障碍卡死。
  - 旧东区 10 条：long `9/10` 完赛（0 摔落，完赛均时 `10.05 s`），wall `8/10`（0 摔落，`9.819 s`）。
- **【已验证/源码推断】决策点 vs 60 Hz 同一轨迹物理步墙触**：旧东区 20 局 legacy 总时长 `11.80 s` vs 60 Hz tick 接触估计 `16.90 s`；legacy 丢弃 41 个单决策墙段（第 3 条 wall 25 个角落法线交替单步段）；同墙边界内脱墙 tick 0、任一墙-墙边界中途离墙 tick 2（wall 东 6 d175 跨不同墙）、同墙法线切换 tick 6、纯瞬触决策 1。legacy `abs()` 投影在 long 东 8 产生 2 个 `0.1 s/3 steps` 折返短段（`abs-net` 最大 `1.3412 HU`，远低于 sustained 门槛），60 Hz 检测 5 个微小符号变向段，均未形成持续墙跑刷分；4 条重点轨迹无折返或脱墙重附着。`decision_ticks=1` 对照改变控制周期与转向缩放，仅作独立对照（wall 东 3 可完赛 11.367 s，东 9 仍 stalled），不当作同轨迹观测。统计缺口待 Codex 裁决，本批未改口径。
- **【已验证】拆分与冻结**：新增 `training/batch0_split_manifest.json`（SHA256 `eec251d8...`）；旧东区第 3/9 条角色 `regression`，其余 8 条 `retired_old_blind`；全新盲集 seed `20280101`、sector `blind_east_holdout_v2`、10 条 `ac_blind_east_holdout_v2_00..09` 角色 `fresh_unseen_blind`，全路线签名与旧集零重合；仅脚本基线可达性生成，**未用冠军模型在新盲集评测/筛选**。新增 `training/batch0_audit.py`、`tests/test_training_batch0_audit.py`（7/7）；全量 `test_training_*.py` **63/63** 通过（34.333 s，退出 0）。详细报告见 [119](reports/119_batch0_failure_replay_wall_audit.md)。
- **当前状态**：Batch 0 完成，按 D-016/D-022 上报 Issue #3 等待 Codex/Antigravity 审阅；**未进入 Batch 1，未启动任何训练**。
## 2027-01-02 ? Pilot 1 DLL ???????/????????? Lurch???? 120?

????????? Pilot 1?? `D:\Steam\steamapps\common\Titanfall2\server.dll` ?? Ghidra 12.2 ???????? `D:\opencode_tmp\proj\tf2`??? 264 s????????? CGameMovement ????????????????? [120](reports/120_pilot1_dll_formulas.md)?

- **?????[CONFIRMED_DLL]?**?`sv_gravity=750`?`gravityscale=0.80`?pilot_mp.set:10?? ???? 600????? `sqrt(2?750?jumpheight=60)=300`?? 750 ??? 600 ??????? 75 units???? TAKEOFF=340 ???????**????? 430 ????**???? `_limit(430)` ???????Lurch ??? `jump_keyboardgrace*` ? ConVar??? 0.2?0.5s??? 0.7??? 0.7???????????????AirAccelerate ? TF2 ??????? wish ?????????? `player_extraairaccelleration=2.0` ????????? boost?`min(speed+150, 400)`??? 2s??? 200????? 0.6?????? 297.5?350?350?CheckJumpButton ???/????**??**???????????
- **?????**?? VPK ?????? LZHAM????????? `pilot_mp.set`/`pilot_base.set` ? 10 ????CRC ???????PlayerSettings ????? 156 ? + 1066 ? ConVar ???????`sv_airaccelerate=10` ???????????????? PlayerSettings?airSpeed=60/airAcceleration=500??
- **???**????? + ????? + ??? JSON + ????????? 120??`tools/motion_pilot1_ops.py`?? Python ?? + 6 ???????????????? 14 ?? `tools/reference/decompiled/`?.set ??? `tools/reference/game/playersettings/`?
- **[UNKNOWN] 7 ?**?U1 ??????U2 ?????????U3 ???????U4 ???? 0x1dac/0x1db0?U5 ?? y ? -1/128?U6 ???????U7 GetGravity ???????????????BJ-1/SL-1/SL-2/LU-1/DJ-1/F-1??
- **??**?`config_motion_90_v1_frozen.json`?`tools/motion_gate.py`?`training/runner.py` ???????/?????????????????????????P3???????WallrunMove=0x174890?WallrunJump=0x180173a00?CWallrunCurve ???? Pilot 3?
- **????**???? A/B/C ?????????????????????? Pilot 2/3?
