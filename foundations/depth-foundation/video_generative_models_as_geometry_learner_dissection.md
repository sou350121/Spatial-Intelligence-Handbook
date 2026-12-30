[//]: # "<!-- ontology-5axis
problem: depth
representation: n/a
sensor: mono
paradigm: generative
time: feed-forward
ref: ../../cheat-sheet/ontology.md §5
-->"

# 视频生成模型作为几何学习器 (Video Generative Models as Geometry Learner)

> **发布时间**：2026-08（arXiv: 2608.28549）
> **论文 / 模型名**：Video Generative Models as Geometry Learner / **GeoNeXt**
> **核心定位**：把 Stable Video Diffusion 的 image-to-video 能力改成 "image → geometry" 的**下一帧预测（next-frames prediction）**——用一个统一模型、59K 合成样本，同时做零样本单目深度与表面法线估计，击败需要 208K 数据的 GeoWizard，并逼近用 62.6M 数据训练的判别式模型。

现有的生成式几何估计把几何图当成可由图像条件生成的“特殊图像”，要么为 depth / normal 各训一个模型（丢掉任务间相关性），要么改架构（加 cross-attention / switch 模块）导致预训练与微调之间的差距变大、需要海量标注。GeoNeXt 的结论是：**不必改架构，只要把“条件生成”改成“共生成下一帧”**，视频扩散模型自带的 temporal attention 就是现成的 image ↔ geometry 耦合通道。

---

## X-Ray 开场

单目深度和表面法线是同一个 3D 结构的两个互补投影，但主流生成式做法把它们拆成两个独立的“图像条件扩散”任务，或者为了统一而改网络结构，代价是数据需求暴涨。GeoNeXt 的做法是：**沿用 Stable Video Diffusion 的原生生成顺序，把 $(x, d, n)$ 当作一段三帧序列，几何就是输入帧的“下一帧”**，训练时只微调去噪 U-Net、只关掉 CLIP/text 分支，其余一律不动。对 spatial AI 研究者来说，这篇文章的价值不在于又刷了一个 SOTA，而在于给出一个可复用的方法论：**视频扩散模型里的时间维度是一种可以“挪用”的结构先验——横向（时序一致性）用在单帧 + 几何之间的双向约束上，等价于免费的跨模态注意力，且几乎不需要新增参数量和训练数据量。**

---

## 📍 研究全景时间线

```
2020 ── MiDaS：大规模混合数据 + 判别式单目深度（Table 1 中 2M）
2023 ── Marigold：把 SD 图像扩散改造成 image-conditioned depth 生成（74K）
2024 ── GeoWizard：图像扩散 + cross-attention/switch 做 depth+normal 联合（208K）
2024 ── DepthFM / Lotus-G / StableNormal：任务专属扩散模型（59K–250K）
2024-25 ── 视频扩散 → 视频深度（Related Work 里的 [25,48,61,27]：目标仍是时序一致性，非联合几何）
2026-08 ── GeoNeXt（本文）：视频扩散 → image↔geometry 的 next-frame prediction
           59K 训练样本 · 1.5B 参数 · 单一模型同时输出 depth + normal
           └ 局限：仅 affine-invariant depth（无 metric 尺度）· 纯合成训练集
                  5-seed ensemble 为论文默认设置 · DiT 变体（WAN）只在附录
```

---

## 1 · 核心架构 / 方法总览

### 1.1 系统 / 组件对比表

| 模块 | 输入 | 输出 | 训练与推理差异 |
|---|---|---|---|
| 冻结 SD VAE（$\mathcal{E}/\mathcal{D}$） | RGB 图像 $\mathbf{x}$、深度 $\mathbf{d}$（单通道 tile 成 3 通道）、法线 $\mathbf{n}$ | latent $\mathbf{z}^{(x)},\mathbf{z}^{(d)},\mathbf{z}^{(n)}$；解码后重建 $\hat{\mathcal{G}}$ | 训练：triplet 全部编码后加噪；推理：只编码输入图像 $\mathbf{x}$ 得到干净条件 $\mathbf{z}_0^{(x)}$，几何 latent 由采样得到。**VAE 全程冻结，不参与微调** |
| 条件构造（conditioning i） | 图像 latent $\mathbf{z}_0^{(x)}$ | 与噪声 latent 拼接后的 U-Net 输入 | 训练：按 SVD 做法把图像 latent **复制到几何槽位**（depth / normal），并把几何 latent 与图像 latent 拼接成最终条件；推理：$\mathbf{z}_t^{(x)},\mathbf{z}_t^{(d)},\mathbf{z}_t^{(n)}$ 三个槽位**全部从高斯噪声初始化**，再拼接干净条件 $\mathbf{z}_0^{(x)}$ |
| SVD 去噪 U-Net（唯一被微调） | 拼接 latent + 噪声水平 $\sigma_t$ | EDM 预条件参数化后的去噪输出，覆盖 image / depth / normal 三槽位 | 训练：对三槽位统一施加标准噪声预测目标；推理：EDM sampler **仅 5 个去噪步**，再对 **5 个不同噪声种子**的输出做 ensemble（NFE = 25） |
| CLIP / text cross-attention 分支 | 原 SVD 的 CLIP 图像 embedding / 文本 | 中间特征的跨注意力条件 | **全程禁用**（条件 ii 被关闭，因为 CLIP 需 resize 图像 → 几何畸变）；见 §6 失败模式 5 |
| 深度后处理 | VAE 解码的 3 通道输出 | 单通道视差图 | 训练在 **disparity 空间**（$d=1/d'$）；深度/法线先归一化到 $[0,1]$ 再 $ (x-0.5)\times 2$ 映射到 $[-1,1]$；解码时**对 3 个通道取平均**恢复单通道 |
| 推理期输出选择 | 三槽位去噪结果 | 深度图 + 法线图 | 预测出的 image latent **被丢弃**（只在训练时作为一致正则），仅 depth / normal latent 进 VAE 解码 |

### 1.2 关键机制

**⚡ Eureka Moment：把几何估计从 “image-conditioned generation” 改写为 “next-frames prediction”——几何不是“另一张要被条件生成的图”，而是“输入帧之后的下一帧”。**

这一步换范式带来三个连锁收益：

1. **免改架构的跨模态耦合**：SVD 的 temporal attention 本来就建模帧间依赖，现在它自动变成 image ↔ depth ↔ normal 之间的双向通道，所以不像 GeoWizard 需要额外 cross-attention / geometry-switch 模块（208K 数据才能收敛，本文 59K）。
2. **共生成即正则**：GeoNeXt 不是 geometry-only 生成器，而是沿同一条去噪轨迹**同时合成图像与几何**。消融 (a) 去掉图像重建分支后，NYUv2 深度 AbsRel 从 5.3 劣化到 6.5、δ1 从 96.8 掉到 95.2，说明这条“无标签、只重建输入”的路径本身就是强监督信号。
3. **顺序无关**：Table 4 交换 depth / normal 的帧位次后指标几乎一致（5.7/96.6 vs 5.3/96.8；5.5/97.2 vs 5.6/97.2），说明模型学到的是三者之间的**关系**而不是位置编码。

### 1.3 信息流 / 架构图

```
训练（triplet 监督，Hypersim + Virtual KITTI 2，59K）

  x          d          n
  │          │          │
 VAE        VAE        VAE        (冻结 SD VAE；d tile→3ch，[0,1]→[-1,1])
  │          │          │
 zx         zd         zn
  └────┬─────┴──────────┘
       ▼   + σ_t·ε   (EDM 前向, p(σ)=N(0.7,1.6), 跟随 SVD)
  [ z_t^(x) | z_t^(d) | z_t^(n) ]  ⊕  [ z0^(x) 复制到几何槽位 ]
       │
       ▼
   SVD U-Net（只微调它；CLIP/text cross-attn 关闭）
   temporal attention:  image ↔ depth ↔ normal  ⇄  (顺序可交换)
       │
       ▼
   EDM 预条件去噪 𝒵_θ  →  三槽位 latent  →  loss 同时监督 image / depth / normal
                                            (image 槽 = 免费的一致性正则)

推理（zero-shot）
  x ──VAE──► z0^(x)   +   z_T^(x), z_T^(d), z_T^(n) ~ N(0, I)
                       │
            5 步 EDM × 5 个噪声种子 (NFE 25)
                       │
       丢弃 image latent ──VAE decode──► depth (disparity) / normal
```

---

## 2 · 数学核心

📌 **Napkin Formula**：

$$\mathcal{G}=(\mathbf{x},\mathbf{d},\mathbf{n})\ \text{当作三帧序列},\qquad \mathbf{z}_t=\mathbf{z}_0+\sigma_t\boldsymbol{\epsilon},\qquad \hat{\mathcal{G}}=\mathcal{Z}_\theta\!\left(\mathcal{G}_t,\ \sigma_t,\ \mathbf{x}\right)$$

一句话直觉：**别把几何当“要被条件生成的目标图”，把它当“输入帧的下一帧”——于是视频模型现成的时序先验直接变成 image ↔ geometry 的正则与耦合通道。**

### 2.1 目标

学习条件分布 $p(\mathbf{g}\mid\mathbf{x})$，其中 $\mathbf{g}=\{\mathbf{d},\mathbf{n}\}$、$\mathbf{x}\in\mathbb{R}^{H\times W\times 3}$；与传统 image-conditioned diffusion 的差别在于**反向过程同时去噪图像槽**，即优化对象是完整 triplet $\mathcal{G}=(\mathbf{x},\mathbf{d},\mathbf{n})$ 而不是 $\mathbf{g}$。

### 2.2 前向过程（EDM 形式，论文 Eq. 3）

$$\mathbf{z}_t \;=\; \mathbf{z}_0 + \sigma_t\,\boldsymbol{\epsilon},\qquad \boldsymbol{\epsilon}\sim\mathcal{N}(\mathbf{0},\mathbf{I})$$

- $\mathbf{z}_0$：干净 latent；$\sigma_t$：噪声水平；$\sigma_{\max}\to$ 分布近似高斯，$\sigma_0=0$。
- 变量说明：训练时 $\sigma_t$ 从 $p(\sigma)=\mathcal{N}(0.7, 1.6)$ 采样（跟随 SVD）。
- 直觉：与 DDPM 的 $\sqrt{1-\beta_t}$ 调度不同，EDM 用**加性高斯**，噪声水平是唯一标度，因此天然支持 1 NFE 的粗采样到 25 NFE 的精细采样的连续权衡（Table 5 就是在这个尺度上扫的）。

### 2.3 预条件去噪器（论文 Eq. 4）

$$\mathcal{Z}_\theta(\mathbf{z}_t,\sigma_t,\mathbf{c}) \;=\; c_{\text{skip}}(\sigma_t)\,\mathbf{z}_t \;+\; c_{\text{out}}(\sigma_t)\,F_\theta\!\left(c_{\text{in}}(\sigma_t)\,\mathbf{z}_t,\ c_{\text{noise}}(\sigma_t),\ \mathbf{c}\right)$$

- $F_\theta$：可学网络（此处为 SVD U-Net）；$\mathbf{c}$：条件（本文是拼接的图像 latent 与几何 latent）。
- 直觉：高噪声时靠 $c_{\text{skip}}$ 旁的残差路径保稳定，$c_{\text{in}}/c_{\text{out}}$ 让不同 $\sigma$ 下的输入输出方差归一化——这是能在 **5 步**内采样的前提。

### 2.4 Latent 空间（论文 Eq. 6）

$$\mathbf{z}^{(\mathcal{G})}=\mathcal{E}(\mathcal{G}),\qquad \hat{\mathcal{G}}=\mathcal{D}\!\left(\mathbf{z}^{(\mathcal{G})}\right)$$

深度是单通道，先 **tile 成 3 通道**送入 RGB VAE 编码器；解码时对三个输出通道取平均恢复单通道。深度与法线统一做“归一化到 $[0,1]$ → $ (x-0.5)\times 2$ → $[-1,1]$”。

### 2.5 训练目标

论文正文只写明：**“Following EDM [28], training minimizes the standard noise-prediction objective using the preconditioned parameterization in Eq. (4).”** 未逐字给出损失表达式。下式为 EDM 标准形式，供复现参考（细节对齐标 `UNVERIFIED`）：

$$\mathcal{L}(\theta)=\mathbb{E}_{\sigma,\boldsymbol{\epsilon},\mathcal{G}}\Big[\,\lambda(\sigma)\,\big\lVert \mathcal{Z}_\theta(\mathbf{z}_t,\sigma_t,\mathbf{c})-\mathbf{z}_0 \big\rVert^{2}\,\Big]$$

差异点在于：**期望同时覆盖 $\mathbf{z}_0^{(x)}$、$\mathbf{z}_0^{(d)}$、$\mathbf{z}_0^{(n)}$ 三个槽位**——这就是“共生成”的数学体现，也是消融 (a) 的对照面。

另有一条实现层约定（§4 Implementation）：深度在 **disparity 空间**训练，$d = 1/d'$，$d$ 为预测视差、$d'$ 为真值深度。这条比任何网络结构改动都更直接影响复现结果（见 §8）。

---

## 3 · 带数字走一遍

**A. 玩具级一步去噪（toy setting，非论文数字）**

设三个槽位各只有一个标量 latent，干净值 $\mathbf{z}_0=(z^{(x)},z^{(d)},z^{(n)})=(0.8,\ 0.2,\ -0.6)$，噪声水平 $\sigma_t=2.0$，采样 $\boldsymbol{\epsilon}=(0.5,-1.0,0.25)$。按 Eq. 3：

$$\mathbf{z}_t=(0.8+2.0\cdot 0.5,\ 0.2+2.0\cdot(-1.0),\ -0.6+2.0\cdot 0.25)=(1.8,\ -1.8,\ -0.1)$$

- 注意图像槽也被加了噪（$0.8\to1.8$），这意味着**损失里有来自图像槽的梯度**；训练时图像 latent 的干净副本又被复制到几何槽位作为条件，因此几何分支拿到的条件与自己的监督信号同源，一致性强。这正是消融 (a) “w/o Image Recon.” 拆掉的部分——实测 NYUv2 AbsRel 从 5.3 退到 6.5（约 +23% 相对误差），即**图像槽不是装饰，它是免费的第二监督源**。
- 对比：GeoWizard 走的是图像条件路线，几何 latent 单槽、无图像重建槽，需要 208K 标注才能收敛。

**B. 时间预算反推（数字全部来自 Table 5，A5000 @ 768×768）**

NFE 定义 = diffusion steps × ensemble size。

- GeoNeXt：1×1 NFE = **1.0 s**；5×5 = 25 NFE = **10.0 s**。
- 由两点线性反推边际成本：$(10.0-1.0)/(25-1)\approx 0.375$ s/NFE，固定开销 $\approx 0.6$ s（VAE 编解码 + 前处理），`UNVERIFIED` 估算。
- 交叉验证两条 baseline 的边际成本：Marigold $(180.5-0.8)/499\approx0.360$ s/NFE；GeoWizard $(272.1-1.2)/499\approx0.543$ s/NFE。三者固定开销都落在一个常数附近，说明**瓶颈在 U-Net 单次前向，而 GeoNeXt 的多槽位前向被摊薄得很好**（1.5B 参数、3 个 latent 槽位，仍接近 Marigold 的 1.9B 单槽位边际成本）。

---

## 4 · 工程视角

### 4.1 论文明确报告的数字

| 项目 | 数值 | 备注 |
|---|---|---|
| 测速硬件 | 单张 NVIDIA A5000 | 原文明确 |
| 测速输入分辨率 | 768×768 | 原文明确 |
| 参数量 | 1.5B | Table 5（GeoNeXt） |
| 对比参数量 | Marigold 1.9B / Lotus-G 1.9B / GeoWizard 0.9B | Table 5 |
| 推理时间（1×1 NFE） | 1.0 s | Table 5 |
| 推理时间（5 步 × 5 种子 = 25 NFE） | 10.0 s | Table 5 |
| 对比推理时间 | Marigold 0.8 s（1×1）/ 180.5 s（50×10）；Lotus-G 0.8 s（1×1）；GeoWizard 1.2 s（1×1）/ 272.1 s（50×10） | Table 5 |
| 训练样本量 | 59K | Table 1 |
| 学习率 / 优化器 | $5\times10^{-6}$ / Adam | §4 Implementation |
| 数据采样比 | Hypersim 90% : Virtual KITTI 10% | §4 Implementation |
| 训练 GPU 型号 / 数量 / 总 GPU-hours | **「论文未报告」** | 全文未给 |
| 显存占用（VRAM） | **「论文未报告」** | 全文未给 |
| 吞吐（FPS） | **「论文未报告」** | 只能由 1.0 s/次 反推，标 `UNVERIFIED` |
| I/O 开销 | **「论文未报告」**（原文明确说“not included in the reported runtime measurements”） | 见下 |

### 4.2 trade-off：步数与种子数的边际收益

这是全文最实用的一张工程账（ETH3D / iBims-N，Table 5）：

| 配置 | NFE | 时间 | ETH3D AbsRel ↓ / δ1 ↑ | iBims-N mean ↓ / 11.25° ↑ |
|---|---|---|---|---|
| GeoNeXt 1×1 | 1 | 1.0 s | 5.8 / 97.0 | 16.8 / 68.9 |
| GeoNeXt 5×5 | 25 | 10.0 s | 5.6 / 97.2 | 16.4 / 69.2 |
| GeoWizard 1×1 | 1 | 1.2 s | 7.3 / 96.3 | 19.9 / 82.0 |
| GeoWizard 50×10 | 500 | 272.1 s | 6.8 / 96.8 | 19.4 / 82.5 |
| Marigold 50×10 | 500 | 180.5 s | 6.5 / 95.9 | 18.5 / 64.7 |

读法：**GeoNeXt 用 10× 时间换 0.2 AbsRel / 0.4° 角误差**；而 GeoWizard 把预算加到 500 NFE、272.1 s 也只从 7.3 挪到 6.8，仍不如 GeoNeXt 的 1 NFE（5.8）。也就是说精度-时间曲线在 GeoNeXt 上是**前段陡、后段平**：若部署卡时间，跑 1 NFE 已经优于所有 baseline 的“重采样”配置。

### 4.3 部署与存储约束

- **单 checkpoint 优势**：Marigold / Lotus-G 这条任务专属路线需要为 depth 与 normal 各存一份（1.9B×2），实测切换时“separate models 需逐个 load / off GPU，其数据搬运延迟可显著超过计算本身”；该 I/O 开销**未计入** Table 5 的 runtime。GeoNeXt 用一个 1.5B 模型产出两路几何。
- **分辨率不一致需注意**：训练在 Hypersim 用 576×768、Virtual KITTI 2 crop 到 352×1216（远平面 80 m），测速与评估在 768×768。论文未说明多长宽比下的 padding/resize 策略——复现时要自己定。
- **跨骨干可移植性**：论文声明方法 architecture-agnostic，DiT 类模型（WAN）上的结果与实现细节放在 supplementary，**正文未给数字**（论文未报告）。

---

## 5 · 数据与评测

### 5.1 训练数据组成（原文逐字来源）

| 数据集 | 性质 | 用量与预处理 |
|---|---|---|
| Hypersim | 合成室内，461 个 photorealistic 场景 | 官方训练 split 约 54K，剔除不完整样本后保留**约 39K**；RGB / depth / normal 统一 resize 到 **576×768** |
| Virtual KITTI 2 | 合成驾驶，5 个城市场景（不同光照/天气） | 用 4 个场景训练，**约 20K** 样本；crop 到 **352×1216**，远平面深度限制 **80 m** |

- 合计 **59K**（39K + 20K），与 Table 1 中 GeoNeXt 的 “59K” 一致。
- 采样策略：**每个 batch 以 9:1 在两个数据集间采样**（Hypersim 90%、Virtual KITTI 10%），明确写为 “Following Marigold”。
- 数据增强：random horizontal flipping。**两个训练集全是合成数据**，这点在解读零样本结果时必须记住。

### 5.2 评测设置

- **零样本**：评测集全部未参与训练。
- 深度（5 个）：**NYUv2、ScanNet、KITTI、ETH3D、DIODE**（室内 + 户外 + 高分辨率）。
- 表面法线（5 个）：**NYUv2、ScanNet、iBims-1**（真实室内）、**Sintel**（高动态户外）、**OASIS**（in-the-wild 网络图）。
- 深度口径：**affine-invariant**（与尺度/移位无关），指标 **AbsRel ↓ / δ1 ↑**；法线指标 **mean angular error ↓ / 11.25° ↑**。
- 推理配置：EDM sampler **5 步** + **5 个不同噪声种子 ensemble**。
- 表格标 `*` 的结果 = 作者自行复现（DepthFM、Lotus-G、GeoWizard 均带 `*`），跨表对比时要区分“原文数字”与“本文复现数字”。
- 消融评测子集：深度用 **NYU 与 ETH3D**，法线用 **NYU 与 iBims-N**（Table 3/4 的列名即 `iBims-N`，主表 Table 2 用 `iBims-1`）。

### 5.3 主要结果（逐字抄录关键数字）

**零样本深度（AbsRel ↓ / δ1 ↑，Table 1）**

| 方法 | 训练数据 | NYUv2 | KITTI | ETH3D | ScanNet | DIODE |
|---|---|---|---|---|---|---|
| DA | 62.6M | 4.3 / 98.1 | 7.6 / 94.7 | 12.7 / 88.2 | 4.3 / 98.1 | 26.0 / 75.9 |
| DA-V2 | 62.6M | 4.5 / 97.9 | 7.4 / 94.6 | 13.1 / 86.5 | 4.2 / 97.8 | 26.5 / 73.4 |
| Marigold | 74K | 5.5 / 96.4 | 9.9 / 91.6 | 6.5 / 95.9 | 6.4 / 95.2 | 30.8 / 77.3 |
| Lotus-G | 59K | 5.4 / 96.6 | 8.5 / 92.2 | 5.9 / 97.0 | 5.9 / 95.6 | 23.0 / 73.0 |
| GeoWizard | 208K | 5.6 / 96.3 | 14.4 / 82.0 | 6.8 / 95.8 | 6.4 / 95.2 | 33.0 / 73.5 |
| **GeoNeXt** | **59K** | **5.3 / 96.8** | **8.2 / 92.6** | **5.6 / 97.2** | **5.9 / 95.8** | **22.6 / 74.3** |

对照 GeoWizard 的原文提法：在 KITTI 上 AbsRel 好 **6.2**、DIODE 上 **10.4**；数据量少用 59K vs 208K。与 DepthAnything 类判别式模型比，原文表述为 “rely on 63.5M training images, our model uses nearly 100× less data”（注意 Table 1 中 DA 列为 62.6M，原文正文写 63.5M，两处不一致，引用时任选其一并注明）。

**零样本法线（mean ↓ / 11.25° ↑，Table 2）**

| 方法 | 训练数据 | NYUv2 | ScanNet | iBims-1 | Sintel | OASIS |
|---|---|---|---|---|---|---|
| DSINE | 160K | 16.4 / 59.6 | 16.2 / 61.0 | 17.1 / 67.4 | 34.9 / 21.5 | 24.4 / 28.8 |
| Omnidata | 12.2M | 23.1 / 45.8 | 22.9 / 47.4 | 19.0 / 62.1 | 41.5 / 11.4 | 24.9 / 31.0 |
| E2E-FT | 74K | 16.5 / 60.4 | 14.7 / 66.1 | 16.1 / 69.7 | 33.5 / 22.3 | 23.2 / 29.4 |
| Lotus-G | 59K | 16.6 / 59.4 | 15.1 / 63.8 | 17.2 / 66.3 | 33.6 / 21.0 | 22.9 / 29.3 |
| GeoWizard | 208K | 18.9 / 50.1 | 17.2 / 53.8 | 19.4 / 62.8 | 40.3 / 12.8 | 25.0 / 23.7 |
| **GeoNeXt** | **59K** | 16.7 / 60.0 | **16.0 / 62.8** | 16.4 / 69.2 | **33.0 / 21.5** | **22.8 / 30.8** |

解读要克制：法线上 GeoNeXt 在 ScanNet / Sintel / OASIS 最好，但在 **NYUv2 上 DSINE(16.4) 与 EESNU(16.2) 优于 GeoNeXt(16.7)**，在 **iBims-1 上 E2E-FT(16.1 / 69.7) 优于 GeoNeXt(16.4 / 69.2)**。原文的措辞是 “competitive or superior accuracy” 与 “best performance across most datasets”，与此一致——**不是全面 SOTA，而是在 59K 数据量下的整体最优**。

**消融（Table 3，NYUv2 / ETH3D 深度，NYUv2 / iBims-N 法线）**

| 变体 | NYUv2 AbsRel/δ1 | ETH3D AbsRel/δ1 | NYUv2 mean/11.25° | iBims-N mean/11.25° |
|---|---|---|---|---|
| (a) w/o Image Recon. | 6.5 / 95.2 | 6.7 / 96.0 | 17.9 / 55.8 | 18.5 / 65.2 |
| (b) w/ CLIP Embed. | 5.6 / 96.5 | 5.8 / 97.0 | 16.9 / 59.6 | 16.5 / 69.0 |
| (c) Full model | **5.3 / 96.8** | **5.6 / 97.2** | **16.7 / 60.2** | **16.4 / 69.2** |
| (d) Depth only | 5.9 / 96.5 | 6.4 / 96.3 | — | — |
| (e) Surface Normal only | — | — | 17.2 / 58.8 | 17.3 / 67.1 |

结论三条：**图像重建槽必须保留**（a 显著变差）；**CLIP 分支必须关掉**（b 是“启用 CLIP”，其全指标均差于完整模型，原文结论为 “excluding the CLIP embedding slightly improves performance”）；**联合训练优于分开训练**（d / e 均劣于 c，说明 depth 与 normal 之间的相关性被真正学到了）。

---

## 6 · 能力与失败模式

### 6.1 能做

- **单一模型、单一推理流程**同时输出 depth + normal，无需切权重、无需任务 token。
- **零样本跨域**：训练只用了两个合成数据集（Hypersim 室内 + Virtual KITTI 2 户外），却在 NYUv2 / ScanNet / KITTI / ETH3D / DIODE / Sintel / OASIS 上有效。
- **数据效率**：59K 样本，少于 GeoWizard（208K）与 Marigold（74K），原文称相对 DA 类模型“nearly 100× less data”。
- **保细节**：定性部分强调 chair / poles / fences 等细结构重建优于对比方法。
- **帧序鲁棒**：depth 与 normal 的槽位可交换（Table 4 差异极小）。
- **预算可调**：1 NFE（1.0 s）到 25 NFE（10.0 s）同一条权重，性能单调（ETH3D AbsRel 5.8 → 5.6）。

### 6.2 不能做 / 会坏

1. **无 metric 尺度**：原文明确 “most approaches, including ours, predict affine-invariant depth”。绝对深度需要额外尺度恢复，且论文未支持内参条件化。
2. **高分辨率/近景场景明显偏弱**：DIODE 上 AbsRel 22.6 / δ1 74.3，是所有深度基准里最差的一栏；这说明 affine-invariant 预测 + 合成训练在近距、高分辨率密集深度下偏差大。
3. **法线在真实室内不是最优**：NYUv2 逊于 DSINE / EESNU，iBims-1 略逊 E2E-FT（见 §5.3 表）。真实室内高频法线仍是判别式/任务专属模型的强项。
4. **默认成绩依赖 ensemble**：Table 5 中 1×1 NFE 的 ETH3D AbsRel 为 5.8，5×5 才到 5.6；若按单次采样部署，指标会回落。
5. **任何需要 resize 的条件通道都不可用（关键修正点）**：原文 `The original cross-attention conditioning in SVD is disabled... because it requires resizing the image, which leads to geometry distortions`。Table 3(b) 那一行 `w/ CLIP Embed.` 表示**启用 CLIP embedding** 的变体，其 NYUv2 深度 AbsRel 5.6 / δ1 96.5、ETH3D 5.8 / 97.0（完整模型为 5.3 / 96.8、5.6 / 97.2），法线 NYUv2 16.9 / 59.6、iBims-N 16.5 / 69.0（完整模型 16.7 / 60.2、16.4 / 69.2）——**CLIP 是“被证明有害并被关闭”的，而不是“有用但被放弃”**。原文结论是 “excluding the CLIP embedding slightly improves performance”。因此在这条 pipeline 里，语义/文本条件无法通过 resize 式通道接入；要做文本可控，必须换非 resize 的条件注入方式。
6. **VAE 重建瓶颈（推断）**：深度 tile 成 3 通道后走同一个人像/自然图像 VAE，解码再对 3 通道取平均。这必然引入一次低通平滑，对细窄几何（栏杆、栅栏）是潜在信息损失。**论文未量化该损失**（`UNVERIFIED`，属方法约束推导，非实测数字）。
7. **法线编码假设（推断）**：法线被当作普通 3 通道图映射到 $[-1,1]$ 送进 SD VAE，而 SD VAE 未见几何图训练，法线的周期性/单位范数结构未必落在其 latent 流形内。仅由消融 (a)(b) 与定性结果无法排除这点，**论文未做 VAE 重建误差的定量分析**。

### 隐含假设 (Hidden Assumptions)

- **几何图与自然图像同分布**：假设冻结的 SD VAE latent 空间足以承载深度/法线，因此可以只做“归一化 + 线性映射到 $[-1,1]$”而不重训 VAE（对比 Orchid 等重训 VAE 的做法）。
- **同像素对齐**：假设“下一帧”在语义上等于“与输入帧像素级对齐的另一张图”。这要求训练数据严格对齐——Hypersim 是合成对齐、Virtual KITTI 2 经 crop 与 80 m 截断处理；若喂入未对齐的 depth/RGB 对，next-frame 先验会直接失效。
- **帧位次可交换**：假设模型学的是三者关系而非绝对顺序（由 Table 4 支撑）。
- **条件始终是真图像**：推理时图像槽从高斯噪声初始化、参与去噪，但条件通道拼的是**干净真图像 latent** $\mathbf{z}_0^{(x)}$；因此“共生成图像”实际是正则项，而不是把生成图像反馈回条件。
- **affine-invariant 足够**：假设下游应用可以从视差恢复尺度，所以不预测 metric depth、不条件化内参。
- **5 次 ensemble 可接受**：默认把 10× 计算预算当作可支付，论文未讨论实时场景下的单次采样降级方案。
- **时序先验可迁移到静态几何**：假设 video diffusion 学到的帧间关系（运动/外观变化）能无损退化为“同场景的几何-外观关系”。这是全文最核心、也最未受控验证的假设（没有不带视频预训练的对照实验）。

---

## 7 · 与相关工作对比

| 方法 | 骨干 / 范式 | 统一 depth+normal | 训练数据 | 是否改架构 | 关键取舍 |
|---|---|---|---|---|---|
| MiDaS / Omnidata / DPT | 判别式回归 | 否（各自任务） | 2M / 12.2M / 1.4M | — | 数据驱动、伪标签噪声、高频细节弱 |
| DA / DA-V2 | 判别式大规模 | 否 | 62.6M | — | 精度强，但规模换精度、依赖数据引擎 |
| Marigold | SD 图像扩散，image-conditioned | 否 | 74K | 轻度 | 零样本开创，但每任务一模型；需 500 NFE 到 6.5（ETH3D） |
| DepthFM / Lotus-G | SD 图像扩散，任务专属 | 否 | 63K / 59K | 轻中度 | 同为 59K 规模的直接对手；仍需分模型 |
| StableNormal | SD 图像扩散，法线专属 | 否 | 250K | 有 | 法线专用，不联合 |
| **GeoWizard** | SD 图像扩散 + 改注意力 / switch | **是** | **208K** | **是（新增模块）** | 统一但数据需求大、单步弱（KITTI AbsRel 14.4），重采样才提升 |
| **GeoNeXt** | **SVD 视频扩散，next-frame 预测** | **是** | **59K** | **否（仅关 CLIP 分支）** | 数据效率与统一性最佳；但保持 image/geometry/geometry 共生成，NFE 与参数量（1.5B）偏高 |

**面试 Tip** — 被问到“为什么是视频扩散而不是图像扩散？”可以这样答：**因为视频模型把“多帧序列”这件事已经学好了，我只需要把几何塞进帧槽位——temporal attention 免费变成 image ↔ geometry 的耦合，不需要像 GeoWizard 那样加 cross-attention/switch 模块，所以 59K 就能收敛（对 208K）。而且我保留图像槽一起生成，等于加了一个零标签的一致性正则，消融上 NYUv2 AbsRel 从 6.5 拉到 5.3。** 接着主动补两条 caveat 显示你读得细：① 帧序可交换（Table 4）说明学到的是关系，不是位置；② 视频预训练本身不能被 resize 式条件破坏——CLIP 分支原文明说是被关闭的，Table 3(b) 显示开启反而全指标变差。

---

## 8 · GitHub-validated pitfalls（atlas 联动, 2026-12-30）

**repo 状态核实**：论文正文只给出项目主页 `https://happy-hsy.github.io/projects/GeoNeXt/`，**未出现 `github.com` 形态的代码仓库链接**，因此本仓库**没有可引用的 issue 流 / commit 历史**。以下 3 条 pitfall **不是**从 issue 抄来的，而是由 §6 的失败模式 + §2/§4 的方法约束机械推导，标 `UNVERIFIED`，待官方 repo 发布后回填验证。

**Pitfall 1 — 深度通道的 1→3→1 变换漏做（推导自 §6 失败模式 6 + VAE 冻结约束）**
约束：冻结的 SD VAE 编码器是 3 通道输入，而深度是单通道，原文规定“tile the map to three channels... at decoding, we average the three output channels”。复现时若直接按单通道送 VAE，会在编码张量形状处直接报错；若推理时不做 3 通道平均而只取第一通道，则预处理的 $[-1,1]$ 映射与训练分布错配，精度不可控。**正确做法**：训练/推理两侧严格对称——encode 前 tile×3，decode 后 mean over channels。

**Pitfall 2 — disparity 空间与 $[-1,1]$ 映射未同步（推导自 §6 失败模式 1 + 预处理约束）**
约束：原文“we operate in disparity space, i.e., $d=1/d'$” 且“normalizing the depth values to $[0,1]$, followed by applying $ (x-0.5)\times 2$”。这意味着网络的监督目标是**归一化后的视差**而不是深度本身。若复现时直接把 metric depth 或已归一化的 depth 送进目标、仅在评估时才取倒数，AbsRel 会系统性崩坏（因为 model 的 affine-invariant 假设被破坏）。**正确做法**：目标端 = 倒数 → 归一化 → 线性映射，三件事按顺序且不可省；评估时再回到 affine-invariant 口径。

**Pitfall 3 — 误开启 SVD 的 CLIP cross-attention（推导自 §6 失败模式 5 + 架构约束）**
约束：原文“The original cross-attention conditioning in SVD is disabled” 且“we disable conditioning (ii) because it requires resizing the image, which leads to geometry distortions”。若直接复用社区 SVD 的默认 image-to-video 配置而不关这条支路，训练/推理都会引入一次图像 resize → 几何畸变；Table 3(b) 正是这个“开启 CLIP”的变体，其全部指标都差于完整模型（NYUv2 AbsRel 5.6 vs 5.3、ETH3D 5.8 vs 5.6、法线 16.9 vs 16.7 / 16.5 vs 16.4），同时多出一个无用模块的显存与开销。**注意不要把这条误读成“CLIP 有用但没保留”——原文结论相反，移除 CLIP 反而略有提升。**

（另附 PItfall 4 的可选提醒，同属推导：默认成绩来自 5 步 × 5 种子的 25 NFE ensemble，单次采样时 ETH3D AbsRel 由 5.6 退到 5.8（Table 5）；若复现结果与主表差 0.2 左右，先核对是否只跑了 1×1。）

---

[← Back to depth estimation README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文 · 未在真机复现的数字标 `UNVERIFIED`

[//]: # "<!-- source: https://arxiv.org/abs/2608.28549 -->"
