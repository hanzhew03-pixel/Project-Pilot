# R-004-76 完成 050 后的独立收尾计划

依据用户本轮授权和 D-016、D-018。仅原 OpenCode 执行一次。先核对远端、STOP、两项 holds、已有回执和本地成果。90 须已领取且其 050 已完成并推送，仍在 active 时再开展本批。未满足则只记录原因，禁止跳过 90 或自行重启已结束请求。开始前向 TO_CODEX 追加本批登记和基线，按协议递增 checkpoint，不变更 received。若有新指令先处理。

代码锁定 956c676caf08ad2691b22bb9ddd78e6ee75eac65 的 tools 和对应测试，检查有关文件无差异，不回退工作树。仅现有 Python 3.11+ 和已装 NumPy，普通权限 CPU 单进程，当前进程 OPENBLAS_NUM_THREADS、MKL_NUM_THREADS、OMP_NUM_THREADS 均设 1。新建仓库外本地空目录，以下文件名替换为该目录绝对路径。每条最多 60 秒，训练各 1200 步上限，每项一次，全批限 10 分钟。禁止安装、覆盖、调参或重试选优。

```text
python -B -m unittest tests.test_speed_bonus tests.test_ravine
python -B -m tools.parkour_bc bc1.npz
python -B -m tools.parkour_bc bc1.npz --evaluate
python -B -m tools.parkour_bc2 bc1.npz bc2.npz
python -B -m tools.long_course blind --paced --checkpoint bc2.npz
python -B -m tools.ravine_bc bc3.npz --train
python -B -m tools.ravine_bc bc3.npz
```

固定源码默认配置，种子依次为 76、77、78。BC2 从本批 BC1 启动，BC3 独立。样本数 2306、22785、7456。对照 SESSION_HANDOFF 表及 docs/HEADLESS_SIM.md，记录脚本 guide 与学生差异。无 NumPy 则跳过训练，仅完成可运行的标准库回归和报告。测试失败、非有限值、超时、样本不符、性能退化、奖励异常时停止受影响链，保留首次异常。无实机、采集、外网对战、系统改动、新训练方案或后台循环。

按 D-018 提交 reports/051_baseline_close.md 和必要交接，列实际版本、运行环境、种子、步数、损失、通过数、掉速、耗时、权重 SHA-256、异常及未做项。原始日志与模型仅存本机。不得用 Linux 参考值填写未运行项。推送前后 check，按实际完成情况更新 checkpoint、done 或 blocked。两项 holds 保留。阶段收尾仅留 GitHub 回报，暂停网页催审，等待用户手动复核。
