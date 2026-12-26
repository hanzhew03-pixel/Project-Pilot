# BC1–3 离线复现与配对诊断

2026-12-26，基于 a32c705c35ae9208a4fa2cadf7ed694ab11551ac，按用户新指令独立执行。云端 Linux Python 3.12.14、NumPy 2.3.5，CPU 单线程。未取得 Windows 检查点，从头训练 BC1、BC3，BC2 继承本次 BC1，核对 BC1 文件哈希未变。未修改训练器或用评估结果选权重。

## 与报告 051 对照

各一次，分别用种子 76、77、78。每项 1200 步，每条命令限 60 秒，超时、非有限损失或基线异常即停。速度与断崖测试 12/12 通过。

|模型|样本|400 / 800 / 1200 步批损失|复现结果|
|---|---:|---|---|
|BC1|2306|0.094230 / 0.045774 / 0.021583|开发 4/4，测试 24/24，493–499 步，压力 108/108|
|BC2|22785|0.018756 / 0.005797 / 0.017374|300–303 各三起点，12/12，均 12 门、零失误，1873–1905 步|
|BC3|7456|0.194801 / 0.065439 / 0.031978|两侧均 1241 步，换墙序列 2/3/4，延长量测试 24/24，重载一致|

BC2 末批损失高于中间批次，二者采样不同，不能据此断定过拟合。原有场景已复用，仅用于回归。

## 冻结后新增对照

每例各跑规则策略和学生，均通过才计入耗时差。正数代表学生更慢。

|模型与判据|规则 / 学生|平均差（模拟步）|学生快 / 平 / 慢|
|---|---|---:|---|
|BC1 完赛且 5 门，两侧各 ±12、±88、±105 度|12/12，12/12|+2|0 / 8 / 4|
|BC2 完赛、12 门、零失误，折返种子 400–403 各三个固定起点|12/12，12/12|+1|0 / 8 / 4|
|BC3 完赛、换墙 2/3/4、零失误，两侧 × 三长度 × 两组物理参数|12/12，12/12|+0.5|1 / 6 / 5|

断崖首次设定 −45/30/90，模拟器拒绝首个参数，无结果。依据 tools/ravine.py 的合法区间 [−30,60] 改为 −15/15/45，物理参数取 (740,480)、(760,520)。未改模拟器。仅属区间内插值。BC2 仅四个新增地图种子，起点共享布局。三组均为模拟诊断，不能推断真实成功率、高手水平或整合能力。下一项建议检查 BC1 ±12 度两侧均慢 6 步的动作时序，保留本轮基准。

## 复测

从仓库根目录运行。下例 out 代表仓库外全新空目录，请替换成其路径。将 OPENBLAS_NUM_THREADS、MKL_NUM_THREADS、OMP_NUM_THREADS 均设为 1。已有权重时跳过三条训练命令。配对输出每行一例，比较 student 与 guide 的 ticks，并同时检查两个 ok 字段。

~~~sh
python -B -m unittest tests.test_speed_bonus tests.test_ravine
python -B -m tools.parkour_bc out/bc1.npz
python -B -m tools.parkour_bc out/bc1.npz --evaluate
python -B -m tools.parkour_bc2 out/bc1.npz out/bc2.npz
python -B -m tools.long_course blind --paced --checkpoint out/bc2.npz
python -B -m tools.ravine_bc out/bc3.npz --train
python -B -m tools.ravine_bc out/bc3.npz
python -B -m tools.bc_paired out bc1
python -B -m tools.bc_paired out bc2
python -B -m tools.bc_paired out bc3
~~~
