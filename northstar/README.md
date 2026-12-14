# northstar/ — Northstar 开发副本

本目录用于存放 Project Pilot 自己的 Northstar 配置、模组和脚本的**开发副本**，例如：

- `northstar/mods/ProjectPilot.Logging/`：状态采集模组。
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

- 本目录暂为空（仅本说明）。
- 当前 Northstar 稳定版：v1.31.16（2026-11-17）。
- 本机尚未安装当前版本；详见 `reports/001_northstar_research.md`。
