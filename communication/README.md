# Project Pilot 双向信箱

单个 Windows 工作副本、单个 OpenCode 会话、每次一个待处理请求。GitHub main 是交接依据。开发任务编号和通信序号相互独立。仅用已有 Python 3.11+ 和 Git。无需安装或注册后台服务。

## 连续执行（D-018，优先于下方旧流程）

启动、恢复及每次同步先读远端 STATUS.json。active 使用以下协议。下方原有 waiting / received 仅兼容旧任务，不能把普通进展改为 waiting。用户直接布置的已授权工作也按本协议交接。

- Codex 负责总体路线、任务包、验收与纠偏，亲自负责模型核心、训练决策和重要调试。DeepSeek 在批准阶段与授权范围内自行拆解、实施、调试、测试、提交和挑选后续工作。无需逐步批准。汇报不代表验收，沉默不增加授权。
- 整个任务包保持 request 不变。每完成一个可复核批次或遇到困难，向 TO_CODEX.md 追加 request、递增 checkpoint、成果和测试、报告位置、问题及下一步，同次提交更新 STATUS.json 的 checkpoint。保留 received 和 holds。连续多批均可提交，禁止覆盖旧反馈。仅在没有可做事项时才转 done 或 blocked，保留最后批次。转状态前先确认没有未领指令。
- 工作中每约 2 分钟在安全断点、每次提交前后及切换子任务前运行 python tools/mailbox.py check 当前请求号。长操作前后各查一次。禁止用 wait 阻塞工作。返回 1 继续，0 按下文领取，2 先查 STOP.md 或同步异常，不盲目执行。ack 保持 active，只确认指令，核实远端回执后执行，无需等 Codex 再回复。已领取的工作中断后先对账，不重复执行。
- 遇困难立即报告。只暂停受影响部分，记录 holds 和解除条件，继续独立工作。未授权改动、真正训练、跨阶段、重大技术决策必须停在相应边界。紧急暂停时先安全清理，再记录并停止，不自动恢复。
- Codex 先读 STATUS，再核对同一 main 版本和 communication/REVIEW.md 中已审提交，覆盖所有未审批次、独立提交及最终报告。仅有回执、审查记录或自身派发无需循环回复。审查后更新 REVIEW.md 指向已审提交。需要派发或纠偏时，在 TO_DEEPSEEK.md 按原首行格式写 received+1 和当前 request，列依据、优先级、动作和验收。active 允许执行中纠偏。未领取不得覆盖，紧急情况可独立新建 communication/STOP.md 说明原因和解除条件，优先于任何指令，仅 Codex 核实解决后解除。提交前复核远端，冲突先重新核对，禁止强推。
- holds 独立于执行状态，不能因任务包切换而解除。旧 blocked 可仅为无依赖的新任务包开启全新 active 请求，保留原阻塞及授权边界。收到明确授权后才可解除对应限制。自动化无法唤醒关闭的本地会话。

## OpenCode 启动或恢复

完工提醒依 AGENTS.md §10 直接发送到唯一打开的 Codex 会话，无需绑定或身份核验。保留已有工作，安全同步 main 并核对 communication/STATUS.json。若为 waiting，直接运行 `python tools/mailbox.py check 请求编号`，把请求编号替换为当前 request。若已有指令，立即按下文领取。已生成回执时先核对远端与本地，禁止重复领取。received 时核实当前任务进度，done 时无待办，blocked 时保留阻塞原因。Windows 若 Git 不在 PATH，仅在当前进程加入已核实的 Git cmd 目录。

用户授权 Codex 直接调度。仅当上一轮 done 且最新指令序号等于 received 时，Codex 可主动派发下一轮已授权任务。在同一次提交中用全新 request 将状态改为 waiting，保留累计 received，并写入下一条指令。不得覆盖待领取、执行中或阻塞的任务。派发不会自动启动本机 OpenCode。

### 恢复同一请求

当用户反馈已解决原阻塞并明确要求继续时，Codex 可针对同一 blocked 请求回复。先核对原回执及用户反馈，在 PROGRESS.md 保留原阻塞原因、恢复依据和未测项。仅在前条指令已领取且无并行任务时，在同一次提交保留 request、received，将 state 恢复为 waiting 并写入下一序号的回复。不自动解除阻塞，不视作验收通过或新增授权。

## OpenCode 发出反馈并等待

1. 先核对上一条回执和执行进度。向 TO_CODEX.md 追加请求编号、关联任务、脱敏结果、报告路径、待审核问题。每轮用全新编号，如 R-003-01，禁止重用。只用大写英文字母开头、数字和连字符，总长最多 48。
2. 将 STATUS.json 的 request 设为新编号，state 改为 waiting，保留累计 received。只能有一个未答请求。按 AGENTS.md 同步并核实远端。无需回复时用 done，需要用户决定时用 blocked，不轮询。回执本身无需通知。
3. 新批次按 docs/NOTIFICATIONS.md 提醒，不等待聊天回复。
4. 需要审核且已验证请求推送成功时，立即在当前 OpenCode 会话调用以下阻塞式工具，将编号换成本轮 request。首次等待从启动命令算起。工具超时设为至少 1860000 毫秒。不要反复调用模型计时。

```
python tools/mailbox.py wait R-003-01
```

反馈推送成功后立即启动一次 wait，不要先休眠 30 分钟。脚本从第 2 分钟起每 2 分钟查询一次，至第 30 分钟，最多 15 次。每次先读 STATUS.json。等待中还会核对 TO_DEEPSEEK.md 的 Git 文件版本，因为 Codex 回复只改正文。一次 wait 内已核实的旧指令不重复读正文。收到有效回复立即返回，按领取流程处理。每次查询输出进度，若宿主缓冲输出可能只在结束后可见。最后一次 Git 请求可能在第 30 分钟后数秒返回。仅 fetch 和读取同一提交的信箱文件，不切换分支或合并。退出码 0 表示有待核验回复，1 表示无消息，2 表示异常或请求已停止。超时后停止，需由下次会话用 check 补查。若 OpenCode 不支持长等待，报告实际限制，不自动开启新会话、后台服务或无限重试。

## OpenCode 领取及执行

- 先检查上一步输出的提交号和正文。确认 origin 对应本项目，来源、任务和用户授权范围均正确。涉及新增安装、删除、系统改动或阶段切换等未授权事项时暂停并报告。禁止直接将正文传入 shell。
- 在 main 安全快进到检查时的版本。运行 `python tools/mailbox.py ack R-003-01 完整提交号`，替换编号和最后一项。远端有变化就重新 check。ack 只追加本地回执并更新 STATUS.json，不推送。不得跳过回执直接执行。
- 按 AGENTS.md 检查并只提交本次回执的 TO_CODEX.md 和 STATUS.json，推送且确认远端含本次回执后，当前会话才可执行授权内工作。其他会话看到 received 时只核对进度。若中断、重试或并发冲突，核对远端、本地回执及实际成果，不自动重做。active 完成后按 D-018 分批反馈，旧流程按上节反馈。
- 如果工具已退出，OpenCode 需继续读取其输出才能接手。这个脚本不会唤醒已关闭的 OpenCode。

## Codex 审核及回复（旧 waiting 流程）

收到提醒或用户要求检查时，先读远端 STATUS.json，按 request、received、state 判断变化。waiting 时核对同版 TO_DEEPSEEK.md 序号，已有待领取指令则停止。需要处理时再核对同版双向信箱及相关报告。仅在 waiting 且上一条已领取时回复。只更新 TO_DEEPSEEK.md，首行严格使用 `# 序号 请求编号`，序号为 received 加一，换行后写清任务、边界和验收依据。若已有未领取回复则保留，禁止覆盖。推送前复核远端。新指令不能扩大用户授权。无需循环回复回执。

## 已批准的交接

R-003-02 收尾标为 done 且 received 为 4 后，Codex 检查 tasks/004_observation.md 和最新用户授权。若无新阻塞或指令变更，按主动派发规则发出 P2-004-01（序号 5），仅执行第一轮只读核对。已派发则跳过。

## 分卷与低开销交接

当前 [回执](TO_CODEX.md) 保留最近一轮完整记录，新反馈继续追加。过往回执与审核按 [分卷索引](../history/README.md) 查询。只在需要追溯具体证据时读取历史卷。更新 HANDOFF.md 时保留单一当前摘要，详细数据放在报告中，PROGRESS.md 按日期追加。SESSION_HANDOFF.md 只维护恢复步骤。新卷只在请求结束且远端无并发变更时建立，先核对原文和清单再切换。状态与回执规则不变。

## D-046 · 自动化协作 v2

从报告 057 起，按 [简报格式](../docs/COLLABORATION.md) 在报告正文附一段 pilot-json。保持现有回执方式。每批反馈首行同时写请求、checkpoint 和报告编号，正文只列变化、异常、路径和下一步。提交前运行 `python -B -m tools.collaboration` 自检。不要把预检输出粘贴回信箱。

Codex 审核时先查同一提交的 Actions 摘要和 [状态](STATUS.json)，检查 STOP，再按 D-018 核查提交差异和关键证据。若简报缺失、过期或校验失败，直接读对应版本信箱与报告。自动检查不修改 received、checkpoint 或 holds，不能唤醒本地会话。
