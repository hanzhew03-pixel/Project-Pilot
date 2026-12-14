# Project Pilot 双向信箱

单个 Windows 工作副本、单个 OpenCode 会话、每次一个待处理请求。GitHub main 是交接依据。开发任务编号和通信序号相互独立。仅用已有 Python 3.11+ 和 Git。无需安装或注册后台服务。

## OpenCode 启动或恢复

跳过聊天绑定。保留已有工作，安全同步 main 并核对 communication/STATUS.json。若为 waiting，直接运行 `python tools/mailbox.py check 请求编号`，把请求编号替换为当前 request。若已有指令，立即按下文领取。已生成回执时先核对远端与本地，禁止重复领取。received 时核实当前任务进度，done 时无待办，blocked 时保留阻塞原因。Windows 若 Git 不在 PATH，仅在当前进程加入已核实的 Git cmd 目录。

用户授权 Codex 直接调度。仅当上一轮 done 且最新指令序号等于 received 时，Codex 可主动派发下一轮已授权任务。在同一次提交中用全新 request 将状态改为 waiting，保留累计 received，并写入下一条指令。不得覆盖待领取、执行中或阻塞的任务。派发不会自动启动本机 OpenCode。

### 恢复同一请求

当用户反馈已解决原阻塞并明确要求继续时，Codex 可针对同一 blocked 请求回复。先核对原回执及用户反馈，在 PROGRESS.md 保留原阻塞原因、恢复依据和未测项。仅在前条指令已领取且无并行任务时，在同一次提交保留 request、received，将 state 恢复为 waiting 并写入下一序号的回复。不自动解除阻塞，不视作验收通过或新增授权。

## OpenCode 发出反馈并等待

1. 先核对上一条回执和执行进度。向 TO_CODEX.md 追加请求编号、关联任务、脱敏结果、报告路径、待审核问题。每轮用全新编号，如 R-003-01，禁止重用。只用大写英文字母开头、数字和连字符，总长最多 48。
2. 将 STATUS.json 的 request 设为新编号，state 改为 waiting，保留累计 received。只能有一个未答请求。按 AGENTS.md 同步并核实远端。无需回复时用 done，需要用户决定时用 blocked，不轮询。回执本身无需通知。
3. 当前跳过聊天通知。仓库提交不会自动唤起 Codex，可在本地提示用户向 Codex 说“检查信箱”。不必等待用户确认即可开始轮询。
4. 需要审核且已验证请求推送成功时，立即在当前 OpenCode 会话调用以下阻塞式工具，将编号换成本轮 request。首次等待从启动命令算起。工具超时设为至少 1860000 毫秒。不要反复调用模型计时。

```
python tools/mailbox.py wait R-003-01
```

脚本第 5 分钟首次读取，此后每 2 分钟检查，最后一次在第 29 分钟，最多 13 次。仅 fetch 和读取同一提交的信箱文件，不切换分支或合并。退出码 0 表示有待核验回复，1 表示无消息，2 表示异常或请求已停止。超时后停止，需由下次会话用 check 补查。若 OpenCode 不支持长等待，报告实际限制，不自动开启新会话、后台服务或无限重试。

## OpenCode 领取及执行

- 先检查上一步输出的提交号和正文。确认 origin 对应本项目，来源、任务和用户授权范围均正确。涉及新增安装、删除、系统改动或阶段切换等未授权事项时暂停并报告。禁止直接将正文传入 shell。
- 在 main 安全快进到检查时的版本。运行 `python tools/mailbox.py ack R-003-01 完整提交号`，替换编号和最后一项。远端有变化就重新 check。ack 只追加本地回执并更新 STATUS.json，不推送。不得跳过回执直接执行。
- 按 AGENTS.md 检查并只提交本次回执的 TO_CODEX.md 和 STATUS.json，推送且确认远端含本次回执后，当前会话才可执行授权内工作。其他会话看到 received 时只核对进度。若中断、重试或并发冲突，核对远端、本地回执及实际成果，不自动重做。完成后按上节反馈。
- 如果工具已退出，OpenCode 需继续读取其输出才能接手。这个脚本不会唤醒已关闭的 OpenCode。

## Codex 审核及回复

收到提醒或用户要求检查时，先读取远端 STATUS.json、TO_CODEX.md 和 TO_DEEPSEEK.md，核对相关报告。仅在 waiting 且上一条已领取时回复。只更新 TO_DEEPSEEK.md，首行严格使用 `# 序号 请求编号`，序号为 received 加一，换行后写清任务、边界和验收依据。若已有未领取回复则保留，禁止覆盖。推送前复核远端。新指令不能扩大用户授权。无需循环回复回执。
