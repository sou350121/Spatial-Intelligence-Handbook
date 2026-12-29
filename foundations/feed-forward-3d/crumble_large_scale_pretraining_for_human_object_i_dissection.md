[//]: # "<!-- ontology-5axis
problem: reconstruction
representation: implicit-sdf
sensor: mono
paradigm: learned
time: feed-forward
ref: ../../cheat-sheet/ontology.md §5
-->"

# Crumble：面向人-物交互重建的大规模预训练 (Crumble: Large-Scale Pretraining for Human-Object Interaction Reconstruction)

> **发布时间**：2026（arXiv:2612.44439）
> **论文 / 模型名**：**Crumble**（配套数据集 **HOIGen1M-3D**）
> **核心定位**：用 1.45M 自动伪标注的 in-the-wild 人-物交互替代「干净但少得可怜」的实验室 3D 标注，做单图前馈 3D HOI 重建（人体+双手+物体 6DOF+尺度+人-物距离场），不需要任何初始化或逐图优化。

痛点：3D HOI 数据几乎全部来自实验室多视角采集（最多 81 个物体实例），前馈模型一出门就失效；而优化类方法必须逐图拟合、对初始化敏感。结论：Crumble 在无初始化、无 test-time optimization 的条件下，Open3DHOI 上接触 F1@5cm 从 21.1 翻到 47.4，碰撞率降到 1.9%，且冻结特征线性探测在 DAMON/3DIR 稠密接触估计上超过所有专用方法。

---

## 🔍 X-Ray 开场

3D 人-物交互（HOI）的监督信号一直被实验室数据锁死：BEHAVE、InterCap 这类数据集标注精确但只有 10–81 个物体、几个固定房间，模型学到的「交互几何」换个物体就不成立。本文的核心主张是**用规模换标注质量** —— 拿 1.06M 影片中段帧，串起一串现成基础模型（VLM 检测交互对 → SAM 3 分割 → MoGe-2 度量深度 → NLF/WiLoR 重建人体与手 → SAM 3D 重建物体），并用一个非常聪明的「用人体重投影深度做 Procrustes 对齐」把人和物体塞进同一个点云帧，得到 1.45M 条噪声伪标签。噪声很大，但多样性足以训练一个真正的交互感知模型。

对 spatial AI 研究者而言，它的意义在于两点：(1) **约束不必留在 test-time**——距离场/接触约束从事后优化被搬进了训练目标（一致性损失 + stop-gradient）；(2) **噪声伪标签可以造出可迁移表示**——冻结特征探针在 DAMON/3DIR 上击败专用接触估计器。同时它给出一条清晰的「工程代价账单」：所谓 feedforward，端到端时延其实被 SAM 3D 的 5 s/物体吃掉了。

---

## 📍 研究全景时间线

```
2018 HMR ──────────────────────────────────────────────────────────────┐
2020 PHOSA（优化拟合 + 手写接触/深度序/碰撞约束）                          │ 优化范式
2022 BEHAVE / CHORE（实验室数据 + 优化）                                   │
2023 StackFLOW（堆叠正态流预测人-物偏移）                                  │ 前馈范式
2024 ProciGen / HDM（程序化合成交互，模板自由）                            │
2024 CONTHO（接触引导精修）                                               │
2025 PromptHMR（可提示 HMR）· CameraHMR · InteractVLM（VLM 接触先验）      │
2025 HOI-TG · ScoreHOI（扩散去噪精修）· Open3DHOI（in-the-wild 评测集）    │
2025 PICO-fit · HOI-Gaussian（3DGS 拟合）                                 │
2026 LEXIS-Flow（潜空间流匹配 + 邻近场引导）· TeHOR · SAM 3D / SAM 3      │
2026 COSMI（组合式多物体合成）                                            │
2026 ★ Crumble + HOIGen1M-3D ────────────────────────────────────────────┘
     「大规模噪声伪监督 + 冻结人体流 + 交互流 + 距离场自洽」
     └ 局限：仍需外部物体 mesh（SAM 3D）；无 signed 距离，靠 top-k 穿透损失；
            无联合多人推理；大物体/近景/薄物体仍失败；BEHAVE 零样本差距大
```

---

## 1 · 核心架构 / 方法总览

Crumble 是一个**双流混合 Transformer（mixture-of-transformers）**：冻结的 PromptHMR「人体流」负责人体先验，新增的「交互流」以物体 mesh 为提示，输出物体位姿/尺度、逐顶点人-物距离场（Laplace 分布）、人体姿态残差与手部姿态。数据侧的 HOIGen1M-3D 则是一条五阶段、层层过滤的自动标注流水线。

### 1.1 系统 / 组件对比表

| 模块 | 输入 | 输出 | 训练与推理差异 |
|---|---|---|---|
| 2D 检测（Gemini 3.8 Flash VLM） | 单帧 JPEG（长边 ≤1280）、JSON schema | 人体框、物体框、物体单名词、交互动词、场景描述、is_child | **仅数据标注阶段**；Crumble 本身不调用 |
| 2D 分割（SAM 3） | 图像 + 语言提示（"person" / VLM 物体名），score>0.2，logit>0.5 | 实例 mask $S_H$、$S_O$（与 VLM 框 IoU 最高者） | 仅标注阶段（另在 DAMON 探针实验中作为测试 mask 来源） |
| 2D 关键点（Sapiens2，1B） | 512×384 人体 crop + 水平翻转 TTA | 每人 21 个手部关键点（score≥0.35 可用） | 仅标注阶段 |
| 单目几何（MoGe-2 ViT-L） | 全分辨率图像 | 度量深度 $D$、内参 $K$、点图 $P$ | 仅标注阶段；提供共享 3D 参考帧 |
| 人体重建（NLF-L，10 个 shape 系数） | 图像、人体框、$K$ | 初始 SMPL-X 网格 $\mathcal{M}_H^0$，参数 $(\theta_H,\beta_H,t_H)$ | 仅标注阶段 |
| 手部重建（WiLoR） | 图像、手框、$K$ | MANO 手指姿态 + 全局手朝向（仅对被保留的人运行） | 仅标注阶段 |
| 手-身缝合（PyMAF-X 风格） | NLF wrist 父关节旋转、MANO 全局手朝向 | 统一 SMPL-X mesh；肘部扭转补偿 ±72° | 仅标注阶段 |
| 物体重建（SAM 3D） | 图像（mask 作 alpha）、点图 $P$ | 物体 mesh $\mathcal{M}_O$、(6DOF pose, scale) | 标注阶段**与推理阶段都要用**（推理时只取 shape，不用其 pose）；两阶段 15/10 采样步 |
| 深度对齐（Procrustes） | 光栅化可见顶点 $V_{vis}$ 及其像素采样深度 | $(s^*,R^*,t^*)$，把人体搬到点图帧 | **仅标注阶段**；推理阶段不需要 |
| 图像/提示编码器（DINOv2 + box/mask 编码器） | 图像、$B_H,S_H,B_O,S_O$ | 视觉/提示 token | **训练与推理都冻结** |
| 人体流（PromptHMR decoder） | 视觉 token + 人体提示 | SMPL-X 全局朝向/姿态/平移、形状 | **冻结**，训练推理一致；BEHAVE 微调时解冻 shape head |
| 交互流（交互 decoder + 新 query） | 视觉 token + 物体提示 + 冻结的人体流 token | $\hat{R}_O,\hat{\tau}_O,\log\hat{s}_O$、距离场 $\hat{\mathcal{D}}$、pose 残差 $\hat{\mathcal{H}}_{res}$、手部 $\hat{\mathcal{H}}_{hand}$ | 唯一被训练的部分；非对称 mask：$Q_I$ 可见全部，$Q_H$ 只见自己 |
| 物体几何编码（BPS） | 归一化到单位球的 canonical mesh 上 16,384 点 | 3072 维偏移 → 线性层 → 1024 维 geometry token | 训练与推理相同；推理时可被置零/均值替换（消融 A.10） |
| 距离头（distance token） | 交互流 token | 4096 个 SMPL-X 顶点上每条 Laplace $(\mu_i,b_i)$ | 训练用 Eq. 4（右删失 NLL）；推理用 $P(d\le\delta)$ 或 $\mu_i$ 可视化 |
| 穿透模块（VolumetricSMPL SDF） | 预测物体表面/体积各 16,384 点 | 穿透深度 $e(\mathbf{p})$ | **仅训练**，固定权重 $\lambda_{pen}=1.20$ |
| 一致性模块（stop-gradient） | $\tilde d_i$（网格距离）与 $\mathrm{sg}(\mu_i,b_i)$ | 一致性损失 | **仅训练**（第 1k 步后开启） |
| 场景拼装（B.7） | 每对预测 | 单场景多人体/多物体 | **仅推理定性展示**；所有定量指标都是 per-pair |

### 1.2 关键机制

**⚡ Eureka Moment：** 当标注噪声无法消除时，就让「噪声」自己互相约束 —— 让交互流在训练期**用自己的距离场去拉自己的几何**（$\mathcal{L}_{cons}$，对 $\mu_i,b_i$ 停梯度），从而把原本只能靠 test-time optimization 兑现的接触约束前移进前馈网络。

三个支撑性设计值得单独记：

1. **人体对齐不用 ICP，用「强 2D 对齐」的副产品**（§3.3）：NLF 的绝对深度不准，但它训练时受 2D 重投影监督，投影轮廓贴合人体。于是光栅化 mesh → 取可见顶点像素处的度量深度 → 反投影得到场景 3D 目标点 $\mathbf{p}_i$ → Procrustes 闭式解。论文实测：不做对齐，Open3DHOI 上物体 CD 是 **135.8 cm**；做了对齐降到 **37.5 cm**（Tab. A.4）—— 一个对齐步骤带来 3.6× 改善。
2. **非对称注意力 mask**：$Q_I$ 可以 attend 到人体流 token，$Q_H$ 不能看到交互流，于是「人→物体」的信息流单向贯通（用人体姿态作为物体放置的线索），同时**完整保住 PromptHMR 的原始输出与先验**。消融（Tab. A.9）显示：冻结+残差 token 优于全量解冻（F1 46.9 vs 44.6/45.3）。
3. **距离场用 Laplace 逐顶点异方差 + 右删失**：$b_i$ 自动降权「图像无法确定距离」的顶点；超过 $d_{max}=15$ cm 的距离只保留「超过」的似然，避免为不可能的远端距离建模。

> 名词校正：ontology 把 representation 记作 `implicit-sdf`，但 Crumble 实际表示是**定义在固定 4096 个 SMPL-X 顶点上的无符号距离场（逐顶点 Laplace 参数）**，不是连续隐式 SDF；有符号内外判定完全交给 VolumetricSMPL 的穿透损失。引用时不要说成 neural implicit SDF。

### 1.3 信息流 / 架构图

```
                        ┌──── 标注期（一次性，1.06M 帧）──────────────────────────┐
  HOIGen-1M 中段帧 ──► VLM(交互对) ──► SAM 3(mask) ──► Sapiens2(手关键点)
                            │                              │
                            ├──► MoGe-2 ──► (D, K, P) ◄────┘
                            │            │
                            ├──► NLF ──► 人体 mesh ──► WiLoR 手 ──► 缝合 SMPL-X
                            │            │                                │
                            │            └─光栅化→可见顶点→采样 D→反投影─┤
                            │                                             ▼
                            └──► SAM 3D ──► 物体 mesh（已在 P 帧）      Procrustes(s,R,t)
                                              │                             │
                                              └────────► HOIGen1M-3D ◄──────┘
                                                         1.45M 对 / 726k 图
                        └────────────────────────────────────────────────────────┘
                                          │ 监督（L1 / smooth-L1）
                                          ▼
  ┌───────────────────── 推理期（单次前向）─────────────────────────────────────┐
  │  图像 ──► DINOv2（冻结）──► 视觉 token                                       │
  │  人体提示 B_H,S_H ──► box/mask 编码 ──► Q_H ──► 冻结 PromptHMR ──► Ĥ_base    │
  │  物体提示 B_O,S_O ──► box/mask 编码 ──┐                                     │
  │  canonical mesh ──► BPS(1024 基点) ──► z_O(1024) ──┤                        │
  │                                                    ▼                        │
  │                                            Q_I（交互流，可训练）              │
  │          ┌───────────────┬───────────────┬─────────┴────────┬──────────────┐│
  │          ▼               ▼               ▼                  ▼              │
  │      R_O, τ_O, s_O   距离场 (μ,b)₄₀₉₆   pose 残差 h_res   手部 6D 旋转      │
  │          │               │               │                  │              │
  │          │        [与几何做一致性]   f_θ + W·h_res(零初始化)  │              │
  │          └───────► t_O = R_torso τ_O + j_0 ◄───────────────┘              │
  │                        （torso 帧 = Kabsch 拟合 11 个躯干关节）              │
  │  输出： Ĥ（SMPL-X 全身+手）, Ô（6DOF+scale）, 𝒟̂（4096 顶点 Laplace 场）       │
  └───────────────────────────────────────────────────────────────────────────┘
```

---

## 2 · 数学核心

📌 **Napkin Formula**：**几何对齐用闭式 Procrustes（把人体搬进点图帧），交互监督用删失 Laplace NLL（让 $b_i$ 自己学会"我不知道"），再把距离场反向钉回网格（stop-grad 一致性）。**

$$(s^*,\mathbf{R}^*,\mathbf{t}^*)=\arg\min_{s,\mathbf{R},\mathbf{t}}\sum_{i=1}^{N}\left\|s\mathbf{R}\mathbf{v}_i+\mathbf{t}-\mathbf{p}_i\right\|_2^2$$

### 2.1 目标一：共享 3D 帧（数据侧）

- **目标**：把独立重建的人体 $\mathcal{M}_H$ 与物体 $\mathcal{M}_O$ 放进同一个度量 3D 帧。
- **公式**：上式中的对应点由下式构造：$\mathbf{p}_i = d_i \mathbf{K}^{-1}[u_i,v_i,1]^\top$，其中 $(u_i,v_i)$ 是可见顶点 $\mathbf{v}_i$ 的光栅化投影，$d_i$ 是从 MoGe-2 深度图 $D$ 在人体 mask 内做 mask-aware 双线性插值采到的深度。
- **变量**：$s$ 全局尺度、$\mathbf{R}$ 旋转、$\mathbf{t}$ 平移；$N$ 为通过 mask 与深度不连续剔除后的可见顶点数（论文另剔除 3×3 邻域平均 3D 距离最大的 5% 像素）。
- **直觉**：物体 mesh 由 SAM 3D 条件于点图 $P$ 生成，**已在 P 帧**；人体 mesh 的绝对深度不可信但 2D 轮廓可信，于是"像素处深度"就是它应处的 3D 位置。闭式求解、不用 RANSAC、等权；若剩下不足 30 对则保留未对齐结果交由过滤步骤裁决。
- **实现细节**：SMPL-X 没有全局尺度，因此实践上**保留 NLF 人体、对物体施加逆变换**，等价于在人体的度量尺度下得到相对配置。

### 2.2 目标二：人-物距离场（模型侧）

- **定义**：对固定 4096 个（模板最远点采样得到的）SMPL-X 顶点 $\{\mathbf{v}_i\}$，$d_i = \min_{\mathbf{p}\in\mathcal{M}_O}\lVert \mathbf{v}_i-\mathbf{p}\rVert_2$；接触标签 $c_i=\mathbb{1}[d_i\le\delta]$，$\delta=5$ cm。距离头输出每条顶点的 Laplace 分布 $(\mu_i,b_i)$，$b_i=b_{min}+\mathrm{softplus}(\cdot)$，$b_{min}=2$ mm（界住 $1/b_i$ 权重）；$d_{max}=15$ cm 右删失。

$$\mathcal{L}_{\mathrm{dist}}=\frac{1}{N}\sum_{i=1}^{N}\begin{cases}\dfrac{|d_i-\mu_i|}{b_i}+\log 2b_i,& d_i<d_{\max},\\ -\log P(d\ge d_{\max}\mid \mu_i,b_i),& d_i\ge d_{\max}\end{cases}$$

- **直觉**：这是异方差回归的 Rao-Blackwell 化版本 —— $b_i$ 大 = 该顶点距离图像定不了，梯度自动变小；$\log$ 项防止 $b_i\to\infty$。删失分支只要求"确实超过 15 cm"。实现上把 $\log 2b_i$ 换成 $\log(b_i/b_{min})$（只差常数，梯度相同，但保证损失非负以配合不确定度加权）。

### 2.3 目标三：把距离场钉回几何（一致性，本文的招牌）

$$\mathcal{L}_{\mathrm{cons}}=\frac{1}{N}\sum_{i=1}^{N}\frac{1}{\mathrm{sg}(b_{i})}\begin{cases}|\tilde{d}_i-\mathrm{sg}(\mu_i)|,& \mathrm{sg}(\mu_i)<d_{\max},\\ \max(0,\,d_{\max}-\tilde{d}_i),& \text{otherwise}\end{cases}$$

- $\tilde d_i$：**预测网格**上顶点 $\hat{\mathbf{v}}_i$ 到**预测物体** $\hat{\mathcal{M}}_O$ 的距离；$\mathrm{sg}(\cdot)$ 为 stop-gradient。
- **为什么必须 stop-grad**：否则距离 token 会通过"漂向几何的误差"或"把 $b_i$ 吹大"来降损失，一致性就退化成自欺。停梯度后，梯度只流向几何 —— 这正是把 test-time optimization 的约束力搬进训练的关键。训练第 1k 步后才开启，给距离 token 先学伪标签的时间。

### 2.4 目标四：接触监督与穿透

接触损失（类别平衡 BCE，$T=1$ cm 的软接触 $\tilde p_i=\sigma((\delta-\tilde d_i)/T)$，正负样本在**整 batch** 上聚合，故几乎不会空）：

$$\mathcal{L}_{\mathrm{contact}}=-\frac{1}{2|\mathcal{C}^{+}|}\sum_{i\in\mathcal{C}^{+}}\log\tilde{p}_i-\frac{1}{2|\mathcal{C}^{-}|}\sum_{i\in\mathcal{C}^{-}}\log(1-\tilde{p}_i)$$

穿透损失（$e(\mathbf{p})=\max(0,-\phi_H(\mathbf{p})-\epsilon)$，$\epsilon=5$ mm；只取每集合里最严重的前 $k=512$ 个点，避免均值稀释）：

$$\mathcal{L}_{\mathrm{pen}}=\frac{\alpha}{k}\sum_{\mathbf{p}\in \mathrm{top}_k(\mathcal{P}_s)} e(\mathbf{p})+\frac{1-\alpha}{k}\sum_{\mathbf{p}\in \mathrm{top}_k(\mathcal{P}_v)} e(\mathbf{p}),\quad \alpha=0.2$$

- $\phi_H$ 来自 **VolumetricSMPL** 的 body SDF；$\mathcal{P}_s$ 为物体表面点、$\mathcal{P}_v$ 为物体**体积内**点（捕捉"人体部位陷进物体"这种表面点看不见的情况）。体积点用「绕数 >0.5 或 32 条随机射线全部命中」来筛，以处理 SAM 3D 的空心双层壳。

总目标用学习的同方差不确定度平衡，穿透项固定权重（因为 hinges 一旦无穿透就恒为 0，学出来的权重会发散）：

$$\mathcal{L}=\sum_{g\in\{\mathrm{H},\mathrm{O}\}}\big(e^{-\eta_g}\mathcal{L}_g+\eta_g\big)+\lambda_{\mathrm{pen}}\mathcal{L}_{\mathrm{pen}},\qquad \lambda_{\mathrm{pen}}=1.20$$

### 2.5 物体位姿的参数化

- 6D 旋转 → Gram-Schmidt → $\hat R_O\in SO(3)$；$\log\hat s_O$；$\hat{\boldsymbol{\tau}}_O$ 为**躯干相对平移**，$\hat{\mathbf{t}}_O=\mathbf{R}_{torso}\hat{\boldsymbol{\tau}}_O+\mathbf{j}_0$（$\mathbf{j}_0$ 骨盆位置，$\mathbf{R}_{torso}$ 由 rest-pose 与 posed SMPL-X 的 11 个骨盆/髋/脊柱/颈/锁骨/肩关节做无尺度 Kabsch 拟合得到）。
- **为什么这样参数化**：显式回避单目人体深度的歧义；躯干帧比 SMPL-X 全局朝向更贴合可见上半身。
- 训练期还有一个补偿：目标 $\boldsymbol{\tau}_O,s_O$ 要乘以 $\hat{\mathcal{H}}$ 与 $\mathcal{H}$ 的**尺寸比**（rest-pose 顶点到均值的 RMS 距离之比），因为伪标签人体的 shape 来自 NLF、Crumble 人体的 shape 来自冻结 PromptHMR；比值 >1.6 或 &lt;1/1.6 视为失败拟合并置 1。

---

## 3 · 带数字走一遍（玩具设定）

> 以下为**教学用玩具数值**，用于说明机制，不是论文报告值。

**(A) Procrustes 对齐 + 尺度过滤（联动 Tab. A.3 的 `[0.3, 3] m` 判据）**

设点图帧中人体有 3 个可见顶点，真实场景点为

$\mathbf{p}_1=(0,0,2.0)$、$\mathbf{p}_2=(0.5,0,2.0)$、$\mathbf{p}_3=(0,0.5,2.0)$ （单位 m）。

NLF 报出的顶点为 $\mathbf{v}_1=(0,0,0)$、$\mathbf{v}_2=(0.4,0,0)$、$\mathbf{v}_3=(0,0.4,0)$。则 $s^*=1.25$、$\mathbf{R}^*=\mathbf{I}$、$\mathbf{t}^*=(0,0,2.0)$，残差为 0。

- 正常情况：人体中位高度 1.6 m → 对齐后 1.6 m，落在 [0.3, 3] 内，通过。
- **深度高估 20%**（$d_i$ 全部 ×1.2）：$s^*\approx 1.5$ → 1.6 m × 1.5/1.25 ≈ 1.92 m，仍通过，但物体相对人的距离被压缩。
- **近景/特写导致深度约 2 倍过大**：$s^*\approx 2.5\to$ 人体最大跨度 >3 m → 被 Step 5a 丢弃。论文报告：被该判据丢弃的 2.0% 候选中，**96% 是超过 3 m**，且「多数是填满画面的近景，其深度约是真实值的两倍」—— 玩具推导与该实测描述一致。

**(B) 删失 Laplace NLL 的"自信度"行为**（单位 cm，$b_{min}=0.2$，$d_{max}=15$）

| 情况 | $d_i$ | $\mu_i$ | $b_i$ | $|d-\mu|/b+\log(b/b_{min})$ | 说明 |
|---|---|---|---|---|---|
| 拟合良好 | 3.0 | 3.0 | 0.2 | $0+0=0$ | 完美 |
| 误差 3 cm，自信 | 3.0 | 6.0 | 0.2 | $15+0=15$ | 惩罚重 |
| 误差 3 cm，不自信 | 3.0 | 6.0 | 3.0 | $1+\log 15=3.7$ | $b$ 学会"我看不清" |
| 拟合良好但不自信 | 3.0 | 3.0 | 3.0 | $0.033+2.7=2.73$ | $\log$ 项反制 $b$ 膨胀 |
| 删失分支 | 20.0 | 12.0 | 0.5 | $-\log P(d\ge 15)=(15-12)/0.5=6$ | 只罚"没超过"的部分 |

结论：只有当"误差小 **且** $b$ 小"才接近 0；这解释了为什么 TAB. A.7 里去掉距离头会同时拖垮物体误差与接触 F1（45.6/45.8 vs 45.1）。

**(C) 一致性损失的梯度方向**：若预测网格给出 $\tilde d_i=8$ cm 而距离场 $\mu_i=3$ cm（$b_i=0.5$），则 $\mathcal{L}_{cons}$ 对该顶点贡献 $|8-3|/0.5=10$，梯度只推向几何（因为 $\mu_i,b_i$ 被 stop-grad），把顶点拉回 3 cm 附近 —— 而距离 token 不会顺势漂向 8 cm。若去掉一致性（Tab. A.7 第 2 行）：CD_o 26.97→27.26、F1 47.4→46.1、Col. 1.86→2.23。

---

## 4 · 工程视角

**逐图前向时延（论文明确报告，附录 B.6）**

| 设置 | 数值（论文原文） |
|---|---|
| 硬件 | RTX 5000 Ada GPU |
| Crumble 前向，batch=32，fp32 | **52 ms / 图** |
| Crumble 前向，batch=32，fp16 混合精度 | **14 ms / 图** |
| Crumble 前向，单图，fp32 / fp16 | **72 ms / 41 ms** |
| 参照 InteractVLM（VLM 用 bf16） | **约 18 s / 图**（同 GPU） |
| 外部 SAM 3D 物体 mesh 输入 | **平均约 +5 s / 物体**（同 GPU） |

**工程读数（由此表直接可推的）**：

- Crumble 本体单图 14–41 ms 量级，相对 InteractVLM 的 ~18 s 快 3 个数量级；但**端到端瓶颈完全在物体 mesh 生成（SAM 3D ≈ 5 s/物体）**，即 Crumble 只占端到端时延的不到 2%。"不带初始化的前馈"≠"不带外部基础模型"。
- fp16 相对 fp32 在 batch=32 下提速约 3.7×（52→14 ms）；单图从 72→41 ms，说明 batch 化收益主要体现在 kernel 占用率。
- SAM 3D 侧配置：两阶段采样步数 **15 / 10**，不用蒸馏、不做 layout 后处理与纹理烘焙，固定随机种子（A.4）。

**训练成本（论文明确报告，B.5）**：4× H100、**10k 步 / 22 小时**、有效 batch **1024 pairs**（每卡 128 pairs × 2 步梯度累积）；AdamW（β=(0.9,0.95)、weight decay $10^{-4}$、峰值 lr $2\times10^{-4}$）、warmup-stable-decay；混合精度；EMA 0.9995（400 步后开始）；一致性损失第 1k 步后开启；验证集为 9k pairs。输入尺寸：图像 **532×532**、mask **152×152**（测试时以 1.2× 人+物联合外接范围的方形窗口）。

**内存 / 显存 / 参数量**：**论文未报告**（未给出 Crumble 或交互流的参数量，也未给出峰值显存占用）。可确认的只有：交互流是唯一可训练部分，PromptHMR 图像/提示编码器与人体流全部冻结（因此不需要其梯度与优化器状态 —— 消融 A.9 也把"解冻后训练更慢"列为不采用的理由之一）。

**标注流水线成本**：对 1.06M 源帧运行 VLM 批量推理 + 5 个 3D 模型；**逐帧成本与总 GPU 小时数论文未报告**（致谢仅提到 IDRIS HPC 配额与 Google Cloud Platform credits）。

**其他部署约束（来自方法本身）**：推理需要人体框/物体框 + mask 作为视觉提示（`B_H,S_H,B_O,S_O`），因此不能直接接入无提示的全图端到端流程；且需要物体 canonical mesh（BPS 采样 16,384 点、$K=1024$ 基点、3072→1024 线性投影）。

---

## 5 · 数据与评测

### 5.1 训练数据：HOIGen1M-3D

- **来源**：HOIGen-1M（作者的 1.06M clip 版本，源自 Panda-70M、ViSR、Mixkit/Pixabay/Pexels）。每 clip 取**中段帧** → 100 万张 in-the-wild 图像。
- **规模**：**1.45M（1,451,164）对**、**726k（725,502）张图像**，平均每图约 2 对；**24 个物体大类、3,466 个不同物体名**；1,923 种交互关系，其中 hold（39%）+ wear（29%）覆盖约三分之二；22 种动词覆盖约 90% 的 pair。
- **过滤漏斗（Tab. A.2）**：VLM 给出 2,108,684 个人体检测 → 其中 754,834 不交互 → **2,078,931 对候选（951,636 图）**；逐阶段丢弃后剩 1,451,164 对 / 725,502 图，即 **丢弃 30.2% 的对、23.8% 的图**。关键阈值（Tab. A.3）：物体 mask 面积 &lt;100 px、mask/box &lt;0.05、无有效深度占比 >0.3、人-物深度范围（10–90 分位）差不 >1 m、躯干关键点 &lt;2、手脸外关键点 &lt;2、投影 mesh-human IoU &lt;0.2、shape 参数 $|\beta_0|>10$ 或 $|\beta_1|>5$、对齐后人体最大跨度 ∉ [0.3, 3] m、物体投影 IoU &lt;0.1、mask 覆盖 &lt;0.2、物体到人体表面距离第 2 百分位 >0.35 m。
- **去重（Tab. A.1 / Fig. A.2）**：用 SSCD 描述子对 Open3DHOI（2,560 图）、DAMON（5,169）、3DIR（5,001）、BEHAVE（63,604）的图像（含训练集；BEHAVE 含 4 个 Kinect 视角）检索最近邻，阈值取 **0.35**（比 DINOv2 的 0.45、[100] 的 0.5 更保守），人工核查相似对；发现 7 张评测图与 HOIGen-1M 共片源，删除 **25 个 clip（来自 10 个视频）**，删除后无评测图存在同片源邻居。
- **元数据**：VLM 生成的文本描述、物体类别、交互关系**未在本工作中使用**，将随数据集发布。

### 5.2 评测设置

**基线口径（关键，容易误读）**：Open3DHOI 上所有指标由 LEXIS 论文的 Tab. 1 统一提供；对 Open3DHOI，**所有基线共用 SAM 3D 重建的物体 mesh（不用其 pose）**；表格按「是否需要初始化 + 是否 test-time 优化」分块，灰底行为需初始化者（除 InteractVLM 用 ICP 物体位姿外，均以「CameraHMR + SAM 3D」为初始化）。

**Open3DHOI（in-the-wild，2,560 图）**：预测人体做**仅人体**的相似变换对齐（"human-only alignment"）后再算指标，因为 GT 物体与 SAM 3D mesh 不共享顶点；该对齐会把人体误差（如全局朝向错）转移到物体指标上。指标：human/object Chamfer（$CD_h$、$CD_o$，cm，各 10k 表面点）、body contact F1@5cm（%，按 CONTHO 口径分别在"有预测接触"/"有 GT 接触"的图像集上平均 P/R 再取 F1）、collision（%，10k 人体点用射线奇偶测试落在物体内的比例）。**GT 自身的 collision 为 2.6%**。

**BEHAVE（in-lab）**：使用官方 train-test split 与原始物体模板；因为预测与 GT 物体共顶点，采用标准协议「人+物联合相似变换」，且先把 SMPL-X 转成 SMPL-H。

**DAMON / 3DIR 稠密接触探测**：同一 2 层 MLP 探针（hidden 2048、ReLU、dropout 0.3 + 输入特征 dropout 0.2），不同冻结骨干（Crumble 的 distance token / DINOv2-L / PromptHMR SMPL decoder token 拼接）；训练损失为 BCE + 2× 软 Dice（逐图计算）、BCE 目标 label smoothing 0.5；60 epoch、AdamW lr $3\times10^{-4}$、wd $10^{-4}$、batch 256、cosine 衰减、10% 训练图做验证选 epoch。Crumble 分支需给人体框与物体框/mask，且**在 DAMON/3DIR 上把物体编码替换为 HOIGen1M-3D 训练集的均值编码**（因为这些数据集按物体标注接触）。DAMON 图像可能含多物体，按多示例学习口径：同一 MLP 打分每对，图像级预测取逐顶点最大值。

### 5.3 结果（数字逐字来自全文）

**Open3DHOI（Tab. 2）**

| 方法 | 需初始化 | 需 test-time 优化 | $CD_h$↓ | $CD_o$↓ | F1@5cm↑ | Col.↓ |
|---|---|---|---|---|---|---|
| InteractVLM | ✓ | ✓ | 7.20 | 38.20 | 37.2 | 5.4 |
| HOI-Gaussian | ✓ | ✓ | 7.28 | 32.02 | 15.1 | 6.1 |
| InteractVLM++ | ✓ | ✓ | 7.20 | 30.11 | 39.4 | 4.7 |
| LEXIS-Flow*（+SDEdit） | ✓ | ✓ | 7.05 | 22.96 | 45.1 | 4.1 |
| HDM | ✗ | ✗ | 13.50 | 49.38 | 14.1 | 8.9 |
| CameraHMR + SAM 3D | ✗ | ✗ | 7.20 | 37.30 | 18.2 | 5.1 |
| LEXIS-Flow | ✗ | ✗ | 8.85 | 35.01 | 21.1 | 6.0 |
| **Crumble** | ✗ | ✗ | **6.53** | 26.97 | **47.4** | **1.9** |

论文措辞：接触 F1 相对此前最优的无初始化方法 LEXIS-Flow「超过两倍」（21.1 vs 47.4）；只有 LEXIS-Flow* 的物体误差更低，低 **4.0 cm**（26.97 vs 22.96）。注意 **LEXIS-Flow 代码未公开**，其数字直接取自原论文，因此无法纳入定性对比。

**感知实验（附录 C.6）**：510 个样本、每样本 3 位评审、多数票；64 位参与者、**3.4k 有效投票**（3,420 票，7 人未通过同位视频注意力检查被剔除其 420 票）。结果：**75%** 的样本偏好 Crumble 胜过 InteractVLM++；与 GT 对比时被评为"更好或不可区分"的占 **56%**（逐图：GT 更好 43.9%、Same 17.8%、Crumble 更好 38.2%）。

**BEHAVE（Tab. 3）**

| 方法 | 在 BEHAVE 训练 | $CD_h$↓ | $CD_o$↓ |
|---|---|---|---|
| PHOSA | ✗ | 12.17 | 26.62 |
| HDM | ✓ | 11.61 | 11.35 |
| CHORE | ✓ | 5.55 | 10.02 |
| StackFLOW | ✓ | 4.33 | 8.87 |
| ScoreHOI | ✓ | 4.85 | 7.86 |
| LEXIS-Flow | ✓ | 3.90 | 7.60 |
| Crumble（zero-shot） | ✗ | 5.10 | 15.22 |
| Crumble（scratch） | ✓ | 3.94 | 7.75 |
| **Crumble（pretrained）** | ✓ | **3.81** | **6.97** |

三点读法：(1) **从零训练就已与最好方法持平**（3.94/7.75），验证架构；(2) 预训练带来增益（→3.81/6.97）；(3) **零样本明显不行**，论文自陈这与 BEHAVE 与所有 in-the-wild 数据（含 HOIGen1M-3D）分布距离极大一致（Fig. A.3 的 $KD_{DINOv2}$ 矩阵）。BEHAVE 微调：2k 步、去掉穿透损失、额外解冻 PromptHMR 的 shape head（因为 BEHAVE 提供受试者体型）。

**稠密接触（Tab. 4，DAMON test / 3DIR test）**

| 方法 | DAMON F1 | Prec. | Rec. | Geo. d. | 3DIR F1 | Prec. | Rec. | Geo. d. |
|---|---|---|---|---|---|---|---|---|
| DECO | 55.0 | 65.0 | 57.0 | 21.32 | 69.0 | 70.0 | 72.0 | 15.25 |
| LEMON (DGCNN) | – | – | – | – | 78.0 | 78.0 | 82.0 | 7.55 |
| InteractVLM | 70.3 | 67.9 | 78.9 | 11.80 | 78.4 | 82.5 | 76.3 | 6.73 |
| PromptHMR (probe) | 63.7 | 63.6 | 73.6 | 21.55 | 69.4 | 64.9 | 80.0 | 23.00 |
| DINOv2 (probe) | 68.3 | 67.0 | 76.6 | 15.12 | 78.0 | 77.8 | 81.6 | 11.38 |
| **Crumble (probe)** | **70.8** | 69.4 | 79.4 | **11.03** | **80.4** | 82.6 | 82.1 | **3.69** |

DINOv2 / PromptHMR 探针对照说明增益确实来自「HOIGen1M-3D 预训练 + 交互流目标」，而不是探针或数据本身。

**消融（Tab. 5 / Tab. A.7，Open3DHOI）**

| 变体 | $CD_h$ | $CD_o$ | F1 | Col. |
|---|---|---|---|---|
| Crumble | 6.53 | 26.97 | 47.4 | 1.86 |
| w/o $\mathcal{L}_{pen}$ | 6.55 | 26.98 | 46.9 | 2.09 |
| w/o $\mathcal{L}_{cons}$（带 pen：6.65 / 27.26 / 46.1 / 2.23） | 6.60 | 27.75 | 45.1 | 2.41 |
| w/o distance head（带 pen：6.65 / 27.54 / 45.8 / 2.34） | 6.66 | 27.65 | 45.6 | 2.45 |
| w/o $\mathcal{L}_{contact}$（无 pen，无 cons） | 6.51 | 27.16 | 44.8 | 1.66 |

**其他带数字的结论**：伪标签本身在 Open3DHOI 上的质量 $CD_h$ 7.3 / $CD_o$ 37.5 cm（对齐后），训练后的 Crumble 反而更好（6.5 / 27.0）——"模型超过了自己的老师"（Tab. A.4）。物体 BPS 编码替换为均值 / 全零（Tab. A.10）：$CD_o$ 26.97→33.86 / 37.28，F1 47.4→40.1 / 33.7。数据规模（Fig. 5）：101k 未过滤 → 过滤为 66k（5%）两项指标同时改善 → 144k（10%）→ 全量 1.45M 持续提升。多种子（D.1，无 pen 变体）：$CD_h$ std 0.02 cm、$CD_o$ 0.08 cm、F1 0.3、Col. 0.03。距离场与网格自洽（D.7）：$\mu_i$ 与 $\tilde d_i$ 的 Spearman 0.79；接触概率分离预测接触顶点的 AUROC 0.946；对 GT 接触的 AUROC 0.916，高于预测网格距离的 0.888。

---

## 6 · 能力与失败模式

### 能做

- **单图、无初始化、无 test-time optimization** 地一次前向给出：SMPL-X 全身（含手指，不含表情）、物体 6DOF + 尺度、4096 顶点上的逐顶点距离分布。
- 物体 mesh 作为**几何提示**被真正使用（Tab. A.10 证明不是当成单纯模板去摆位）。
- **特征可迁移**：冻结特征 + 2 层 MLP 探针 → DAMON 70.8 F1、3DIR 80.4 F1，超过所有专用模型，且 3DIR 测地误差 3.69 cm 大幅领先。
- 场景拼装（B.7）：支持单人多物体（平均 shape/骨盆、关节旋转取 chordal mean、物体随该对的 torso 帧移动）与多人共享物体（mask IoU>0.5，取均值后再把人搬回），定性示例在 HICO-DET 测试图上。

### 不能做 / 失败模式（都有论文证据）

1. **大物体**：物体误差随物体尺寸上升（按类别 Spearman 0.63，按图 0.42）；最大 1/5 的物体贡献总 $CD_o$ 的 **29%**；大物体碰撞 4.9% vs 最小 1/5 的 0.06%，接触 F1 35.5 vs 64.6（Tab. A.11）。坐/躺在大物体（床、长凳）上时人-物互穿（Fig. A.11）。
2. **近景 / 人体可见部分少**：身体可能"塌陷"，物体飘离手部；数据侧也系统性把这类样本过滤掉了（躯干关键点 &lt;2 直接丢弃 close-up crop），所以模型从未见过它们 → **OOD 结构性缺失**。
3. **罕见姿态与极端视角**混淆；并且存在**向高频交互的偏置**：站在自行车旁的人被判成"骑车"（Fig. A.11 中例）。
4. **薄物体**（滑板、冲浪板）位置错；**半透明/镂空物体**（网球拍）错位可追溯到伪标签本身（深度穿过网球线落在拍与背景之间，Fig. A.6 Depth 行）。
5. **无 signed 距离意识**：$d_i$ 无符号，不知道顶点在物体内还是外；内外判定完全依赖穿透损失（$\phi_H$ 只在训练期查询）。
6. **物体误差天花板受 SAM 3D 限制**：推理必需物体 mesh，若换成均值/零编码 $CD_o$ 直接涨 7–10 cm（Tab. A.10）。
7. **无联合多实例建模**：每次前向只处理一对；merge 只是平均/chordal mean 的工程拼装，论文明确说此合并只服务定性展示，定量结果全是 per-pair。
8. **实验室域泛化差**：BEHAVE 零样本 5.10 / 15.22，明显落后于在该域训练的方法（自陈原因是 BEHAVE 与所有 in-the-wild 数据集距离极大）。
9. **对提示质量的依赖**：评测直接使用给定的人/物 mask 与框；而 Open3DHOI 自身 GT 有至少 **3.4%** 样本存在错误/不精确 mask（200 个投影最不一致样本中：17 人体 + 24 物体 mask 覆盖了错误实例；42 人体 + 6 物体 mask 不精确/不完整）。

### 隐含假设 (Hidden Assumptions)

- **假设 1：单目度量深度 $D$ 可信。** 整套伪标注以 MoGe-2 的点图为共享参考帧；一旦深度错（近景约 2 倍偏大），对齐尺度 $s^*$ 就错，最后只能靠「人体跨度 ∈ [0.3, 3] m」这种粗筛兜底，而筛不掉的会以**小误差**留在训练集里。伪标签误差归因（A.7，200 对人工检查）：**深度-HMR 不一致 41%**、SAM 3D 29%、点图本身 22%、NLF 姿态 5%、VLM 检测 3%。这意味着 **手-物接触这种 &lt;10 cm 级细节的监督信号先天被污染**。
- **假设 2：物体 mesh 在推理时可得且基本正确。** 未在论文中被质疑，但它是全系统的前提，且是时延主导项（~5 s/物体）。
- **假设 3：单张图的人类深度由 PromptHMR 定，物体相对它摆。** 物体平移是躯干相对的，因此人体深度错误会整体平移物体；仅在训练期用尺寸比（rest-pose RMD 之比，clip 到 1.6）缓解 NLF 与 PromptHMR **体型不一致**导致的偏移。
- **假设 4：距离场定义在固定的 4096 个模板顶点上**（最远点采样），与网格三角化解耦 —— 好处是探针可直接迁移到 SMPL 顶点，代价是空间分辨率由这 4096 个点决定，且"距离"是顶点到 mesh 的无符号最近距离，不含法向/有符号信息。
- **假设 5：交互是逐对的。** 多人体、同一人体多物体之间的相互约束（如两只手都拿同一物体、多人共享物体）在模型层面不存在。
- **假设 6：canonical mesh 可归一化进单位球由 BPS 线性编码。** 物体尺寸信息**只**通过 $\log\hat s_O$ 承载；BPS 是 1024 个固定基点的偏移，形状表达的细粒度受限于此。
- **假设 7：用同方差不确定度加权可替代穿透项的自适应权重。** 论文自己说明这个选择：hinge 一旦无穿透就恒 0，学出的 $\eta$ 会无界增长，所以 $\lambda_{pen}$ 必须固定。

---

## 7 · 与相关工作对比

| 维度 | 优化类（PHOSA、PICO-fit、CHORE、HOI-Gaussian、TeHOR、InteractVLM） | 前馈类（CONTHO、HOI-TG、StackFLOW、ScoreHOI、LEXIS-Flow） | **Crumble** |
|---|---|---|---|
| 推理成本 | 逐图拟合，昂贵 | 单次前向（部分带后期优化/扩散引导） | 单次前向（14–41 ms，RTX 5000 Ada） |
| 初始化依赖 | 需要 | 一般不需要（LEXIS-Flow* 变体需要） | 不需要 |
| 训练数据 | 多为实验室/合成 | 实验室（BEHAVE/InterCap）或程序化合成（ProciGen）；LEXIS-Flow 无 in-the-wild 3D 交互监督 | **1.45M 自动伪标注 in-the-wild**（HOIGen1M-3D） |
| 物体表示 | 检索模板 / 3DGS / 固定收集 | 多为模板/检索 | 由 SAM 3D 从图像给出，再 BPS 编码为几何提示 |
| 接触/交互监督位置 | 推理期约束（优化/引导采样） | 部分为接触预测或流匹配引导 | **训练期一致化**（$\mathcal{L}_{cons}$ + stop-grad）+ 逐顶点 Laplace 距离场 + top-k 穿透 |
| Open3DHOI 接触 F1 | 37.2–39.4（需初始化） | 21.1（无初始化最佳）；45.1（需初始化 + SDEdit） | **47.4**（无初始化） |
| 迁移接触估计 | 无（InteractVLM 专用） | 无（LEXIS-Flow 代码未公开） | 冻结特征探针 DAMON 70.8 / 3DIR 80.4 |

其他参照：数据规模上，HOIGen1M-3D 对比实验室数据（BEHAVE 20 物体、InterCap 10 物体、CHAIRS 81 物体最多、HODome 23、IMHD 10）、半人工 in-the-wild（WildHOI 8 物体类、Open3DHOI 2.5k 图仅测试集、无训练划分）；"大规模噪声监督"的传统在视觉社区已有先例（CLIP、HowTo100M、DC12M、Depth Anything），本文把它搬到 3D HOI。

**面试 Tip（被问到怎么答）**：如果被问「它跟 LEXIS-Flow / InteractVLM 到底差在哪，凭什么说 SOTA」，标准答法是**先切分评测条件**：Tab. 2 把方法分成"需初始化+需优化"和"无初始化"两块，Crumble 在**无初始化无优化**这一格里全指标第一（$CD_h$ 6.53、$CD_o$ 26.97、F1 47.4、Col. 1.9），只有在**允许用 CameraHMR+SAM 3D 初始化再做 SDEdit 采样**的 LEXIS-Flow* 上物体误差输了 4.0 cm；而它自己的 F1（45.1）其实仍低于 Crumble。另外一定要补一句：LEXIS-Flow 的代码没有公开，它的数字是从原论文抄的，无法复跑 —— 这也是为什么 Crumble 只与 InteractVLM++ 做定性/感知对比。

---

## 8 · GitHub-validated pitfalls（atlas 联动，2026-12-29）

**仓库信号核查（诚实声明）**：全文只给出项目主页 `crumble.abenetatos.com` 与「Our data, code, and models will be publicly released」的承诺；**正文中没有 Crumble 的 github.com 链接**（唯一出现的 `github.com/saidwivedi/InteractVLM/.../FIX.md` 属于参考文献 [19]，是 InteractVLM 的勘误说明，不是本文 repo）。因此**无法做 community issue 级验证**，以下 3 条 pitfall 由 §6 的失败模式 + 方法约束**推导**，标注为未经验证。

### Pitfall 1 ·「前馈」不等于「无外部 3D 依赖」：SAM 3D 是硬前置
- **机制来源**：§6 失败模式 6 + Tab. A.10（物体编码换成均值/零后 $CD_o$ 26.97→33.86 / 37.28、F1 47.4→40.1 / 33.7）。
- **方法约束**：模型输入契约里显式包含 canonical 物体 mesh（Eq. 3 的 $\bar{\mathcal{M}}_O$），评测时统一由 SAM 3D 提供，且**只取 shape、不用其 pose**。
- **工程后果**：端到端时延由 SAM 3D 的 ~5 s/物体主导（B.6），而 Crumble 本体 14–41 ms；且 SAM 3D 的物体误差（伪标签误差归因中占 29%）会直接沿用。若把项目页代码用于实时场景，必须先做「物体 mesh 缓存/检索模板」的分支，否则复现不出纸面 14 ms 的体感。

### Pitfall 2 · 数据侧「近景/儿童/无躯干」被系统性过滤 → 推理时结构性 OOD
- **机制来源**：§6 失败模式 2（近景时身体塌陷、物体飘离手部；论文 Fig. A.11 中左）。
- **方法约束**：过滤 Step 1 直接丢弃 VLM 标记的儿童（110,663 对）与极小框；Step 3 要求置信躯干关键点 ≥2（197,224 对，单条最狠的过滤器）、手脸外关键点 ≥2；Step 5a 丢弃对齐后人体跨度 ∉ [0.3, 3] m（其中 96% 超过 3 m，多为填满画面的近景、深度约 2 倍偏大）。
- **工程后果**：这些样本从未进入训练集，因此**不是模型"学错了"，而是"没学过"**。复现时若输入是手机近景/半身人像，应预期失败且**不要用微调硬救**（伪标签本身在该域就不可信）；正确做法是加前置裁剪或引入带深度不确定度的补数据。

### Pitfall 3 · 距离场是 unsigned 的，碰撞只能靠 top-k 穿透损失，去掉就翻车；且大物体必穿
- **机制来源**：§6 失败模式 1 与 5（大物体碰撞 4.9% vs 0.06%，最大 1/5 物体贡献 29% 的 $CD_o$）。
- **方法约束**：$d_i=\min\|\mathbf{v}_i-\mathbf{p}\|_2$ 无符号（论文明确写「do not tell whether a vertex lies inside or outside」）；$\mathcal{L}_{pen}$ 以 $\epsilon=5$ mm 容差、每集合 top-$k=512$ / 共 16,384 点计算，且因计算昂贵在**主表消融里被省掉**（Tab. 5 全部变体都 w/o $\mathcal{L}_{pen}$）。
- **工程后果**：(a) 任何「复现时为了省算力去掉 $\mathcal{L}_{pen}$」的做法会直接让 Col. 从 1.86 涨到 2.09 并把 F1 降 0.5，进而在大物体上恶化；(b) 由于 top-512 是**绝对点数**配额，物体越大表面点越稀，最严重穿透未必落进 top-k，观感上就是"坐在床上就穿模"；(c) 想修必须补 signed 场或按面积自适应配额，而不是简单调大 $\lambda_{pen}$。

### Pitfall 4（附带）· 探针复现的关键细节容易被漏掉
- **机制来源**：§5.3 与 C.5 的协议约束。
- **方法约束**：Crumble 探针在 DAMON/3DIR 上**必须把物体编码替换为 HOIGen1M-3D 训练集的均值编码**（这两个数据集的接触标注逐物体而非逐图）；DAMON 用**多示例学习的逐顶点最大值**聚合多物体 contact，且测试 mask 是用 SAM 3（以标注的接触物体名作提示）现算的，不是 GT；DAMON 接触还含脚-地面接触，而 3DIR 只标注与交互物体的接触。
- **工程后果**：若照抄代码但喂真实物体编码、或把 DAMON 每图单物体处理，探针分数无法复现 Tab. 4（70.8 / 80.4），会被误判成"探针迁移不成立"。

---

[← Back to Human-Object Interaction README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文（含附录 A–E）· 未在真机复现的数字标 `UNVERIFIED`；本文所有指标数字均逐字取自全文表格。§4 中 Crumble 参数量、峰值显存、伪标注流水线总成本原文未给出，已标「论文未报告」。§8 无官方 repo 链接可核，pitfalls 为机制推导，未经 issue 流验证。

[//]: # "<!-- source: https://arxiv.org/abs/2612.44439 -->"
