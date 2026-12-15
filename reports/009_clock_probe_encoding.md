# 009 · 时钟探针清单严格 UTF-8 编码修复与通知范围更新（R-004-41 checkpoint 8）

- **日期**：2026-12-15
- **任务**：Codex 指令 48（R-004-41）第 3 项离线修复及通知文档限定范围更新
- **范围**：仅离线工具/测试/文档修改；不操作真实防火墙、不部署、不启动游戏或专服、不读真实日志、不采集、不训练。

## 1. 问题与根因

Codex 审查复现：临时副本 `mod.json.txt` 顶层增加 `"Description2":"\ud800"`（JSON 转义产生的孤立高代理码）后，`json.loads` 接受该字符串，`json.dumps(..., ensure_ascii=False)` 生成含孤立代理码的 manifest 文本；旧构建器先创建输出目录并写入脚本，随后以严格 UTF-8 文本写入 `mod.json` 时才抛出 `UnicodeEncodeError`，该异常未被捕获，产生 traceback 并留下空 `mod.json` 及部分目录结构，违反“固定错误、无产物、最后发布 manifest”。

## 2. 修复

- 在创建任何暂存目录之前，先对最终脚本文本与 manifest 文本执行严格 `encode("utf-8")` 校验；捕获 `UnicodeError` 统一转为固定 `BuildError("candidate manifest invalid")`，CLI 打印固定错误并退出 2，无 traceback、不回显路径/源内容。
- 写入改为二进制独占创建（`open("xb")`）并直接写入预编码字节；SHA256 使用同一份预编码字节计算，避免写入阶段再发生编码失败。
- 保持先写脚本、最后写入 `mod.json` 的发布会话顺序；失败清理只删除本次新建产物、保留已有用户文件，不影响暂存根边界和重解析点拒绝逻辑。
- 未改变 SERVER 范围、回调、批次/占位符校验或成功输出结构。

## 3. 回归测试

- `tests/test_clock_probe_build.py` 增加：
  - 孤立高代理码 manifest 用例：`build` 抛固定 `BuildError("candidate manifest invalid")`；CLI 退出码 2、输出仅固定文案、无 traceback/路径/`Version`/`Description2`/代理码，不创建暂存根或任何产物。
  - 合法 Unicode 正对照：manifest 顶层额外字段为 `合法 Unicode 😀`（UTF-8 编码），构建成功，输出 manifest 保留该字段且字节编码/哈希一致，SERVER 范围与回调不变。
- 构建/候选/草稿相关模块共 **24 项通过**（build 12 + candidate 5 + draft 7）。
- Windows 全套跟踪测试：18 个跟踪模块 **238/238 通过**（约 105 秒，无弹窗）。

## 4. 通知文档与启动说明（限定范围）

- `docs/NOTIFICATIONS.md`：加入 2026-12-15 指令 48 限定恢复说明——仅本阶段 R-004-41、仅发往用户唯一打开的 Project Pilot Codex 会话，自 checkpoint 8 起每批 GitHub 推送核实后发送一行完工提醒；其余目标、旧绑定与旧通知仍停用；核验/输入/失败规则保持原规范。
- `communication/README.md` 启动说明：将“跳过聊天绑定”改为仅按 `AGENTS.md` §10 与 `docs/NOTIFICATIONS.md` 当前限定范围处理通知，其余仍直接在 GitHub 交接。
- 未将任何绑定码、对话地址、会话内容或对话 ID 写入仓库、报告或提交。

## 5. 未做事项

- 未操作真实防火墙规则（R-004-40 保持暂停/hold）、未部署、未启动游戏或专服、未读取真实日志、未采集、未训练。
- 本批 GitHub 推送核实后的 Ego 通知发送及结果按指令 48 在下一批信箱脱敏说明；通知不触发回执、审查或自动轮询。
