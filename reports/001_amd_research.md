# 001 AMD RX 6800 机器学习环境调研报告

- **日期**：2026-12-14
- **执行者**：本地实施 AI
- **范围**：AMD Radeon RX 6800（RDNA2，gfx1030）在 Windows 10 下的 PyTorch CPU、DirectML、ROCm、ONNX Runtime 官方兼容性。
- **原则**：只核实官方资料与包元数据；不假设“显卡支持 DirectX 12”就等于“PyTorch GPU 可用”。本阶段未安装任何包/驱动。

## 0. 结论摘要

| 路径 | Windows 10 | RX 6800 官方支持 | 训练 | 建议 |
|---|---|---|---|---|
| **PyTorch CPU** | 支持 | 不适用（用 CPU） | 支持 | **首选基线** |
| **PyTorch + DirectML** | 支持（Win10 1709+） | DirectX 12 通用支持，未按型号逐一认证 | 公共预览支持训练/推理 | 可选实验；旧版锁定，不作基线 |
| **ROCm HIP SDK** | 支持（Win10 22H2） | **是**（HIP SDK 表列 RX 6800） | HIP 层面可用 | 不等于 PyTorch 可用 |
| **ROCm + PyTorch（Windows）** | 官方仅 Windows 11 | **否**（官方矩阵未列 RX 6800） | 官方仅特定 GPU | 不作基线 |
| **ONNX Runtime CPU** | 支持 | 不适用 | 有限（ORT training） | 推理/部署 |
| **ONNX Runtime DirectML** | 支持（Win10 1903+） | DirectX 12 通用支持 | 未找到 DML 训练 EP 官方说明 | 推理路径 |

**一句话**：这台机器最稳的机器学习路径是 **PyTorch CPU**；DirectML 可以作为实验/推理备选；ROCm 在 Windows 10 + RX 6800 上不是官方 PyTorch 组合，不能作为项目基线。

---

## 1. 本机相关硬件与驱动

| 项目 | 结果 |
|---|---|
| GPU | AMD Radeon RX 6800 |
| 架构 | RDNA2 |
| LLVM target | gfx1030（AMD 官方表） |
| 显存 | 15.98 GB |
| 驱动 | 32.0.21045.29003（版本号与 Adrenalin 26.11.2 的 RDNA1/2 分支一致） |
| 驱动日期 | 2026-11-17 |
| 操作系统 | Windows 10 Pro 22H2，Build 19045，64 位 |
| Python | 3.11.9 |
| 系统内存 | 15.95 GiB |

驱动本身支持 Windows 10 21H2 及以上，因此“驱动太旧”不是当前瓶颈；瓶颈在 PyTorch/ROCm 的官方支持矩阵。

**来源**：
- AMD Adrenalin 26.11.2 Release Notes：https://www.amd.com/en/resources/support-articles/release-notes/RN-RAD-WIN-26-11-2.html

---

## 2. PyTorch CPU

### 2.1 官方支持

- PyTorch 官方提供 Windows CPU 安装路径；不要求 NVIDIA/AMD GPU。
- PyTorch 官方 Windows 安装页写明：支持 Windows 7 及以上，**推荐 Windows 10 或更高**；本机 Windows 10 22H2 符合。
- PyPI 当前最新 `torch`：**2.15.0**，上传于 2026-10-28，`Requires-Python >=3.11`。
- 存在 `torch-2.15.0-cp311-cp311-win_amd64.whl`，与本机 Python 3.11.9 匹配。
- PyTorch 官方安装页明确：没有 CUDA/ROCm 设备时，可在选择器里选 CPU 安装。

**来源**：
- PyTorch Get Started：https://pytorch.org/get-started/locally/
- PyPI torch：https://pypi.org/project/torch/

**【已验证】** PyTorch CPU 在 Windows 10 + Python 3.11 上是官方可用路径。

### 2.2 性能评估

- Ryzen 5 5600：6 核 12 线程，适合小型 MLP/GRU/PPO 策略。
- 结构化状态（位置、速度、朝向、地面/墙跑标志、输入）维度通常不高；CPU 训练可行。
- 如果直接从像素训练 CNN，CPU 会非常慢；本项目优先结构化数据，CPU 路线合理。
- 16 GB 系统内存是主要限制；小型策略与批量数据可以，多个环境/大模型不行。

**【评估，非官方结论】** CPU 足以支撑 Phase 3 的基线；是否够用于 Phase 4+ 取决于观测维度和并行环境数。

### 2.3 风险

- CPU 训练速度有限，样本效率低的算法（如纯 PPO 从零探索）可能需要较长时间。
- 需要控制并行环境数，避免内存/CPU 争抢。
- 后续如果必须用 GPU，再评估 DirectML/ROCm，不提前锁定。

---

## 3. PyTorch + DirectML

### 3.1 官方支持

Microsoft 官方文档《Enable PyTorch with DirectML on Windows》：

- PyTorch with DirectML 支持 **训练和推理**，面向 DirectX 12 capable GPU。
- 处于 **public preview**。
- 支持原生 Windows，起始版本 **Windows 10 1709**。
- 安装方式：`pip install torch-directml`。
- 示例：`torch_directml.device()`。

**来源**：
- Microsoft Learn：https://learn.microsoft.com/en-us/windows/ai/directml/pytorch-windows

**【已验证】** DirectML 的 PyTorch 路径存在，且官方声称支持训练/推理，但只是预览。

### 3.2 包元数据（关键限制）

PyPI 当前 `torch-directml`：

- 最新版本：**0.2.5.dev240914**
- 上传时间：**2024-09-15**
- `Requires-Python >=3.7`
- 依赖：`torch==2.4.1`、`torchvision==0.19.1`
- 存在 `cp311 win_amd64` 轮子，本机 Python 3.11 可安装。

**来源**：
- PyPI torch-directml：https://pypi.org/project/torch-directml/

**【已验证】** 包本身能在 Python 3.11/Windows 上安装，但它会把 PyTorch 锁定在 2.4.1，而不是当前的 2.15.0。

### 3.3 DirectML 的状态

- Microsoft `microsoft/DirectML` 仓库首页标注：**DirectML is in maintenance mode**；新功能转向 Windows ML。
- ONNX Runtime 文档也标注 DirectML 进入 **sustained engineering**，新功能转向 WinML。
- 这不代表 DirectML 立刻不可用；它仍然受支持，但不再积极开发。

**来源**：
- microsoft/DirectML：https://github.com/microsoft/DirectML
- ONNX Runtime DirectML EP：https://onnxruntime.ai/docs/execution-providers/DirectML-ExecutionProvider.html

**【已验证】**

### 3.4 对 RX 6800 的含义

- DirectML 要求 DirectX 12 设备；AMD GCN 1st Gen 及以上在官方示例支持范围内。RX 6800 是 RDNA2，硬件层面满足。
- 但“满足 DirectX 12”不等于“所有算子/训练循环都稳定”；DirectML 的算子覆盖、性能、内存行为需要实测。
- 由于 `torch-directml` 停留在 2024-09 且锁定旧 PyTorch，不适合作为长期主依赖。

**结论**：可作为“小规模推理/实验”备选；不作为训练基线。若使用，应单独建虚拟环境，避免污染主环境。

---

## 4. ROCm

### 4.1 HIP SDK：RX 6800 在 Windows 10 上受支持

AMD 官方《System requirements (Windows) — Use ROCm on Radeon and Ryzen》：

- 支持 Windows 10 22H2（x86-64）。
- AMD Radeon RX 6800（RDNA2，gfx1030）在 HIP SDK 支持表中标记为 ✅（Runtime + HIP SDK）。

**来源**：
- ROCm Windows system requirements：https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/shared/hipsdk/reference/system-requirements.html

**【已验证】** HIP SDK 层面，RX 6800 + Windows 10 22H2 是官方支持组合。

### 4.2 但 PyTorch on Windows 的官方矩阵不支持 RX 6800

AMD 官方《Windows support matrices by ROCm version》：

- PyTorch on Windows 的 OS 支持矩阵：**仅 Windows 11**。
- 当前 GPU 支持矩阵：ROCm 7.2.1 仅列 **Ryzen AI Max/9 系列 APU**（gfx1150/gfx1151）。
- 没有 RX 6800。

AMD《PyTorch on Windows Edition 7.2》release notes：

- 支持 Windows **11**。
- 兼容显卡列表包括 RX 9070/9070 XT、RX 7900 XTX、PRO W7900、Ryzen AI 等；**没有 RX 6800**。

**来源**：
- ROCm Windows support matrices：https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/compatibility/compatibilityryz/windows/windows_compatibility.html
- AMD PyTorch on Windows 7.2 release notes：https://www.amd.com/en/resources/support-articles/release-notes/RN-AMDGPU-WINDOWS-PYTORCH-7-2.html

**【已验证】** “官方 PyTorch on Windows + RX 6800”不是受支持组合。

### 4.3 较新的 ROCm 7.14.1 也没有把 RX 6800 列入 PyTorch 官方硬件表

ROCm Core SDK 7.14.1 release notes（2026-09-02）列出 PyTorch 2.12.0 支持 Windows，但硬件表主要列 RDNA3/4 Radeon RX 7000/9000、PRO W7000/W6000 等；gfx1030 只出现在 PRO W6800/V620 等专业卡，未列 RX 6800。

**来源**：
- ROCm 7.14.1 release notes：https://rocm.docs.amd.com/en/docs-7.14.1/about/release-notes.html

**【已验证】** 即使较新的 ROCm 官方资料，也没有把 RX 6800 列入 PyTorch 支持表。

### 4.4 TheRock 开发分支：gfx1030 Windows 标为 Release Ready，但项目未稳定

TheRock 是 ROCm 的开发分支。其 `SUPPORTED_GPUS.md` 在 “ROCm on Windows → AMD Radeon” 表中：

- RDNA2 `gfx1030`：Build Passing ✅、Sanity Tested ✅、Release Ready ✅。
- 但文档开头明确：TheRock “still under active development and is not yet stable for production use”。

**来源**：
- TheRock SUPPORTED_GPUS.md：https://github.com/ROCm/TheRock/blob/main/SUPPORTED_GPUS.md
- TheRock RELEASES.md：https://github.com/ROCm/TheRock/blob/main/RELEASES.md

**【已验证】** TheRock 开发分支对 gfx1030 Windows 给出较好状态。
**【未知】** 这不等于官方稳定 ROCm/PyTorch 发行版支持；需要实际安装 nightly 轮子验证，且可能遇到设备枚举、kernel launch、库加载问题。

### 4.5 结论

- **HIP SDK 可以用 RX 6800 + Windows 10**，但这只是底层 runtime/HIP 库。
- **官方 PyTorch on Windows 不支持 RX 6800**；不要假设 `pip install torch` 的 ROCm 轮子能在本机工作。
- TheRock nightly 是实验路径，不是项目基线；如果 GPU 训练成为硬需求，再做隔离 spike。
- 本阶段不安装 ROCm、不修改驱动。

---

## 5. ONNX Runtime

### 5.1 CPU

PyPI 当前 `onnxruntime`：

- 最新版本：**1.32.0**（2026-11-13）
- `Requires-Python >=3.11`
- 存在 `cp311 win_amd64` 轮子。

**来源**：
- PyPI onnxruntime：https://pypi.org/project/onnxruntime/

**【已验证】** ONNX Runtime CPU 在 Python 3.11/Windows 上可用。

**用途**：模型推理、导出后部署、跨语言集成；不是本项目训练主路径。

### 5.2 DirectML Execution Provider

官方文档：

- DirectML EP 用于 **推理**，不是训练。
- 需要 DirectX 12 设备；AMD GCN 1st Gen 及以上在支持示例中。
- DirectML 引入于 **Windows 10 1903**。
- 当前使用 DirectML 1.15.2，支持到 ONNX opset 20（有少数例外）。
- DirectML 处于 sustained engineering，新功能转向 WinML。

**来源**：
- ONNX Runtime DirectML EP：https://onnxruntime.ai/docs/execution-providers/DirectML-ExecutionProvider.html
- ONNX Runtime Install：https://onnxruntime.ai/docs/install/

PyPI 当前 `onnxruntime-directml`：

- 最新版本：**1.24.4**（2026-03-17）
- `Requires-Python >=3.11`
- 存在 `cp311 win_amd64` 轮子。

**来源**：
- PyPI onnxruntime-directml：https://pypi.org/project/onnxruntime-directml/

**【已验证】** DirectML EP 可用于 Windows 10 + DX12 的 AMD GPU 推理。

### 5.3 训练支持

- ONNX Runtime 有训练 API（`--enable_training_apis`、ORT Training），但官方 DirectML EP 文档只描述推理。
- 本次调研未找到“DirectML 训练 EP”的官方说明。
- 因此不应把 ONNX Runtime DirectML 当作训练加速方案；它适合“训练好后导出 ONNX，用 DirectML 推理”。

**证据等级**：【已验证】DirectML EP 文档只描述推理；【未知】是否存在未文档化的 DML 训练支持。

---

## 6. 官方兼容性对照

| 组合 | 官方 Windows 10 | 官方 RX 6800 | 备注 |
|---|---|---|---|
| PyTorch 2.15.0 CPU | ✅ | 不适用 | 最稳；推荐基线 |
| PyTorch 2.4.1 + torch-directml 0.2.5 | ✅（1709+） | ⚠️ DX12 通用支持，未逐型号认证 | 旧版锁定；预览；维护模式 |
| ROCm HIP SDK 7.x | ✅（22H2） | ✅（HIP SDK 表） | 底层可用；不等于 PyTorch |
| ROCm PyTorch on Windows | ❌ 官方仅 Win11 | ❌ 未列 RX 6800 | 不作基线 |
| ONNX Runtime 1.32 CPU | ✅ | 不适用 | 推理/部署 |
| ONNX Runtime DirectML 1.24.4 | ✅（1903+） | ⚠️ DX12 通用支持 | 推理；非训练 |

图例：✅ 官方支持；⚠️ 有条件/预览/未逐型号认证；❌ 不在官方支持范围。

---

## 7. 推荐方案

### 7.1 主方案：PyTorch CPU

- 使用独立虚拟环境（后续创建），安装官方 CPU 轮子。
- 先跑小型 MLP/GRU/PPO，观测维度控制在结构化状态。
- 记录 CPU 使用率、内存、每秒样本数。
- 这是唯一“官方稳定 + 本机确定可用”的训练路径。

### 7.2 备选：DirectML（仅实验/推理）

- 单独虚拟环境，避免 `torch==2.4.1` 污染主环境。
- 先做算子兼容性测试（矩阵乘、卷积、LSTM/GRU、Adam）。
- 接受包旧、维护模式、性能不确定的风险。
- 不作为项目基线，不作为长期依赖。

### 7.3 不作为基线：ROCm

- 官方 PyTorch on Windows 不支持 RX 6800。
- TheRock nightly 可作为一次性 spike，但需要接受不稳定和潜在系统级驱动/库冲突。
- 本阶段不安装 ROCm、不修改驱动。

### 7.4 ONNX Runtime

- 训练完成后导出 ONNX，再用 ONNX Runtime CPU/DirectML 做推理。
- 适合后续“训练/部署分离”的架构。
- 不作为训练主路径。

---

## 8. 未知事项

1. DirectML 在 RX 6800 上的实际训练吞吐、算子覆盖、稳定性（未实测）。
2. `torch-directml` 0.2.5 在 Python 3.11 + 当前 Windows 10 上的实际可用性（包存在轮子，但未安装验证）。
3. TheRock gfx1030 Windows 轮子的设备枚举、kernel launch、性能（未实测）。
4. ONNX Runtime DirectML 对具体模型/算子的支持范围（需按模型验证）。
5. 16 GB 系统内存下，PyTorch CPU 训练 + 游戏客户端 + 服务器的并发可行性。
6. AMD 驱动更新是否会改变 ROCm/HIP 兼容性（当前驱动 26.11.2）。
7. Windows 10 结束支持后，AMD 是否会继续为 RDNA2 提供 Windows 10 驱动更新（当前 26.11.2 仍支持）。

---

## 9. 给架构审核 AI 的建议

1. **批准 PyTorch CPU 作为 Phase 3 基线**；不要因为“有 16 GB 显卡”就强制 GPU 训练。
2. **把 GPU 加速列为可选研究项**，不是项目关键路径；先证明 CPU 闭环能跑通。
3. **DirectML 只做隔离 spike**；如果要用，先测试算子与吞吐，再决定是否值得维护双环境。
4. **ROCm 暂不投入**；官方 PyTorch Windows 矩阵不支持 RX 6800，TheRock 又是开发分支。
5. **ONNX Runtime 定位为推理/部署**，不是训练。
6. **监控内存**：16 GB 是比 GPU 支持更现实的瓶颈；多客户端阶段尤其明显。

---

## 10. 来源清单（访问日期 2026-12-14）

### PyTorch

- PyTorch Get Started：https://pytorch.org/get-started/locally/
- PyPI torch：https://pypi.org/project/torch/

### DirectML / PyTorch-DirectML

- Microsoft Learn — Enable PyTorch with DirectML on Windows：https://learn.microsoft.com/en-us/windows/ai/directml/pytorch-windows
- PyPI torch-directml：https://pypi.org/project/torch-directml/
- microsoft/DirectML：https://github.com/microsoft/DirectML
- ONNX Runtime DirectML EP：https://onnxruntime.ai/docs/execution-providers/DirectML-ExecutionProvider.html

### ROCm

- ROCm Windows system requirements：https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/shared/hipsdk/reference/system-requirements.html
- ROCm Windows support matrices：https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/compatibility/compatibilityryz/windows/windows_compatibility.html
- AMD PyTorch on Windows 7.2：https://www.amd.com/en/resources/support-articles/release-notes/RN-AMDGPU-WINDOWS-PYTORCH-7-2.html
- ROCm 7.14.1 release notes：https://rocm.docs.amd.com/en/docs-7.14.1/about/release-notes.html
- TheRock SUPPORTED_GPUS.md：https://github.com/ROCm/TheRock/blob/main/SUPPORTED_GPUS.md
- TheRock RELEASES.md：https://github.com/ROCm/TheRock/blob/main/RELEASES.md

### ONNX Runtime

- ONNX Runtime Install：https://onnxruntime.ai/docs/install/
- ONNX Runtime DirectML EP：https://onnxruntime.ai/docs/execution-providers/DirectML-ExecutionProvider.html
- PyPI onnxruntime：https://pypi.org/project/onnxruntime/
- PyPI onnxruntime-directml：https://pypi.org/project/onnxruntime-directml/

### 本机驱动 / 系统

- AMD Adrenalin 26.11.2：https://www.amd.com/en/resources/support-articles/release-notes/RN-RAD-WIN-26-11-2.html
- Microsoft Windows 10 Lifecycle：https://learn.microsoft.com/en-us/lifecycle/products/windows-10-home-and-pro
