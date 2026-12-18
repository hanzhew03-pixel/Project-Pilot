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
