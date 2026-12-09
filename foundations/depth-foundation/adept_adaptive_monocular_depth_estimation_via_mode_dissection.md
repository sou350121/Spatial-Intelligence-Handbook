[//]: # "<!-- ontology-5axis
problem: depth
representation: n/a
sensor: mono
paradigm: learned
time: filter-streaming
ref: ../../cheat-sheet/ontology.md §5
-->"

# ADEPT：基于模型在环光度调优与采集风险预测的自适应单目深度估计 (ADEPT: Adaptive Monocular Depth Estimation via Model-In-The-Loop Photometric Tuning with Capture Risk Prediction)

> **发布时间**：2026-11-20（arXiv:2611.27423v1，cs.RO）
> **论文 / 模型名**：ADEPT
> **核心定位**：把"冻结深度模型自己在不同曝光/增益下预测有多不一致"当作采集质量信号，在线调曝光与增益，使单目深度估计（MDE）在机器人运动与光照变化下更稳——比内置 auto-exposure（AE）降 14.6% 平均 Abs_rel，比最佳先验控制器（Zhang et al. [11]）降 10.0%。

单目深度模型的精度不只由权重决定，还由"拍照那一刻的曝光与增益"决定：长曝光在暗处能收更多光，却在转向时糊成一团；短曝光保住了运动细节，却欠曝丢纹理。ADEPT 的结论是：**不必在线拿 GT 深度，只要让冻结的深度模型自己"比较"两种曝光下预测的相对变化（RRD），再配一个上下文高斯过程控制器，就能选出让 MDE 更准的相机设置。**

## X-Ray 开场

普通相机控制优化的是"图像好不好看"（亮度/梯度/熵），但 MDE 需要的不是好看，而是"对深度推断有用的证据"。ADEPT 提出 **reference-relative disagreement（RRD）**：在同一场景、近似同一视角下，把"GT 误差最低的参考捕获"的深度预测当作锚，衡量候选捕获的深度预测相对锚偏了多少；训练一个 165,910 参数的小网络用冻结 MDE 的 encoder 特征 + 相机/运动/光照上下文来回归这个 RRD，再用一个 **contextual GP bandit** 在线选下一组曝光/增益。对 spatial AI 研究者而言，它示范了一条"**model-in-the-loop 的采集-感知闭环**"——感知模型不只是被动消费者，它的内部一致性可以反过来驱动传感器参数。

## 📍 研究全景时间线

```
经典图像统计相机控制     学习式任务感知控制         冻结模型置信度反馈      本文
(梯度/熵/亮度/噪声)  →  (VO reward / 图像属性reward) → (LENS: 分类置信度)  →  ADEPT (2026)
   Shin[5] 等              Zhang[11] / Lee[10] /       准静态候选选择          RRD for MDE
                           Tomasi[12]                                        + contextual GP
                                                                             + motion/photometric 约束
MDE 侧:  Depth Anything v2 (relative + metric) ─────────────────────────────► 作为 frozen backbone
```

本文的位置：把"任务感知相机控制"第一次系统地对齐到 **MDE 这个下游任务**，并用 sequential 的 GP 控制替代一次性候选选择。**本文局限**：单一机器人平台、固定轨迹、16 配置小网格、受控室内光照（&lt;5 lux 到 ≈70 lux）、依赖外部 motion/illumination 标签、配准失败样本被丢弃。

## 1 · 核心架构 / 方法总览

### 1.1 系统 / 组件对比表

| 模块 | 输入 | 输出 | 训练 vs 推理差异 |
|---|---|---|---|
| 冻结 MDE `f_φ`（Depth Anything v2 Small, 640×480） | RGB 图像 `x_t` | 深度 `d̂`（relative 或 metric） | 全程冻结，不训练 |
| RRD 风险预测器（FiLM-conditioned，165,910 params） | encoder 特征 `v_t` + 相机 `c_t=(e,g)` + motion `m_t` + illumination `ℓ_t` | 均值 `b_θ(z_t)` 与 log-variance `V_θ(z_t)` | 离线用 GT 构造 RRD 目标训练（NLL + ranking）；在线只前向，**不需要 GT / 参考图** |
| 上下文 GP 控制器 | 最近 `W=48` 条 `(u_t, q_t)` 记录，`u_t=(c_t, ξ_t, τ_t)` | 下一组 `c_{t+1}=(e,g)` | 无训练；在线更新 GP 后验 |
| 可采纳性过滤器（motion envelope + photometric guard） | motion/illumination 状态 + 当前图像统计 | 候选集 `C_t ⊆ C` | 规则式，无学习 |

### 1.2 关键机制

**⚡ Eureka Moment**：**同一场景、不同曝光下，冻结 MDE 的深度预测差异（RRD）可以作为"该相机设置对 MDE 有多好"的免 GT 代理信号**——模型自己"知道"它在哪种采集条件下看得更清。

核心设计三条：
1. **RRD 目标**：GT 选出组内最低误差参考 `c*(s)`，RRD 度量候选深度预测相对参考预测的归一化偏差（Eq. 7）。
2. **回归 + 排序双损失**：Gaussian NLL（Eq. 8）拟合均值/方差，listwise ranking（Eq. 9–10）对齐候选间排序；`|C_mini|=8, λ_rank=0.1, T=0.02`。
3. **风险敏感评分 + contextual GP-UCB**：`q_t = b_θ + κσ_θ`（κ=1.645）作为采集成本，GP 用 product kernel（相机 × motion × illumination × 时间）在候选集上做 `argmin[μ_GP − β_GP σ_GP + λ_switch·1{c≠c_t}]`。

### 1.3 信息流 ASCII 图

```
             ┌─────────────── 在线闭环（每步 t）───────────────┐
             │                                                │
  c_t=(e,g)  ▼                                                │
  ───────► [相机捕获 x_t] ──► [冻结 MDE encoder] ──► v_t      │
                │                    │                        │
                │                    ▼                        │
                │          [RRD 预测器] ──► b_θ, V_θ ──► q_t = b_θ+κσ_θ
                │                                             │
                │   (motion m_t / illumination ℓ_t 外部输入)   │
                │                                             ▼
                └──────────────────────────► [上下文 GP 后验] ──► [可采纳性过滤 C_t]
                                                                    │
                                            c_{t+1} = argmin_{c∈C_t}[μ_GP−βσ_GP+λ_switch·1]
                                                                    │
                                                                    └──► 下一组曝光/增益
```

离线训练阶段另有：GT 深度 → 选参考 `c*` → 算 RRD 标签 → 训练预测器（冻结 MDE 不变）。

## 2 · 数学核心

📌 **Napkin Formula**：
```
q_t = b_θ(z_t) + κ·σ_θ(z_t)                              # 风险敏感采集成本
c_{t+1} = argmin_{c∈C_t} [ μ_GP(c) − β_GP·σ_GP(c) + λ_switch·1{c≠c_t} ]
```
一句话：**用冻结模型特征预测"这组曝光会让深度偏离参考多少"，再用 GP-UCB 在合法曝光/增益里选成本最低的下一组。**

**目标**：在线选相机配置使 MDE 误差最小，但在线无 GT。
**代理公式（RRD，Eq. 7）**：
```
D(z_{s,c}) = (1/|Ω|) Σ_{p∈Ω} |d̃_p(z_{s,c}) − d̃_p(z_{s,c*(s)})| / d̃_p(z_{s,c*(s)})
```
**训练目标（Eq. 8 + Eq. 10）**：
```
L_NLL  = ½ [ e^{−V_θ}(D − b_θ)² + V_θ ]
L_rank = − Σ_c π_c^tar log π_c^pred ,  π_c ∝ e^{D/T} 或 e^{b_θ/T}
L = L_NLL + λ_rank·L_rank
```
**GP 部分（Eq. 13–17）**：对历史分数标准化 `q̃_{i|t}=(q_i−q̄_t)/γ_t`，`γ_t=max{σ_{q,t}, γ_min}`；product kernel `k = k_c·k_m·k_l·k_τ`（相机各向异性 SE、motion/illumination 类别核、时间指数核）；还原尺度 `μ_GP=q̄_t+γ_t μ̃_GP`。

**变量说明**：`s` 场景状态；`c=(e,g)` 曝光/增益；`d̃` 经 scale-and-shift 对齐（relative）或原样（metric）的深度；`Ω` 有效像素集；`σ_θ²` 预测方差；`κ` 风险惩罚权重；`β_GP` 探索系数；`λ_switch` 切换惩罚；`C_t` 经 motion/光度过滤后的可采纳集。

**直觉**：RRD 是"候选预测相对锚预测的百分比漂移"，与真实 `ΔAbs_rel` 同序（在配准捕获组内，减掉场景项后只留相机效应 + 交互项）；GP 则在"已知哪些配置好"的历史上做平滑外推 + 不确定性探索。

## 3 · 带数字走一遍（玩具设定）

**RRD 计算**（3 像素、单通道、已对齐，纯示范）：
- 参考捕获 `c*` 的深度预测（= 锚）：`d̃* = [1.0, 2.0, 4.0]`
- 候选捕获 `c` 的深度预测：`d̃(c) = [1.1, 2.2, 3.6]`
- 逐像素相对差：`[0.10, 0.10, 0.10]`
- **RRD = (0.10+0.10+0.10)/3 = 0.10**

预测器要学的就是：给定 `z = (v, c, ξ)`，输出 `b_θ ≈ 0.10`、`σ_θ`。训练时若另有一个候选 RRD=0.25，ranking 损失会把它排在 0.10 之后（RRD 越小越优）。

**GP 选择简化**（两个候选，示范）：
- 候选 A：`μ_GP=0.12, σ_GP=0.04` → score = `0.12 − 0.5×0.04 + 0 = 0.10`
- 候选 B：`μ_GP=0.09, σ_GP=0.15` → score = `0.09 − 0.5×0.15 = 0.015`（未加切换项）
- 若当前配置=A，B 切换项 `λ_switch=0.005` → B score = `0.020`，A 仍更优（避免无谓切换）。
- 若 B 的不确定性再大（`σ_GP=0.20`），B score = `0.09−0.10= −0.01` &lt; A 的 0.10 → 触发探索。

这展示了 `β_GP` 如何平衡"利用好配置"与"探索不确定配置"，`λ_switch` 如何抑制抖动。（数字为玩具，非论文实测。）

## 4 · 工程视角

论文在 **Jetson Orin Nano** 上报告了序列化端到端延迟（Table VI，单位 ms）：

| 方法 | MDE | Image Processing | Control | Total | FPS |
|---|---|---|---|---|---|
| Built-in AE | 205.82 | &lt;1 | &lt;1 | 205.82 | 4.858 |
| Shin et al. [5] | （未单列，MDE 主导 205.82） | 34.32 | 109.07 | 349.21 | 2.863 |
| Zhang et al. [11] | （未单列） | — | 116.57 | 322.39 | 3.101 |
| **Ours** | **205.82** | **26.32** | **66.13** | **298.27 ± 11.15** | **3.352** |

关键工程数字（正文明确给出）：
- MDE 推理在所有方法中占主导，`205.82 ms`。
- ADEPT control 延迟 `66.13 ms` = 相机切换 `59.48 ms` + 决策计算 `6.65 ms`。
- Zhang 决策计算 `7.03 ms`；Shin 图像质量计算 `34.32 ms`、相机切换 `98.51 ms`。
- 预测器推理（Image Processing）`26.32 ms`。
- 模型规模：Depth Anything v2 **Small** @ 640×480；风险预测器 **165,910** 参数。
- 历史窗口 `W=48`；在线异步更新（GP conditioning 与预测器推理重叠，只用已完成观测）。

Trade-off 解读：ADEPT 的 total 比内置 AE 高约 45%（`298.27 vs 205.82`），但低于两个先验控制器；功耗/带宽主要被 MDE 吃掉，控制器本身决策只有 `6.65 ms`；**相机切换 `59.48 ms` 是闭环真正的隐藏瓶颈**——若相机驱动不支持快速参数切换，闭环带宽下降，`W=48` 历史覆盖的时间窗会失真。内存/显存论文未报告（`UNVERIFIED`）。

## 5 · 数据与评测

**数据采集**（Sec. V-A1）：
- 平台：AgileX Robotics **LIMO Pro** + **Orbbec 336** 相机 + **NVIDIA Jetson Orin Nano**；固定轨迹往返，最大线速度 `1.0 m/s`、角速度 `1.0 rad/s`。
- 配置网格：`C = ({4,8,16,32} ms) × {16,32,64,128}`，共 **16** 组曝光-增益。
- 规模：约 **51K** 帧；按 scene-configuration 划分 **3 训练 + 3 验证**配置，同一配置的所有 lap 归入单一 split。
- 场景：Val 1 用临时墙围合；Val 2 移除墙（开放）；Val 3 保留开放布局并增加带纹理的墙覆盖。
- 光照：bright `≈70 lux`、normal `≈10 lux`、dark `<5 lux`。
- 运动：stop `<0.05 m/s`、slow `0.05–0.25 m/s`、fast `0.25–1.0 m/s`；平移可忽略时按角速度 `0.5 rad/s` 阈值分 rotate / spin。motion 来自 LIMO Pro 轮编码器，**illumination 为人工赋值**。
- 配准：用 GT 深度配准近似同视角，要求空间重叠 ≥ **95%**、ECC > **0.9**、最大平移误差 **32 px**；失败注册被丢弃。组内最低 `Abs_rel` 者为参考，其余为候选。

**评测设置**：
- 离线选择：Pearson / Spearman（预测分 `b̂` 与 `ΔAbs_rel`）、绝对/相对 selection regret、`R_rel<10%` / `<15%` 容差准确率；训练 mini-set `|C_mini|=8`，离线评估 `|C_mini|=10`。
- 在线：`Abs_rel` 与 `δ_1.25`，每个"场景 × 光照"条件重复 **5** 次，报 mean ± std；affine-invariant DAv2 在 inverse-depth 空间做 scale-and-shift 对齐，Metric DAv2 不对齐。
- 九条件等权平均：ADEPT `0.06062`、built-in AE `0.07096`、Zhang et al. [11] `0.06734` → 降 **14.6%** 与 **10.0%**。

**关键结果（逐字）**：
- 离线：`Metric-DAv2` 验证 Pearson `0.95098`、Spearman `0.64873`、绝对 regret `0.003714`；`TTA` 验证 Pearson `0.31304`、`Grad.` 验证 Pearson `−0.14095`。
- "Across all backbone and scene combinations, our method reduces absolute selection regret by **59.6%–92.4%** relative to the uncertainty baselines."
- 在线：ADEPT 在 **8/9** 条件最低 `Abs_rel`、**7/9** 条件最高 `δ_1.25`；例如 Bright Scene 1 `0.04776±0.001 / 0.96271±0.004`，Dark Scene 2 `0.05815±0.002 / 0.95806±0.002`。Normal Scene 1 中 Zhang `0.04410±0.003` 最优。
- ANOVA（Table I）：`ΔAbs_rel` 的 camera 主效应 `70.38%`、scene `0.81%`、交互 `19.10%`；RRD 对应 `76.27% / 0.71% / 10.65%`（255 观测、4 场景类型、16 配置）。

## 6 · 能力与失败模式

**能做**：
- 在受控室内、固定轨迹上，跨三种验证场景 × 三种光照，8/9 条件取得最低 `Abs_rel`，7/9 条件最高 `δ_1.25`（Table III 原文）。
- 在线自适应，**不需要 GT 深度或参考图像**，只靠冻结 MDE 特征 + 预测器 + GP。
- 相比两个先验控制器与内置 AE 全面更优（九条件等权均值：`0.06062 vs 0.07096 / 0.06734`）。
- 离线风险预测的排序质量显著优于 training-free 不确定度（TTA / gradient）。
- 消融显示 RRD 目标优于直接 GT `ΔAbs_rel` 监督（验证绝对 regret `0.013029 → 0.009819`，降 **24.6%**），去掉 ranking 升到 `0.0146962`（完整目标降 **33.2%**）；motion + photometric 双滤镜在暗条件 Val 1 降 `Abs_rel` **4.69%**。

**不能做 / 失败模式**：
- **场景迁移下降**：验证集绝对 regret `0.009819` 明显高于训练集 `0.003659`（Table II）；验证结构（去墙/加纹理）与训练不同，RRD 排序能力打折。
- **依赖外部状态标签**：illumination 是人工赋值、motion 来自轮编码器；标签错误会同时污染 GP context 与可采纳性过滤。
- **配准失败偏置**：要求 ≥95% 重叠 / ECC>0.9 / ≤32px，快速旋转或稀疏纹理场景注册失败样本被丢弃，模型在最需要控制的 spin 上监督最少。
- **场景-相机强交互**：ANOVA 显示 `ΔAbs_rel` 交互项占 `19.10%`，加性 RRD 预测未必完全捕捉。
- **只调曝光与增益**：不控对焦/光圈/ISO；固定 16 网格，跨越网格外（如 >32 ms 或更高增益）无保证。
- **领域窄**：室内、`<5` 到 `≈70 lux`、单平台单轨迹；室外强光、动态物体、高速运动未验证。

### 隐含假设 (Hidden Assumptions)

1. **RRD 与真实误差同序**：假设配准组内"候选与 GT 最优参考的预测差异"能反映"候选与参考的真实 `Abs_rel` 差"。论文自己承认这只是 surrogate、"without assuming mathematical equivalence"（§VI）。
2. **短时准静态**：配准（≥95% 重叠）隐含场景在捕获组内近似静止，快速运动下假设破裂。
3. **状态可观测**：假设 motion（轮编码器）与 illumination（人工）在线始终可用且正确。
4. **冻结特征足够判别**：假设冻结 DAv2 encoder 特征 + FiLM 条件能区分曝光/增益带来的采集质量差异，且不被 backbone 分布偏移破坏。
5. **GP 平滑性**：假设 `(c, ξ, τ)` 上成本平滑，product kernel + 手工 length scale（`λ_e=λ_g=0.35, λ_τ=5.0`）能外推；换相机/换网格则超参不迁移。

## 7 · 与相关工作对比

| 方法 | 反馈信号 | 在线需 GT？ | 控制方式 | 运动/光照感知 | MDE 专用 |
|---|---|---|---|---|---|
| Shin et al. [5] | 梯度/熵/亮度/噪声统计 | 否 | Nelder–Mead 搜索 | 否 | 否 |
| Zhang et al. [11] | DRL + VO reward | 否 | 在线策略（DRL-Feat） | 部分 | 否 |
| LENS [13] | 冻结分类模型 confidence | 否 | 准静态候选选择 | 否（准静态） | 否 |
| TTA [19] | test-time augmentation 不确定度 | 否 | 离线 selection | 否 | 是（MDE 不确定度） |
| Gradient [17] | 梯度不确定度 | 否 | 离线 selection | 否 | 是（MDE 不确定度） |
| **ADEPT (Ours)** | **RRD（冻结 MDE 预测相对差）+ ranking** | **否** | **contextual GP bandit + admissibility** | **是（motion + illumination context）** | **是** |

核心差异：已有方法优化外观统计、VO reward 或分类置信度，ADEPT 用 **MDE 自身的预测不一致**作为监督目标，并把选择做成 **sequential contextual GP**，显式处理运动与光照变化；同时用 motion envelope + photometric guard 约束探索空间。

**面试 Tip（被问到怎么答）**：若问"这和 LENS 有何本质区别？"——LENS 用的是**分类模型的 confidence**、在**准静态候选集**里挑；ADEPT 用的是**冻结 MDE 的 reference-relative disagreement**，并且把控制做成**带上下文的 GP bandit**，因此能在 viewpoint、motion、illumination 连续变化下 sequential 更新，且额外有 motion/photometric 硬约束防止 GP 探索把画面拍爆/拍黑。

## 8 · GitHub-validated pitfalls (atlas 联动, 2026-12-09)

**官方 repo 未在论文中给出**（全文未出现可点击的 `github.com` 链接，仅在正文提及使用了 `Zhang et al. [11]` 公开的 DRL-Feat checkpoint）。因此以下 2–3 条 pitfall 由 §6 失败模式 + 方法约束**推导**，**未经 issue 验证**：

1. **旋转/spin 场景监督最稀疏**（源自 §6"配准失败样本被丢弃" + 方法约束"配准要求 ≥95% 重叠、ECC>0.9、≤32px"）：快速旋转导致配准大量失败，训练集里 spin 状态样本最少；部署时恰是 spin 最需要估计，RRD 预测可靠性下降，且 GP 在 spin 的 motion 类别核上先验弱。工程上需针对旋转单独补采/放宽配准，否则闭环在转向时退化。
2. **换相机/改网格即超参失效**（源自 §6"只控曝光/增益、固定 16 网格" + 方法约束"`λ_e=λ_g=0.35` 是在归一化网格索引上的 SE 核"）：GP 的相机核长度尺度绑定当前 16 点网格索引；换成不同曝光范围或不同相机，需重新标定 `λ_e, λ_g, λ_τ, β_GP`，否则后验失真——这是方法约束直接导致的部署迁移成本。
3. **illumination 标签是人工赋值**（源自 §6"依赖外部状态标签" + 方法约束"illumination states are manually assigned"）：在线若光照标签缺失或落在边界（如自动亮度切换瞬间），photometric guard 的过曝/欠曝阈值（饱和像素比 `0.89`/`≥243`、阴影像素比 `0.50`/`≤45`）与 GP context 会同时用错，可能选到被过滤逻辑放行的坏配置。工程上应把 illumination 改为可在线估计或对标签不确定性做鲁棒化。

---
[← Back to depth-foundation README](./README.md)
> **Status**：v0.1 · 基于 arXiv 全文 · 未在真机复现的数字标 `UNVERIFIED`

[//]: # "<!-- source: https://arxiv.org/abs/2611.27423 -->"
