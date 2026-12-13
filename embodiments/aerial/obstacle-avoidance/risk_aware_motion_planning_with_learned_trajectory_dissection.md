[//]: # "<!-- ontology-5axis
problem: navigation
representation: n/a
sensor: n/a
paradigm: hybrid
time: per-scene
ref: ../../cheat-sheet/ontology.md §5
-->"

# 风险感知运动规划：学习型轨迹基元 + 概率安全评估 (Risk-Aware Motion Planning with Learned Trajectory Primitives and Probabilistic Safety Assessment)

> **发布时间**：2026-07（arXiv:2607.26802；submitted to IEEE）
> **论文 / 模型名**：Risk-Aware Motion Planning with Learned Trajectory Primitives and Probabilistic Safety Assessment（框架内组件：MP-RBFN、Analytic Collision Probability、MPC Refinement）
> **核心定位**：把“碰撞风险”从优化器的非凸约束里挪到采样阶段的前置过滤器——用解析的占据重叠概率在候选层面直接筛掉危险终态，再让一个轻量 MPC 只负责“磨平轨迹”，从而同时拿到低保碰撞率（24%）与高运动学可行性（96%）。

城市自动驾驶的运动规划长期卡在一个三难里：优化法平滑可行但被非凸避障约束拖死、易陷局部最优；采样法探索快但基元靠解析简化、常违反车辆极限；纯学习法推理快但不可解释、不给可行性保证。本文主张三者不是替代关系而是分工关系：学习基元负责“想得广”，解析概率负责“判得准”，MPC 负责“做得合法”。

## X-Ray 开场

它要解决的问题是：在密集、不确定的城市交通里，如何既快速又安全地生成动力学可行的轨迹。做法是把规划拆成三段流水线——(1) 由 RBFN（MP-RBFN）从采样出的目标状态一次性推理出 jerk 最小的候选轨迹；(2) 用基于占据重叠的**解析碰撞概率**（不是 Mahalanobis 距离近似）给每个候选打分与阈值过滤；(3) 只用选中的那条轨迹作参考，跑一个**不含碰撞约束**的轻量 OCP 做可行性精修。对 spatial AI 研究者的意义在于：它示范了“概率几何（Minkowski 和 + 卷积 + 白化 + 一维积分的闭式近似）如何作为一个可插拔、可验证的安全层嵌入学习式规划器”，而不是把安全寄望于网络本身——优化问题里根本没有碰撞项，但输出的碰撞率反而更低。

## 📍 研究全景时间线

```
解析 jerk-minimal 基元          采样规划落地            神经基元出现            本文（混合架构）
(1D 点质量线性化解, [5])  →  (Frenetix, 多项式基元   →  (MP-RBFN [7], RBFN    →  (学习基元 + 解析碰撞
     平滑、可解释                + Mahalanobis 风险        拟合 OCP 解,         概率 + MPC 精修)
     但忽略车辆约束近似           近似, SOTA 基线)          推理快但可行性差)      24% 碰撞 / 96% 可行
        │                        │                      │                     │
        └── 局限: 不满足运动学 ────┴── 局限: 风险近似失真 ──┴── 局限: >55% 违反约束 ──┘
                                                                                本文局限:
                                                                        · 高斯单峰预测假设
                                                                        · 无真实世界测试
                                                                        · 时延/算力未报告
```

时间轴上的位置：本文是 **MP-RBFN 的“下游补全”**——它不改进网络，而是把网络输出的“快但不可行”的候选，用解析风险筛选 + 轻量优化两条腿修成“可执行且低风险”的轨迹。

## 1 · 核心架构 / 方法总览

### 1.1 系统组件对比

| 模块 | 输入 | 输出 | 训练 / 推理差异 |
|---|---|---|---|
| 风险感知目标状态采样 (III-A4) | 自车状态、道路几何、周围车预测（含不确定度）、参考线 | 一组可行终态 $(x_f,y_f,\theta_f)$，经碰撞阈值 $P_{coll,\max}=0.01$ 过滤 | 无学习；纯几何 + 动力学前向仿真定 $x_{\max}$，式(5) 定 $y_{\min}/y_{\max}$ |
| MP-RBFN 基元生成 [7] | $\mathbf{q}=[x_0,y_0,\theta_0,v_0,\delta_0,x_f,y_f,\theta_f]^\mathsf{T}$ | 时间离散轨迹 $\boldsymbol{\zeta}=\{\mathbf{x}_\tau\}$，$\mathbf{x}_\tau=[x,y,v,\delta,\theta]$ | **离线训练**（PyTorch，>2 million 条 OCP 最优解，MSE）；**在线仅一次前向**，$K=1024$ 个 RBF 中心 |
| 解析碰撞概率评估 (III-B) | 每个候选轨迹各时刻的自车/障碍占据 + 高斯协方差 | 每步 $P_c^\tau$，轨迹级 $P_{c,\zeta}=\max_\tau\{P_c^\tau\}$ | 无学习；向量化式(9)，沿碰撞区边界做一维积分 |
| 候选排序 (III-C) | 轨迹的 $C_v,C_a,C_{\dot a},C_d,C_\theta,C_{\text{coll}}$ | 最优候选 $\tilde{\boldsymbol{\zeta}}=\arg\min C_\zeta$ | 无学习；权重见 Table I（$w_{\text{coll}}=10$ 最大） |
| MPC 精修 (III-C, 式11) | $\tilde{\boldsymbol{\zeta}}$（首末状态 + 全时域参考） | 严格可行的最终轨迹与控制量 | 无学习；**在线求解**，acados + HPIPM，**不含碰撞约束** |

### 1.2 关键机制

**⚡ Eureka Moment：把碰撞风险做成“候选空间的剪枝器”而不是“优化器的约束”，于是非凸避障从 OCP 里彻底消失，优化器退化为一个平滑器——安全由采样层的解析概率保证，可行性由 OCP 保证，两者解耦后各自都能做到极致。**

支撑这个洞见的三块机制：

1. **两级风险过滤**：先过滤“目标状态”（终态层面的粗筛），再评估“沿轨迹每步”的 $P_c$（时序层面的细筛）。终态过滤还把兜底写死：若所有终态都超阈值，保留 **100** 条最低风险轨迹，保证密集场景下采样不空。
2. **精确而非近似的风险度量**：$P_c = \int_\Omega p_{\tilde{\mathbf{x}}}\,d\tilde{\mathbf{x}}$，$\Omega=S_e\oplus S_o$（两个车辆足迹的 Minkowski 和）。相比 Frenetix 的 Mahalanobis 距离近似，它**把车辆形状与真实重叠面积算进去了**——这正是 Fig.7/Fig.8 中“既不撞对向车也不出路面”的关键。
3. **精修阶段故意不要碰撞约束**：因为探索阶段已把候选限制在低风险区，OCP 只需靠近参考 + 压控制量，问题规模与收敛难度大幅下降。

### 1.3 信息流

```
 self state ─┐
 road geom ──┼─→ [风险感知终态采样] ──(P_c < 0.01 过滤)──┐
 prediction ─┘        ↑ 式(5) 车道边界            │
 (mean+cov)           │                          ↓
                  [MP-RBFN]  ──→ 候选轨迹集 {ζ_i} ──→ [解析 P_c 评估] ──→ [多目标代价 C_ζ 排序]
                   (1 次前向)                        (式6–9)               (Table I, w_coll=10)
                                                                              │ 选最优 ζ̃
                                                                              ↓
                                              [MPC 精修 式(11), 无碰撞约束] ──→ 执行轨迹
                                              acados/HPIPM, 同一车辆模型式(3)(4)
```

## 2 · 数学核心

📌 **Napkin Formula**：
$$P_c=\Pr\big(\tilde{\mathbf{x}}\in S_e\oplus S_o\big),\quad \tilde{\mathbf{x}}\sim\mathcal{N}(\boldsymbol{\mu}_o-\boldsymbol{\mu}_e,\ \boldsymbol{\Sigma}_o+\boldsymbol{\Sigma}_e)$$
——碰撞概率就是“相对位姿落进 Minkowski 和区域”的高斯质量；白化后它退化成一维误差函数的乘积。

**目标**：给任意候选轨迹一个**形状感知、时序聚合**的标量风险，且必须便宜到能在每个采样候选上算。

**公式链条**：

1. 定义（式6）：$P_c=\iint I_c\,p_{\mathbf{x}_e}p_{\mathbf{x}_o}\,d\mathbf{x}_o d\mathbf{x}_e$，$I_c$ 为占据重叠指示函数。变量：$\mathbf{x}_e,\mathbf{x}_o$ 自车/障碍位姿。
2. 换元到相对位姿（式7）：$P_c=\int_\Omega p_{\tilde{\mathbf{x}}}\,d\tilde{\mathbf{x}}$，$\Omega=S_e\oplus S_o$；$p_{\tilde{\mathbf{x}}}=p_{\mathbf{x}_o}*p_{\mathbf{x}_e}$。
3. 高斯闭合（式8）：$\tilde{\boldsymbol{\mu}}=\boldsymbol{\mu}_o-\boldsymbol{\mu}_e$，$\tilde{\boldsymbol{\Sigma}}=\boldsymbol{\Sigma}_o+\boldsymbol{\Sigma}_e$——**自车与障碍的不确定度可加**（独立假设）。
4. 白化（数值条件数）：$\hat{\mathbf{x}}=W(\tilde{\mathbf{x}}-\tilde{\boldsymbol{\mu}})$，$W^\top W=\Sigma_x^{-1}$ ⇒ $p(\hat{\mathbf{x}})=p(\hat x)p(\hat y)$ 各向同性、可分离。
5. 降维（式9）：沿 $\partial\Omega$ 的 $N$ 段边界，每段对 $\hat y$ 用 CDF 差、对 $\hat x$ 再积一次：
$$P_c=\sum_{n=1}^{N}\int_{\hat x_{l,n}}^{\hat x_{h,n}}p_{\hat x}\big(F_{\hat y}(\hat y_{h,n})-F_{\hat y}(0)\big)\,d\hat x$$
6. 时序聚合：$P_{c,\zeta}=\max_{\tau\in T}\{P_c^\tau\}$（取最坏时刻，保守但可解释）。
7. 进代价（式10 / Table I）：$C_{\text{coll}}=(P_{c,\zeta}\cdot 100)^2$，$w_{\text{coll}}=10$。

**直觉**：二维多边形重叠积分没有闭式解，但“白化 + 只沿边界积 + 一维高斯可分离”把它变成 $N$ 次一维积分；而 `×100 再平方` 是把 $[0,0.01]$ 的概率拉伸成 $[0,1]$ 的代价尺度，避免风险项被速度/偏移项淹没。

## 3 · 带数字走一遍（玩具设定，非论文实验）

**设定**（明确为玩具，仅用论文给出的车辆宽度 $w=1.6\,\mathrm{m}$ 与阈值 $0.01$ 作为锚点）：把障碍车足迹近似为 $4.0\times1.6\,\mathrm{m}$ 的矩形（长为示范假设），自车同尺寸；相对位姿高斯各向同性，$\sigma_x=\sigma_y=0.5\,\mathrm{m}$（白化后即为单位方差）。

**Step 1 — 构造碰撞区**：$\Omega=S_e\oplus S_o$ 为 Minkowski 和，两矩形同向时半宽为 $a=4.0\,\mathrm{m}$（纵向）、$b=1.6\,\mathrm{m}$（横向）。

**Step 2 — 算一次 $P_c$**：设相对均值 $\tilde{\boldsymbol{\mu}}=(0,\ 2.0\,\mathrm{m})$（即横向净距 2 m）。
$$P_c=\underbrace{\big[\Phi(\tfrac{4.0}{0.5})-\Phi(\tfrac{-4.0}{0.5})\big]}_{\approx 1}\cdot\big[\Phi(\tfrac{1.6-2.0}{0.5})-\Phi(\tfrac{-1.6-2.0}{0.5})\big]=\Phi(-0.8)-\Phi(-7.2)\approx 0.2119$$
（若纵向也用 3.0 m 半宽则 $\Phi(-0.8)\approx0.2119$ 不变——纵向几乎必然重叠，横向决定一切。）

**Step 3 — 对照阈值**：$P_c\approx0.21 \gg P_{coll,\max}=0.01$ ⇒ 该终态被丢弃。

**Step 4 — 反解“要多少净距才安全”**：要求单侧尾概率 $<0.01$ ⇒ $(\Delta y-1.6)/0.5>2.326$ ⇒ $\Delta y>2.76\,\mathrm{m}$。即 $\sigma=0.5\,\mathrm{m}$ 的不确定度下，横向需约 **2.8 m** 才算 1% 风险以内——这解释了 Fig.6 中“混合法障碍距离代价分布有更高的最大值但不更高均值”：它敢在 1% 阈值附近贴过去，而不会无脑拉开距离。

**Step 5 — 代价尺度感**：若 $P_{c,\zeta}=0.01$，则 $C_{\text{coll}}=(0.01\times100)^2=1$，加权后 $10$；若降到 $0.005$，$C_{\text{coll}}=0.25$，加权 $2.5$。而 $w_v=1$（有终态加成时为 4）——风险项在量级上与速度跟踪项同权甚至更大，**排序实际由风险主导**，这与“碰撞率显著下降、成功率不降”的实验结果是自洽的。

## 4 · 工程视角

| 维度 | 论文给出的信息 | 说明 |
|---|---|---|
| 单次规划时延 | **论文未报告** | 全文只定性称 MP-RBFN “low inference times” / “rapid trajectory inference”，无 ms 级数字 |
| 控制周期 / 重规划频率 | 规划时域 $T=3\,\mathrm{s}$、重采样步长 $\Delta t=0.1\,\mathrm{s}$ | 即 30 个离散点；**实际重规划周期论文未报告** |
| 硬件型号 | **论文未报告** | 全部实验为 CommonRoad 仿真，未提 CPU/GPU |
| 显存 / 内存 | **论文未报告** | 网络为 PyTorch 实现，$K=1024$ 个 RBF 中心；未给参数量或显存 |
| 求解器 | acados（NLP）+ HPIPM（QP 子问题） | 精修 OCP 的落地栈，论文明确 |
| 候选规模 | 采样密度 $dx/dy=2\,\mathrm{m}$、$d\theta=0.16\,\mathrm{rad}$；兜底保留 **100** 条最低风险候选 | 候选数由终态网格 × 朝向网格决定，论文未给最终候选条数 |
| 部署约束（结构性） | 精修阶段**不含碰撞约束** | 这是复杂度可控的根因；代价是安全性完全押在采样层的 $P_c$ 上 |

**Trade-off 读取**：真正的“实时性论证”不是数字，而是**问题结构的削减**——(a) 网络只做一次前向替代在线 OCP；(b) 优化问题去掉非凸碰撞约束；(c) 用学习先验给 OCP 提供近似最优初值，降低对初始化敏感度与局部最优风险（Discussion 明确这样表述）。若要在实车上落地，**唯一未验证的关键量就是“候选条数 × 30 步 × 解析 $P_c$ × 障碍数”的向量化耗时是否塞进控制周期**——论文没有回答，属于必须自测的 `UNVERIFIED` 项。

## 5 · 数据与评测

**数据 / 场景来源**：全部实验在 **1000 个 CommonRoad benchmark scenarios** 上完成（原文：“All experiments are performed on 1000 CommonRoad benchmark scenarios [37]”）；车辆参数取自 [37]（Table II）。网络训练数据为 **more than 2 million** 条离线 OCP 最优解（来自 [7]）。

**对比基线（关键区分）**：
- **Frenetix [12]**：**已有的 SOTA 解析采样规划器**（多项式 jerk-minimal 基元 + Mahalanobis 距离碰撞风险近似）——是外部基准，不是本文自建。
- **MP-RBFN only**：**本文消融变体**——只用同一套学习基元生成，去掉优化精修。
- **MPC only**：**本文消融变体**——纯优化式，在式(11) 上外挂式(9) 的碰撞风险与式(12) 道路边界 barrier（$d_{\min}=0.5\,\mathrm{m}$）。

**指标与结果（逐字取自全文）**：

| 指标 | Hybrid（本文） | Frenetix | MP-RBFN only | MPC only |
|---|---|---|---|---|
| Collision 率 | **24%** | 33% | 35% | 69% |
| Success 率 | **52%** | 52% | 52% | 26% |
| 可行性（CommonRoad drivability checker [41]） | **96%** | 83% | “violate vehicle constraints in more than 55% of the scenarios” | 论文未报告 |
| Time Limit | 方向性：本文 **高于** Frenetix 与 MP-RBFN only，但这些情况保持无碰撞 | — | — | — |

Fig.5 的聚合柱状图另给出时间上限/无效轨迹的分项百分比（图注数值序列含 14%、13%、5%、10%、3%、7%、5% 等），但正文未逐项与各方法一一对应标注，故此处不擅自配对。

**评测条件说明**（避免误读）：碰撞率是在 1000 个固定场景上的**开环/闭环混合仿真统计**，不含真实世界；"成功"指在场景时间上限内到达目标；"可行性"通过把规划控制量前向仿真后与车辆极限比对得到——即**它检验的是运动学一致性，不是安全性**。Fig.6 的代价比较为**归一化后**的障碍距离 / 转向率 / 纵向 jerk，只能读分布形状不能读绝对值。

## 6 · 能力与失败模式

**能做（有据可依）**：
- 在密集/对向交通中做出“贴着 1% 风险走”的机动：Fig.7 左转绕对向车且不出路面；Fig.8 只轻微向车道中心偏移，既增大对前车净距又保持对对向车距离。
- 把不可行候选修成可行：$96\%$ vs Frenetix $83\%$ vs MP-RBFN only $>55\%$ 违反约束。
- 给出**可验证**的风险数字：$P_c$ 是解析量，可复核；精修阶段的可行性由 OCP 约束显式保证——这是它相对纯学习规划的核心卖点（Discussion 明示）。
- 转向率分布更集中、纵向 jerk 更低（Fig.6），说明精修既保可行又保舒适。

**不能做 / 会失败**：
- **不敢前进**：Time Limit 比例高于 Frenetix 与 MP-RBFN only，作者解释为“当没有足够低风险候选时选择不推进”。这是 $P_{coll,\max}=0.01$ 硬阈值 + “兜底仅保 100 条最低风险”的直接后果——**保守性换来的安全**。
- **绝对碰撞率仍高**：24% 的场景仍碰撞，说明解析 $P_c$ 只覆盖“已知预测 + 高斯不确定度”，对预测错误无能为力。
- **OOD 机动未覆盖**：作者自述“performance in rare or out-of-distribution scenarios remains to be examined, as the learned primitives may not sufficiently cover all required maneuvers”。
- **多模态交互缺失**：预测被假设为外部模块提供，且风险计算用单一高斯（式8 的可加性要求单峰）；作者把“捕捉交通多模态的概率预测”列为未来工作。

### 隐含假设 (Hidden Assumptions)

1. **周围车预测是单峰高斯且已给定**：式(8) 的 $\tilde{\boldsymbol{\Sigma}}=\boldsymbol{\Sigma}_o+\boldsymbol{\Sigma}_e$ 依赖独立性与高斯性；真实交互（让行/抢行）是多峰的，此时 $P_c$ 会被系统性低估。
2. **自车不确定度可被上游量化**：$\boldsymbol{\Sigma}_e$ 来自定位/控制误差传播，论文未建模其来源，默认“有且准”。
3. **车辆 = 非线性运动学单轨模型**（式3）：无轮胎侧偏、无载荷转移，$a_{\text{lat}}$ 上限 $4.9\,\mathrm{m/s^2}$ 之外的真实极限行为未验证。
4. **风险 = 空间占据重叠**：不含遮挡导致的认知不确定性、不含法规/路权语义风险。
5. **局部规划闭环**：终态在 3 s 内可达、横向边界由参考线附近道路几何给出（式5），默认全局路线已给定且合理。
6. **仿真可迁移**：CommonRoad 场景分布 ≈ 真实城市分布；论文明确“will test in real-world”尚未做。

## 7 · 与相关工作对比

| 方法族 | 代表 | 基元来源 | 风险处理 | 可行性保证 | 主要短板 |
|---|---|---|---|---|---|
| 解析采样 | Frenetix [12]；jerk-minimal [5] | 1D 点质量线性化解析解 / 多项式 | Mahalanobis 距离近似 | 无（本文测得其可行率 83%） | 形状不敏感、易违反车辆极限 |
| 几何采样 | 多项式 [6]、样条 [16]、回旋线 [17]、Bézier [18] | 几何曲线拟合动力学 | 多靠代价函数 | 弱 | 需调参、动力学近似 |
| 纯优化 | 本文 MPC only 变体；[3] | — | 本文用式(9) + barrier 式(12) | 强（显式约束） | 非凸 ⇒ 局部最优（本文实测 69% 碰撞） |
| 学习基元 | MP-RBFN [7]；RL [4]；多项式网络 [8] | 神经网络拟合 OCP | 通常无显式概率 | 无（本文实测 >55% 违反约束） | 不可解释、不可验证 |
| 风险感知（VaR/CVaR/风险场） | [24,26,27]；[31–36] | 各异 | 连续风险度量 / 概率占据 | 因方法而异 | 常与采样或优化强耦合，算不起 |
| **本文（混合）** | — | RBFN 学习 jerk-minimal | **解析占据重叠概率（形状感知）** | **MPC 精修显式保证（96%）** | 保守致 Time Limit 偏高；依赖单峰高斯预测 |

**面试 Tip（被问到“这工作和 Frenetix / MP-RBFN 什么关系”怎么答）**：不要说“我们提了三个基线对比”，要这样说——**Frenetix 是已有 SOTA 解析采样规划器，我们把它当外部参照；MP-RBFN 是我们复用的学习基元生成器（[7]），"MP-RBFN only" 是去掉精修的消融；"MPC only" 是把我们的解析风险项塞进纯优化器的消融。三者一起把"基元质量 / 风险度量精度 / 可行性保证"三个因素拆开归因：碰撞率下降主要归因于解析概率（vs Frenetix 的 Mahalanobis），可行性从 >55% 违反跳到 96% 主要归因于 MPC 精修。**

## 8 · GitHub-validated pitfalls (atlas 联动, 2026-12-13)

**Repo 状态说明（诚实标注）**：论文正文出现纯文本串 `https://github.com/TUM-AVS/Risk-Aware-Motion-Planning`（“The code is available as open-source software”），但在所给全文中该串**未以可点击超链接形式嵌入**，且论文为 “submitted to the IEEE for possible publication” 的预印本状态。因此按本 atlas 的判定规则，**按“无 repo 信号”处理**：不引用任何 issue 编号、commit、日期或社区报告。以下 3 条 pitfall 均由 **§6 的失败模式 × 本文的方法约束** 机械推导而来，**未经 issue 验证**，落地前请自行实测。

- **P1 · 硬阈值 + 兜底导致的“原地等待”死锁**
  失败模式依据：§6 “Time Limit 比例高于 Frenetix 与 MP-RBFN only，这些情况保持无碰撞”。
  方法约束依据：III-A4 规定 $P_{coll,\max}=0.01$ 过滤终态，且“若全部超阈值则只保留 100 条最低风险轨迹”。
  推导：在密集对向/汇流场景，若**所有**采样终态的 $P_c>0.01$，规划器只会从 100 条候选中挑“最不坏”的一条——而代价函数同时含 $C_v,C_d$ 的参考跟踪项，若这 100 条都严重偏离参考，速度项也大，选出的可能是“最慢的那条”。表现出来就是车停在路口不动，直到场景时间上限。**工程含义**：部署时必须加一个“停滞检测 → 临时放宽 $P_{coll,\max}$ 或切换保守机动库”的 supervisor，否则在真实路口会被后车按喇叭。

- **P2 · 高斯单峰假设在交互场景下系统性低估风险**
  失败模式依据：§6 “多模态交互缺失”“rare/OOD 场景待考察”。
  方法约束依据：式(8) 只用 $\tilde{\boldsymbol{\mu}}=\boldsymbol{\mu}_o-\boldsymbol{\mu}_e$、$\tilde{\boldsymbol{\Sigma}}=\boldsymbol{\Sigma}_o+\boldsymbol{\Sigma}_e$ 一个高斯；式(9) 的边界积分明确只对单一 $p_{\hat x}p_{\hat y}$ 做积分。
  推导：若上游预测给出**双峰**（前车 50% 让行 / 50% 抢行），把它压成一个均值落在两峰之间的高斯后，$\tilde{\boldsymbol{\Sigma}}$ 被“抹宽”但质量被摊薄——在真正危险的那一峰附近 $p_{\tilde{\mathbf{x}}}$ 反而变小，$P_c$ 低于真实碰撞概率。**表现**：预测模块给出高不确定度时，规划器反而更“敢冲”，这与其“风险感知”的名义相反。**工程含义**：把 $P_c$ 从“单高斯”改成“混合高斯取 max 或加权和”（作者已列为未来工作），或在预测熵高时强制把 $P_{coll,\max}$ 收紧。

- **P3 · 精修 OCP 一旦求解失败，安全性无回退路径**
  失败模式依据：§6 “MP-RBFN only 的 state transitions 在 >55% 场景违反车辆约束”——即未精修的基元本身不可执行。
  方法约束依据：III-C 的精修 OCP 用 acados + HPIPM，且**故意不含碰撞约束**（“without the need for computationally prohibitive additional collision constraints”），安全性完全由上游 $P_c$ 过滤承担。
  推导：精修阶段是**唯一**保证运动学可行性的环节；若在实车控制周期内 acados 未收敛（初值来自学习基元，OOD 机动下初值差 ⇒ 迭代数上升），只能降级执行 $\tilde{\boldsymbol{\zeta}}$ 或上一周期轨迹。前者按本文自己的测量有 >55% 概率违反约束，后者在动态场景中风险未知。**工程含义**：必须记录求解器返回码并设计降级策略（例如把 $a,\dot\delta$ 直接裁剪到 Table II 的硬边界后再下发），不能假设“MPC 一定解得出来”。

---

[← Back to navigation README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文（预印本，submitted to IEEE）· 未在真机复现的数字标 `UNVERIFIED`；§4 全部时延/算力/硬件项论文未报告；§8 无 repo 信号，pitfall 为推导项。

[//]: # "<!-- source: https://arxiv.org/abs/2607.26802 -->"
