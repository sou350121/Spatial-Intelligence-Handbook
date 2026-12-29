[//]: # "<!-- ontology-5axis
problem: n/a
representation: n/a
sensor: n/a
paradigm: learned
time: incremental
ref: ../../cheat-sheet/ontology.md §5
-->"

# Geo-LoRA：几何感知的低秩子空间演化用于持续学习 (Geo-LoRA: Geometry-Aware Subspace Evolution for Low-Rank Adaptation in Continual Learning)

> **发布时间**：2026（GreenMM '26: Efficient Systems and AI for the Planet, November 10–14, 2026, Rio de Janeiro, Brazil；DOI 10.1145/3840750.3841444；arXiv:2608.26960）
> **论文 / 模型名**：Geo-LoRA
> **核心定位**：面向 rehearsal-free class-incremental learning（CIL）的 LoRA 适配器：它不新增任何 adapter 类型，只用三个**训练期投影几何正则**（SPP / ACSA / MCBO），约束共享支与任务特定支的低秩子空间如何跨任务演化；在 ViT-B/16（IN1K / IN21K）上于 ImageNet-R、ImageNet-A、VTAB、CUB200、OmniBenchmark、CIFAR-100 六个 benchmark 全面超过 CL-LoRA 等 baseline，推理时间几乎不变。
> **Ontology 轴**：problem = n/a · representation = n/a · sensor = n/a · paradigm = learned · time = incremental

先给痛点与结论：LoRA 在 CIL 中的问题在于低秩方向的演化过程没有几何控制（共享子空间跨任务漂移、深层任务适配器反复挤占历史方向）；论文的结论是：把 LoRA 的 $A$ 矩阵当作 Grassmann 流形上的子空间点，用投影算子（projector）度量**子空间层面**的演化和复用程度，比在参数层面加正则更有效。

---

## X-Ray 开场

在 rehearsal-free CIL 里冻结 ViT、只训 LoRA 已经流行，但现有方法要么每任务挂一个新 LoRA（参数线性增长），要么共享但只做参数级约束；于是浅层共享子空间会跨任务漂移，使旧类 prototype 与新特征错位，深层任务 LoRA 会反复占用已有方向，造成子空间拥挤（subspace crowding）。本文提出 **Geo-LoRA**：沿用 CL-LoRA 的 Dual-LoRA 结构（前 $l=6$ 个 block 共享、后 6 个 block 任务特定），但把两个分支都视为“会演化的低秩子空间”，用 SPP（连续 projector 的平方 chordal 距离）、ACSA（主方向对齐 + 残差方向软阈值）、MCBO（深度 block 的归一化投影重叠相对中位数软惩罚）三种训练期约束同时管理工作与稳定性。对 spatial AI 研究者的意义：这是一套**可直接套到任何 PEFT 持续适配流程上的几何度量与正则**（子空间漂移、主/残差分解、历史复用率），而且投影算子计算便宜、零推理开销。

---

## 📍 研究全景时间线

```
2017  LwF (Li & Hoiem)                  ── 蒸馏式 CIL 起点
2022  L2P (Wang et al., 2022b)          ── prompt pool，rehearsal-free PEFT-CIL
2022  DualPrompt (Wang et al., 2022a)   ── general/expert prompt 双分支
2023  CODA-Prompt (Smith et al., 2023)  ── 分解式注意力 prompt
2024  InfLoRA (Liang & Li, 2024)        ── LoRA 已有干扰问题被明确提出
2025  SD-LoRA (Wu et al., 2025)         ── 单支 LoRA 持续学习
2025  BiLoRA (Zhu et al., 2025) / ACMap (Fukuda et al., 2025) / SEMA (Wang et al., 2025)
2025  CL-LoRA (He et al., 2025)         ── Dual-LoRA：浅层共享 + 深层任务特定
2026  Geo-LoRA (本文)                    ── 不改结构，只加几何正则：
                                            SPP(漂移) + ACSA(主/残差) + MCBO(复用)
        │
        └─ 本文局限：未报告 λ/β/ε 与 τ_0；未报告显存/参数量具体数值；
           仍依赖任务特定分支（推理路由/任务 ID 协议未说明）；
           任务等分且类不重叠；只在图像分类 benchmark 上验，无具身/连续时序场景
```

---

## 1 · 核心架构 / 方法总览

### 1.1 系统/组件对比表

| 模块 | 输入 | 输出 | 训练与推理差异 |
|---|---|---|---|
| Dual-LoRA 共享支（浅层 block $i \le l$，$l=6$） | 前一层特征 $z_{i-1}^t$ | $f_\theta^i(z_{i-1}^t) + A_s^i B_s^i z_{i-1}^t$ | 训练：跨任务持续更新同一共享 LoRA；推理：直接前向，需保留 |
| Dual-LoRA 任务特定支（深层 block $i > l$） | 前一层特征 | $f_\theta^i(z_{i-1}^t) + A_t^i B_t^i z_{i-1}^t$ | 训练：每任务新建/更新 $A_t^i, B_t^i$；推理：产生该任务的 task-specific 表示（论文未说明任务选择方式） |
| SPP（Subspace Projection Preservation） | 任务 $t{-}1$ 与 $t$ 结束时的拼接共享上投影矩阵 $A_{t-1}\in\mathbb{R}^{d\times q_{t-1}}$、$A_t\in\mathbb{R}^{d\times q_t}$ | 平方 chordal 距离标量 $\mathcal{L}_{\mathrm{SPP}}$ | 仅训练；先做 thin-QR 再算 $P=QQ^\top$，推理不参与 |
| ACSA（Adaptive Core–Slack Alignment） | $A_{t-1}, A_t$ 的 reduced QR 基 $Q_{t-1}, Q_t$、秩 $r_{t-1}, r_t$、EMA 参考 $\tau_{t-1}$ | $\mathcal{L}_{\mathrm{core}}$、$\mathcal{L}_{\mathrm{slack}}$、加权后的 $\mathcal{L}_{\mathrm{ACSA}}$ | 仅训练；需维护 EMA 统计量 $\tau_t$ |
| MCBO（Median-Calibrated Block Overlap） | 每个深层 block $b$ 的历史子空间基 $V_b$、当前任务 $A_b^{(t)}$ | 归一化重叠 $S_b^{(t)}$、任务内中位数 $\tau^{(t)}$、$\mathcal{L}_{\mathrm{MCBO}}$ | 仅训练；需为每个深层 block 累积历史基 $V_b$ |
| 分类头（prototype + cosine） | 共享支 backbone 特征、各任务分支特征 | 与类 prototype 的余弦相似度分类 | 训练：计算类 prototype；推理：同协议，无额外参数 |
| 总目标 | $\mathcal{L}_{\mathrm{ce}}$ + 三个几何项 | 反向传播到当前可训练 LoRA | 推理阶段三个几何项完全不参与（论文称 no inference-time overhead） |

### 1.2 关键机制

**⚡ Eureka Moment：LoRA 的 $A$ 矩阵定义的是 $\mathrm{Gr}(q,d)$ 上的一个子空间点而不是一组参数（$A \to AU$ 换基不改变所表示子空间），所以跨任务的“变化量”必须在 projector（基不变量）层面度量——把 CIL 从“加/冻结 adapter”重新表述为“管理低秩子空间的轨迹”。**

三条推论构成方法主体：

1. **共享支 → 慢漂**：$\|P_t - P_{t-1}\|_F^2$ 直接给出特征漂移上界（Eq. 6），压制漂移即保护旧 prototype 兼容性。
2. **共享支 → 区分“转动”与“扩张”**：主方向（core）转动应严格惩罚，残差方向（slack）激活是必要可塑性，用软阈值自适应放行。
3. **深层任务支 → 防过度复用**：历史子空间随任务增长、当前更新低秩（秩不匹配，Grassmann 距离不适用），改用**归一化投影重叠**并按 block 中位数校准惩罚。

### 1.3 信息流 ASCII 图

```
                 ┌──────────────── 任务 t 的训练步 ────────────────┐
输入 x ──► block 1..6 (共享 LoRA A_s^i B_s^i, r=10)
                 │
                 ├──► 拼接所有浅层 A_s^i ⇒ A_t ∈ R^{d×q_t}
                 │        ├─ thin-QR ⇒ Q_t  ──► SPP: ‖P_t − P_{t−1}‖_F²
                 │        └─ reduced QR + r_c=min(r_{t−1},r_t)
                 │                 ├─ s_core = ‖Q̃_{t−1}ᵀQ̃_t‖_F²/r_c ⇒ L_core = 1−s_core
                 │                 └─ e_slack（残差对称重叠）⇒ τ_t = βτ_{t−1}+(1−β)e_slack
                 │                          ⇒ L_slack = softplus(e_slack − τ_t)
                 │                 ⇒ L_ACSA = s_core·L_core + (1−s_core)·L_slack
                 ▼
           block 7..12 (任务特定 LoRA A_t^i B_t^i)
                 │
                 └──► 每 block b：V_b（历史基，单位正交）、A_b^{(t)}
                          ⇒ S_b = (1/r)·tr(A_b^{(t)ᵀ}V_b V_bᵀ A_b^{(t)} (A_b^{(t)ᵀ}A_b^{(t)}+εI)⁻¹)
                          ⇒ τ^{(t)} = median_b S_b
                          ⇒ L_MCBO = mean_b softplus(S_b − τ^{(t)})
                 ▼
     分类：cosine(feature, class prototypes) ──► L_ce
     总损失 L = L_ce + λ_spp L_SPP + λ_acsa L_ACSA + λ_mcbo L_MCBO
        （L_SPP/L_ACSA/L_MCBO 只在训练期存在；推理只留 feature + prototypes）
```

---

## 2 · 数学核心

📌 **Napkin Formula**：把三个正则压成一句话——**所有约束都是“当前低秩方向落在某个历史/参考子空间里的能量占比”与其理想值的差**：

$$\mathcal{L}_{\text{geo}} = \underbrace{\|P_t-P_{t-1}\|_F^2}_{\text{共享支别漂}} \;+\; \underbrace{(1-s_{\text{core}}) + \text{softplus}(e_{\text{slack}}-\tau_t)}_{\text{主方向别转、残差方向别乱跑}} \;+\; \underbrace{\mathbb{E}_b\,\text{softplus}(S_b-\operatorname{median}S)}_{\text{深层别扎堆}}$$

且当两个 rank 相等的子空间夹角为 $\theta$ 时，SPP 与 ACSA-core 满足恒等关系 $\mathcal{L}_{\mathrm{SPP}} = 2 r_c (1 - s_{\mathrm{core}})$——**两项在同一几何量上取不同函数形式**（平方弦距离 vs 归一化对齐度）。

### 2.1 SPP：Grassmann 上的平方 chordal 距离

**目标**：让共享支的低秩子空间在相邻任务之间尽量不动，使旧类 prototype 仍与新特征对齐。

**公式**：

$$P_{t} = A_t (A_t^\top A_t)^{-1} A_t^\top,\qquad \mathcal{L}_{\mathrm{SPP}} = \|P_t - P_{t-1}\|_F^2$$

**变量**：$A_t \in \mathbb{R}^{d\times q_t}$ 是所有浅层共享 LoRA 上投影矩阵拼接后的矩阵（$q_t$ = 各浅层共享 LoRA 低秩宽度之和），$P_t$ 是到 $\mathrm{col}(A_t)$ 的正交投影算子；论文指出可用 thin-QR $A=QR$ 得 $P=QQ^\top$，数值稳定且可微。

**直觉**：$P$ 是子空间的基不变量表示（$A\to AU$ 不变），所以 $\|P_t-P_{t-1}\|_F^2$ 是 Grassmann 上的平方 chordal 距离；并且对任意输入特征 $x$ 有

$$\|P_t x - P_{t-1}x\|_2^2 \le \|P_t - P_{t-1}\|_F^2\,\|x\|_2^2$$

即**降低 $\mathcal{L}_{\mathrm{SPP}}$ 直接限制共享支的特征漂移**，从而兼容早先任务的 prototype。

### 2.2 ACSA：主方向对齐 + 残差软阈值

**目标**：区分“既有共享子空间内部的转动”（应严格限制）与“新方向的激活/扩张”（应允许）。

**主方向（core）**：

$$\tilde Q_{t-1}=Q_{t-1}(:,1{:}r_c),\quad \tilde Q_t=Q_t(:,1{:}r_c),\quad r_c=\min(r_{t-1},r_t)$$

$$s_{\mathrm{core}}^{(t)}=\frac{\|\tilde Q_{t-1}^\top \tilde Q_t\|_F^2}{r_c}=\frac{1}{r_c}\sum_{i=1}^{r_c}\cos^2\theta_i,\qquad \mathcal{L}_{\mathrm{core}}^{(t)}=1-s_{\mathrm{core}}^{(t)}$$

其中 $\theta_i$ 是两子空间的 principal angles；$s_{\mathrm{core}}$ 是 Grassmann 不变量（相似度），$\mathcal{L}_{\mathrm{core}}$ 惩罚已建立子空间的转动。

**残差（slack）**：测量新激活方向与既有子空间的对称重叠

$$e_{\mathrm{slack}}^{(t)}=\frac{1}{2r_c}\Big(\mathbb{I}[r_{t-1}>r_c]\|Q_t^\top Q_{t-1}(:,r_c{+}1{:}r_{t-1})\|_F^2 + \mathbb{I}[r_t>r_c]\|Q_{t-1}^\top Q_t(:,r_c{+}1{:}r_t)\|_F^2\Big)$$

（当 $r_{t-1}=r_t=r_c$ 时退化为 $e_{\mathrm{slack}}^{(t)} = 1-s_{\mathrm{core}}^{(t)}$，保证正则仍活跃。）

**自适应参考与软惩罚**：

$$\tau_t = \beta\tau_{t-1}+(1-\beta)e_{\mathrm{slack}}^{(t)},\ \beta\in(0,1);\qquad \mathcal{L}_{\mathrm{slack}}^{(t)}=\log\!\big(1+\exp(e_{\mathrm{slack}}^{(t)}-\tau_t)\big)$$

**总权重**：

$$\mathcal{L}_{\mathrm{ACSA}}^{(t)} = s_{\mathrm{core}}^{(t)}\,\mathcal{L}_{\mathrm{core}}^{(t)} + \big(1-s_{\mathrm{core}}^{(t)}\big)\,\mathcal{L}_{\mathrm{slack}}^{(t)}$$

**直觉**：两任务子空间高度相似（$s_{\mathrm{core}}\!\approx\!1$）时，权重压倒性地给 $\mathcal{L}_{\mathrm{core}}$（保稳定）；对齐弱时权重转向 $\mathcal{L}_{\mathrm{slack}}$（给可塑性）。

### 2.3 MCBO：按中位数校准的归一化投影重叠

**目标**：深层任务特定 LoRA 反复落在历史方向上会导致子空间拥挤；要惩罚“统计上过度”的复用，而不是一律禁止复用。

**历史基**：$V_b\in\mathbb{R}^{d\times r_b},\ V_b^\top V_b=I$（所有历史任务在该 block 的任务特定更新张成的子空间，单位正交基）。

**投影能量 → 归一化**：

$$R_b^{(t)} = A_b^{(t)\top} V_b V_b^\top A_b^{(t)},\qquad G_b^{(t)} = A_b^{(t)\top}A_b^{(t)} + \varepsilon I,\ \varepsilon>0$$

$$\tilde R_b^{(t)} = G_b^{(t)-1/2} R_b^{(t)} G_b^{(t)-1/2}$$

**block 级重叠分**：

$$S_b^{(t)} = \frac{1}{r}\operatorname{tr}\big(\tilde R_b^{(t)}\big) = \frac{1}{r}\operatorname{tr}\!\Big(A_b^{(t)\top}V_b V_b^\top A_b^{(t)}\big(A_b^{(t)\top}A_b^{(t)}+\varepsilon I\big)^{-1}\Big)$$

**中位数校准 + 软惩罚**：

$$\tau^{(t)} = \operatorname{median}\{S_b^{(t)} \mid b\in\mathcal{B}_{\mathrm{deep}}\},\qquad \mathcal{L}_{\mathrm{MCBO}}^{(t)} = \frac{1}{|\mathcal{B}_{\mathrm{deep}}|}\sum_{b\in\mathcal{B}_{\mathrm{deep}}}\log\!\big(1+\exp(S_b^{(t)}-\tau^{(t)})\big)$$

**直觉**：用 $\varepsilon I$ 保证 $A_b^{(t)\top}A_b^{(t)}$ 病态/奇异时仍可逆，从而去掉尺度依赖，只留下“当前更新有多少能量落在历史子空间内”的几何量（近似是 $[0,1]$ 区间的能量占比，$\varepsilon\to0$ 且 $A_b$ 列独立时 $\tilde R_b$ 是投影阵，$S_b\in[0,1]$）。$\tau^{(t)}$ 让不同 block 的“典型复用水平”自动成为基线：只有超过本任务中位数的 block 被较强惩罚。注意 softplus 在 $S_b=\tau$ 处仍等于 $\ln 2$，且梯度 $\sigma(S_b-\tau)$ 对**低于**中位数的 block 也非零——它是软压力，不是 hinge。

### 2.4 训练目标与推理

$$\mathcal{L}=\mathcal{L}_{\mathrm{ce}}+\lambda_{\mathrm{spp}}\mathcal{L}_{\mathrm{SPP}}+\lambda_{\mathrm{acsa}}\mathcal{L}_{\mathrm{ACSA}}+\lambda_{\mathrm{mcbo}}\mathcal{L}_{\mathrm{MCBO}}$$

推理走标准 prototype 协议：共享支产出 backbone 特征、各任务支产出对应表示，用 cosine 相似度与训练期算好的类 prototype 分类。三个几何项只在训练期存在。（三个 $\lambda$ 与 $\beta,\varepsilon,\tau_0$ 的取值：**论文未报告**。）

---

## 3 · 带数字走一遍（玩具设定，非论文数值）

**设定**：$d=3$，共享支只有一个 1 维低秩方向（$r_{t-1}=r_t=r_c=1$）。任务 $t{-}1$ 的方向 $A_{t-1}=(1,0,0)^\top$，任务 $t$ 的方向 $A_t=(\cos 30^\circ,\sin 30^\circ,0)^\top=(0.866,0.5,0)$。

Step 1 — projector：
$P_{t-1}=\mathrm{diag}(1,0,0)$，$P_t=\begin{bmatrix}0.75&0.433&0\\0.433&0.25&0\\0&0&0\end{bmatrix}$。

Step 2 — SPP：$P_t-P_{t-1}$ 的非零元为 $0.25,\ -0.433,\ -0.433,\ -0.25$，平方和 $=0.0625+0.1875+0.1875+0.0625=0.5$，所以 $\mathcal{L}_{\mathrm{SPP}}=0.5$。（与标准恒等式 $2\sin^2\theta = 2\cdot0.25=0.5$ 一致。）

Step 3 — ACSA core：$s_{\mathrm{core}}=\cos^2 30^\circ=0.75$，$\mathcal{L}_{\mathrm{core}}=0.25$。验证恒等关系 $\mathcal{L}_{\mathrm{SPP}} = 2r_c(1-s_{\mathrm{core}}) = 2\times1\times0.25 = 0.5$ ✔。

Step 4 — ACSA slack：因 $r_{t-1}=r_t=r_c$，退化为 $e_{\mathrm{slack}} = 1-s_{\mathrm{core}}=0.25$。给定 $\beta=0.9$、上一任务 $\tau_{t-1}=0.20$，则 $\tau_t = 0.9\times0.20 + 0.1\times0.25 = 0.205$，故
$\mathcal{L}_{\mathrm{slack}}=\ln(1+e^{0.25-0.205})=\ln(1+e^{0.045})=\ln(2.046)\approx 0.716$。
合成：$\mathcal{L}_{\mathrm{ACSA}} = 0.75\times0.25 + 0.25\times0.716 \approx 0.188+0.179 = 0.367$。

Step 5 — MCBO（玩具深层 3 个 block）：历史基 $V_b=(1,0,0)^\top$，当前 $A_b$ 为单位列，取 $\varepsilon=0.01$，则 $S_b = (A_b^\top V_b V_b^\top A_b)/(A_b^\top A_b + 0.01) = (\text{第 1 分量})^2 / 1.01$。设三个 block 的第一个分量平方分别为 $0.64,\ 0.3025,\ 0.01$，得 $S=(0.634,\,0.300,\,0.010)$。中位数 $\tau^{(20)} = 0.300$。三项 softplus：
$\ln(1+e^{0.334})\approx0.874$、$\ln(1+e^{0})\approx0.693$、$\ln(1+e^{-0.29})\approx0.578$，平均 $\mathcal{L}_{\mathrm{MCBO}}\approx 0.715$。

**读法**：即便重叠为 $0.01$ 的“好”block 也贡献 $\approx0.578$，中位数那一个固定贡献 $\ln 2\approx0.693$——**MCBO 的损失绝对值没有“零点”，别拿它当健康度指标看，要看梯度与 $S_b$ 分布本身**（论文 Fig. 4(b) 正是可视化 overlap 的下降，而非 loss 值）。

---

## 4 · 工程视角

以下只写论文给出的数字，其余明确标注未报告。

| 项目 | 论文数值 / 表述 | 备注 |
|---|---|---|
| 总训练时间（ImageNet-A，20 task） | Baseline `44.37 min`；Geo-LoRA `46.85 min` | Table 5 原文 |
| 总训练时间（ImageNet-A，10 task） | Baseline `30.83 min`；Geo-LoRA `32.27 min` | Table 5 原文 |
| 推理时间（ImageNet-A，20 task） | Baseline `77.84 s`；Geo-LoRA `77.60 s` | Table 5 原文 |
| 推理时间（ImageNet-A，10 task） | Baseline `39.61 s`；Geo-LoRA `39.54 s` | Table 5 原文 |
| 训练开销的定性结论 | 「incurs only a slight increase in overall training time, while its inference time remains nearly unchanged」 | 论文未报告开销百分比 |
| 硬件 | Geo-LoRA 及其余方法在 `NVIDIA RTX 3090`；SD-LoRA 因显存需求大在 `NVIDIA H800` | 正文 Implementation Details |
| GPU 显存占用 | **论文未报告**（仅定性说 SD-LoRA「requires substantially more GPU memory」） | — |
| FPS / 吞吐 | **论文未报告** | — |
| 可训练参数量具体数值 | **论文未报告**（仅 Figure 1 以「number of trainable parameters」为 x 轴与 baseline 对比，正文称「small number of trainable parameters」） | — |
| 模型规格 | ViT-B/16，$N=12$ blocks；LoRA rank $r=10$，$A\in\mathbb{R}^{768\times10}$、$B\in\mathbb{R}^{10\times768}$；共享支插入前 $l=6$ 个 block，任务特定支插入其余 6 个 block | 正文给出 |
| 框架 | PyTorch + PILOT | 正文给出 |
| 正则超参 $\lambda_{\mathrm{spp}},\lambda_{\mathrm{acsa}},\lambda_{\mathrm{mcbo}},\beta,\varepsilon,\tau_0$ | **论文未报告** | 见 §8 |

**部署 trade-off 的实质**：三个正则**只进训练计算图**，因此推理路径是“冻结 backbone + 共享 LoRA + 任务特定 LoRA + cosine prototype”，与 CL-LoRA 完全同构（Table 5 的推理时间差异是秒级、且 Geo-LoRA 略低，与“no inference-time overhead”一致）。真正的成本从三处来：(1) 浅层拼接矩阵 $A_t \in \mathbb{R}^{d\times q_t}$ 上的 QR 与 projector（$O(d q^2)$ 级，$d=768$、$q$ 为浅层 6 个 rank-10 模块拼接宽度）；(2) 每个深层 block 维护一份历史正交基 $V_b$ 及其秩随任务增长（这是训练期内存，**论文未报告其规模**）；(3) MCBO 每个训练步对全部深层 block 做一次 `(A_b^T A_b + εI)^{-1}` 求逆（$r\times r$ 小矩阵）。优势：不改 LoRA 结构、不新增 adapter 类型、不需要 replay buffer、不需要任务数上限。

---

## 5 · 数据与评测

**数据集（含任务切分，逐字来自原文）**：六个 rehearsal-free CIL benchmark——`CIFAR-100`（100 natural categories）、`ImageNet-R` 与 `ImageNet-A`（各 `200` ImageNet-derived classes，分别含 artistic / adversarial distribution shifts）、`CUB200`（`200` fine-grained bird species）、`VTAB`（沿用先前工作构造的 `50-class` 子集，跨多种视觉域）、`OmniBenchmark`（`300` heterogeneous classes）。切分方式：「All datasets are split into $T$ equal-sized tasks to create CIL sequences of varying lengths.」任务长度：$T=20$、$T=10$、$T=5$（VTAB 固定 $T=5$，CUB-200 $T=10$），另有 $T=40$ 长程与 $T=5$ 短程实验（ImageNet-A/R，1K backbone）。

**Backbone**：`ViT-B/16-IN1K` 与 `ViT-B/16-IN21K`（两者均自 ImageNet-21K 初始化，前者再在 ImageNet-1K 微调）。

**指标**：$A_T$ = 完成最后一个任务后在所有已见类上的准确率；$\bar A$ = 平均准确率（论文表述：对每个任务 $t$ 计算 $A_t$ 后取平均）。所有结果单位为 `%`。

**对比方法（逐字）**：L2P、DualPrompt、CODA-Prompt、InfLoRA、SD-LoRA、ACMap、SEMA、BiLoRA、CL-LoRA。

**关键数字（Table 1，ViT-B/16-IN1K，Geo-LoRA vs 最强 baseline CL-LoRA，格式 $A_T$ / $\bar A$）**：

| 设定 | CL-LoRA | Geo-LoRA |
|---|---|---|
| ImageNet-R (T=20) | 78.37 / 84.39 | **79.62 / 84.93** |
| ImageNet-R (T=10) | 80.15 / 85.72 | **81.21 / 86.46** |
| ImageNet-A (T=20) | 53.26 / 64.73 | **54.58 / 65.22** |
| ImageNet-A (T=10) | 57.43 / 68.70 | **59.62 / 69.90** |
| VTAB (T=5) | 93.06 / 94.05 | **93.96 / 94.71** |
| CUB-200 (T=10) | 78.12 / 86.32 | **78.63 / 88.35** |

论文自述的提升幅度：「accuracy improvements of `2.19%` and `1.25%` on ImageNet-A (10 tasks) and ImageNet-R (20 tasks) … when using the 1K pretrained model」。

**Table 2（ViT-B/16-IN21K）对应值**：Geo-LoRA 为 78.30/84.12（IN-R, T=20）、80.95/86.15（IN-R, T=10）、52.73/64.85（IN-A, T=20）、58.79/69.53（IN-A, T=10）、93.72/94.85（VTAB, T=5）、80.41/89.05（CUB-200, T=10）；CL-LoRA 为 77.42/83.57、80.20/85.41、51.35/63.75、58.09/69.30、93.31/93.51、79.32/88.12。

**长/短程极值（Table 3/4，IN1K）**：$T=40$ 时 Geo-LoRA 在 ImageNet-R 为 73.90 / 82.19、ImageNet-A 为 44.04 / 57.53（CL-LoRA：73.37 / 81.54、43.45 / 56.97）；$T=5$ 时为 82.48 / 86.85、64.25 / 72.83（CL-LoRA：82.05 / 86.15、63.39 / 72.32）。

**消融（Table 6，ImageNet-A，1K，三列分别为 20task / 10task / 5task 的 $A_T$）**：Baseline `53.26 / 57.43 / 63.39`；`+ SPP + ACSA` `53.84 / 58.42 / 63.71`；`+ SPP + MCBO` `54.10 / 59.04 / 63.98`；`+ ACSA + MCBO` `53.92 / 58.97 / 63.84`；Full Geo-LoRA `54.58 / 59.62 / 64.25`。（可核对：这里的 Baseline 数值与 Table 1 中 CL-LoRA 的 ImageNet-A 数值 53.26 / 57.43 一致。）

**SPP 归一化消融（Table 7，ImageNet-R 20 tasks）**：带 $\varepsilon I$ 的协方差式归一化 `79.27 / 84.77`；纯 projector `79.62 / 84.93`（Table 7 两行下标均写作 $A_{t-1}$，见 §8）。

**机制验证（Fig. 4）**：(a) SPP 在训练 epoch 尺度上抑制共享子空间漂移；(b) MCBO 降低深层任务特定 LoRA 的 median-calibrated overlap；(c) ACSA 提升跨任务 core 对齐；(d) ACSA 在训练过程中维持更高的 core 对齐。**论文未报告这些曲线上的具体数值**。

---

## 6 · 能力与失败模式

**能做**：
- 在**冻结 ViT + 无 exemplar** 条件下，跨 5/10/20/40 任务的图像分类序列稳定压过所有对比 PEFT-CIL 方法（含强 baseline CL-LoRA），且在分布偏移强（ImageNet-A 对抗扰动、ImageNet-R 艺术风格）与细粒度（CUB-200）场景都成立。
- 三种几何正则**互补**：Table 6 显示任缺一项都掉点（如去掉 SPP 或 ACSA 的组合均低于 Full）。
- 提供**可直接读的几何诊断量**：子空间漂移（$\|P_t-P_{t-1}\|_F^2$）、core 对齐（$s_{\mathrm{core}}$）、block 复用率（$S_b$）——这对调试持续学习训练过程本身有价值。
- 零推理开销、不新增 adapter 类型、不需要 replay。

**不能做 / 未覆盖**：
- **只在 task-aware 的类增量图像分类上验证**：每任务有任务特定的深层 LoRA 分支，论文对推理时如何选择分支、任务 ID 是否可用**未作说明**。
- **无任何具身 / 时序 / 多模态场景**：不含视频流、连续到达（非等分）任务、跨域持续预训练。
- **未报告超参取值**（$\lambda$、$\beta$、$\varepsilon$、$\tau_0$）与显存、参数量具体数值，因此"参数效率"的可复现性依赖 Figure 1 的曲线比较而非数字。
- **未做 $l$（共享/任务特定分界层）与 $r$ 的消融**：正文仅固定报告 $l=6$、$r=10$。

### 隐含假设 (Hidden Assumptions)

1. **basis 不变性是唯一需要的对称性**：整套 SPP/ACSA 依赖“$A$ 与其正交基等价”，但 LoRA 的真实前向是 $ABx$，$A$ 的列**尺度与 $B$ 耦合**；论文的 projector 只看 $\mathrm{col}(A)$，即隐含假设“$A$ 的列尺度/病态不影响结论”，因此才对 SPP 依赖 thin-QR、对 MCBO 依赖 $\varepsilon I$。
2. **`principal-angle core` = QR 的前 $r_c$ 列**（Eq. 7 的 $\tilde Q = Q(:,1{:}r_c)$）：这隐含假设拼接矩阵 $A_t$ 的**列顺序**已按“重要性/既存性”排好，且 QR 未 pivot。若共享支新方向被拼在靠前位置，$s_{\mathrm{core}}$ 的语义会漂移（见 §8）。
3. **中位数 = 合理复用水平**：MCBO 假设同一任务内各深层 block 的复用率中位数就是“正常基线”，因此**全局性拥挤无法被检测**——若所有 block 同步高复用，$\tau^{(t)}$ 同步抬高，惩罚被自我中和。
4. **任务独立同分布等分、类不重叠**：数据切分假设 $T$ 等大小、类集互斥；非均衡/非平稳到达的序列不在评测内。
5. **旧类 prototype 固定**：SPP 的动机是“$S_{t-1}$ 下的旧类 prototype 固定”，即隐含假设 prototype 一旦算完就不再更新（论文按标准 prototype 协议描述，未讨论 prototype 重估）。
6. **浅层共享 / 深层任务特定的二分是正确归纳偏置**：$l=6$ 是硬编码，论文未验证不同模型深度或不同任务序列下该分界的最优性。

---

## 7 · 与相关工作对比

| 方法 | 适配器结构 | 主要约束对象 | 是否直接约束子空间轨迹 | ImageNet-R T=20 $A_T$ (IN1K) | ImageNet-A T=20 $A_T$ (IN1K) |
|---|---|---|---|---|---|
| L2P (Wang et al., 2022b) | prompt pool | token 级 prompt 选择 | 否 | 68.97 | 38.48 |
| DualPrompt (Wang et al., 2022a) | general + expert prompt | token 级 prompt | 否 | 65.23 | 50.23 |
| CODA-Prompt (Smith et al., 2023) | 分解式 prompt 注意力 | token 级 prompt 组合 | 否 | 69.38 | 35.02 |
| InfLoRA (Liang & Li, 2024) | LoRA（子空间干扰分析） | 参数/子空间干扰 | 部分 | 68.89 | 46.21 |
| SD-LoRA (Wu et al., 2025) | 单支 LoRA | 参数级 | 否 | 75.26 | 52.71 |
| BiLoRA (Zhu et al., 2025) | 单支双 LoRA | 参数级 | 否 | 72.07 | 40.75 |
| ACMap (Fukuda et al., 2025) | adapter | 模块级 | 否 | 73.75 | 53.29 |
| SEMA (Wang et al., 2025) | 语义引导 adapter | 模块级 | 否 | 74.53 | 48.52 |
| CL-LoRA (He et al., 2025) | **Dual-LoRA**（浅共享 + 深任务特定） | 参数/预测目标 | 否（本文的结构骨架） | 78.37 | 53.26 |
| **Geo-LoRA (本文)** | **同 CL-LoRA 结构，不新增 adapter** | **共享/任务特定子空间的 projector 几何** | **是** | **79.62** | **54.58** |

差异一句话总结：与 CL-LoRA 结构完全相同，差别只是**在训练目标里加了三个投影几何项**；与前 LLoRA 类方法（InfLoRA/SD-LoRA/BiLoRA）相比，Geo-LoRA 是**双支 + 子空间层面控制**，而非单支 + 参数级惩罚。

**面试 Tip**：被问“这跟 InfLoRA / CL-LoRA 到底差在哪”，一句话答——*“它没换结构也没加容量，换的是度量空间：把 LoRA 的 $A$ 看成 $\mathrm{Gr}(q,d)$ 上的点，用基不变的 projector 来做漂移（SPP）、主/残差分权（ACSA）、历史复用率（MCBO）三项训练期正则，所以推理时间不变、增益全部来自‘子空间怎么演化’这件事被显式管住了。”* 接着主动补一句局限：三个 $\lambda$ 与 $\beta/\varepsilon$ 未公开取值，复现要自己网格搜索；MCBO 的中位数是自指的，检测不了全层同步拥挤。

---

## 8 · GitHub-validated pitfalls（atlas 联动，2026-12-29）

**repo 状态说明**：论文全文**未出现任何 `github.com` 链接**（正文与 Implementation Details 只说「All baseline implementations are based on publicly released official code or reported numbers from published papers」，本文代码未给出链接）。因此本节**无法引用任何真实 issue/commit**，以下 3 条 pitfall 全部由 §6 失败模式 + 方法约束**推导**，标注为 `UNVERIFIED`（未经社区 issue 验证）。

1. **正则超参缺口导致复现不可确定性（`UNVERIFIED`，由 Eq. (11)(12)(16)(21) 推导）**
   §2.4 的 $\lambda_{\mathrm{spp}},\lambda_{\mathrm{acsa}},\lambda_{\mathrm{mcbo}}$、Eq. (11) 的 $\beta\in(0,1)$、Eq. (16) 的 $\varepsilon>0$、以及 EMA 初值 $\tau_0$ 在全文 Implementation Details 中都未给出取值；而 §6 的失败模式 1（结果强依赖三项互补权重，Table 6 显示任缺一项掉点）说明这些值不是可忽略的。落地时**必须**把它们作为搜索维度，并同步记录 $\tau_0$（$\tau_0$ 取值不当会让 Eq. (12) 的 softplus 在第一任务上直接饱和）。

2. **ACSA 的 “core” 语义依赖 QR 列序（`UNVERIFIED`，由 Eq. (7) 的 $\tilde Q=Q(:,1{:}r_c)$ + §6 隐含假设 2 推导）**
   Eq. (7) 定义 core 相似度用的是 `Q_{t-1}(:,1:r_c)` 与 `Q_t(:,1:r_c)`，而 $Q$ 来自拼接矩阵 $A_t$ 的 reduced QR。QR 不带 pivot 时，前 $r_c$ 列只是拼接列顺序下的前若干基向量，**不保证"既有主方向"排在前面**；一旦新任务的方向被拼在靠前位置，$s_{\mathrm{core}}$ 就不会反映"既有共享子空间是否转动"，Eq. (13) 的稳定/可塑性加权也随之错配。复现时必须显式规定拼接顺序与是否使用 pivoted QR，否则同一份代码换上不同拼接顺序结果会变。

3. **MCBO 的 median + softplus 组合有两个实现陷阱（`UNVERIFIED`，由 Eq. (19)(20) + §3 玩具数值推导）**
   (a) $\tau^{(t)}=\operatorname{median}\{S_b^{(t)}\}$ 内嵌在 Eq. (20) 的损失里，中位数算子在一般实现中不可导，论文未说明是否 detach——若不 detach，autograd 会在排序处报错或产生无意义梯度；应把 $\tau^{(t)}$ 当常数/统计量。
   (b) 由 §3 的玩具计算可见，softplus 在 $S_b=\tau$ 处仍等于 $\ln 2$，且梯度 $\sigma(S_b-\tau)$ 对所有 block 非零，即它对**低于**中位数的 block 也持续施压；这与 hinge 的行为不同，叠加上 §6 隐含假设 3（中位数自指），当一批 block 同步提高复用时惩罚会被自我中和。若换成 hinge 或加 detach 的阈值版，需重新标定 $\lambda_{\mathrm{mcbo}}$。
   （附：Table 7 两行的下标均写作 $A_{t-1}$，与 Eq. (4) 的 $P_t$ 定义下标不一致，复现该消融时需自行判断是"跨任务 $P_t$ vs $P_{t-1}$"还是同任务归一化——`UNVERIFIED`。）

---

[← Back to 持续学习 / PEFT 模块 README](./README.md)

> **Status**：v0.1 · 基于 arXiv:2608.26960 全文（GreenMM '26）· 论文未给出 repo 链接，§8 全部为推导性 pitfall（`UNVERIFIED`）· 未在真机/本地复现的数字均按原文逐字抄录，未报告项已显式标注「论文未报告」

[//]: # "<!-- source: https://arxiv.org/abs/2608.26960 -->"
