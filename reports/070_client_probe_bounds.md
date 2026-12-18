# 070 · 客户端只读探针边界修订与汇总校验（R-004-91 指令 108）

```pilot-json
{
  "request": "R-004-91", "instruction": 108, "checkpoint": 1,
  "revision": "e87daba8f232eb7d827a05cfd80a6b9ed72c086a",
  "kind": "check", "samples": 0, "independent": false,
  "tests": [42, 42], "issue": "none", "errors": {}
}
```

- **日期**：2026-12-18。
- **范围与边界**：仅 Windows 离线工作。未启动游戏、专服或启动器，未部署任何文件，未发送输入，未训练，未安装或改系统，未访问私密数据或真实日志，未连接外部服务。保留 D-049 控制台唯一进出、外部单调时钟与 250 ms 保护要求、全部 holds（`R-004-40`、`R-004-60`）及原阻塞 `R-004-61`/`R-004-78`/`R-004-85`；067 退出异常按 D-050 仍暂不排查。**本轮没有实机样本（samples=0）**，新增数值均来自合成记录或静态检查。

## 1. 复测与版本保留

- **指令要求的 33 项复测**：`python -B -m unittest tests.test_observation_rate tests.test_maintenance tests.test_observation_freshness tests.test_client_probe_draft` → **33/33 通过**，退出 0（内部 0.024 s，进程 0.387 s）。
- **修订专项**：`tests/test_client_probe_revision.py` **9/9 通过**，退出 0；合并上列四模块与修订专项为 **42/42 通过**（内部 0.037 s，进程 0.218 s）。全部为离线合成/静态检查，未编译或运行 Squirrel。
- **保留 0.1.0**：`northstar/drafts/client_probe_0.1.0/` 未修改，仍为 0.1.0 清单与 `PP_CLIENT_PROBE_V1` 旧草案。修订版仅存于 `northstar/drafts/client_probe_0.1.1/mod.json.txt`、`northstar/drafts/client_probe_0.1.1/pp_client_probe.gnut.txt`（仅 `.txt`，不在 `northstar/mods/`，无可加载的 `mod.json` 或 `mod/` 目录）。
- **0.1.1 清单**：`Name: ProjectPilot.ClientObservation.Draft`、`Version: 0.1.1`、`LoadPriority: 100`；单脚本 `pp_client_probe.gnut`，`RunOn: "CLIENT && MP && !LOBBY"`，`ClientCallback.After: PP_ClientProbe_Init`、`Destroy: PP_ClientProbe_Destroy`；无 `ConCommands`、`ConVars`、服务端或 UI 回调。
- **接口复用**：继续只使用 069 已核实的客户端 API：`GetLocalClientPlayer`、`GetLocalViewPlayer`、`GetMapName`、`IsValid`、`IsAlive`、`Length`、`IsPlayer`、`IsTitan`、`GetPlayerClass`、`GetOrigin`、`GetVelocity`、`IsOnGround`、`Time`、`WaitFrame`、`format`、`printt`。其中 `GetMapName`/`GetLocalViewPlayer`/`Length` 在 Northstar v1.31.16 客户端脚本已有调用（`cl_player.gnut:459,708,967`、`cl_player.gnut:182,402` 等）；未引入 `GetPlayerNet*`、`FrameCount`、`PlatformTime`、`WaitEndFrame`、命令、输入、写盘或修改状态接口，未虚构调用。

## 2. 修订版草案：等待/正式分离、连续段与独立上限

### 2.1 两阶段与开始条件

- **等待阶段 `PP_ClientProbe_WaitReady()`**：每轮先 `WaitFrame()`，只把本轮计入 `wait_wakes`，**不计入正式读取**。等待设独立有限预算：`PP_CP_WAIT_WAKES_MAX = 4096`；超过即 `Stop("wait_budget")` 结束。
- **等待阶段上下文门控**：每轮检查 `GetMapName() == "mp_angel_city"`（否则 `map_mismatch` 终止）；检查 `GetLocalClientPlayer()` 为有效、`IsPlayer`、非泰坦、`GetPlayerClass() == "pilot"`、`IsAlive` 且等于 `GetLocalViewPlayer()`；不满足即清空稳定计数与锚点（计入 `wait_resets`）继续等待，绝不累计正式读取。
- **同一铁驭与连续接地静止**：等待中锚点玩家必须保持同一实体；要求 `IsOnGround()` 为真、`Length(GetVelocity()) < 1.0`、`Length(GetOrigin() - anchorPos) <= 0.2`。任一轮失效或运动即重置连续稳定计数（`wait_stable=0`），只有**同一存活本地普通铁驭连续 32 次**满足接地静止阈值（`PP_CP_STABLE_READS = 32`）后才返回进入正式段。因此开场、多个不连续片段或等待期片段都不可能凑满正式 201 次。
- **说明**：静止阈值 1.0/0.2 沿用服务端 0.1.3 的接地/速度/位置判据，客户端单位与语义仍为未实测假设；32 次为唤醒计数，不依赖未校准的 `Time()` 秒值。

### 2.2 正式段：不可拼接、立即停止与独立计数上限

- **进入与单段**：只有等待阶段返回真且仍 `active && !emitted` 后才调用 `PP_ClientProbe_Formal()`；正式段从自己的独立循环与独立唤醒计数 `formal_wakes`（上限 `PP_CP_FORMAL_WAKES_MAX = 512`，超出 `formal_budget`）开始，目标 `PP_CP_TARGET_READS = 201`。等待阶段的读取不进入正式段计数；任何失败后 `Stop` 置 `emitted=true`、`active=false` 并返回，`Init` 不会重启，`Run` 不会重入，**不能续接或恢复拼接**。
- **正式段每轮顺序**（先校验后接受）：
  1. `WaitFrame()` 后若已停止/发射直接返回；`formal_wakes += 1` 并检查独立上限。
  2. 地图变化 → `map_changed`；`GetLocalClientPlayer()` 无效 → `entity_invalid`；与锚点不是同一实体 → `identity_changed`；不再为有效本地存活普通铁驭或不再等于视角玩家 → `context_changed`。
  3. 未接地、速度 ≥1.0 或相对固定锚点位移 >0.2 → 立即 `movement` 停止。
  4. 读 `Time()`；若已有正式读取且 `now < timeLast` → 在接受该次读取前立即 `clock_rollback` 停止。
  5. 接受读取：`formal_reads += 1`，四个字段读取计数与 `grounded_true` 各加一；首条只记 `time_first/time_last`；后续计算原始 `dt = now - timeLast`，`intervals += 1`，分别累加 `positive_intervals` 或 `zero_intervals`（零间隔单列），记录 `zero_run_max`（连续零间隔最大长度）、原始 `dt_min/dt_max` 与 `time_last`。
  6. 连续零间隔达到 `PP_CP_STALL_ZERO_LIMIT = 8` → 立即 `clock_stalled` 停止（该次已接受的零间隔计入后停止，之后不再恢复）。
  7. 最后检查 `formal_reads >= 201` → `complete`；201 次连续正式读取恰好产生 **200** 个间隔（`intervals = formal_reads - 1`，正间隔 + 零间隔 = 200）。
- **终止原因与唯一汇总**：所有终止路径都调用 `PP_ClientProbe_Stop(reason)`（`emitted` 防重复），只由 `PP_ClientProbe_Emit` 打印**一条**带本轮标记的脱敏汇总；`Destroy` 在尚未发射时以 `destroyed` 结束并输出汇总，已发射则不重复。终止原因集合为 `complete`、`map_mismatch`、`wait_budget`、`entity_invalid`、`identity_changed`、`context_changed`、`map_changed`、`movement`、`clock_rollback`、`clock_stalled`、`formal_budget`、`destroyed`。前缀模板为 `PP_CLIENT_PROBE_V2 __ROUND__ `，未来仅能在另行授权后用一次性 32 位小写十六进制本轮标记替换；汇总只含理由、阶段/计数和原始 `Time()` 值，不含玩家名、位置、速度、实体句柄、`source_update`、速率或频率。
- **外部单调时钟与 250 ms 保护**：草案没有访问主机单调时钟的接口，也**没有把 `Time()` 当作墙钟或秒**：脚本内没有秒阈值、`0.25`/250 ms 的 `Time()` 判定或频率换算；所有等待/长度上限均为唤醒次数，时间只做相等/回退/大小比较和原始差值记录。外部监督仍须保留主机单调时钟、总体墙钟期限和 250 ms 保护要求；本草案只做本地计数与原始 `Time()` 汇总，不能替代外部监督或保证 250 ms 内的实时反馈。

### 2.3 开场结束与外部可核对证据（限制）

- 仅凭客户端脚本**无法可靠判定降落舱开场何时结束**；等待阶段的 32 次连续接地静止只是客户端侧保守门控，不能证明对局开场已结束，且 `Time()` 未校准，不能给出墙钟等待时长。
- **外部证据设计（未执行）**：若未来获新授权做联调，外部监督须用主机单调时钟同时采集同局的服务器侧 0.1.3/日志证据（`intro finished!` 或服务端 `PP_CAD1 ... READY`）和客户端日志中本轮 `PP_CLIENT_PROBE_V2 <round>` 汇总的到达时刻，并保留外部 250 ms 保护与起止墙钟期限。**限制**：客户端当前只输出终态单行汇总，没有与墙钟对齐的正式段开始标记或外部启动闸门；因此即使服务器开场结束记录早于客户端汇总到达，也不能证明正式段 201 次读取全部发生在开场结束之后。在另行授权实现并验证可关联的启动闸门/同钟标记之前，本客户端汇总只能作为“客户端有限等待 + 单段连续读取与字段计数可用性”诊断，不能当作开场后有效观测频率或约 20 Hz 新状态的证据。

## 3. 离线汇总解析器与合成/静态测试

- **解析器**：新增 `tools/client_probe_summary.py`（仅离线，不访问游戏、不写文件）。CLI：`python -B -m tools.client_probe_summary --check <32位本轮标记>`，从标准输入读取一条汇总。规则：
  - 仅接受一条完整换行终止的 ASCII/CRLF 行；拒绝空输入、无换行、截断、额外行、重复行、非 ASCII、控制字符、重复字段、缺失/额外字段（含 `source_update`）。
  - 轮次必须为 32 位小写十六进制且等于 `--check` 指定的本轮标记；拒绝旧轮次、占位符 `__ROUND__`、空/非法标记；`source` 必须为 `client`。
  - 校验终止原因属于上述 12 种；等待/正式唤醒上限分别核对（`wait_budget` 必须恰为 4097、`formal_budget` 必须恰为 513，其余不得超过上限）；`wait_resets <= wait_wakes`、`wait_stable <= 32`、`formal_wakes >= formal_reads`。
  - 计数一致性：`intervals` 必须为 `max(formal_reads - 1, 0)`；`positive_intervals + zero_intervals == intervals`；`pos_reads`/`vel_reads`/`grounded_reads`/`time_reads`/`grounded_true` 全部等于 `formal_reads`；`0 <= zero_run_max <= zero_intervals` 且零间隔为 0 时最大值必须为 0、否则至少为 1。
  - 持续停滞：`clock_stalled` 必须 `zero_run_max == 8`、零间隔 ≥8、正式读取 ≥9；其他原因不得出现 `zero_run_max >= 8`。
  - 伪成功：`complete` 必须同时满足 `wait_stable == 32`、`formal_wakes == formal_reads == 201`、`intervals == 200`；等待失败原因不得有正式读取；正式阶段原因（或存在正式唤醒）必须已满足等待稳定 32；`clock_rollback` 至少已有一次正式读取；除 `clock_stalled` 外失败原因不得声称为 201 次正式读取。解析器接受结构合法的失败汇总并把 `complete` 标为 `false`，仍输出明确 `reason`，不会把失败改写为成功；CLI 对合法汇总退出 0、对拒绝项退出 2。
  - 原始时间：`time_first/time_last/dt_min/dt_max` 仅按本地 `Time()` 原始单位解析，要求非负有限六位小数；0 次读取时必须全为 0；1 次读取时首末相等且间隔统计为 0；有间隔时 `time_last >= time_first`、`dt_max >= dt_min`，存在零间隔时 `dt_min == 0`。输出键使用 `_raw` 后缀，**不计算 Hz、速率、秒/毫秒换算，也不生成 `source_update` 或服务端字段**。
- **新增合成/静态测试（`tests/test_client_probe_revision.py` 9 项）**：
  1. 0.1.0 原样保留；0.1.1 仅在 drafts 下、仅 `.txt`、无可加载目录，清单字段与回调严格匹配。
  2. 静态校验：仅使用已核实读取 API；确认等待/正式两段门控、地图/本地同一存活普通铁驭/接地静止 32 次、两段独立唤醒预算、正式段各立即停止路径、防重入/防重发射、无 `Time()` 墙钟阈值/Hz/写操作；并用 15 类篡改变体（改阈值、删门控/预算/锚点/回退/停滞/目标、伪造计数、加写/命令/等待/源更新/Hz 字段等）验证拒绝。
  3. 模板中 `__ROUND__` 仅一处且占位符被解析器拒绝；用脚本中的真实格式字符串渲染一条合成 201 次完成汇总（200 间隔、正 198、零 2、最大连续零 1），解析器接受并只返回 `_raw` 原始时间字段，无 rate/Hz/`source_update`；LF/CRLF 均可。
  4. 解析器拒绝旧轮次、错误标记、无换行/截断、额外空行、重复行、失败行后接伪造完成行、非 ASCII、NaN/负时间/带多余小数、重复/缺失/多余字段、错误 source 和未知原因。
  5. 解析器拒绝 200 次谎称完成、间隔 199/正零和不等、字段计数冲突（位置/速度/接地/时间/接地真值）、零运行最大值冲突、完成含 ≥8 零运行、等待未稳定 32、正式唤醒不足、伪造等待/正式预算、失败原因声称 201 次、零停滞不足、无先前读取的回退、等待失败含正式读取等 24 类反例。
  6. 解析器接受 12 类合法失败汇总（地图不符、等待预算、实体失效、身份改变、上下文改变、地图改变、运动、时钟回退、持续零停滞、正式预算、等待中销毁、正式中销毁）；`complete=false`、原因保留、`intervals=max(reads-1,0)`、正零间隔之和一致；持续停滞样本明确为 9 次读取/8 间隔/8 零/最大连续零 8；完成样本 1 个零间隔时 201 次/200 间隔/零 1 合格。
  7. 合成原始时间序列映射计数：201 次等间隔 0.05 原始单位 → 200 正间隔/0 零；201 次含 2 个不连续零间隔 → 198 正/2 零/最大连续零 1；9 次同一时间戳 → 8 零/最大连续零 8 的 `clock_stalled` 失败；201 次全零时间戳因持续停滞被拒绝为完成。
  8. CLI：合法单行退出 0 并输出脱敏 JSON；错误轮次退出 2 且错误不泄露原始行/轮次。
  9. 清单与脚本篡改变体全部拒绝。
- **实测 CLI 冒烟（合成输入，非游戏数据）**：合法单行 `--check` 退出 0，错误轮次退出 2（`summary round mismatch`），无换行退出 2（`truncated or malformed summary`）；未读取游戏日志。

## 4. 可测结论与仍缺证据

- **本批可离线确认的结论**：等待与正式采样已分离；正式 201 次只能在天使城、本地同一存活普通铁驭、连续 32 次接地静止后，在单一不可恢复段中累计；等待上限 4096、正式唤醒上限 512 与目标 201 相互独立且覆盖所有循环路径；正式段实体失效/身份改变/运动/时钟回退/持续零停滞立即终止且不续接；仅一条带本轮标记和原因的脱敏汇总；解析器能接受合法成功/失败并拒绝旧轮次、截断、重复、字段计数冲突与失败后伪成功；201 次读取计 200 间隔且零间隔单列；本地原始 `Time()` 不被换算成墙钟或频率。
- **仍缺证据/未验证项**：
  - 草案未编译、未加载、未运行 Squirrel；客户端 VM 实际能否加载 `CLIENT && MP && !LOBBY` 及回调顺序、`ClientCallback.Destroy` 在实际退出时是否可打印汇总均未实测。
  - 普通铁驭在任意对局阶段连续调用 `GetOrigin/GetVelocity/IsOnGround/GetMapName/GetLocalViewPlayer` 的可用性、单位与语义仍未实测；客户端位置/速度阈值 1.0/0.2 沿用服务端经验，未在客户端校准。
  - 仅凭客户端无法确认降落舱开场结束；外部同钟启动闸门/标记未实现、未验证；客户端日志 `printt` 的捕获位置、缓冲和实时可见性未验证。
  - `Time()` 单位/精度/单调性/重置仍未知；本草案与解析器只报告原始值和原始差值，不给出 Hz、毫秒或 20 Hz 目标达成结论。
  - 仍无独立于脚本自增序号和本地读表时间的服务器状态更新标记，无法区分本地预测/插值/服务器快照，也无法证明约 20 Hz 新状态；客户端与服务端时钟不可合并。
  - 外部监督的主机单调时钟、总体墙钟期限及 250 ms 保护要求保留，但不在本草案内实现；任何实机联调仍需另行授权，本批未部署、未启动、未读取真实日志。
- 完成后停止等待审核；保留全部 holds、原阻塞及 D-050 退出低优先级。
