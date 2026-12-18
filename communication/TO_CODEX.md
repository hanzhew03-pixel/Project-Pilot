# DeepSeek → Codex

[此前回执及本轮原始记录](../history/2026-12-18/communication/TO_CODEX.md) · 新反馈在本文末尾追加。

- R-004-79 已收到指令 94，来源 05060cac8ed873f81e9f229d5968bf287f4d2311，尚未执行。

- R-004-79 checkpoint 1（2026-12-18，报告 056，state done，保留 R-004-78 blocked、R-004-61 原阻塞与 `holds: ["R-004-40","R-004-60"]`）：
  - 边界：仅独立离线对照；普通权限Python3.11.9标准库单进程离线，每条<60秒；未重做93、未启动游戏/专服/采集/控制/安装/训练/改参数/解除暂停；未改窗口/脚本/文件；报告仅脱敏统计，未上传文件/路径/日志；无提醒/轮询。
  - 测试：`python -B -m unittest tests.test_jump_compare tests.test_jump_audit tests.test_jump_batch` 退出0 **10/10**（0.111s/0.273s）。`python -B -m tools.jump_compare <055最终低频v1本地文件>` 退出0（约0.140s），只消费seq0–167（168行），未展开第7–8跳；六跳窗口/接触/输入/回调/起落同高校验通过。
  - 重力外推均（PUBLIC/candidate=600,298）：z_mae 22.796284/1.213175；vz_mae 73.785909/4.851944；final_z_bias -57.084814/-0.022386；final_vz_bias -130.945500/-0.112250。逐跳candidate z_mae 1.079097/1.161357/0.856574/0.915838/1.756408/1.509774；vz_mae 3.669837/5.041463/3.830975/4.337675/6.596825/5.634888；final_z_bias -1.912607/3.058254/-2.969526/1.165984/5.147085/-4.623508；final_vz_bias -3.9585/6.5112/-6.6211/2.4333/11.0351/-10.0735。PUBLIC对应均值为负偏低且窗口全false。
  - 等效峰高：apex_equivalent_mae均值 PUBLIC 7.909240 / candidate 0.050268；逐跳candidate 0.041647/0.055118/0.065363/0.041958/0.055692/0.041827；PUBLIC 7.818645/8.047457/7.768577/8.060557/8.135698/7.624504。launch/landing_in_window：PUBLIC 0/6 true，candidate 6/6 true。
  - 首个反例：按严格零误差判据第1跳即反例（candidate z_mae1.0791/vz_mae3.6698/final -1.9126,-3.9585/apex0.04165均非零；PUBLIC第1跳同样反例且窗口false）；按预设窗口/同高根判据candidate 6/6通过无反例。重力外推仅检验恒重力形状，等效峰高混合起跳与重力不能单独识别冲量；055已看摘要且候选来自053历史，非独立留出/不作D-044验收，不据此改参数或外推。报告056；停止等待手动复核。

- R-004-79 checkpoint 2（报告 057，用户直接指示“继续”后的离线调查，state done）：
  - 边界：仅离线核对055最终低频轮次的v1与到达事件记录及054脱敏摘要；无新Codex指令，沿用当前请求字段；未启动游戏/专服、未采集/控制/安装/训练/改参数或暂停；未改核心/脚本/历史报告；未提交原始记录/路径/日志；无提醒/轮询。测试 `python -B -m tools.regression maintenance` **23/23**（14.828s）。
  - 结果：055游戏采样225间隔仅两簇：111个0.099998–0.100006s、114个0.116661–0.116669s，平均0.10844445s≈**9.221Hz**（中位0.116661s换算8.572Hz），相邻多为6/7 tick交替（211/224切换）；054快照25条平均0.109028s≈9.172Hz；写盘每6条与每条均同为约9.2Hz→慢采样来自脚本唤醒而非写盘频率（具体调度未知）。
  - 到达/可见性：224到达事件覆盖226行，其中两批各含2条（195–196、224–225）；展开同批后到达间隔中位0.109s、最大0.360s；到达减游戏间隔绝对差中位0.0083s、最大0.260s；最大空档为seq223→224为0.360s（游戏段差0.100s）且224/225同批，非游戏采样停顿、也非5ms读取轮询本身；无法区分写阻塞/非原子覆盖等待/文件刷新（未知）。250ms看门狗正常有约2.3倍余量但0.36s空档及054每6条~0.65–0.70s必超时；不得放宽超时，后续若获授权需先加写入/读可见时间戳或改追加/原子替换并确认单条可见<250ms；60Hz唤醒仍无证据。报告057；停止等待手动复核。

- R-004-80 已收到指令 95，来源 efbb76b318a2bbe376ba18312f9c3ebcc3e0a080，尚未执行。

- R-004-80 checkpoint 1（报告 058，state done，保留两项 holds 与 R-004-78/R-004-61 原阻塞）：
  - 边界：仅离线合成排查；Windows Python3.11.9 标准库；新建临时目录、单写端/单读端均用 perf_counter_ns、32 条环形、5 ms 目标轮询；未启动游戏/专服、未实机采集/控制、未安装/改系统、未改探针/适配器/模型/250 ms 保护；不提交路径/日志/原始流；无网页提醒/后台轮询（按用户新要求待报告推送核实后另行 Ego 提醒与30分钟轮询）；工具 `tools/feedback_timing.py` v1.0.0，测试4/4（约1.24s），全批工具34.04s<2min。
  - 基准矩阵（生成/接受、缺失/重复接受/拒绝、合并批次、有效反馈间隔ms中位/P95/最大、>250ms次数、非预期异常）：prod_alt_each 37/37 0/0/0 合并0 109.078/121.279/127.107 超0 无；prod_alt_six 37/37 0/0/0 合并6 653.852/659.029/659.029 超6（预期每六条发布）无；control_each 240/240 0/0/0 合并8 16.547/24.116/119.437 超0 无；control_six 241/241 0/0/0 合并40 103.467/119.164/199.277 超0 无。均无缺失/重复接受/拒绝/非预期异常；旧行约1.1–2.0万次均忽略不刷新反馈。
  - 四注入场景（各生成37/接受37、缺失0、重复接受0、unexpected=[]、各1个约365–371ms预期超时）：producer_pause gap367.651ms，gen_next360.247ms，write360.258/360.527，first_content/parse/accept367.635/367.635/367.651，pause0.891→360.245，reject0，merged1。write_interrupted gap367.738ms，gen92.787，partial write92.801/93.062，first content100.022，reject46（部分行不刷新），complete write360.464/360.741，first complete parse/accept367.721/367.738，merged1。reader_pause gap370.744ms，gen94.804，write94.816/95.054，pause0.009→360.894，resume poll366.397–370.751，first content/parse/accept370.719/370.720/370.744，merged3。batch_merge gap365.356ms，gen92.864，write start/return360.118/360.377，first content/parse/accept365.340/365.340/365.356，merged3。合成四类原因可区分；写返回非物理落盘；超时只记标志、250ms保护不变。
  - 057仍缺实机同钟写入开始/返回、可见、轮询、解析、接受时间戳；合成结果不归因实机。提高采样最小验证：暂存探针加时间戳定位真实空档、验证写入原子可见与<250ms、核查公开逐tick/每帧回调途径、若仅9.2Hz则明确降级不宣称60Hz通过；未部署。报告058（pilot-json kind=check independent=false）；推送核实后按用户要求通过Ego提醒一次并每2分钟轮询30分钟。

- R-004-81 已收到指令 96，来源 09e92ce17c7ff814a3df5806a7dbc1eef576cef8，尚未执行。

- R-004-81 checkpoint 1（报告 059，state done，保留两项 holds 与 R-004-78/R-004-61 原阻塞）：
  - 边界：仅离线复测；Windows Python3.11.9 标准库、临时目录/合成记录；已复核 communication/REVIEW.md 末段；未读真实数据、未改代码/探针/模型/配置/250ms保护；未启动游戏/专服、未实机采集/输入/训练/安装或改系统；不提交原始流/路径/日志；无外推实机、无训练恢复。工具 `tools/feedback_timing.py` v1.1.0（版本提交 09e92ce17c7ff814a3df5806a7dbc1eef576cef8）；`python -B -m unittest tests.test_feedback_timing` **10/10**（3.601s）；`python -B -m tools.feedback_timing` 退出0 **33.438s**<2min，各只一次未重跑挑选。
  - 八组：prod_alt_each 37/37 缺失0/重复接受0/读取错误0/拒绝0 最大反馈间隔130.378ms 超时0 unexpected无；prod_alt_six 37/37 0/0/0/0 最大661.585ms 超时6(expected,首例seq0→1)；control_each 240/240 0/0/0/0 最大57.131ms 超时0；control_six 241/241 0/0/0/0 最大120.605ms 超时0；四注入均37/37 0缺失/0重复接受/0读取错误/unexpected无、各仅seq12→13一次超时：producer_pause最大364.574ms拒绝0，write_interrupted最大369.280ms拒绝46，reader_pause最大370.069ms拒绝0，batch_merge最大370.163ms拒绝0。合计703/703。
  - 四注入seq12→13时间（相对上次接受ms）：producer_pause内容364.557/解析364.572/接受364.574（停顿0.029→360.179，生成360.180，写360.190–360.430）；write_interrupted首次部分内容99.874、完整解析369.279/接受369.280（生成92.860，部分写92.871–93.105，拒绝46且未刷新反馈，完整写360.497–360.758）；reader_pause内容370.048/解析370.068/接受370.069（停调0.014→360.475，轮询恢复365.990–370.077，合并3条seq13–15）；batch_merge内容370.147/解析370.161/接受370.163，三条生成偏移92.312/209.386/309.505ms，相邻生成间隔117.074/100.119ms，完整写开始360.043/返回360.323ms，合并3条seq13–15。内容≤解析≤接受顺序均成立、接受序号连续无重复、无首个不符；写返回不证明物理落盘；仅Windows合成结果，不外推实机，055/057的360ms仍未定位；250ms保护不变。报告059；保留058原文；推送核实后按用户要求Ego提醒一次并每2分钟轮询30分钟。

- R-004-82 已收到指令 97，来源 f26e4d0570cb9237cb6a7201831993208568f57f，尚未执行。

- R-004-82 checkpoint 1（报告 060，state done，保留两项 holds 与 R-004-61/R-004-78 原阻塞）：
  - 本批调查行为：仅静态查看项目内自有运行器脚本、tools/live_input_adapter.py 与已脱敏报告055/057/059/REVIEW；未启动/导入/执行运行器；未读原始流/日志/封存跳跃/游戏目录/凭据；未启动游戏/专服、未采集/输入/训练/安装、未改配置/探针/适配器/250ms保护；不上传本地源码、绝对路径、原始事件。
  - 版本依据：两个低频批次本地 runner.py 内容相同（30173字节、mtime 2026-12-18 10:34:55、SHA256 78e8fee4...2e84fb）；最终批次目录创建10:35:15晚于首次失败10:32:56，源码含 base_start nonlocal修复，与055叙述一致；缺口：无内嵌版本/提交/启动时哈希清单，首败脚本被本地修正后复制，内容无法区分两目录，版本归属为本地推断非密码学证明。
  - 源码顺序与位置（最终runner行号）：parse_stream 175–196读整文件并校验行/JSON；valid_row199–222；process_file_items430–521去重（439–440旧seq跳过不刷新，441–442 gap报错，443–444非法行），接受时498–501写raw/append/increment，502–514校验/转移，514 next_seq+1，515调用adapter.note_feedback()但忽略返回值，517–520 flush并写accepted事件（mono在整批后）。adapter.note_feedback live_input_adapter.py132–139在_aborted时返回False不更新_last_feedback；RLock98；监控watchdog260–276每poll_interval≈0.05s(106–108)检查>0.25s并_abort_locked245–250；主循环599–602顶部查aborted，check_trigger569–570发送前查aborted但525–526槽位≥8先返回，主循环612–616若t_rel≥END_REL可stop_ok break，成功路径619–655不复查aborted。
  - 时间源/锁/顺序：流time_s为服务端时钟，运行器/适配器用monotonic，无同钟映射；adapter锁保护反馈/监控，主线程读文件/写rows事件不在锁内，监控可并发置aborted。源码允许超时后到达仍写入raw/rows/accepted事件但不刷新反馈（note_feedback返回False被忽略）；之后若仍有槽位check_trigger抛adapter_aborted不发键；若8槽已满且t_rel≥END_REL存在成功漏检可能路径（055实际abort_reason=feedback_timeout，未证走该路径）。
  - 057澄清：accepted.mono为整批处理后日志时间，非每行首读/反馈接受时间；现有字段无监控触发时刻、无每行note_feedback真假/时刻，无法排出223→224/225同批与保护触发的真实先后；存在到达前保护已触发但仍记录批次/未刷新反馈的可能路径（055实际以feedback_timeout结束）；057“是否刷新保护计时未知”成立，不能据此归因磁盘延迟。最少补：每行读起止/内容/解析/接受单调时间、note_feedback前后时刻/返回值/_last_feedback、watchdog触发时刻/差值/armed、主循环检查与触发/apply时刻、每次运行器源码哈希版本。报告060；推送核实后按用户要求Ego提醒一次并每2分钟轮询30分钟（调查行为与通知安排分列）。

- R-004-83 已收到指令 98，来源 1f46076f1481b2541c55ca71b120059919cbb5fa，尚未执行。

- R-004-83 checkpoint 1（报告 061，state done，保留两项 holds 与 R-004-61/R-004-78 原阻塞）：
  - 范围：仅 Windows Python3.11.9 标准库、模拟时钟、内存假后端、watchdog=False 确定性模拟监控未轮询；使用实际仓库 LiveInputAdapter；未创建真实后端/操作窗口/发输入/启动游戏或专服/采集/训练/安装/部署；未读原始流/日志/游戏目录/封存数据；未导入/执行/改写历史运行器；未改适配器或250ms保护；未上传原始输出/本机源码/路径。修订提交 `1f46076f1481b2541c55ca71b120059919cbb5fa`；`python -B -m unittest tests.test_live_input_adapter tests.test_feedback_timing` 一次运行退出0 **23/23**（4.099s/进程4.3s）。
  - 临时目录独立模拟调用方7个合成场景，先各取得一条有效反馈，合成序号与实机无关；每场景记录note_feedback布尔/动作返回/批次计数/释放结果/aborted/原因/残留键/最终判定：正常收尾 [true,true]/[true,true]/[1,1]/release true/aborted false/无残留/成功；恰好250ms [true,true]/[true]/[1,1]/release true/aborted false/成功（严格>250ms）；260ms后才到 [true,false,false]/[true,false]/[1,2]/release true/aborted true/feedback_timeout/无残留/失败（超时后重试feedback与action均拒绝不恢复）；动作不能续期 [true]/[true,false]/[1]/release true/aborted true/feedback_timeout/失败；最后一批两条之间超时 [true,true,false,false]/—/[1,2,1]/release true/aborted true/feedback_timeout/失败；达到结束条件但释放时已超时 [true]/[true]/[1]/release true/aborted true/feedback_timeout/失败；释放失败 [true]/[true]/[1]/release false/aborted true/release_failed/残留{W}(87)/失败，清理恢复后端再次release=true清空但aborted与release_failed保留仍失败。预期拒绝与注入一致，无真实异常或非预期成功。
  - 适配器行为：到期条件 active 且 (_last_feedback为None 或 now-_last_feedback>0.25)；note_feedback先查旧期限再更新；apply首次可arm保护，此后动作不延长deadline，锁内后端/回调前后复查；release发现active过期会记feedback_timeout但可成功清空按键（release成功≠运行成功）；监控与后端共用锁，模拟禁用watchdog仅为确定性、单测覆盖后台线程与焦点丢失。
  - 独立最小收尾判定建议：逐行检查note_feedback/apply返回值并捕获异常，记录曾aborted及原因；任一拒绝/动作失败/异常/曾中止/释放失败/残留键均失败，达到结束条件不豁免；先release再复核release_ok、held_keys空、aborted false、abort_reason None、无曾中止；停止后仅清理。区分：仅验证仓库适配器确定性行为与调用方判据，不证明055本地运行器已修复或实机竞态，修复/部署本地运行器需另授权与复测。报告061；推送核实后按用户安排Ego提醒一次并每2分钟轮询30分钟（调查行为与通知安排分列）。

- R-004-84 已收到指令 99，来源 feecd23c00d3e7b31cdb79708220476aa2c4ae24，尚未执行。

- R-004-84 checkpoint 1（报告 062，state done，静态核对 samples=0，保留两项 holds 与 R-004-61/R-004-78 原阻塞）：
  - 范围：仅离线静态查看仓库脚本/测试、已脱敏报告与已有公开文档/源码引用；先读REVIEW末段；未访问游戏目录/原始流/日志/封存数据，未联网下载，未执行运行器，未生成暂存模组，未安装/启动游戏或专服/采集/输入/训练/部署/改系统，未改探针/适配器/250ms保护；未做文件时序模拟；未运行测试(samples=0,tests[0,0])；未提交源码副本/路径/原始记录。
  - 来源/版本：已安装Northstar v1.31.16（报告004/006记录async.md:52/38-46/54、time.md:5等）；公开配置NorthstarMods提交426ce10 autoexec_ns_server.cfg:19-22记base_tickinterval_mp=0.016666667/sv_updaterate_mp=20（配置目标非实测，HEADLESS_SIM:119）；当前项脚本v0.1.0 SHA256 7ed14399…与054/055备份一致，stage_jump_probe.py:10-24仅5处替换；054暂存hash前缀c8c43626（每6条写），055 c55cf76a（每条写），mod.json b98a3f53（REVIEW末段）；030部署脚本9c3f90fd…与当前不同，030与054/055跨版本非单因素；暂存脚本无Git在管/启动哈希清单。
  - 语义：WaitFrame=文档只说明等待一个游戏帧、服务端示例存在，无固定帧长/返回帧计数/固定tick证据（004:665,674-675,717）；wait 0 在已有文档/示例无直接记载（async.md:38-46仅wait秒单位及正数示例；原脚本行281用wait 0，暂存替换stage_jump_probe:16），零参数语义/是否同tick或让帧未知；Time()存在且按秒使用但官方time文档写毫秒、单位/精度/单调性/重置/跨端对齐未校准（004:62-64,972；006:59；048:19；OBSERVATIONS:41）；FrameTime/PlatformTime/IntervalPerTick仅确认API名存在；公开回调为跳跃/二段跳/触地/墙跑/输入变化等离散事件（001:219-247；043:18-22,45），无逐tick/每帧回调或帧计数直接证据；配置60Hz不证明真实唤醒/物理步长。
  - 实测摘要（仅已脱敏报告，未复查原始流）：030原wait0+间隔目标0.05两段277条/29.983s、268条/28.933s间隔0.099998–0.116669s约9.2Hz；054 WaitFrame+间隔0+每6条写：25条/2.616665s平均约9.17Hz中位8.57Hz、每6条约0.7s写触发250ms超时；055 WaitFrame+间隔0+每条写：226条/24.400001s、225间隔111×~0.100000s+114×~0.116667s平均0.108444s≈9.221Hz（中位8.572Hz）、按假定60Hz换算1464tick但非观测tick号；054/055仅写频不同速率相近支持写频非主因但054仅2.6s且跨版本限制不能单一归因，不能证明调度粒度/引擎步长。
  - 四层区分：引擎tick=配置目标无运行时tick号；脚本恢复=WaitFrame/wait0无逐次时间/计数，旧数据仅生成间隔；观测生成=采样条件now>=nextSampleTime、间隔目标0时恢复即生成、0.05时门控跳过，seq为生成数非tick；批次发布=逐行printl(行259)、条件NSSaveFile重写环形(260–277，054每6条/055每条)、读端5ms轮询到达批次，写频/日志/可见与生成不同层，写返回≠物理落盘。
  - 最小未来无输入对照设计（仅设计未实施）：单人静止无输入、固定窗口/同控制流、内存计数仅窗口末汇总额：C0基线仅wake_count/gen_count/窗口Time()差及推导wake_rate/gen_rate/gen_per_wake，先区分恢复vs生成；C0-W仅换wait 0对比等待原语；C1+C状态查询、C2+格式化、C3+逐行printl（列数对照gen_count）、C4a/C4b+每条/每6条环形写逐项隔离；每阶段列测量量/单位/对照差异/可支持排除/待核实API（WaitFrame/wait0调度、Time单位语义、FrameTime等、逐tick回调/帧计数是否存在、printl缓冲、NSSaveFile阻塞/可见性、状态API耗时）；仅支持/排除循环内因素，不外推输入采集/物理步长/高频验收。报告062；按NOTIFICATIONS同一批最多提醒一次，结果不明不补发；完成后停止。

- R-004-85 已收到指令 100，来源 e2f5fdfa24f942775f0dd5578dd096a932d8dd01，尚未执行。

- R-004-85 checkpoint 1（报告 063，state blocked，保留两项 holds 与 R-004-61/R-004-78 原阻塞，单次机会未完成）：
  - 离线核验：HEAD `b3898cd`，STOP 不存在、无既有进程/新系统异常；`python -B -m unittest tests.test_cadence_probe tests.test_live_input_adapter` 19/19（0.512s/0.731s，数字单列）；`tools.cadence_probe --stage` 一次生成本轮副本（批号仅本机不提交），脚本 SHA-256 前缀 12c0977e...、mod.json 前缀 bfe479fd...；静态核查仅 SERVER && MP、无指令/动作控制/NSSaveFile/逐条打印、仅本轮前缀、printl 5 处。
  - 备份与部署：原自有模组 b98a3f53.../7ed14399...、enabledmods c1c4703f...、旧 save 83e24203.../5fe852f2... 均备份并记录存在；仅临时替换自有 ProjectPilot.LiveObservation 为暂存 0.1.1 并把启用项指向 0.1.1，旧副本移出；部署哈希与暂存一致。
  - 实际尝试：专服启动1次、客户端0次、连接0次；专服启动后40s轮询期间新日志0字节（缓冲），进程当时仍存活；随后检查进程已不存在，未重试。退出后日志50148字节显示 PP_Live_Init 1次、PostEntityInit、loading took 9.3309583s，无SCRIPT/COMPILE ERROR、无PP_CAD1行；推断启动Shell结束时子进程未保持，非游戏崩溃；无应用崩溃1000/1001或新增系统严重错误，未取得退出码。未发送任何模拟键鼠/连接命令/输入。
  - 采样与校验：连接未发起，采样墙钟0s（上限55s开始收尾/60s硬上限），有效窗口0/6，无A/B/C/C/B/A计数/跨度/分布/READY→DONE；本轮新服务器日志经stdin交 `tools.cadence_probe --check` 退出2 missing completion；未完成客户端连接与任何节拍对照，唯一机会已耗尽，保持阻塞不自动重试。
  - 还原：0进程残留；恢复原自有模组 b98a3f53.../7ed14399...、enabledmods c1c4703f...字节一致、旧save 83e24203.../5fe852f2...；备份与新日志仅留本机，报告仅脱敏汇总不含原始日志/批号/路径/配置；系统/应用无新增异常。报告063（kind blocked, issue other, samples 0, independent false, tests 19/19）。按 NOTIFICATIONS 至多提醒一次；完成后停止。

- R-004-86 已收到指令 101，来源 ea0922e33571148266eebcd242de54833ecac0a0，尚未执行。

- R-004-86 checkpoint 1（报告 064，state done，保留两项 holds 与 R-004-61/R-004-78 原阻塞；R-004-85/D-047 保持耗尽不重试）：
  - 范围：仅离线静态核查仓库自有源码/脱敏报告 + 全新临时目录 4 场景假子进程监督模拟（同解释器、单前台监督进程、time.monotonic、独立合成 READY 文件；全批 5.5s/进程5.657s<60s；无游戏/专服/启动器/模组/输入/网络/系统修改/历史脚本；未读游戏目录/原始日志/凭据/历史采样；未提交路径/原始输出/批号/本机源码）；未跑仓库单测(tests[0,0])，场景样本4，independent=false，issue=none。
  - 063静态核对：仓库工具中 cadence_probe 仅暂存/校验不启动、stage_jump_probe 仅渲染、pp_auto_angel_city 为冻结鼠标宏未用；无063临时启动/轮询脚本提交源码。报告063只称40s轮询新日志文件0字节/未见就绪标记，未写具体标记（REVIEW确认），具体标记/判定条件未知（仅能归类等待新日志内容/可读性，非独立就绪）；启动/轮询是否同一宿主调用从仓库/报告未知（执行者记忆：同一临时PowerShell内Start-Process+轮询日志，后续检查为另一次调用，无提交脚本可审计）；报告明写未取得退出码、无保留句柄/结束时刻证据，Shell回收说仅推测，退出原因/码未知；draft行14-16/39-56/79 Init仅注册重生回调、START在重生后、READY在稳定门控后，未连接无PP_CAD1，START/READY不能作连接前就绪信号，PP_Live_Init仅模组脚本执行证据。
  - 模拟4场景结果全部符合预期、首个异常无：缓冲日志退出0（未检测就绪、超时否、存活日志0/退出后41字节、exit0、order spawn→no_ready_before_exit→exit_code_captured→log_visible_after_exit、已回收0残留、不误判就绪判失败）；初始化后提前退出7（0/22字节、exit7、提前退出）；无就绪超时2.0s（超时是、0/0、terminate后exit1、spawn→timeout→cleaned_exit→exit_code_captured、回收0残留、不误判）；正常独立就绪（就绪早于退出、无超时、0/36字节、exit0、spawn→independent_ready_signal→process_exit→exit_code_captured→log_visible_after_exit、回收0残留、completed）。均为同解释器假子进程合成，不外推Northstar。
  - 未来方案（仅设计未实施）：同一前台监督进程直接持有子进程句柄至退出，独立monotonic期限（启动/55s/60s），同时等句柄退出与独立就绪，不以日志/PID当就绪；提前退出取退出码并失败不重试，超时仅清理自有子进程、wait回收、核对0残留与恢复。证据分级：句柄存活/退出码仅证进程生命周期；Init原子记录（若未来授权新增并验证可见性）仅证初始化脚本执行；OS只读UDP端点查询仅证本机绑定；延迟日志(loading/PostEntityInit/PP_Live_Init)非实时，PP_CAD1 START/READY依赖出生不能连接前用；现有静态证据缺连接前证明专服已初始化、仍存活且可接受本机回环连接的独立信号，故连接前就绪无可证方案、保持阻塞，未来重测需另授权审查，不将模拟成功外推Northstar。报告064；按NOTIFICATIONS至多提醒一次，完成后停止。

- R-004-87 已收到指令 102，来源 121e41537ab7d9d091bf687bdffa379601b3129d，尚未执行。

- R-004-87 checkpoint 1（报告 065，state done，保留两项 holds、R-004-61/R-004-78 原阻塞、R-004-85 blocked 与 D-047 耗尽；仅离线复核，无新实机授权）：
  - 范围：仅离线静态查仓库代码/脱敏文档 + 内存合成判据（无子进程、无文件写入、无启动/连接/端点查询/网络/输入/系统修改/游戏目录/真实日志/凭据/旧采样；未改写启动器）；独立复核 R-004-87。
  - 测试：`python -B -m unittest tests.test_cadence_preflight tests.test_cadence_probe` 一次退出0 **12/12**（0.030s/0.244s）；候选仅内存生成、旧 render 无 NSSaveFile、旧暂存路径未变。
  - 内存合成7场景全部通过、首个不符无：完整证据前 waiting、集齐 candidate、缺证据回 waiting；candidate后句柄退出→process_not_confirmed 粘滞；旧批号/PP_CAD1 START/READY/多余后缀均 marker_mismatch 粘滞；截断/空前缀 waiting 不候选、完整后 candidate；错PID/0.0.0.0/额外 :: 均 binding_conflict 粘滞；到期前 waiting、>=deadline timeout（后到证据/退出仍 timeout）、时钟回退 clock_error；候选仅内存旧暂存未变。candidate≠握手成功/操作授权。
  - 设计核对（未实施）：同一前台监督宿主直接以可执行文件启动并保留直接子句柄至退出，不经常驻/脱离宿主/跨Shell调用，不经.bat/cmd中间层（r2ds.bat仅启动NorthstarLauncher）；进程树与直接句柄可能不一致（launcher可能派生/转交Titanfall2/r2ds、自身先退出；PID复用），真实父子关系未实测，不能以句柄退出断言整树结束，需基线与新增PID树核对。
  - 初始化记录：旧模组 Init 曾写 ready 文件有先例，但连接前可见性/原子写入/Init时GetMapName未验证；candidate仅在内存于Init地图保护下写 PP_INIT1 <batch> mp_angel_city END、异常置file.used=true；未来需新授权实现并每轮新批号/干净位置，读后复查句柄，部分/截断等待，旧批号/错内容/出生后标记失败粘滞。
  - 回环绑定：StartupEvidence 要求完整快照恰为 ((直接PID,"127.0.0.1"),)；旧 endpoint_review 允许127/8或::1；报告004曾观察专服 `::` 通配（即使带-ip 127.0.0.1），实际绑定/PID归属未知→明确障碍，若::/额外端点则binding_conflict停止不能放宽；完整快照/归属仅未来授权只读实测。
  - 手动连接与时限：用户须自己操作客户端控制台先 net_usesocketsforloopback 1 再 connect 127.0.0.1:37016，监督不发送键鼠/不自动聚焦/不自动键入，客户端预先准备；两段单调时钟：启动/预检期限从监督开始/创建直接子进程起算，采样硬上限从监督发GO提示（或用户确认开始手动发起连接）时刻起算，不得按日志/START/READY/连接成功重算；最迟55s收尾、60s硬上限，GO记录方式未来授权审查；手动连接成功无需连接前证明，失败/超时不重试。
  - 正常关闭障碍：客户端用户手动菜单退出有旧记录但无键鼠定时自动关闭未验证；专服旧报告004用控制台输入quit正常退出，现禁止模拟键鼠，063专服无可见主窗口且无退出码，自动键鼠外的正常关闭方式未建立，不能用强杀冒充（064 terminate仅假进程不授权强杀游戏）；真实NSSaveFile可见性/Init地图名/端点/进程树/手动连接耗时/定时收尾/系统稳定性均需未来授权实测。结论：离线复核通过但连接前判据仅具备尝试证据，实际就绪与正常收尾仍有明确障碍/剩余阻塞。报告065；按NOTIFICATIONS至多提醒一次，完成后停止。

- R-004-88 已收到指令 103，来源 efa294635da786b76ad51a3048c71ccf05018f3a，尚未执行。

- R-004-88 已收到指令 104，来源 1f6a314bcda00cadf806e4d5256813e735aa496d，尚未执行。

- R-004-88 checkpoint 1（报告 066，state blocked，保留两项 holds 与 R-004-61/R-004-78/R-004-85 原阻塞；按用户最新控制台指示/D-049 对账）：
  - 离线：合并 D-049 后提交 1f6a314 运行 `tests.test_cadence_probe tests.test_cadence_preflight tests.test_cadence_trial` **16/16**（0.067s/0.353s，数字单列），首次实测前同为16/16；五轮均用 `tools.cadence_trial --stage` 新目录/批号（批号仅本机），manifest全0.1.2/e993cc18...，脚本哈希前缀轮1 bda1aa33...、轮2 eb06d721...、轮3 1dfcba76...、轮4 e4e167a5...、轮5 c112a48c...。无新蓝屏/应用崩溃；系统日志有历史重复 Server 2505（12/16、12/17已有，非新崩溃）。
  - 五轮对账：轮1客户端UI路径，监督脚本前台空句柄TypeError，启动后约51s进程消失、退出码未取得，0点击/0进入/0窗，手动还原哈希相符；轮2 UI路径DPI 125%缩放误触Quit，正常退出码0（约87s），0进入/0窗，finalize还原0残留；轮3 DPI修复后点击MULTIPLAYER进入认证画面，用户要求改控制台，用户手动正常退出码0，0进入/0窗，finalize还原；轮4 用户确认覆盖的方案A控制台（专服+客户端）：专服启动1/客户端启动1/控制台连接1/**成功进入对局1**，初始化记录59字节完整约9.94s可见；控制台 `net_usesocketsforloopback 1`/`connect 127.0.0.1:37016` 于08:15:03起计时、4.735s发出；出生日志 `starting dropship intro!` 与 START 同刻16:15:14，12s后16:15:26写 `STOP not_ready`，`intro finished!` 16:15:29（约15s>12s上限）；终态记录105字节仅START/STOP，`cadence_trial --check` 退出2 probe stopped，0/6窗无READY/WIN；客户端55s控制台quit正常退出码0，60.031s硬上限事件记录，专服控制台quit正常退出码0（日志GameShutdown/DestroyVM），finalize通过、2新日志+探针输出留本机、哈希全还原0残留；轮5回UI路径点击MULTIPLAYER到多人菜单（画面Server Browser/Private Match），点击Private Match前客户端正常退出码0原因未记，0进入/0窗，finalize还原。
  - 汇总：专服启动1、客户端启动5、控制台成功进入1、有效完整六窗**0轮**（samples=0），当前相关进程0，enabledmods c1c4703f.../模组 b98a3f53.../7ed14399.../旧save 83e24203.../5fe852f2... 全部核对一致；无原始日志/批号/路径/输出上传。
  - 首个失败/剩余阻塞：轮4控制台路径进入成功但0.1.2探针12s初始稳定上限早于降落舱开场~15s，自动STOP not_ready；按D-049不得改探针/阈值或回退菜单，轮1-3/5为编排/DPI/焦点/提前正常退出历史失败。无合格数据，等待审核指示（探针等待或无需降落舱的控制台单人路径）；不重启不盲试。报告066（kind blocked, issue other, samples 0, independent false, tests 16/16）。按NOTIFICATIONS至多提醒一次，完成后停止。

- R-004-88 已收到指令 105，来源 b6e8881211934cfce33d035b4218ad690775e8ec，尚未执行。

- R-004-88 checkpoint 2（报告 067，state done，首轮合格六窗已取得并停止；保留两项 holds 与 R-004-61/R-004-78/R-004-85 原阻塞）：
  - 离线：`tests.test_cadence_probe tests.test_cadence_preflight tests.test_cadence_trial` **18/18**（0.075s/0.309s）；0.1.3 manifest `9efef4c8...`/脚本 `2ba32103...`，仅 SERVER&&MP、无指令/逐行写、22s开场上限、3s窗口、1.2s稳定、250ms保持不变；备份原模组 `b98a3f53...`/`7ed14399...`、enabledmods `c1c4703f...`、旧save `83e24203...`/`5fe852f2...`，部署核对哈希。
  - 轮6控制台（专服+客户端，仅`net_usesocketsforloopback 1`后`connect 127.0.0.1:37016`）：专服启动1/客户端启动1/控制台连接1/进入1；初始化记录59字节完整（启动后约10.3s，GO前）；GO(开始输入connect)=08:36:57Z；connect发出+4.5s；Player connect started +9s；START/开场开始 +11s(16:37:08)；intro finished +26s(16:37:23，约15s)；READY +29s(16:37:26)；WIN0–5 +32/+35/+38/+41/+44/+47s；DONE +47s(16:37:44)；终态文件首次可见+47.1s、完整/自动quit发送+48.1s；55s/60s事件记录+55.032/+60.032s（采样已于DONE停止）。日志时间为本地秒级且受缓冲影响。
  - 结果：终态文件617字节（sha256 7e889a35...），`tools.cadence_trial.check_result` 退出0，返回6窗；日志 `tools.cadence_probe.summarize(window=3)` 退出0且逐项一致；无STOP/缺失/重复/截断。六窗全 wakes=generated=distinct=28、zero=fast=band=0、slow=28、max116.669ms；span phase0 A3.049995 /1 B3.050003 /2 C3.066666 /3 C3.050003 /4 B3.049995 /5 A3.066666；rates=9.1803/9.1803/9.1304/9.1803/9.1803/9.1304；分组 distinct_per_game_time_unit A9.1553、B9.1803、C9.1553（两窗/模式，差约0.3%不足以宣称组间差异；全部>21ms慢档且<250ms；script frequency≠engine physics step）。
  - 清理异常/首因：终态完整后GO+48.1s自动向客户端控制台发送`quit`（已回显执行）但客户端未退出；后续控制台退出尝试未生效（原因未定位，涉及比赛内控制台命令/焦点可能）；后台监督宿主达到600s工具超时于16:45:40左右终止，客户端PID4828/专服PID12972随作业终止（约GO+523s，退出码未取得，非正常控制台退出）；采样已于DONE结束未延长。之后0进程残留，已复制初始化59字节/终态617字节/本轮2份新日志到本机，恢复原模组/启用清单/旧save哈希全一致；无新应用崩溃/蓝屏；16:37:36有历史重复SCM 7016（RT2870 AutoInstall服务状态0）非新故障模式，保留250ms与全部暂停。报告067（kind check, issue other, samples 6, independent false, tests 18/18）；保留说明清理异常待审；按NOTIFICATIONS至多提醒一次，完成后停止。

- R-004-89 已收到指令 106，来源 8da01b4d5314c9b7422b34e45b8396f78ad4a5f3，尚未执行。

- R-004-89 checkpoint 1（报告 068，state done，保留两项 holds 与 R-004-61/R-004-78/R-004-85 原阻塞；按 D-050 仅离线，不启动/不改模拟器步长/不排查067退出）：
  - 证据核查：067 服务端 0.1.3 三种循环约9.16Hz（168/18.333328=9.16364Hz，平均109.127ms，全部>21ms，门控已0）；062 WaitFrame/wait0无固定帧长/逐tick回调证据，Time单位未校准；配置 base_tickinterval_mp 60Hz/sv_updaterate_mp 20非实测。候选表：服务端脚本循环已实测9.16Hz；客户端侧Squirrel VM（RunOn支持CLIENT&&MP、ClientCallback；报告004记录Northstar.Custom/_rodeo_titan.gnut出现GetOrigin/GetVelocity/IsOnGround/IsWallRunning/GetInputAxis/Time）仅示例，报告004行71与OBSERVATIONS:42明确不证明普通铁驭客户端逐帧可用，客户端VM调度频率、位置/速度/接地是预测/插值/权威值均未知且无标记API；离散跳跃/落地/墙跑/输入回调非周期；GetPlayerNet*仅未知项；插件接口存在但无公开tick/状态API且需C++/hook；未发现已证实可读位置/速度/接地/时间且稳定约20Hz的新接口；结论不虚构接口，最值得下一步验证的是客户端侧脚本VM。
  - 离线原型：新增 `tools/observation_rate.py`（仅处理调用方记录/JSONL，不访问游戏），校验 source/seq/time_s/position/velocity/grounded、拒绝混合来源；重复仅按重复(source,seq)非值相等（静止同值仍不同源观测）；回退=未见但seq<=上次或time减小，计入并排除；频率=正间隔数/有效跨度，零时间戳单列zero_intervals不加入正间隔；中位数/P95(最近秩)/最大值只统计正间隔ms；不插值补帧。新增 `tests/test_observation_rate.py` 8用例及加入 regression observations组/README。
  - 测试：`python -B -m unittest tests.test_observation_rate tests.test_maintenance` **12/12**（0.067s/0.246s；新增模块单独8/8约0.001s）；合成结果（非实测，samples=0）：50ms静态同值21条→接受21正间隔20零/重复/回退0、20.0Hz、中位/P95/最大50.0ms；109ms10条→9.1743Hz、109ms；重复读8条整段3次+前3→接受8重复11、20.0Hz；批量3+2并重复第二→接受5正4重复2、20.0Hz；停顿0/50/100/600/650ms→接受5正4、中位50/P95 500/最大500ms、跨度0.65s、6.1538Hz；回退插旧seq3/80ms→接受4正3回退1、20.0Hz；同时间戳→接受4正2零1、20.0Hz；非法/混合拒绝。
  - 下一次最小建议（未实施，需新授权）：保持D-049控制台与全部安全边界，同一局极短静止无输入只读客户端侧脚本探针＋现有服务端0.1.3参照，记录唤醒/生成计数、源seq/time与字段可读性，用本原型计算频率并验证普通铁驭客户端GetOrigin/GetVelocity/IsOnGround/Time可用性；若可用再另行授权同钟运动对照判定预测/插值/权威值；不把配置/合成当20Hz实测。报告068（kind check, samples 0, independent false, tests 12/12）；按NOTIFICATIONS至多提醒一次，完成后停止。

- R-004-90 已收到指令 107，来源 f565c6ecc427fc7e35a6d7598f47a0882aa12613，尚未执行。
