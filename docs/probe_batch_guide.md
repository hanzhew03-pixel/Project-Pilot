# 离线匿名批量诊断说明

在包含 `tools` 包的工作目录中运行以下命令，并从 stdin 输入 JSONL：

```text
python -B -S -m tools.probe_batch_cli
```

输入须为 UTF-8 且无 BOM，每行一个严格 JSON 对象，只能包含 `kind`、`reads`、`state_code`、`boot_delta_s`、`intro_delta_s`、`intro_bucket` 六键。上限为 4096 行、整批 1 MiB、每行 4096 字节。合法时输出匿名汇总；输入不合规或超限时退出码为 2。

字段规则：`kind` 为 `early_unknown`、`later_unknown`、`has_reads` 或 `other_empty`；`reads` 是非负整数，`early_unknown` 与 `other_empty` 必须为 0，`has_reads` 必须大于 0；`state_code` 是 null 或有符号 32 位整数（-2147483648 至 2147483647），仅 `early_unknown`、`later_unknown` 允许非空。`boot_delta_s` 是 null 或 0 至 172799 的整数；`intro_delta_s` 是 null 或 -172799 至 172799 的整数；`intro_bucket` 按 `intro_delta_s` 为 null、负数、0、正数，分别取 `missing`、`negative`、`zero`、`positive`。两项时钟差均非空时，其和不得超过 172799。整数不接受布尔值。

[示例文件](probe_batch_example.jsonl) 是三行虚构输入。案例手算：总行数 3；读数和 3；有编号行数 1（编号 0 也算有编号）；首唤缺编号行数 1（第 1 行为 `early_unknown`，且 `state_code=null`、`intro_delta_s=null`、`intro_bucket=missing`）。

重复行按出现次数逐行计数，不视为独立样本。本功能只接受上述匿名诊断行，不支持原始日志，也不推断因果关系、发生频率或训练是否成功。
## Windows 离线自测

在仓库根目录用下列命令按原始字节传递样例，避免终端转码。无需启动游戏。

```powershell
python -B -S -c "from pathlib import Path; from tools.probe_batch_cli import main; import io; raise SystemExit(main([], io.BytesIO(Path('docs/probe_batch_example.jsonl').read_bytes())))"
```

每行必须以 LF 或 CRLF 结束。字节限制包含换行。不要在匿名数据中保留标记、路径、日期或身份信息。遇到错误请按批次检查格式，切勿将原始日志发往外部服务。
