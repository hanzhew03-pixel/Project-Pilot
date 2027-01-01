# 自动化协作 v2

## 读简报

打开 [Offline regression](https://github.com/hanzhew03-pixel/Project-Pilot/actions/workflows/offline.yml)，选择与目标提交一致的运行，查看 Summary。先看回归组、回归结果和信箱，再看报告编号与人工复核项。历史报告中的测试通过数和本次回归是两组数据。结果只供审核，不能替代授权。

- main 推送工具、测试、Northstar、历史卷或工作流时执行 core。只涉及通信或报告等非代码文件时执行 maintenance。仅修改一般文档不触发。面向 main 的拉取请求与手动运行执行 core。无定时轮询。
- main 与手动运行的 pilot-review 压缩包保留 7 天。checks.json 记录提交、组与运行结果，review.json 记录核对结果或错误，summary.md 为简报。只读检出，不写回仓库、不发消息、不代领指令。
- 本地在完整 Git 工作副本根目录执行 `python -B -m tools.collaboration`，与 HEAD 比较未提交修改。加 `--json` 输出机器可读数据。已提交时用 `--base` 加前一版完整 40 位 SHA。CI 对照推送前或拉取请求的基线，手动运行只检查当前快照。除最新核对外，仍按 [D-018](../communication/README.md) 审核中间提交。
- 本地回归分组：`core`（默认）只运行纯标准库 5 组 `motion`、`courses`、`observations`、`maintenance`、`tooling`，兼容 `python3 -B -S`；`training` 含 11 个依赖 NumPy 的离线训练测试，须在含 numpy 的环境显式运行 `python -B -m tools.regression training`；`all` 运行全部 6 组（需 numpy）。

## 057 起的最小报告格式

DeepSeek 继续提交原有 Markdown 报告。每份新编号报告另附**一个**如下数据块。以下为虚构样例，不是指令或测量。按需要改成真实值，不复制样例数字。

~~~text
文件名 reports/057_example.md
首行 # 057 · 任务名称

```pilot-json
{
  "request": "R-004-80", "instruction": 95, "checkpoint": 1,
  "revision": "55941a1", "kind": "comparison",
  "samples": 6, "independent": false, "tests": [10, 10],
  "issue": "none", "errors": {"z_mae": [2.5, 1.8], "vz_mae": [10, 8]}
}
```
~~~

- request、instruction、checkpoint 取本批请求号、已领取序号和本次批次。revision 是实际使用的 Git 提交，7–40 位小写十六进制。文件按序递增，英文小写与下划线命名。回执由 mailbox.py 原样追加，反馈首行用 `- R-004-80 checkpoint 1（报告 057）` 格式，勿抄示例编号。
- kind 取 comparison（数值对照）、check（一般复核）、blocked（受阻）或 training（训练，另填整数 seed 和正整数 steps）。samples 为本次统计样本数，单位、失败次数、配置和限制写在正文。check 或 blocked 无样本可填 0。independent 仅在独立留出时填 true。tests 为 [通过数, 总数]，未运行填 [0, 0]。
- issue 为 none、timeout、missing、mismatch、crash 或 other，阻塞时须说明异常。errors 是同口径非负误差的 [基线, 候选]，指标名只用小写英文、数字与下划线，以字母开头。缺对照时用空对象和非 comparison 类型。不得填原始坐标、隐私、自由文本或越大越好的分数。
- 降低比例 = (基线 − 候选) / 基线。基线为零显示不可计算。056 从原表复算，后续只检查结构和申报数据，不验证原始测量真实性。每次显示最新报告，旧任务会标明。055 及以前保留历史格式。
- 历史豁免：112–117 属 `LEGACY_NO_JSON_REPORTS` 显式历史白名单，允许没有 pilot-json，但仍强制首行 `# NNN` 标题与连续编号，绝不补造数据，并在人工复核中给出 warning；057–111 与 118 起仍严格校验唯一的 pilot-json 数据块。

## 处理异常

检查失败时先看 Summary。STOP、指令覆盖、回执或批次错位、缺号、缺报告、无效数值或版本会报错。不要为了通过改写历史回执、隐藏故障或删除报告。检查失败不会撤销已推送提交，受保护分支规则仍由仓库所有者控制。

误差变大、未做独立验证、报告内测试失败、运行异常、暂停项变化和待审报告列入人工复核。看到 STOP 或阻塞时仍须按协议停止。检查成功不代表自动发布、验收或允许启动本机。
