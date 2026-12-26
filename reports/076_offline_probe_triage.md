# 076 · 075 首唤失败复核和离线状态诊断

```pilot-json
{
  "request":"R-004-96","instruction":113,"checkpoint":1,
  "revision":"28a22f86b14f8710a06ead263cd525c82afbf013",
  "kind":"blocked","samples":0,"independent":false,
  "tests":[41,41],"issue":"other","errors":{}
}
```

2026-12-26。Codex 对 075 的追加审核，未再次执行指令 113。基于 a32c705，保留原信箱状态、暂停项及全部实机限制。

## 实证

本地只读复核两份原日志，长度与 SHA-256 前缀均符合 075。客户端 98,811 字节，第 1070 行唯一 V3 终态，经原提取器和解析器验证。初始化回调与首唤失败均打印于 14:12:12。服务端 54,228 字节，第 558、559 行开场事件打印于 14:12:13。复算时轮次取自原日志唯一标记，只核对内部一致性，未独立验证轮次身份。未上传日志或真实标记。

分类 early_unknown，正式读取 0，状态编号缺失。两端打印差 +1 秒，不能据此推断实际顺序、具体枚举、频率或有效训练样本。约 9.16 Hz 的既有服务端基线不变。

## 变更及复核

- tools.client_probe_triage.triage(client, server, expected_round) 接收同轮完整日志字节与可信轮次，调用既有 V3 校验。生产使用应从独立记录传入轮次并核对服务端日志配对。tools.probe_diagnostics.aggregate 仅汇总脱敏行。
- MiMo 承担纯统计模块及 29 项合成测试。Codex 负责真实日志接入、状态分支、独立测试与复核。交叉验收发现两段时间差各自合法但总跨度超窗，已修复，55 项交叉测试通过。
- northstar/drafts/client_probe_0.1.3 仅为未部署草稿，保留原终止门槛，未知时另打印同轮原始整数，不推测名称。旧版仍冻结，原部署器未切换。未做引擎编译或实机验证。
- Windows Python 3.11.9，临时设置 PYTHONUTF8=1。运行 python -B -S -m unittest tests.test_probe_contract tests.test_probe_diagnostics tests.test_client_probe_triage 共 41 项通过。python -B -S -m tools.regression core 追加向量前共 414 项，413 通过，跳过 1 项。原环境未设 UTF-8 时，原版子进程输出解码导致 5 项错误，改用进程级 UTF-8 后通过。

## 裁决

保留 blocked。诊断工具可供离线复核，不能放宽未知状态门控。追加的十个时间窗边界向量均已通过，至此收尾，不部署、不启动游戏、不采样、不训练。实机另需授权。
