# northstar/ — Northstar 开发副本

本目录用于存放 Project Pilot 自己的 Northstar 配置、模组和脚本的**开发副本**，例如：

- `northstar/mods/ProjectPilot.Observation/`：仅服务端的观测脚手架（未部署，未启用采样）。
- `northstar/mods/ProjectPilot.LiveObservation/`：Phase 2 本机实测用只读服务端观测模组（临时部署，可独立卸载；原始输出只留本机日志）。
- `northstar/drafts/clock_probe_0.0.3/`：空服时钟探针候选文本；可用 `python tools/build_clock_probe.py --batch <32位小写十六进制>` 在固定的已忽略暂存根 `logs/clock_probe_staging/<batch>` 下离线生成暂存副本（不接受任意路径，不部署、不覆盖）。
- `northstar/drafts/motion_v2_0.1.0/`：动作观测 v2 服务器只读采集草稿文本（`.txt`），不部署、不自动加载、不自动启动；手动命令启动前须用 `python -m tools.build_motion_v2_draft` 生成一次性 token 的临时文本副本（固定忽略暂存根、不生成可加载目录，预期 batch/run_id 单独保存在 `expected.json`）；原始 `PP_MOTION_V2` 记录由 `tools/extract_motion.py` 按独立预期批次离线校验提取。
- `northstar/drafts/client_probe_0.1.0/`：客户端只读调用节拍与字段可用性探针草案（`.txt`，未部署、无可加载目录）。仅在客户端 VM 使用已核实的读取 API；无独立更新标记，不声称 20 Hz 新状态，只输出一条原始 `Time()` 汇总行。
- `northstar/drafts/client_probe_0.1.1/`：离线修订的客户端探针草案（`.txt`，未部署、无可加载目录）。区分有限等待与单段连续正式采样：等待天使城、本地同一存活普通铁驭、连续接地静止达到阈值；正式段 201 次读取受独立唤醒上限保护，实体失效/身份改变/运动/时钟回退/持续停滞立即停止且不续接。前缀 `__ROUND__` 为一次性本轮标记占位；汇总由 `tools/client_probe_summary.py` 离线校验，只含原始本地 `Time()` 与计数，不推断源更新或 20 Hz。
- `northstar/drafts/client_probe_0.1.2/`：仅离线、不可加载的经典天使城降落舱状态门控草案（`.txt`，未部署）。`PP_CLIENT_PROBE_V3` 要求本轮先看到 Prematch、有效运输舰父实体、正常进入 Playing、确认脱离运输舰后才累计 32 次稳定接地；正式段离开 Playing/重登舰/父实体无效立即失败。由独立 `tools/client_probe_state_summary.py` 校验，与 V2 摘要互不认可；状态切换不是运动更新标记。合成日志演练见 `tools/client_probe_log_extract.py`（不读取真实日志）。
- `northstar/configs/`：本地服务器配置模板。
- `northstar/notes/`：版本、启动参数、日志位置等笔记。

## 不要放在这里

- 《泰坦陨落 2》的原始游戏文件（`bin/`、`r2/`、`*.vpk`、`*.rpak` 等）。
- Northstar 发布包中的大体积二进制文件。
- 任何账号凭据、令牌、密码。
- 从公共服务器下载的玩家数据。

这些内容应留在游戏安装目录，或由 `.gitignore` 排除。

## 版本与安全

- 本项目只连接本地/局域网私人服务器，不连接公共对战服务器。
- 安装/更新 Northstar 前先记录版本；变更后跑回归测试。
- 旧版 Northstar 残留（本机为 v1.15.3）不得直接覆盖；先备份再处理。
- 服务器启动参数、端口、地图和游戏模式应记录在 `northstar/notes/` 或 `docs/`。

## 当前状态

- `northstar/mods/ProjectPilot.Observation/` 已准备未部署的仅服务端脚手架：空初始化函数，以及 `pp_clock_start` / `pp_clock_stop` 两个手动诊断命令。
- 命令回调只打印固定的“未启用”标记，不采样、不读玩家数据、不建线程、不写文件。
- 当前安装 Northstar v1.31.16；Phase 1 的本地专服与客户端连接已验证。
- 该脚手架尚未复制到游戏目录、未部署；部署与停用方式见 `reports/004_observation.md`。
