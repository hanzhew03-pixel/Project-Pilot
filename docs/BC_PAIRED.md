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

## MiMo 审核后的分层补测

用户转交 MiMo 的评审指出复跑不能证明泛化，必须逐例核对。由 Codex 固定用例和判据并执行，非第三方封存盲测。地图与断崖没有共同的场景接口，故分开测试，不拼成 240 例。三个模型在补测前后 SHA-256 一致。

要求每层 100% 满足上表相应判据。额外拒绝进程异常、超时、缺失记录和非有限输出。四个批次均正常结束，86 条用例唯一，无失败。没有独立的实机安全观测，不能声称已验证安全性。

- BC1 32/32。12 和 15 Hz 各 16/16，重力 742、758，空中加速度 485、515，方向 ±1，起始角 ±33°，全组合，每因素每档 16/16。
- BC2 30/30。8210 至 8219 每个折返种子 3/3；起点 (−24°,150)、(8°,80)、(24°,230) 分别 10/10。仅覆盖同一布局生成器。
- BC3 24/24。延长量 −22、9、54 分别 8/8；方向 ±1、重力 740/760、加速度 480/520 全交叉，每长度每个组合 1/1。沿用已有物理条件，长度为新值。

~~~sh
python -B -m tools.bc_cross out bc1
python -B -m tools.bc_cross out bc2 --block 0
python -B -m tools.bc_cross out bc2 --block 1
python -B -m tools.bc_cross out bc3
python -B -m unittest tests.test_bc_cross tests.test_ravine tests.test_speed_bonus
~~~

每批上限 60 秒，由调用方限时。退出 2 需检查参数或失败记录。15 项测试通过。后续复用这些场景仅作回归。
