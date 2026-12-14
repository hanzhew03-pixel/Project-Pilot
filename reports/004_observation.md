# 004 天使城观测格式首轮报告

- **日期**：2026-12-14
- **任务**：`tasks/004_observation.md` / 信箱 `P2-004-01`
- **范围**：只读核对观测格式、校验工具与已安装 Northstar v1.31.16 脚本；不启动游戏、不采集、不部署、不修改配置。
- **结论**：格式与校验工具通过；字段的源码调用存在，但普通铁驭在客户端/服务器 VM 的实际可用性、时钟单位和跳跃事件语义仍属未知。

## 1. 本轮完成项

- 运行 `python -m unittest discover -s tests -v`：**26/26 通过**。
- 使用 `docs/OBSERVATIONS.md` 的两行人工样例生成 `logs/synthetic_observations_demo.jsonl`，运行 `tools/check_observations.py`：
  - 退出码 0
  - `samples=2`
  - `missing.jump_pressed=2`
  - `landing_candidates=0`
  - `duration_s≈0.1`
- 上述结果来自**人工合成样例**，不是游戏实测，不能当作天使城轨迹或模型输入。

## 2. 字段核对

### 2.1 位置与速度

| 字段 | 已安装脚本证据 | 上下文 | 可用性判断 |
|---|---|---|---|
| `position` | `R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/_utility_shared.nut:586`：`player.GetOrigin()` | 服务器端脚本 | 源码调用存在；普通铁驭采样频率/精度未验证 |
| `position` | `R2Northstar/mods/Northstar.Custom/mod/scripts/vscripts/rodeo/_rodeo_titan.gnut:619-621`：`GetAttachmentOrigin` / `GetOrigin` | Northstar.Custom 脚本 | 源码示例；该位置是骑乘场景，不能证明普通铁驭任意时刻可用 |
| `velocity` | `R2Northstar/mods/Northstar.Custom/mod/scripts/vscripts/rodeo/_rodeo_titan.gnut:1414`：`player.GetVelocity()` | Northstar.Custom 脚本 | 源码调用存在；客户端/服务器实际可用性未验证 |

### 2.2 接地与墙跑

| 字段 | 已安装脚本证据 | 上下文 | 可用性判断 |
|---|---|---|---|
| `grounded` | `R2Northstar/mods/Northstar.Custom/mod/scripts/vscripts/rodeo/_rodeo_titan.gnut:2294`：`!player.IsOnGround()` | 脚本条件 | 源码调用存在；普通铁驭逐帧读取未验证 |
| `wall_running` | `R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/mp/_stats.nut:636,640,967`：`victim.IsWallRunning()` / `player.IsWallRunning()` | 服务器端统计脚本 | 服务器端调用存在；客户端可用性未验证 |
| `wall_running` | `R2Northstar/mods/Northstar.Custom/mod/scripts/vscripts/rodeo/_rodeo_titan.gnut:2294`：`!player.IsWallRunning()` | Northstar.Custom 脚本 | 源码示例；未证明客户端/服务器同一帧一致 |
| 墙挂 | `_rodeo_titan.gnut:2294`：`!player.IsWallHanging()` | 脚本条件 | 存在，但观测格式当前没有 `wall_hanging` 字段；未知是否需要扩展 |

### 2.3 跳跃按下

| 字段 | 已安装脚本证据 | 上下文 | 可用性判断 |
|---|---|---|---|
| `jump_pressed` | `R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/_codecallbacks_common.gnut:805`：`CodeCallback_OnPlayerJump` | 服务器端 CodeCallback | 事件回调存在；是否映射为“自上一样本后按下”未验证 |
| `jump_pressed` | 同文件 `:817`：`CodeCallback_OnPlayerDoubleJump` | 服务器端 CodeCallback | 二段跳事件存在；与普通跳跃合并/区分未定义 |
| 按键按住 | `R2Northstar/mods/Northstar.Custom/mod/scripts/vscripts/gamemodes/_gamemode_fastball_intro.gnut:221`：`player.IsInputCommandHeld( IN_JUMP )` | 脚本示例 | 这是“按住”状态，不等于“本采样区间发生按下”；不能替代 `jump_pressed` |
| 输入回调 | `_codecallbacks_player_input.gnut:546-547`：`GetInputAxisRight/Forward` | 服务器端输入回调脚本 | 源码调用存在；输入语义/量程未知 |

**结论**：`jump_pressed` 不应由 `IsInputCommandHeld` 直接推断；需要 `OnPlayerJump`/输入命令回调与采样序号对齐，且当前没有实际验证。

### 2.4 前后左右输入轴

| 字段 | 已安装脚本证据 | 上下文 | 可用性判断 |
|---|---|---|---|
| `forward` / `right` | `R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/_codecallbacks_player_input.gnut:546-547`：`player.GetInputAxisRight()` / `GetInputAxisForward()` | 服务器端输入回调 | 调用存在；范围、死区、键鼠/手柄差异未知 |
| `forward` / `right` | `R2Northstar/mods/Northstar.Custom/mod/scripts/vscripts/rodeo/_rodeo_titan.gnut:426-427`（或 CustomServers 副本 `:424-425`） | Northstar.Custom 脚本 | 源码示例；不能证明普通铁驭客户端逐帧可用 |

**注意**：`docs/OBSERVATIONS.md` 明确要求输入轴与手柄原始信号分开；当前格式没有手柄原始轴字段，不能把 `forward/right` 当作原始手柄读数。

### 2.5 时钟

| 字段/API | 证据 | 可用性判断 |
|---|---|---|
| `time_s` | `_rodeo_titan.gnut:2294` 使用 `Time()`；`_utility_shared.nut` 多处使用 `Time()` | 调用存在；单位/精度/跨端一致性未验证 |
| `Time()` | 官方文档：https://docs.northstar.tf/Modding/reference/respawn/native_server/time/ | 文档描述与脚本用法可能不一致（文档写毫秒，脚本常按秒比较）；必须实测确认 |
| `FrameTime()` / `PlatformTime()` / `IntervalPerTick()` | 同上官方文档 | API 存在；未验证适合作为采样时间基准 |

**重要**：不同采样端（server/client）的 `Time()` 不能未经对齐直接按 `time_s` 合并；`docs/OBSERVATIONS.md` 的“不同端时钟未对齐前不合并”必须保留。

## 3. 客户端/服务器区分

- 上述服务器端证据主要来自 `Northstar.CustomServers`：`_utility_shared.nut`、`_stats.nut`、`_codecallbacks_common.gnut`、`_codecallbacks_player_input.gnut`。
- `Northstar.Custom` 中的 `_rodeo_titan.gnut` 是脚本用法示例，包含 `GetOrigin`/`GetVelocity`/`GetInputAxis*`/`Time` 等调用，但**不能据此证明普通铁驭客户端逐帧可用**。
- 当前没有部署任何采样模组；没有证明客户端与服务器在同一帧、同一玩家上可读取同一组字段。
- 源码示例 ≠ 实际可用性；本轮不把任何字段标为“已实测可用”。

## 4. 日志位置与数据边界

- 游戏/Northstar 日志相对位置：`R2Northstar/logs/nslogYYYY-MM-DD HH-MM-SS.txt`（相对游戏根目录）。
- 本项目合成数据：`logs/synthetic_observations_demo.jsonl`（已被 `.gitignore` 排除）。
- 原始日志、游戏文件、个人路径和账号信息不上传。
- 真实观测数据应写入已忽略的 `logs/`，每个文件单会话、单采样端、单本地测试玩家；不作为模型输入，除非后续明确批准。

## 5. 未知项与最小验证建议

1. **普通铁驭客户端/服务器字段可用性**：建议后续部署只读 Squirrel 探针，分别记录 server/client，测试静止、行走、跳跃落地、墙跑；不注入输入。
2. **`Time()` 单位与精度**：用同一段 30 秒静止/移动数据对比 wall clock；确认 `time_s` 单位、单调性和重载重置行为。
3. **`jump_pressed` 语义**：用 `CodeCallback_OnPlayerJump`/`OnPlayerDoubleJump` 与连续采样对齐，定义“自上一样本后按下”；不要用 `IsInputCommandHeld` 代替。
4. **输入轴范围/死区/设备差异**：分别用键鼠与手柄记录 `GetInputAxisForward/Right`，确认量程和死区；保留原始手柄信号为独立字段（未来版本）。
5. **墙跑/墙挂状态**：确认 `IsWallRunning`/`IsWallHanging` 在 server/client 的一致性；决定是否增加 `wall_hanging` 字段。
6. **采样频率与漏样**：连续 `seq` 不能排除卡顿/截断；需记录实际采样间隔和文件完整性。
7. **日志字段来源**：当前没有实际观测日志，只有源码调用证据；不得把 `docs/OBSERVATIONS.md` 合成样例当作实测。

## 6. 通信诊断（不阻塞主任务）

- 本机已有只读绑定探针和相关说明（未提交、已暂停），上一次只读测试能在唯一候选页中识别助手独立标识并保存本地绑定。
- **唯一锁定**：只读阶段有部分证据；**发送时身份复核**：未知/未实现，当前工具没有发送能力。
- 未访问浏览器、未发送消息、未重试绑定、未输出绑定码或地址。
- 结论：聊天通知仍不可用于自动发送；继续以 GitHub 信箱为准。

## 7. 结论

- 观测格式校验工具与 26 项测试通过。
- 合成样例验证了“缺失不等于零”、序号/时间/会话隔离和候选落地计数逻辑。
- 字段的 API 调用在已安装 v1.31.16 脚本中有证据，但普通铁驭的客户端/服务器实际可用性、时钟单位和跳跃事件语义仍需实测。
- 本轮未启动游戏、未采集、未部署、未修改配置、未训练。

## 8. 证据路径

- `docs/OBSERVATIONS.md`
- `tools/check_observations.py`
- `tests/test_observations.py`
- `R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/_utility_shared.nut`
- `R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/mp/_stats.nut`
- `R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/_codecallbacks_common.gnut`
- `R2Northstar/mods/Northstar.CustomServers/mod/scripts/vscripts/_codecallbacks_player_input.gnut`
- `R2Northstar/mods/Northstar.Custom/mod/scripts/vscripts/rodeo/_rodeo_titan.gnut`
- 官方 Time 文档：https://docs.northstar.tf/Modding/reference/respawn/native_server/time/
- 官方 Entities 文档：https://docs.northstar.tf/Modding/reference/respawn/entities/
