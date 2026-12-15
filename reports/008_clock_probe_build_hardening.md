# 008 · 时钟探针构建边界加固与防火墙桩证据补强（R-004-41 checkpoint 7）

- **日期**：2026-12-15
- **任务**：Codex 指令 47（R-004-41）
- **范围**：仅离线工具/测试/文档修改；不部署、不启动游戏或专服、不读真实日志、不采集、不训练、不操作真实防火墙规则。

## 1. 时钟探针暂存边界（问题 1）

Codex 指出旧实现允许 `--out <任意路径>`，可能把暂存目录写到游戏 mods 路径。已修改 `tools/build_clock_probe.py`：

- 移除 `--out` 参数；CLI 只接受 `--batch`（严格 32 位小写十六进制）。输出路径由固定暂存根 `logs/clock_probe_staging/<batch>` 决定（`logs/*` 已被 `.gitignore` 忽略），为单级批次目录，不接受任何路径输入。
- 生产常量为 `DEFAULT_STAGE_ROOT = ROOT / "logs" / "clock_probe_staging"`；测试通过替换模块常量 `STAGE_ROOT` 使用临时根，不改变生产入口。
- 拒绝路径穿越/绝对路径/源包外或源包内输出：批次正则直接拒绝 `/`、`\`、`..`、盘符等；构建前验证暂存根与父目录；对暂存根、父目录以及位于仓库内时的 `ROOT`、`ROOT/logs` 检查符号链接/Windows 重解析点（`st_file_attributes & FILE_ATTRIBUTE_REPARSE_POINT` 或 `os.path.islink`）。
- 保留独占不覆盖：输出目录已存在或为文件/链接即拒绝；不触碰已有用户文件。先创建目录、写入脚本文件，**最后发布 `mod.json`**；任何写入失败只清理本次新建目录/文件，不留下可加载半成品，不删除已有用户文件。
- 测试覆盖：拒绝时外部 `mock_game/R2Northstar/mods/probe` 零写入；正常输出两文件哈希与源替换一致；重复构建不覆盖且哈希不变；已有 sentinel 保留；失败发布后仅新目录被清理；暂存根为文件、模拟重解析、真实 Windows junction 均拒绝；`--out` 参数被 argparse 拒绝且外部零写入。
- `northstar/README.md` 的 CLI 命令已同步为新形式（无 `--out`）。

## 2. 畸形源文件处理（问题 2）

- 源码库读取同时捕获 `OSError`/`UnicodeError`，统一返回固定 `BuildError("source package unavailable")`。
- manifest 显式校验：顶层必须是对象（dict）；`Version == "0.0.3"`；`ConCommands` 为 2 项对象且名称/函数/`Context` 为 `SERVER`；`Scripts` 为单元素列表且元素为对象、`Path == "pp_clock_probe.gnut"`、`RunOn == "SERVER && MP"`、`ServerCallback` 严格等于 `After=PP_Observation_Init`、`Destroy=PP_Clock_Destroy`。任何类型或范围异常统一固定 `BuildError("candidate manifest invalid")`，不再泄露 `AttributeError`/`UnicodeDecodeError`。
- 保持源包 `Name`/`Version`/`LoadPriority`/`ConCommands`/`Scripts` 不变，仅更新 `Description` 为离线暂存标记；测试核对 SERVER 范围与回调未被改变。
- 回归覆盖：manifest 为 `[]`、`{"Version":"0.0.3","Scripts":[null]}`、manifest/script 非法 UTF-8、RunOn 改为 CLIENT、回调被改、命令 Context 被改、占位符缺失；`build` 只抛固定 `BuildError`；CLI 退出码 2、无 traceback、不回显路径或源内容、不创建任何产物。

## 3. 防火墙内存桩证据补强（问题 3）

- `tests/test_firewall_temp_block_ps.py` 的测试 harness 捕获子进程输出（`Start-Process -RedirectStandardOutput` 到测试临时文件），保留真实父子退出链；桩记录移除调用与删除后两存储计数（`PP_TEST_REMOVE=<store>|<name>|<persistent_count>|<active_count>`）。
- 掩码形式 + `NotApplicable` 场景现在断言：`CREATE_STARTED=True`、`PLAN_RESULT=aborted`、`PLAN_REASON=effective_not_confirmed`（证明通过形状校验并实际到达生效判定，非提前中止）、`CLEANUP_STATUS=ok`、`RESIDUE=false`、仅移除 `PersistentStore` 中本次唯一规则且删除后两存储计数均为 0；退出码 21。
- 新增未知状态（`EnforcementStatus=Unknown`）、空状态（Primary/Enforcement 为空）、Primary 为空值（null）场景：同样到达生效判定、清理成功、双存储为空、退出码 21，不得成功。
- `RemoveFail` 场景：退出码 22、`CLEANUP_STATUS=cleanup_failed`、`RESIDUE=unknown`；`ResidueAfterRemove` 场景：退出码 22、`CLEANUP_STATUS=residue`、`RESIDUE=true`、删除后持久 0/生效 1。
- `Full` 掩码正对照：退出码 20、`PLAN_RESULT=ok`、清理成功、双存储 0。未修改真实规则或放宽任何判据。

## 4. 验证结果

- 时钟探针 build + candidate + draft 相关模块共 **23 项通过**（build 11 + candidate 5 + draft 7）。
- Windows 全套跟踪测试：18 个跟踪模块 **237/237 通过**（约 169 秒，无弹窗）。
- 未部署、未启动游戏或专服、未读取真实日志、未采集、未训练、未操作浏览器；R-004-40 真实操作保持暂停，无已知防火墙规则残留。
- 下一步：提交并推送 checkpoint 7，等待 Codex 审核；继续不依赖真实隔离的离线事项。
