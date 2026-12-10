[//]: # "<!-- ontology-5axis
problem: n/a
representation: n/a
sensor: mono
paradigm: learned
time: feed-forward
ref: ../../cheat-sheet/ontology.md §5
-->"

# 让轻量检测 Transformer 实现全整数推理 (Enabling Fully Integer-Only Inference for Lightweight Detection Transformers)

> **发布时间**：arXiv v2 · 2026-11-25（期刊：Journal of Systems Architecture）
> **论文 / 模型名**：**I-LW-DETR**（I-LW-DETR，即 integer-only LW-DETR）
> **核心定位**：首个**全整数**（forward 中不含任何浮点）的**轻量可变形 DETR**——把 LW-DETR 的 deformable attention、多尺度 projector、GELU/Softmax/LayerNorm 全部改造成整数可实现形式；相对 FP32，PTQ 下体积缩小约 3.6×、BOPs 降低一个数量级以上。

导语：现有 ViT 量化工作（I-BERT / I-ViT / I-Segmenter）只解决了分类和分割上的整数非线性问题，而现代检测 Transformer 特有的**可变形采样、异构尺度特征投影、离群激活下的非线性**仍让 softmax/GELU/LayerNorm 留在浮点。本文的结论是：要把 DETR 做到 end-to-end 整数，**只做数值逼近不够，必须同时改架构**——删掉 bilinear 插值和 sin/cos 编码，再为每个非线性算子设计"输入域有界"的整数版本。

X-Ray：它要解决的是"检测 Transformer 在 NPU/MCU 上跑不起来"这个部署瓶颈——不是精度不够，而是计算图里有浮点算子。做法是把 LW-DETR 改成一个"整数友好版本"QR-LW-DETR（最近邻采样替代双线性插值、可学习位置查询替代正弦编码），再用三个新算子（SD-ShiftGELU、Constrained Shiftmax、scale-preserving split conv）修复整数化带来的精度崩塌。对 spatial AI 研究者而言，它的意义是给出了一份"**哪些算子必须先改架构、哪些只差数值技巧**"的清单，以及一个反直觉结论：量化崩点不在 linear 层，而在 GELU 和 attention 归一的动态范围。

---

## 📍 研究全景时间线

```
I-BERT (NLP)            I-ViT                 I-Segmenter            EIQ-DETR            I-LW-DETR (本文)
整数 exp/softmax   →    整数 ViT 全套非线性  →  首个全整数分割 ViT  →  首个全整数 DETR   →  首个全整数
（ShiftExp/GELU）       （ShiftGELU/Shiftmax）  （λ-ShiftGELU）       （常规 DETR，     轻量可变形 DETR
                                              稠密预测长尾分布     无 deformable）   + 多尺度融合
                                                                                        │
                                                              LW-DETR（轻量检测器）──────┘
                                                                                        ▼
                                                                              本文局限：
                                                                              · 无 on-device latency / energy
                                                                              · 只测 8/8/16，未下探低比特
                                                                              · 只覆盖 LW-DETR 家族
```

演进逻辑：整数算子库从 NLP → 分类 → 分割，一路把"非线性"啃下来；但**检测**多出两个别人没有的麻烦——deformable attention 的**分数坐标插值**和**多尺度 projector 的异构动态范围**。本文的位置正是"把整数化从 dense prediction 推进到 deformable detection"，代价是必须先动架构。

---

## 1 · 核心架构 / 方法总览

### 1.1 系统 / 组件对比表

| 模块 | 输入 → 输出 | 原始 LW-DETR（FP32） | QR-LW-DETR（量化就绪的 FP32 基线） | I-LW-DETR（全整数） |
|---|---|---|---|---|
| Patch embed / 投影 | image → tokens | Conv2d FP32 | 不变 | QuantConv2d（INT8，per-channel 权重 / per-tensor 激活） |
| ViT encoder（global + window attn + FFN） | tokens → 多尺度特征 | Softmax / GELU / LayerNorm 浮点 | 不变 | Constrained Shiftmax / SD-ShiftGELU / I-LayerNorm（Newton 迭代 **10 → 20**） |
| 多尺度 Projector | 多 stage 特征 → 融合特征 | Concat → 单个 Conv2d（共享一个激活 scale） | 不变 | **Scale-preserving split conv**：N 个独立分支 + dyadic 重标定到公共 scale |
| Deformable cross-attn 采样 | reference point + offset → 特征值 | **双线性插值**（分数权重、多次 FP MAC） | **最近邻采样** | 同一最近邻采样，整数索引（映射到硬件 GATHER） |
| 位置查询生成 | top-K reference boxes → positional query | **sin/cos 正弦编码**（三角函数） | **可学习线性投影** | 同一线性投影，走标准整数 matmul 管线 |
| Decoder（3 blocks） | queries + 特征 → refined queries | 浮点 | 不变 | 全整数（self-attn / cross-attn / FFN） |
| 检测头 | queries → cls + box | Linear + exp | 不变 | QuantLinear + ShiftExp |
| 前向精度配置 | — | FP32 | FP32 | **8/8/16**（8-bit 权重、8-bit 激活、16-bit 中间精度） |

关键点：**QR-LW-DETR 是一个"先降精度无关损失"的中间产物**——它把两个"原理上无法整数化"的算子换成可整数化的等价结构，代价是 FP32 下就已经掉了点 mAP（COCO Tiny 42.6 → 42.0，Medium 52.5 → 50.8）。

### 1.2 关键机制

**⚡ Eureka Moment：量化崩塌的根因不是"精度位宽不够"，而是每个非线性算子被喂进了超出其整数近似有效域的动态范围——所以解法是把动态范围问题"局部化"到每个元素/每个分支，而不是全局加位宽。**

三个具体落点：

1. **SD-ShiftGELU**：I-ViT 的 ShiftGELU 为了让 `exp` 输入非正，做了**向量级** `I_Δ = I_p − max(I_p)`；一个离群大正值会把同向量其它元素推到 ShiftExp 的高相对误差区（论文 Figure 3：负得越深，相对误差越大）。本文改用**符号分段**的等价恒等式 σ(z)=1/(1+e^&#123;−z&#125;) (z≥0) / e^z/(1+e^z) (z&lt;0)，得到 `I_Δ = I_p − ReLU(I_p) ≤ 0`，**逐元素独立**，不需要全局 max。
2. **Constrained Shiftmax**：I-ViT 用固定除法精度 M；注意力指数和 `S_sum` 一旦超过 32-bit 可表示范围，归一化因子变粗甚至**塌成 0**。本文为**每个 Shiftmax block** 在校准阶段标定一个分母移位 `s_d`，并用**商-余数累加**保证 `⌊S_sum/2^{s_d}⌋` 精确（而非逐项截断后求和）。
3. **Scale-preserving split conv**：projector 把不同 stage 的特征 concat 后共用一个激活 scale，被**动态范围最大**的那组特征绑架，小范围特征的有效量化分辨率被浪费。改成 N 个独立卷积分支各带自己的 scale，累加前用**固定仿射（dyadic 乘移）**重标定到 `max(分支 scale)`。

### 1.3 信息流（全整数前向）

```
Image 640×640
   │ patch embed  [CONV_2D, INT8]
   ▼
ViT Encoder ×{6|10}  ── LayerNorm: I-LayerNorm (整数 Newton 开方, 20 iters)
   │                 ── FFN GELU : SD-ShiftGELU  (ShiftExp + 符号分段)
   │                 ── Attn Softmax: Constrained Shiftmax (per-block s_d)
   ▼ 多尺度特征 {1,3,5} / {2,4,5,9}
Projector  ✂ Concat→Conv2d  改为  N 个独立分支 {S_x1..S_xN}
   │        每个分支各自量化 → 累加前 dyadic 重标定到 S_out = max(S_xi)
   ▼
top-K reference boxes ──[learnable FC 替代 sin/cos]──► positional queries
   ▼
Decoder ×3 : self-attn(Shiftmax) → deformable cross-attn(nearest-neighbor, GATHER)
             → FFN(SD-ShiftGELU) → I-LayerNorm
   ▼
Detection Head : QuantLinear + ShiftExp → boxes / classes
   ▼
全整数输出（携带 S_x, S_w, S_exp 作为编译期常量）
```

---

## 2 · 数学核心

📌 **Napkin Formula**

```
整数 MAC：      Y ≈ S_x·S_w·(I_x · I_w) + b            （scale 只在累加后乘一次）
非线性不变式：  ① exp 的输入必须 ≤ 0（且靠"逐元素符号"而非"向量 max"实现）
               ② 除法分母必须可被 M_hw = 31 bit 表示 → s_d = max(M_target − 31, 0)
```

### 2.1 线性算子（沿用 I-ViT）

- **目标**：把 `Y = XW + b` 完全放进整数域。
- **公式**：`X ≈ S_x I_x`，`W ≈ S_w I_w` ⇒ `Y ≈ S_x S_w (I_x I_w) + b`。
- **变量**：`S_x` 激活 scale（**per-tensor** 对称量化）、`S_w` 权重 scale（**per-channel** 对称量化）、`I_x, I_w` 有符号整数张量、无 zero-point。
- **直觉**：把"乘法"全部塌缩成整数 MAC，浮点只剩一次事后缩放——这正是 NPU 的 `CONV_2D`/`FULLY_CONNECTED`/`MATMUL` 原语。

### 2.2 Scale-preserving split conv

- **目标**：让每个 encoder stage 的特征保留自己的激活分辨率。
- **做法**：`Conv2d(Concat(f_1..f_N))` → `Σ_i Conv2d_i(f_i)`，分支 `i` 输出 `S_xi S_wi (I_xi * I_wi)`；因 scale 不同不能直接相加，先重标定到 `S_out = max_i(S_xi)`。
- **直觉**：`S_xi/S_out` 与 `S_wi` 在校准后是**常量**，可折叠成 dyadic 乘移（`(I·m) >> s`），不引入运行时除法，累加仍是整数。

### 2.3 SD-ShiftGELU

- **目标**：整数域近似 `GELU(x) ≈ x·σ(1.702x)`，且指数输入恒 ≤ 0。
- **公式链**：
  - `I_p = I_in + (I_in ≫ 1) + (I_in ≫ 3) + (I_in ≫ 4)` ≈ `1.702·I_in`（1 + 0.5 + 0.125 + 0.0625 = 1.6875，是 1.702 的移位分解）。
  - `I_Δ = I_p − ReLU(I_p) ≤ 0`（**逐元素**；这是对 I-ViT `I_p − max(I_p)` 的替换）。
  - `(I_exp, S_exp) = ShiftExp(I_Δ, S_x, k_inter)`，满足 `S_exp·I_exp ≈ e^{S_x I_Δ}`。
  - 对 `z ≥ 0` 还需 `σ(z)=1/(1+e^{−z})` 的分母项：同时对 `−I_shift = −ReLU(I_p)` 再做一次 ShiftExp 得到 `I_exp'`，然后 `IntDiv(I_exp, I_exp + I_exp', k_out)` 得 sigmoid。
- **直觉**：两条分支在数学上恒等，但把"该走 exp(−|z|) 还是 e^&#123;−|z|&#125; 型"的选择交给了**每个元素自己的符号**，而不是"这一行里最大的那个数"。离群值再也无法污染同行其它元素。

### 2.4 Constrained Shiftmax

- **目标**：整数 Softmax，且归一化因子在 32-bit 内可表示。
- **原 I-ViT 形式**：`I_out_i = ⌊(2^M − 1)/Σ_j I_exp_j⌋ · I_exp_i ≫ (M − (k_out − 1))`，本文固定 `M = M_hw = 31`。
- **校准式（核心）**：`M_req = ⌈log2(S_sum)⌉`，`M_target = M_req + m_p`（`m_p = 4` 固定余量），`s_d = max(M_target − M_hw, 0)`。
- **精确分母（商-余数）**：`I_exp_i = Q_i 2^{s_d} + r_i`，`S_R = ΣQ_i + ⌊Σr_i / 2^{s_d}⌋ = ⌊S_sum/2^{s_d}⌋`（论文 eq. 15 vs 17 的差别就在这一步）。
- **钳位与因子**：`S_R = clamp(S_R, 1, 2^31 − 1)`，`F = ⌊(2^31 − 1)/S_R⌋`，`I_out_i = ⌊I_exp_i · F⌋ ≫ (31 − k_out + 1 + s_d)`。
- **直觉**：`s_d` 是"把分母右移到可表示范围"的档位；它由**校准期观测到的指数和统计**决定，因此是编译期常量。余数回收保证右移不是"逐项丢低位"的偏置误差——naive 版会**系统性低估**分母（从而系统性放大注意力概率）。

---

## 3 · 带数字走一遍（玩具设定）

### 3.1 SD-ShiftGELU：向量 max 如何毁掉一个正常元素

设某 FFN 通道向量（浮点）`x = [6.0, 0.5, −1.0]`，则 `1.702x = [10.212, 0.851, −1.702]`，真值 `GELU = x·σ(1.702x)`：

| x | 1.702x | σ | GELU（真值） |
|---|---|---|---|
| 6.0 | 10.212 | ≈0.99996 | ≈5.9998 |
| 0.5 | 0.851 | ≈0.7006 | ≈0.3503 |
| −1.0 | −1.702 | ≈0.1541 | ≈−0.1541 |

- **I-ViT ShiftGELU**：`max(I_p)` 来自第一个元素，整行被平移到 `[0, −9.361, −11.914]`。第三元素要算的指数自变量从 `−1.702` 被推到 `−11.914` —— 落在 ShiftExp 相对误差最大的深负区（Figure 3），其 σ 误差直接乘到 `x = −1` 上。
- **SD-ShiftGELU**：逐元素判断符号，第三元素走 `z<0` 分支，指数自变量保持 `−1.702`，仍在低误差区；第二元素走 `z≥0` 分支用 `exp(−0.851)`。**没有任何元素因为邻居大而被牺牲。**
- **实测证据**（论文 Table 8 / Figure 9，真实 GELU 激活上的 RMSE）：I-ViT `1.076`、I-Segmenter `0.5595`、EIQ-DETR `0.04335`、SD-ShiftGELU `0.02489`——差 40 倍以上，与"Tiny 模型 GELU 量化后 mAP 归零"的现象一致。

### 3.2 Constrained Shiftmax：`s_d` 与商-余数（数值为玩具设定，`M_hw` 缩到 7 以便手算）

取某注意力块 3 个整数指数值 `I_exp = [101, 61, 31]`（玩具），`S_sum = 193`，`m_p = 4`，玩具硬件精度 `M_hw = 7`（真实 `M_hw = 31`）：

1. `M_req = ⌈log2 193⌉ = 8`
2. `M_target = 8 + 4 = 12`
3. `s_d = max(12 − 7, 0) = 5`
4. **naive 分母**：`(101≫5)+(61≫5)+(31≫5) = 3+1+0 = 4` —— 相对精确值低估 **33%**
5. **商-余数**：`Q = [3,1,0]`，`r = [5,29,31]`，`Σr = 65`，`⌊65/32⌋ = 2` ⇒ `S_R = 4 + 2 = 6 = ⌊193/32⌋` ✔
6. `F = ⌊(2^7 − 1)/6⌋ = ⌊127/6⌋ = 21`，`I_out_i = (I_exp_i · 21) ≫ (7 − k_out + 1 + 5)`

真实管线里 `M_hw = 31`，因此 `s_d ≥ 1` 只在 `⌈log2 S_sum⌉ + 4 > 31`，即 `S_sum ≳ 2^27` 时才触发——这正是**大分辨率/多 token 的 Tiny 模型**最容易触发的条件（Table 9：只量化 Softmax 时 Tiny 从 42.0 掉到 5.5 mAP，Small/Medium 分别只掉 4.2 / 6.4）。

---

## 4 · 工程视角

| 维度 | 论文报告值 | 备注 |
|---|---|---|
| 参数量 / 模型体积 | COCO：Tiny `12.85` MB、Small `17.21` MB、Medium `30.44` MB（FP32 基线 `45.98` / `55.54` / `107.73` MB），约 **3.6×** 压缩 | 8-bit 权重存储 |
| 计算量 BOPs | Tiny `0.89` T、Small `1.32` T、Medium `3.04` T（FP32 `11.52` / `17.06` / `43.84` T） | 结论章写 **12.9–14.4×** 降低；BOPs 按 Bayesian Bits 式 `Σ Ops·b_a·b_w` 计，含非线性引入的额外整数运算 |
| **推理延迟 / FPS / 吞吐** | **论文未报告** | §7.3 明确：不做 on-device 测量，"reported on-device latency or energy" 留待未来工作 |
| **显存 / 内存占用** | **论文未报告**（仅给模型参数体积 MB） | 训练用 4× NVIDIA A100 80 GB，仅为训练环境 |
| **硬件实测** | **论文未报告** | 只做**算子兼容性分析**（Arm Ethos-U85 + Vela 文档），明示"does not constitute a deployment study" |
| 量化配置 | `8/8/16`：8-bit 权重、8-bit 激活、16-bit 中间精度（部分非线性） | 未下探 4-bit 等低比特 |
| QAT 成本 | 15 epochs，lr `5×10^-7`，从 PTQ 校准模型出发，STE 反传 | **QAT 需要 FP32 反传**——边缘端无法自行完成 |
| PTQ 校准成本 | 500 batch（batch size 1），滑动平均 + 百分位范围估计 | 校准同时定 `s_d` |

**部署约束（三点 trade-off）**：

1. **"全整数" ≠ "可部署"**。论文自己给出判据：计算图里的算子必须映射到目标硬件**已有的整数原语**。Table 10 显示 `CONV_2D / FULLY_CONNECTED / MATMUL / ADD / MEAN / GATHER` 可对应，但 **GELU 与 Softmax 无专用整数原语**，只能用整数算术（或可选的 `LOGISTIC`/`SOFTMAX`）拼——即"能算"但很可能"不快"。
2. **16-bit 中间精度的代价**：为了不让非线性进一步崩溃，部分算子用 16-bit 中间量，BOPs 里已计入；这意味着加速器必须支持混合 8/16-bit 数据通路，纯 INT8 流水线并不完全匹配。
3. **数据相关索引**：deformable 采样（`GATHER`）、`ShiftExp`、`I-LayerNorm` 都是 data-dependent 计算，其硬件映射"may depend on the compiler implementation"——这是编译器/布局问题的雷区，而非算子本身缺失。

---

## 5 · 数据与评测

**数据集**（逐字来自 §4.1）：

- **COCO**：主 benchmark，80 类，标准 COCO 评测协议；主指标 **mAP（IoU 0.50–0.95，步长 0.05，十阈值平均）**，另报 `AP_S` / `AP_M` / `AP_L`。
- **VisDrone**：航空小目标 benchmark，密集、小、部分遮挡；使用 **official training 和 test-dev splits**，同一套 COCO 指标。
- 输入统一 resize 到 **640×640**。

**指标定义**：模型体积 MB（参数存储）；**BOPs** 按 Bayesian Bits 公式 `BOPs = Σ_l Ops_l × b_a,l × b_w,l`，FP32 模型两项取 32；结果以 TBOPs（`10^12`）报，操作数用 GOPs（`10^9`）。

**模型变体**（Table 1）：Tiny（encoder 6 层 / dim 192 / query 100）、Small（10 层 / 192 / 300）、Medium（10 层 / 384 / 300），decoder 均 3 层；projector 尺度 Tiny 用 `1, 3, 5`，Small/Medium 用 `2, 4, 5, 9`。

**训练 / 量化协议**：

- 对称量化（权重 per-channel、激活 per-tensor），无 zero-point。
- COCO：直接用原 LW-DETR 预训练 checkpoint 作 FP32 基线。
- VisDrone：先用 COCO checkpoint 换分类头，**冻结主干训 5 epochs**，再**全模型微调 200 epochs**（delayed cosine，lr 保持 `10^-4` 到第 40 epoch 后衰减到 `10^-6`），然后才做 QR 改造与量化。
- PTQ：FP32 权重冻结，模块替换为量化版；校准 500 batch（bs=1），滑动平均 + 百分位估计，同时初始化 `s_d`。
- QAT：从校准后的 PTQ 模型出发，fake-quant 前向、FP32 反向、STE 近似取整梯度，**15 epochs，lr `5×10^-7`**；观测器（activation observer）在 QAT 期间**冻结**（范围已在 PTQ 定死）。

**主要结果（COCO，逐字数字）**：

| 变体 | 设置 | 精度 | Int-only | Size(MB) | BOPs(T) | mAP | AP_S | AP_M | AP_L |
|---|---|---|---|---|---|---|---|---|---|
| Tiny | LW-DETR FP32 | — | ✗ | 45.98 | 11.52 | **42.6** | 22.7 | 47.4 | 60.0 |
| Tiny | QR-LW-DETR | FP32 | ✗ | 46.49 | 11.54 | 42.0 | 22.1 | 46.5 | 58.8 |
| Tiny | PTQ | 8/8/16 | ✓ | 12.85 | 0.89 | 36.0 | 17.7 | 40.5 | 51.5 |
| Tiny | QAT | 8/8/16 | ✓ | 12.85 | 0.89 | 37.9 | 19 | 42.1 | 54.5 |
| Small | LW-DETR FP32 | — | ✗ | 55.54 | 17.06 | **48.0** | 26.8 | 52.5 | 65.6 |
| Small | QR-LW-DETR | FP32 | ✗ | 56.05 | 17.10 | 46.4 | 25.3 | 50.8 | 64.0 |
| Small | PTQ | 8/8/16 | ✓ | 17.21 | 1.32 | 41.6 | 21.7 | 46.5 | 57.4 |
| Small | QAT | 8/8/16 | ✓ | 17.21 | 1.32 | 43.7 | 23.6 | 47.8 | 60.1 |
| Medium | LW-DETR FP32 | — | ✗ | 107.73 | 43.84 | **52.5** | 32.7 | 57.6 | 70.6 |
| Medium | QR-LW-DETR | FP32 | ✗ | 108.23 | 43.88 | 50.8 | 30.2 | 55.5 | 68.8 |
| Medium | PTQ | 8/8/16 | ✓ | 30.44 | 3.04 | 44 | 24.9 | 48.4 | 60.6 |
| Medium | QAT | 8/8/16 | ✓ | 30.44 | 3.04 | 47.1 | 26.5 | 51.5 | 64.6 |

- QAT 相对 PTQ 恢复 **1.9–3.1 mAP**；相对各自 QR 基线的保留率：PTQ `85.7% / 89.7% / 86.6%`，QAT `90.2% / 94.2% / 92.7%` → **Tiny 最敏感、Small 最鲁棒**（非单调）。
- 等预算横比：I-LW-DETR-Small 比 FP32 LW-DETR-Tiny 高 **1.1 mAP**，且小 **2.7×**、BOPs 少 **8.7×**；I-LW-DETR-Medium 再高 **4.5 mAP**（小 1.5×、少 3.8×），距 FP32 LW-DETR-Small 仅差 **0.9 mAP**（小 1.8×、少 5.6×）。
- 结论章总账：QAT 后相对 FP32 LW-DETR 掉 **4.3–5.4 mAP**，体积约 **3.6×**，算力降 **12.9–14.4×**。

**VisDrone 迁移（Table 3，逐字）**：Tiny QR `15.0` → PTQ `7.8`（`AP_S` 6.6 → **2.3**）→ QAT `10.9`（`AP_S` 4.1）；Small QR `17.2` → PTQ `13.3` → QAT `15.6`；Medium QR `19` → PTQ `11.4` → QAT `15`。作者自陈可能原因：**最近邻采样替代双线性插值，削弱了极小目标所需的定位精度**。

---

## 6 · 能力与失败模式

**能做**

- 在 `8/8/16` 下给出**路径上无浮点**的完整 DETR 计算图（含 deformable attention 与多尺度融合），PTQ/QAT 两种设置都可用。
- 三个模型尺度上算力降一个数量级以上，且在同内存/算力预算下**"大整数模型 > 小浮点模型"**。
- 迁移到航空小目标数据（VisDrone）仍保持"缩体积、降算力"的收益，QAT 显著回收精度。

**不能做 / 会崩**

- **裸用 I-ViT 整数算子 = 精度归零**：全量化朴素管线 Tiny `0.0`、Small `1.3`、Medium `3.6` mAP（Table 6 第一行）。
- **只量化 GELU 就会打死 Tiny**：`0.0`（Table 5）；**只量化 encoder Softmax**：Tiny `6.3`、Small `42.3`、Medium `44.0`。
- **只量化 projector Conv2d**：Tiny `41.5`、Small `41.7`、Medium `37.6`（Medium 掉 13.2 mAP，Scale mismatch 随特征维度增长而恶化，Table 7：Medium 用 split conv 从 `37.6` → `49.1`）。
- **小目标**：VisDrone 上 `AP_S` 从 QR `6.6` 掉到 PTQ `2.3`，QAT 也只到 `4.1`，恢复能力明显弱于 `AP_M`/`AP_L`。
- **没有延迟/能耗结论**：不能从 BOPs 推断 NPU 上真的更快。

### 隐含假设 (Hidden Assumptions)

1. **`8/8/16` 足够**：所有结论建立在 8-bit 权重/激活 + 16-bit 中间精度上；更激进低比特未测（§7.3 自承）。
2. **per-tensor 激活量化可接受**：激活只用单个 scale（只有 projector 被分支化成多个 scale），假设检测激活分布不出现严重 per-channel 离群——这与 SPIQ/ORQ-ViT 的思路相反。
3. **校准分布代表推理分布**：`s_d`、激活范围、`S_x` 全部在 500 batch 校准期一次定死，QAT 期间 observer 冻结 ⇒ 假设部署域与校准域同分布。
4. **静态 `s_d` 足够**：`s_d` 是**每块一个常量**，不随输入自适应；假设推理时 `S_sum` 的统计不会显著超出校准观测。
5. **最近邻采样「精度损失可接受」**：用 GATHER 换掉双线性插值，假设亚像素定位精度对 COCO 级目标不关键——VisDrone 的 `AP_S` 结果说明这个假设在极小目标上不成立。
6. **BOPs 是好的成本代理**：全篇用 BOPs 代替 latency，假设算子构成差异不改变硬件效率排序（deformable 的 data-dependent GATHER 恰恰是最可疑的一环）。
7. **Newton 迭代 20 次已收敛**：仅把 I-ViT 的 10 次提到 20 次，未讨论更极端动态范围下是否仍够。
8. **LW-DETR 家族可外推**：假设结论能推广到 Deformable DETR / RT-DETR / Lite DETR（§7.3 列为 future work）。

---

## 7 · 与相关工作对比

| 方法 | Detector / Backbone | Attention | 设置 | 精度 | **Int-only** | Size (MB) | BOPs (T) | mAP |
|---|---|---|---|---|---|---|---|---|
| QwT | DETR / R50 | G | PTQ | 8/8 | ✗ | 58.4 | – | 41.7 |
| IGQ-ViT | DETR / R50 | G | PTQ | 6/6 | ✗ | – | – | 41.3 |
| Reg-PTQ | DETR / R50 | G | PTQ | 4/4 | ✗ | – | – | 37.4 |
| Q-DETR | DETR / R50 | G | QAT | 4/4/8 | ✗ | 19.9 | – | 39.4 |
| AQ-DETR | Def. DETR / R50 | D | QAT | 4/4/4 | ✗ | 24.9 | – | 44.1 |
| QRT-DETR | RT-DETR / R18 | H/D | PTQ | 8/8/8 | ✗ | 20.25 | – | 46.3 |
| **EIQ-DETR** | DETR / Swin-T | W/G | QAT | 8/8/8 | **✓** | 43.49 | 5.90 | 44.1 |
| **I-LW-DETR-Tiny** | LW-DETR / ViT-T | W/G/**D** | QAT | 8/8/16 | **✓** | 12.85 | 0.89 | 37.9 |
| **I-LW-DETR-Small** | LW-DETR / ViT-S | W/G/**D** | QAT | 8/8/16 | **✓** | 17.21 | 1.32 | 43.7 |
| **I-LW-DETR-Medium** | LW-DETR / ViT-M | W/G/**D** | QAT | 8/8/16 | **✓** | 30.44 | 3.04 | 47.1 |

**读表注意**（论文自己强调）：这是 **system-level** 对比——检测器架构、backbone、attention 类型、精度配置全不同，mAP/体积/BOPs 差异是"架构 + 量化"的合成效果，不是量化方案本身的消融。唯一可类比对象是 **EIQ-DETR**（另一个全整数 DETR）：I-LW-DETR-Medium 以 `30.44` MB / `3.04` TBOPs 得 `47.1` mAP，对 `43.49` MB / `5.90` TBOPs / `44.1` mAP——**更小、更省、更准**，但注意本文是 `8/8/16`，EIQ-DETR 报的是 `8/8/8`，且 EIQ-DETR **不处理 deformable attention**。非全整数基线（Q-DETR/AQ-DETR/QRT-DETR 等）只宜作精度参照，不能拿来比算力。

**面试 Tip**：被问"这篇和 EIQ-DETR / I-ViT 什么关系"，一句话答：**I-ViT 给的是"整数非线性算子库"，EIQ-DETR 证明"全整数 DETR 可行但只做了全局注意力的常规 DETR"，本文补的是 lightweight + deformable + multi-scale 这一段——而这段的主要难点不是数值逼近，是架构里存在双线性插值和三角函数这两类"根本没法整数化"的算子，必须先换结构再谈量化。** 不要一上来报 mAP，先说清"8/8/16 vs 8/8/8 不可直接比"。

---

## 8 · GitHub-validated pitfalls (atlas 联动, 2026-12-10)

**Repo 状态（诚实标注）**：论文摘要写的是 "Code **will be** available at github.com/ms245755/I-LW-DETR"——是**将来时**，且在该 PDF 中为**纯文本串、非可点击超链接**。按本 handbook 的判定口径，这**不构成有效 repo 信号**：无法确认仓库已发布、无法确认 issue 流存在、更无法核对任何 commit / issue 编号。因此本节**不含任何 issue 引用**，以下 3 条 pitfall 全部由 **§6 失败模式 × 论文自身的方法约束**机械推导，**未经社区 issue 验证**。

### Pitfall 1：换数据集/换分辨率后 attention 归一化会"复发"崩溃
- **失败模式来源（§6）**：I-ViT Shiftmax 在 Tiny 上把 mAP 打到 `5.5`（Table 9）/ `6.3`（Table 5），根因是归一化因子塌向 0。
- **方法约束**：`s_d` 由**校准期**统计的 `M_req = ⌈log2(S_sum)⌉` 定出，`s_d = max(M_req + m_p − 31, 0)`，`m_p = 4` 固定，且 QAT 时 **observer 冻结**（§4.4）。
- **推导**：`S_sum` 随 token 数（分辨率）、场景密度单调增。把在 640×640 COCO 上校准的模型直接挪到更高分辨率或 VisDrone 这类密集场景，`S_sum` 可能越过校准档位，`S_R` 触到 `clamp(S_R, 1, 2^31−1)` 上界 → `F = ⌊(2^31−1)/S_R⌋` 变粗，注意力权重被压扁。**必须重跑校准（500 batch）重新标 `s_d`，不能复用 checkpoint 的 scale**。

### Pitfall 2：最近邻采样 = 小目标定位精度不可逆的损失
- **失败模式来源（§6）**：VisDrone 上 `AP_S` QR `6.6` → PTQ `2.3` → QAT `4.1`，而 `AP_M/AP_L` 恢复得好得多；论文 §5.1 与 §7.3 两处点名"bilinear → nearest-neighbor"是嫌疑主因。
- **方法约束**：`§3.1.1` 把双线性插值**替换**为最近邻采样（不是量化它），因此这是**全精度 QR-LW-DETR 阶段就已生效**的结构改动，QAT 也学不回来（梯度无法恢复已被丢弃的亚像素信息）。
- **推导**：任何以 8–32 px 小目标为主的场景（航拍、遥感、卫星）都要预期 `AP_S` 系统性下滑；这不是 bit-width 问题，**加位宽、加 QAT epoch 都救不回来**，只能改回插值的整数近似（例如定点插值权重）另做设计。

### Pitfall 3：所谓"全整数"在通用推理栈上会悄悄退回浮点
- **失败模式来源（§6/§4）**：论文明确"全整数图是必要条件而非充分条件"，Table 10 中 `SD-ShiftGELU` 与 `Calibrated Shiftmax` 只能映射为"*Integer arithmetic* / LOGISTIC(optional) / SOFTMAX(optional)"，deformable sampling 只能映射到 `GATHER`；§7.3 直接写明不做 on-device 测量，因为"Standard GPU fake-quantization or generic INT8 runtimes would not faithfully represent the proposed fully integer-only pipeline"。
- **方法约束**：`Shiftmax` 依赖 **31-bit 整数除法 + 移位**、`ShiftExp` 依赖 floor/clamp/`≪`、`I-LayerNorm` 依赖整数 Newton 开方（20 次迭代）；累加需 32-bit（含 `clamp` 到 `2^31−1`），部分乘积接近 32-bit 上限。
- **推导**：把该模型导出到只提供 INT8 卷积/矩阵乘的运行时（典型 TFLite int8 kernel、多数 NPU 编译器的默认后端），上述算子会**整体 fallback 到 FP32 或 FP16**——图能跑、数字也还行，但"fully integer-only"这个卖点**当场失效**，且你会同时失去 BOPs 表里那个 12.9–14.4× 的算力收益。验收标准必须写成"**图里不存在任何浮点算子（含 fallback）**"，而不是"模型是 8-bit 的"。

---

> **Status**：v0.1 · 基于 arXiv 全文（v2）· 未在真机复现的数字标 `UNVERIFIED`（本文所有 latency / 能耗 / on-device 指标均为"论文未报告"，未做任何估算填充）

---

[← Back to Efficient Detection Transformers / Quantization README](./README.md)

[//]: # "<!-- source: https://arxiv.org/abs/2607.24981 -->"
