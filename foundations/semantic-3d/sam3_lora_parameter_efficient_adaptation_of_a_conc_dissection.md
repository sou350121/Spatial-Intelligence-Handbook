[//]: # "<!-- ontology-5axis
problem: n/a
representation: n/a
sensor: mono
paradigm: learned
time: feed-forward
ref: ../../cheat-sheet/ontology.md §5
-->"

# SAM3-LoRA：概念提示式基座模型的多类结构缺陷分割参数高效适配 (SAM3-LoRA: Parameter-Efficient Adaptation of a Concept-Promptable Foundation Model for Multi-Class Structural Defect Segmentation)

> **发布时间**：2026（arXiv:2609.00469）
> **论文 / 模型名**：SAM3-LoRA
> **核心定位**：把 open-vocabulary 概念提示分割基座 SAM3 用 LoRA 适配到多类结构缺陷（裂缝 / 混凝土剥落 / 渗水）；比全量微调省 >98.6% 可训练参数，比零样本 SAM3 在两个数据集上像素 IoU 提升 19.9× / 51.8×。

导语：提示式基座模型的接口是语言而非类别表，所以「拿到一份 COCO 格式标注」并不等于「拿到了可用的监督」——它既缺 `c↦t` 的提示映射，又缺「模型应当什么都不返回」的负监督。本文给出这两个缺口的具体补法，并证明收益跨数据集成立，而不是单一数据集的偶然。

## X-Ray 开场

SAM3 这类模型接受一句自由文本（"crack"）就返回图中所有该概念的实例，但预训练分布很宽、单类缺陷很窄，直接零样本几乎不可用（S2DS 上冻结基座在全部 5 个检测指标上**恰好为 0**）。本文做了两件方法论上的事：把 COCO 类别名**逐字**当 prompt、把每张图里**缺席的每个数据集类别**都当作零检测查询来监督 presence token——后者修掉一个只在正提示指标下完全不可见的崩溃：presence 预测与文本条件解耦，模型对任何 prompt 都开火。对 spatial AI 研究者而言，这意味着：适配偶应带文本条件的基座模型时，**「教它不响应什么」与「教它响应什么」是同等重要的监督设计**，而 adapter 放置位置（不是 rank）与任务本身的交互，可能强于容量本身。

## 📍 研究全景时间线

```
2021 ── LoRA (Hu et al.)：ΔW = BA 低秩更新，基座冻结
2023 ── SAM：1B+ masks 数据引擎，几何提示（点/框），class-agnostic
        └ SAMed：医学图像上的 SAM 适配；SAM + LoRA 用于结构裂缝（Guo et al.）
          CrackSAM：adapter + LoRA      ← 均为单类裂缝、第一代几何提示 SAM
        任务专用网络线：LC-DeepLab / Mini-Unet / SE-TransUNet / Mask R-CNN+SfM
2024 ── SAM 2：视频，streaming memory
2025 ── SAM3：提示接口从几何基元推广到 open-vocabulary 文本概念，
              并引入 presence token 把「概念是否存在」与「逐 query 定位」解耦
2026 ── ★ 本文 SAM3-LoRA
        · c↦t：COCO 类别名逐字作 prompt（无模板、无同义词扩展、无 learned embedding）
        · 硬负提示两档（域内穷举 + 域外抽样），修补 positive-only 监督的 presence–text 解耦
        · 固定 rank=16 的 placement 消融：124 层 / 0.121% vs 314 层 / 1.341%
        · 跨数据集验证：自建隧道衬砌（3 类）→ 公开 S2DS（2 类）
  ↓ 未解 / 本文自认局限
  · 无量化负提示基准，两档负提示未做对照消融（§VI-F iv）
  · 跨数据集 adapter 对比被实现版本差异污染：两边 "Light" 挂的模块不同（124 vs 67）
  · 绝对检测指标仍低；碎片化未做合并后处理
  · 只测了 2 个混凝土 / 隧道表面域；钢、木等视觉上不同的检测域未测
```

## 1 · 核心架构 / 方法总览

### 1.1 系统组件对比表

| 模块 | 输入 | 输出 | 训练与推理差异 |
|---|---|---|---|
| 图像编码器（ViT，1008×1008，patch 14，width 1024，32 blocks，16 heads；仅 4 个均匀分布 block 全局注意力，其余局部窗口） | 图像 $I$ | 多尺度特征（neck 投影到统一 256 维） | 基座冻结；Full 在 32 个 block 的 fused-QKV / 输出投影 / 两层 MLP 挂 LoRA（128 层），Light 不挂；推理无差异 |
| 文本编码器（CLIP-style，BPE 分词，256 维） | 提示文本 $t$（类别名字符串 / 负提示概念名） | text tokens（256 维，与图像空间对齐） | 两种配置**都冻结**（论文称这是设计选择而非省容量）；推理无差异 |
| 几何编码器（3 层） | box / point prompt | 与文本等价的提示嵌入 | **本文未使用**；Full 挂 38 个适配层，Light 不挂 |
| 融合编码器（6 层） | 图像 tokens + text tokens | prompt-conditioned 特征 | Light 与 Full 都挂 48 层 attention；Full 额外挂 12 层 FFN |
| 检测解码器（6 层，$N=200$ 个 learned object queries） | 融合特征 + 200 queries（自注意力 + 文本交叉 + 图像交叉 + 迭代框精修） | $\\{(\hat m_j,\hat s_j)\\}_{j=1}^{200}$ 与 $\hat p$ | Light 与 Full 都挂 72 层 attention；Full 额外挂 12 层 FFN |
| 分割头（pixel decoder，3 级上采样） | query + prompt embedding | 掩膜 | Light 与 Full 都挂 4 层 prompt cross-attention |
| 硬负提示监督（§III-E） | Tier 1：图中未出现的每个数据集类别名；Tier 2：20 个通用物体池中每图抽 ≤3 个 | 空目标集（200 个 query 全推向 no-object，presence token 推向 absence） | **仅训练期**（验证集同样构造，用于早停）；推理期不存在——推理时的 prompt 由用户给定 |
| presence token | 文本条件 + 融合特征 | $\hat p$（该概念是否存在于图像） | 由 presence loss 监督（权重 20）；推理期用于**门控**输出（先 gate 再计分） |
| 评估脚本 | 预测 + COCO ground truth | 10 项指标（掩膜分辨率 288×288） | 仅评估期；图索引必须 0-based 对齐（§IV-D 曾因此把 pixel IoU 从 ≈0.86 打成 ≈0.02） |

### 1.2 关键机制

**⚡ Eureka Moment 1（本文最不显眼、也最重要的一条）**：用 COCO 类别名训练概念提示模型时，监督信号**只有正提示**，于是 presence 预测 $\hat p$ 与文本条件解耦、退化成恒开火——这在论文报告的全部 10 个指标上都**看不见**；解法是把图中缺席的每个类别都作为零检测查询监督，不花任何标注成本。

**⚡ Eureka Moment 2**：类别表本身就是 prompt 词表——不需要模板、不需要同义词扩展、不需要 learned class embedding，前提是标签名是**有语义的名词短语**（"crack" / "water ingress" 可以，"C1" / "type-2" 不行，因为冻结的文本编码器对从未有意义见过的 token 无能为力）。

配套的两条工程性洞见：
- **冻结文本编码器**是为了保住概念空间的几何（"plane" 靠近 "car"、远离 "crack"），从而让负提示**泛化到训练中没见过的负概念**；论文报告在小词表上微调文本编码器会侵蚀这种 prompt 判别力。这条机制同时也是负提示能泛化的前提。
- **SAM3 的注意力是 fused QKV**（query/key/value 存在一个拼接矩阵里并在 fused kernel 内应用），根本没有可挂 LoRA 的独立线性层；必须先做一次**精确的再参数化**（把四个显式投影的权重从预训练 fused 矩阵对应切片拷贝过来），注意力上的 LoRA 才有可能。

### 1.3 信息流 ASCII 图（含 adapter 放置）

```
图像 I (1008×1008)                         提示文本 t（= 类别名，逐字小写）
   │                                              │
   ▼                                              ▼
[ViT 图像编码器 32 blocks]                 [CLIP 文本编码器]  ✱两配置均冻结
   │  128 层可挂 LoRA (仅 Full)                  │  text tokens (256-d)
   ▼                                              │
[Multi-scale neck → 256-d]                        │
   │  image tokens                               │
   └──────────────┬───────────────────────────────┘
                  ▼
        [融合编码器 6 层]   48 层 attention（Light+Full）／12 层 FFN（仅 Full）
                  │
                  ▼
    [检测解码器 6 层, N=200 queries]  72 层 attention（Light+Full）／12 层 FFN（仅 Full）
                  │  ├── presence token → p̂  ──► 门控（gate）
                  │  └── {(m̂_j, ŝ_j)}
                  ▼
     [分割头 pixel decoder, 3×上采样]  4 层 prompt cross-attn
                  │
                  ▼
              掩膜输出

训练期额外注入：
   Tier 1 硬负提示：每图 × 每个「无标注的数据集类别」→ 空目标集（每遍数据都有）
   Tier 2 硬负提示：每图从 20 个通用物体池抽 ≤3 个 → 空目标集（自动剔除与类别名共享词的条目）
   验证集同样构造负查询 → 早停用的 val loss 反映 prompt 判别力，而非只反映正提示掩膜质量
```

## 2 · 数学核心

📌 **Napkin Formula**：$\mathbf{h}=\mathbf{W}_0\mathbf{x}+\frac{\alpha}{r}\mathbf{B}\mathbf{A}\mathbf{x}$，参数账本就是 $|\Delta\theta|=r\sum_l(d^l_{\text{in}}+d^l_{\text{out}})$；而**真正的命题不在这一行**——在 $\hat p(t)\equiv 1$（正提示唯一监督下的 presence–文本解耦）如何被 $\{\text{缺席类别}\}=\varnothing$ 的查询打破。

### 2.1 问题形式化：基座模型比传统分割网络多要求两样东西

传统分割网络学映射 $I\mapsto\{(\hat m,\hat c)\}$，$\hat c$ 取值于训练期固定的 $\mathcal{C}$。概念提示模型实现的是

$$ f_\theta(I,t)\longmapsto \big(\{(\hat m_j,\hat s_j)\}_{j=1}^{N},\ \hat p\big),\qquad t\ \text{为自由文本} $$

其中 $\hat p$ 是「被提示的概念是否出现在 $I$ 中」的标量估计。**标签集不是模型的一部分**。因此适配有两个非平凡要求：
1. 必须定义 $c\mapsto t$ 的映射，标注才能监督一个语言条件模型（§III-D）；
2. 必须为 $\hat p\to 0$ 提供监督，即「正确行为是返回空」——而只含已标注对象的数据集**从不呈现这种情况**（§III-E）。

第三条要求参数高效：找 $|\Delta\theta|\ll|\theta|$ 的更新，保持预训练 $\theta$ 不动。

### 2.2 LoRA 层

$$ \mathbf{h}=\mathbf{W}_0\mathbf{x}+\frac{\alpha}{r}\,\mathbf{B}\mathbf{A}\mathbf{x},\qquad \mathbf{A}\in\mathbb{R}^{d_{\text{in}}\times r},\quad \mathbf{B}\in\mathbb{R}^{r\times d_{\text{out}}} $$

- $\mathbf{W}_0$：冻结的预训练投影；$\mathbf{A},\mathbf{B}$：唯一可训练量；$r\ll\min(d_{\text{in}},d_{\text{out}})$；$\alpha$：缩放因子。
- 初始化：$\mathbf{A}$ 用 Kaiming-uniform，$\mathbf{B}$ **置零** → 初始化时适配模型与预训练模型**严格等价**，只在 adapter 学起来之后才偏离；adapter 输入上加 dropout。
- 本文全程 $r=16$、$\alpha=32$、adapter dropout $=0.1$。

可训练参数总数（对适配层集合 $\mathcal{L}$）：

$$ |\Delta\theta|=r\sum_{l\in\mathcal{L}}\big(d^{\,l}_{\text{in}}+d^{\,l}_{\text{out}}\big) $$

**与冻结权重的量级无关**——这就是为什么 trunk（width 1024）的 128 层能吃掉约 9.0M 参数：模块数只涨 2.5×，参数量却涨 11.2×。

### 2.3 类别 → 概念监督

$$ t_c = \mathrm{lower}\big(\mathrm{name}(c)\big)\ \text{（逐字，不加模板 / 同义词 / learned embedding）} $$

单图内按类别分组，**每出现一个类发一个查询**，其目标集含该类别在该图的全部实例。这一步把模型从 referring-expression segmenter 变成**穷举式概念检测器**：图里有 4 条裂缝，查询 "crack" 就要被监督返回全部 4 条，而不是最显著的那一条。类别表中存在但该 split 全无标注的项（如某些标注工具吐出的占位 supercategory 行）被剔除。

几何转换：图像 resize 到 1008×1008 并逐通道归一化；框由绝对 corner-size 转归一化 center 形式；polygon 与 RLE 都解码成二值掩膜后按输入分辨率重采样——用**最近邻**而非双线性，因为双线性会把主导裂缝标注的**单像素宽**结构糊掉。无标注图像不丢弃，而是发一个空目标集的通用查询（让无标注背景也参与监督）。

### 2.4 硬负提示监督

设 $\mathcal{C}$ 为数据集类别表、$\mathcal{C}_I\subseteq\mathcal{C}$ 为图像 $I$ 中实际标注出现的类别：

- **Tier 1（域内、穷举）** $\mathcal{N}^{\text{in}}(I)=\mathcal{C}\setminus\mathcal{C}_I$，**每一遍数据**都发。三分类隧道集每张标注图最多贡献 2 个负查询；S2DS 每图单类别，恰贡献 1 个。论文报告：**随机抽样**这类负例信号太稀疏，三个缺陷 prompt 会收敛到分割同一块区域。
- **Tier 2（域外、抽样）** 从 $|\mathcal{P}|=20$ 个通用物体池（"car"、"person"、"bicycle" 等）每图抽至多 3 个，约束为 $\text{word}(p)\cap\text{word}(c)=\varnothing$（有 "water ingress" 类别后，"water" 被自动剔除——否则「这张渗水图上 "water" 应返回空」与正类自相矛盾）。

负查询与正查询走**同一机制**，只是目标集为空：200 个 object query 全被推向 no-object，presence token 推向 absence。已知边界：目标类别的**近义词**（"fracture"、"gap"）在冻结概念空间里离 "crack" 太近，仍可能触发——论文明确这是模型在报告真实的概念邻近性，不是监督缺陷；若必须压制，需显式加入池。

### 2.5 训练目标（SAM3 检测+分割损失，正负查询同构）

- 匹配：Hungarian 二分图匹配，代价 = 分类 2.0 + 框 $L_1$ 5.0 + generalized IoU 2.0。
- 匹配后惩罚：二分类损失（正类权重 10）与 presence 损失（各加权 **20**）；框 $L_1$ 与 generalized-IoU（5 与 2）；掩膜损失 = focal（$\alpha=0.25,\ \gamma=2$，权重 **200**）+ Dice（权重 10）。
- 掩膜项权重远高于框定位项，反映像素级掩膜质量才是缺陷分割的目标量。
- 辅助 one-to-many 匹配器：一个 GT 可被至多 4 个 query 匹配，贡献一轮**两倍基权重**的额外项，为裂缝这类细长、常碎裂的形状加密训练信号。

## 3 · 带数字走一遍（玩具 / 由论文数直接推导）

**(a) Light 配置的参数量就是一行乘法。** 124 个适配层全部宽 256：

$$ 124\times 16\times(256+256)=124\times 8192=1{,}015{,}808 $$

论文写 `0.121%`。反推分母 ≈ 839.5M，与正文「approximately 848 million parameters」一致（用 848M 直接除得 0.1198%，两者差异来自「≈848M」的取整）。

**(b) 为什么 314 模块只该是 2.5×，参数却涨 11.2×。** 看 ViT trunk 单 block（width $d=1024$，FFN 扩展 4.625 → 隐藏宽 4736）：
- fused QKV：$(1024+3072)\times 16=65{,}536$，其中 3072 = 3×1024
- attention 输出投影：$(1024+1024)\times 16=32{,}768$
- 两层 MLP：$(1024+4736)\times16\times 2=184{,}320$
- 单 block 合计 $=282{,}624$；32 blocks → $9{,}043{,}968\approx 9.0\text{M}$

论文写「其 128 个适配层独占约 9.0 million」，与此吻合。模块数 $314/124=2.53\times$，参数 $11{,}419{,}776/1{,}015{,}808=11.24\times$——这就是「2.5 倍模块 → 11.2 倍参数」的来历：trunk 的 $d$ 是 4×，FFN 再乘 4.625。

**(c) 玩具：presence 为什么会在正提示唯一下解耦（玩具设定，仅示意）。** 设 $\mathcal{C}=\{\text{crack},\text{spalling}\}$，训练查询集恒为 $\{(\text{"crack"},\text{有目标}),(\text{"spalling"},\text{有目标})\}$。对 presence 分支而言，标签 $\hat p=1$ 与文本 $t$ 在数据中**恒同时出现**，模型学到的等价最优解是 $\hat p\equiv 1$（零损失）。此时传入 "car"，$\hat p=1$，200 个 query 按已学到的视觉先验输出裂缝 → 「提示任何词都返回裂缝」。因为 $\hat p$ 的损失在正查询上恒为 0，**任何只在正 prompt 上计算的指标都无法察觉**。加 Tier 1 后，"spalling" 在裂缝图上必须 $\hat p=0$，约束才变成 $\hat p=\mathbb{1}[t\text{ 与视觉证据匹配}]$。

**(d) 玩具：细结构为何让 IoU 与 mAP 双双塌陷（与 §IV-C 的论证一致）。** 设一条 1 像素宽、长 $L$、宽 $w=3$ 的裂缝，GT 面积 $3L$。预测整体偏移 1 像素：交集 $2L$，并集 $4L$，$\text{IoU}=0.5$——视觉上"找到了"，IoU 却封顶在 0.5。若把它预测成两段各长 $L/2$ 的不相连片段：每段与完整 GT 的 $\text{IoU}=\frac{1.5L}{3L}=0.5$，于是实例匹配全判失败（GT 记 1 次漏检 + 两段各记 1 次误检，三重惩罚）。这解释了为什么论文中 S2DS 上 pixel IoU `0.8554` 与 mAP@50 `0.2207` 会有那么大的落差。

## 4 · 工程视角

| 项目 | 论文报告值 |
|---|---|
| 训练硬件 | two NVIDIA RTX 5090 GPUs（32,607 MiB each），CUDA 13.0，PyTorch 2.13.0 |
| 单卡显存峰值 / 推理显存 | **论文未报告** |
| 训练批量 | 隧道集：batch size 2 across two GPUs；S2DS 的 Full 因适配足迹更大需分布式训练、batch size 1 per GPU（effective batch size 2） |
| 梯度累积 | 8 steps（梯度裁剪 norm 1.0） |
| 数值精度 | bfloat16 mixed precision |
| 优化器 / 调度 | AdamW（**只作用于 adapter 矩阵**）、lr $1\times10^{-4}$、weight decay 0.01、cosine schedule、200 warmup steps、固定随机种子 |
| 基座参数量 | 约 `848 million` |
| 可训练参数量 | Light `1,015,808`（`0.121%`）／Full `11,419,776`（`1.341%`）；相对全量微调减少 >`98.6%` |
| checkpoint 体积 | 仅存 adapter 权重 →「tens of megabytes」而非全量 checkpoint 的「several gigabytes」 |
| 训练时长 / 单 epoch 时间 | **论文未报告** |
| 推理延迟 / FPS / 吞吐 | **论文未报告** |
| 输入与评估分辨率 | 图像输入 1008×1008；指标在 288×288 掩膜分辨率上计算 |
| 训练 epoch 区间（Table IX） | 隧道集：Light 观测 epochs 5–15、Full epochs 1–16；S2DS：Light epochs 7–15、Full 在 epoch 11 早停 |

**部署 trade-off 的实质结论（都有论文数字支撑）**：
1. **适配成本极低**：两种配置都在**一台双卡工作站**（而非集群）上训练，可训练参数 &lt;1.4%，且 adapter-only checkpoint 只有数十 MB —— 论文据此主张「一个冻结基座 + 多个站点特定 adapter」在无专用基础设施的机构内是可运维的。
2. **容量不等于收益**：隧道集这个受控对比里，可训练参数涨 11.2× 并没有换来一致提升——**较小的 Light 拿到更高的 pixel IoU**（0.338 vs 0.329），Full 只在检测导向指标（pixel precision 0.519、IL recall 0.672）上领先。作者据此反对「默认选显存能塞下的最大足迹」。
3. **早停是必需项，不是优化项**：Full 在隧道集 **epoch 1** 达到 val loss 最优（≈4.30），到 epoch 16 恶化到 8.28；Light 则在 epoch 5 才最优、随后缓慢退化。作者结论是：在几百到几千张图的训练集上，密集适配 + 不早停 = 灾难。
4. **显存会真的卡住**：S2DS 上 Full 被迫把 per-GPU batch 降到 1（有效 2），说明在 32,607 MiB 级别消费卡上仍有 batch 约束。
5. **两个工程前置动作**：① 注意力 fused-QKV 必须先精确再参数化（切片拷贝成四个显式投影）才能挂 LoRA；② 掩膜重采样用最近邻（双线性会破坏 1 像素宽裂缝）。
6. **推理期是否把低秩项合并回 $\mathbf{W}_0$：论文未报告**；本文所有指标都通过同一推理管线、并用 presence 估值做门控后再计分。

## 5 · 数据与评测

### 5.1 数据集（两个，互不重叠）

| 特征 | Tunnel lining（自建） | S2DS（公开，Benz & Rodehorst [9]） |
|---|---|---|
| 缺陷类别 | 3 类（crack, concrete spalling, water ingress） | 2 类（crack, spalling）；无渗水对应类 |
| 多缺陷共现 | 常见 | 无（每图单类别） |
| 训练图（原始 / 增强） | 431 / **1,292**（三倍增强：水平翻转、亮度、曝光） | 563 / 563（无增强） |
| 验证 / 测试图 | 81 / 50 | 87 / 93 |
| 训练标注数 | 2,407 | 1,243 |
| 多数训练类别 | crack（**70.8%**） | crack（**70.9%**） |
| 图像域 | 地下隧道管片衬砌 | 通用混凝土表面 benchmark |

S2DS 以原生尺度使用、未做增强。注意两集结构差异（共现、增强、类别数）在作者自己的解释中直接影响跨数据集结果的可比性（§VI-E）。

### 5.2 评测设置（讲条件）

- **10 项指标**，在验证集与测试集上分别独立计算：mAP（IoU 0.50–0.95）、mAP@50、mAP@75；category-grouped F1（cgF1）同范围与 @50；**像素级** IoU / precision / recall；mean per-prompt IoU；**实例级（IL）recall**。
- **像素级指标的计算单元是 (image, prompt)**：取所有预测掩膜的并集与 GT 掩膜并集在 **288×288** 分辨率上逐像素比较；per-category 表里的 $n$ 就是这些单元数（隧道渗水测试仅 $n=5$）。
- **预测先经 presence 估值门控再计分**——这一点对被报出的基线数字有决定性影响（§V-F 的 Fig. 13：基线原始置信度掩膜其实贴近剥落边界，但落在 presence 门以下，被记为 recall 为 0）。
- **基线定义隔离变量**：冻结基线 = 未做任何适配的 SAM3，用同一类别名提示、走**完全相同的管线**评估，以把「适配的效应」与其它一切因素分开。
- **评估完整性披露（§IV-D，值得单独记住）**：初期 S2DS 评估中，验证脚本把每条预测的源图引用指向 COCO 原始 **1-based** 图像 id 而非 **0-based** 数据集位置，导致所有预测都对错了 GT 掩膜，指标近零；仅修正索引（不改权重、不改预测）就把 pixel IoU 从约 `0.02` 变到约 `0.86`。同一趟修复还纠正了一个硬编码的单类别占位（这才使得 §V-C 的 per-category 拆解可行）。作者明确指出：**「指标一致近零但可视化预测明显正确」是提示式模型评估管线的特征性 bug 签名**。

### 5.3 主要结果（逐字引用论文数字）

| 测试集指标 | Tunnel 基线 | Tunnel 最佳 | S2DS 基线 | S2DS 最佳 |
|---|---|---|---|---|
| Pixel IoU | 0.017 | 0.338（Light）19.9× | 0.0165 | 0.8554（Light）51.8× |
| Pixel precision | 0.018 | 0.519（Full）28.8× | 0.1217 | 0.9185（Light）7.5× |
| Pixel recall | 0.303 | 0.589（Light）1.9× | 0.0187 | 0.9257（Light）49.5× |
| Mean per-prompt IoU | 0.096 | 0.282（Full）2.9× | 0.0931 | 0.5831（Light）6.3× |
| IL recall | 0.375 | 0.672（Full）1.8× | 0.574 | 1.000（两配置）1.7× |
| mAP (0.50:0.95) | 0.006 | 0.053（Full）8.8× | 0.0000 | 0.0978（Full）无有限倍数 |
| mAP@50 | 0.043 | 0.109（Full）2.5× | 0.0000 | 0.2207（Light）无有限倍数 |
| mAP@75 | 0.0002 | 0.046（Light）230×\* | 0.0000 | 0.0831（Light）无有限倍数 |
| cgF1 (0.50:0.95) | 0.004 | 0.037（Full）9.3× | 0.0000 | 0.1349（Light）无有限倍数 |
| cgF1@50 | 0.023 | 0.074（Full）3.2× | 0.0000 | 0.2822（Light）无有限倍数 |

\* 论文自注：该倍数建立在近零分母（0.0002）上，只应读作**方向一致**，不应读作精确倍数。S2DS 上 5 个检测指标的基线**恰为 0**（在任何置信度与 IoU 阈值下无真阳性），故无有限倍数可定义；作者也指出适配偶在 S2DS 的检测绝对值（test mAP `0.094–0.098`、cgF1 `0.112–0.135`）**高于**隧道集的对应值（`0.048–0.053`、`0.034–0.037`）。

**Per-category（测试集像素 IoU）**：
- 隧道集基线：crack `0.199`、concrete spalling `0.011`、water ingress 恰 `0.000`；适配后 crack `0.337`（Full）、spalling `0.395`（Light）、water ingress `0.378`（Light），对应 1.7× / 35.9× / 从零起步。
- S2DS 基线：crack `0.1533`、spalling 恰 `0.0000`；适配后 spalling `0.8720`（Light）、crack `0.4317`（Full），对应无界增益 / 2.8×。
- 关键规律：**适配收益与冻结模型在**该类别**上的既有能力成反比**，且两数据集一致；crack 是两边训练多数类（70.8% / 70.9%）却拿到最低的适配后 pixel IoU；冻结基线的 crack 像素 recall 很高（隧道 `0.720`、S2DS `0.9911`）而 IoU 很低 → 宽泛、不精确的覆盖。

**训练动态（Table IX）**：隧道 Light最佳 epoch 5（≈4.87，5–15 缓升至 5.59）；隧道 Full 最佳 epoch 1（≈4.30，1–16 立即升至 8.28）；S2DS Light最佳 epoch 7（4.267，7–15 缓而轻）；S2DS Full最佳 epoch 3（3.597，3–11 升至 3.78 后早停）。

## 6 · 能力与失败模式

### 能做

- 从**纯 COCO 格式**类别标注直接监督一个语言条件分割模型（无需模板、同义词表或 learned embedding），前提是标签名可读。
- 多类、共现缺陷的**穷举式概念检索**：一句 "crack" 返回该图全部裂缝实例（按类别分组的查询监督）。
- 在**单台双卡工作站**上完成适配，checkpoint 只有数十 MB，支持「一个基座 + 多站点 adapter」。
- **跨数据集迁移**：同一协议在两个独立采集的数据集上，10 个指标方向一致地改善。
- 对**无自然图像类比**的类别（渗水、剥落）从零建立表征——这两个类别在冻结基线上的 pixel IoU 恰为 0.000 / 0.0000。

### 不能做（论文明确承认或直接显现）

- **绝对检测指标仍低**：S2DS test mAP `0.094–0.098`、隧道 `0.048–0.053`；论文把它部分归因于细结构的几何惩罚与预测碎片化，部分承认为真实局限。
- **没有量化负提示基准**：presence–text 解耦被诊断并缓解，但论文自认「reports no quantitative negative-prompt benchmark」，两档负提示也未做对照消融（§VI-F iv）。
- **跨数据集容量结论不可用**：两批实验跑在**不同实现版本**上，共享标签 "Light" 配置实际适配的模块集不同（隧道 124 个 attention 投影 vs S2DS 67 个「视觉骨干 MLP + 1 个 mask-decoder attention」，参数 `5,922,816`/`0.700%` vs 隧道 `1,015,808`/`0.121%`；S2DS Full 188 模块 / `6,914,048`/`0.816%`）。因此**不给出容量选型建议**。
- **近义词无法压制**："fracture"、"gap" 在概念空间里靠近 "crack"，仍会触发；需要显式加入负池。
- **不透明标签名不可用**：如 "C1"、"type-2" 必须先在 schema 层面映射成描述性名称——冻结文本编码器帮不上忙。
- **域外语域未测**：只有两个混凝土/隧道衬砌域；钢、木等不同视觉域「remains untested」。
- **小样本 per-category 单元**：如隧道渗水 test 仅 $n=5$，逐类数值只应读作指示性。
- **隧道 vs S2DS 的 2.5× 绝对差距未被归因**（0.338 vs 0.8554，而冻结基线几乎相同 0.017 vs 0.0165）：作者明确说「这一归因未经证实」，场景复杂度与标注密度、增强、分辨率、类别数混在一起。

### 隐含假设 (Hidden Assumptions)

1. **标签名是描述性名词短语且落在预训练概念空间内**。这是整个「零模板监督」方案的地基；schema 换成编码式命名即整体失效。
2. **类别表干净**：不含占位 supercategory 行（否则会定义一个无视觉支撑的概念）。
3. **负池与类别词不重叠**。若复用该流程到路面数据，"road" 必须替换而不是当作负概念训练。
4. **冻结文本编码器保持概念空间几何**——负提示的泛化能力完全建立在这条上；一旦改用可训练文本编码器，负提示泛化与 prompt 判别力的论证都不再成立。
5. **presence 门控是正确行为**。Fig. 13 说明基线的「0 recall」部分来自 gating 而非掩膜质量——即指标假设门控先于定位。
6. **像素级并集指标代表"质量"**。在细结构上这是必要补充（否则 fragment 惩罚三重计），但它也掩盖了碎片化；论文因此把 pixel IoU 与 mAP@50 的巨大差距读作"找到了但切碎了"。
7. **单帧、单模态（mono）静态图像**。无时序/视频假设，SAM2 式的 streaming memory 未被触及。
8. **收益结构假设**：某类别零样本能力≈0 ⇒ 适配收益最大。这在两数据集的两类共享类别上成立，但水渗只在其中一个数据集出现，因此该结论的类别覆盖是有限的（作者自述）。
9. **早停在几百–几千图量级上必要**，且验证损失必须包含负查询（否则早停信号只反映正提示掩膜质量）。

## 7 · 与相关工作对比

| 工作 | 模型代数 / 提示接口 | 类别数 | 适配方式 | 数据集 | 与本文的关键差异 |
|---|---|---|---|---|---|
| SAM [1] | 第一代，几何提示（点/框），class-agnostic | 单类（按 prompt） | 零样本 | — | 无文本条件 → 无 class-to-prompt 问题 |
| SAM 2 [2] | 视频 streaming memory | 单类 | 零样本 | — | 本文只做静态图像 |
| **SAM3 [3]** | **open-vocabulary 文本概念 + presence token** | 开放词表 | 本文的基座 | — | 预训练分布宽，零样本在窄域缺陷上近乎失效（S2DS 5 项检测指标恰 0） |
| SAMed [10] | 第一代 SAM | 医学分割 | LoRA/adapter | 医学 | 非 civil 域、非概念提示 |
| Guo et al. [7] | 第一代 SAM + LoRA | **单类**裂缝 | LoRA | 结构裂缝 | 单类、几何提示、无负提示/提示映射问题 |
| CrackSAM [8] | 第一代 SAM，adapter + LoRA | **单类**裂缝 | adapter + LoRA | 裂缝 | 同上；未做 placement 消融 |
| Ahmadi et al. [11] | SAM 零样本 | — | 无适配 | civil 基础设施 | 零样本评估 |
| Ye et al. [12] | SAM 实例分割 | 砌体裂缝 | — | 自建砌体裂缝集 | 自建单集，无跨数据集迁移验证 |
| Wu et al. [13] | FESS-SAM | 隧道线阵图像全要素**语义**分割 | — | 隧道 | 语义而非实例/概念提示 |
| 任务专用网络 [14–28]（LC-DeepLab、Mini-Unet、SE-TransUNet、Mask R-CNN + SfM 等） | 无基座，随机/ImageNet 初始化 | 逐类分别建模 | 全量训练 | 各自自建集 | 类别被当作**分离的建模问题**而非联合；无开放词表接口 |
| **本文 SAM3-LoRA** | SAM3，文本概念提示 | **多类联合**（3 类 / 2 类） | LoRA，固定 rank 的两种 placement（0.121% / 1.341%） | 自建隧道集 + 公开 S2DS | 首个把「怎么从 COCO 造提示监督」与「正提示唯一下的 presence 崩溃」显式提出并修补的工作 |

**面试 Tip（被问到「这和 SAMed / CrackSAM 有什么本质区别，不就是把 LoRA 套到 SAM 上吗？」）**：
答——区别不在 LoRA，在**监督接口**。第一代 SAM 的提示是点或框，标签通过一个分类头进来，所以「多类」只是换 head；SAM3 的提示是自由文本，标签集不在模型里，于是适配前你必须先解决两个它不提供的东西：(1) $c\mapsto t$ 的映射（我们证明 COCO 类别名逐字即可用，因为应用域词表本来就是描述性名词短语，但 "C1" 这类编码式标签不行）；(2) $\hat p\to 0$ 的监督——只给正提示训练会让 presence 与文本条件解耦，模型对 "car" 也返回裂缝，而这在**只在正 prompt 上算的全部 10 个指标下完全不可见**。修补方法是每图对每个缺席类别发零检测查询（域内穷举 + 域外抽样，且负池自动剔除与类别名共享词的条目），零标注成本。再加一句：我们做的是**固定 rank 的 placement 消融**，结论是 11.2 倍可训练参数没有换来一致提升——所以不要默认选最大足迹。

## 8 · GitHub-validated pitfalls (atlas 联动, 2027-01-01)

论文 §VIII 声明实现公开于 `https://github.com/Sompote/sam3_lora`（AI Research Group, KMUTT, 2026），S2DS 来自 Benz & Rodehorst [9]。**截至 2027-01-01，我没有该 repo 的 issue 流数据可用于引用**，因此以下 pitfall 全部由**论文已记录的失败模式（§6）+ 方法约束（§III / §IV-D）推导**，未经 issue 验证；不附带任何 issue 编号。

**Pitfall 1 · 「指标全升，但模型坏了」——正提示唯一监督的 presence–text 解耦。**
*推导链*：§6 首个失败模式（「$\hat p$ 退化成恒开火，对任何提示都响应」）× §III-D 的约束（每张图只对**存在**的类别发查询 → 训练集恒满足 $\hat p=1$）。复现时若照搬 COCO 常规流程只做正查询，10 项指标全部改善，但用 "car"/"bicycle" 提示仍返回裂缝；论文明确指出这个崩溃「invisible to every metric computed on positive prompts」。**自查**：跑 §III-E 两档负查询，并自己搭一个负提示判别测试（作者承认为缺失项，§VI-F iv）；同时确认验证集也构造了负查询——否则早停信号对 prompt 判别力是盲的。

**Pitfall 2 · 对 SAM3 注意力直接套 LoRA 会静默失效。**
*推导链*：§6 隐含假设侧的方法约束（§III-C）——SAM3 的注意力块用 **fused multi-head attention**，Q/K/V 存在一个拼接矩阵里并在 fused kernel 内应用，**不存在可挂载的独立线性层**。必须先做**精确再参数化**：建四个显式投影模块，权重从预训练 fused 矩阵的对应切片拷贝。若跳过这一步，要么挂不上，要么只在 output projection 上挂了 adapter（可训练参数账目就对不上 `124 × 16 × (256+256) = 1,015,808`，这是最快的自检信号）。

**Pitfall 3 · 负提示池与类别名的词重叠会训练出自相矛盾的监督。**
*推导链*：§6 隐含假设 #3（负池与类别词不得重叠）× §III-E 的约束（用含 "water ingress" 的类别表时，通用池里的 "water" 必须自动剔除，否则「这张渗水图上 "water" 应返回空」与正类冲突）。复用这套流程到新域时，这类冲突会以「类别精确率莫名下降」的形式出现；论文给出的判据是：池中任何**可能真实出现在该域图像里**的概念（例如路面缺陷数据里的 "road"）都必须**替换**而不是训练为负例。

**Pitfall 4 · 不早停 = 权重被训坏，而且大足迹坏得更快。**
*推导链*：§6 的失败模式（更大适配足迹更快拟合训练分布、随后发散）× §V-E 的实测约束：隧道 Full 在 epoch 1 达最优（≈4.30），到 epoch 16 恶化到 8.28；S2DS Full 在 epoch 3 最优、epoch 11 早停。若沿用「固定 epoch 数」的常规脚本，最坏情况下你会拿到一个比最优 checkpoint 差得多的模型，且完全看不出原因。作者结论：频繁验证 + 早停在此条件下是**默认项而非优化项**。

**Pitfall 5 · 「指标一致近零但预测看起来正确」几乎一定是评估脚本的索引对齐 bug。**
*推导链*：§6 的评估完整性失败模式（§IV-D）× 方法约束（提示式模型的预测与 GT 是通过 prompt-conditioned 结构关联的，不是 image-indexed）。论文记录的具体机制：把预测的源图引用指向 COCO 原始 **1-based** image id 而非 **0-based** 数据集位置 → 每条预测都对错 GT；**仅修索引、不改权重和预测**，pixel IoU 就从约 `0.02` 变成约 `0.86`。同一趟还发现一个硬编码单类别占位符会阻断 per-category 拆解。**自查顺序**：先跑单图推理路径确认可视化正确 → 再查索引与类别字段，而不是先怀疑模型。

**Pitfall 6 · 掩膜重采样用了双线性，裂缝会被糊掉；以及存在一个看不见的 presence 门。**
*推导链*：§6 细结构失败模式 + §III-D 的明确约束——polygon/RLE 解码后的掩膜重采样**必须用最近邻**（双线性会模糊主导裂缝标注的单像素宽结构）；同时 §V-F 的 Fig. 13 显示基线的原始置信度掩膜其实贴近剥落边界，但落在 **presence 门**以下被记作 0 recall——说明「presence gating，而不只是掩膜质量，决定了基线在被报出的那一类上的数字」。调试任何「预测明明对但指标为 0」的案例时，先检查门控，再检查阈值，最后才怀疑掩膜。

---
[← Back to Structural Defect Segmentation](../README.md)

> **Status**：v0.1 · 基于 arXiv 全文（arXiv:2609.00469）· 未在真机复现的数字标 `UNVERIFIED`；论文未报告的项（推理延迟、FPS、吞吐、峰值显存、训练时长）已逐项标注「论文未报告」。§8 的 GitHub pitfall 全部为方法推导，未经 issue 流验证。

[//]: # "<!-- source: https://arxiv.org/abs/2609.00469 -->"
