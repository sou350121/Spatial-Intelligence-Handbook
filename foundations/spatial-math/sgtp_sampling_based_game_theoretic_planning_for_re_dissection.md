[//]: # "<!-- ontology-5axis
problem: navigation
representation: n/a
sensor: n/a
paradigm: geometric
time: incremental
ref: ../../cheat-sheet/ontology.md §5
-->"

# 采样式博弈规划：面向实时多车自动驾驶赛车的 SGTP (SGTP: Sampling-based Game-Theoretic Planning for Real-Time Multi-Vehicle Autonomous Racing)

> **发布时间**：arXiv 2607.25388（论文全文版本，2026 年）
> **论文 / 模型名**：SGTP（Sampling-based Game-Theoretic Planning）
> **核心定位**：把博弈论 Iterative Best Response（IBR）的每一次 best-response 子问题，从"解非凸 MPC"换成"GPU 并行采样 K 条控制序列 + 博弈代价排序 + 硬约束可行性过滤"，在 0.095 s 量级给出多车竞速的对抗行为。

多车轮对轮（wheel-to-wheel）竞速要求规划器既产出**多样化的对抗策略**（跟车、封堵、抢线、超车），又能在策略之间**可靠切换**；优化类方法（MPCC/MPC）对初值敏感、耗时抖动，采样式方法（MPPI）用软惩罚避撞、近距离时给出不可行机动，而学习类方法又难以解释。本文的结论是：**用采样近似 best response、用硬可行性过滤保证安全、用一个"博弈感知代价"塑造对抗**，三者组合可以在 F1TENTH 仿真里以 95.24% 胜率、99.35% 完成率、0.095 s 平均单次规划时间跑满 50 s 的对抗赛。

## X-Ray 开场

这篇论文要解决的问题是：**多车竞速中"想赢"和"算得快、不撞车"三者互相冲突**——博弈论要求反复求解各自的 best response，而每个子问题若用 MPC 解，非凸、初值敏感、耗时不可预测。它的做法是：把每个 best response 子问题降级为"采样 K 条控制序列 → 用新设计的 game-aware cost（contest / longitudinal / blocking / safety 四项）排序 → 用赛道边界 + 车间碰撞的**硬**检查筛掉不可行样本 → 取最低代价可行样本"，再把这一层嵌回 IBR 循环，最后给 ego 加一次额外的 best response。

对 spatial AI 研究者意味着：**"采样式近似 + 硬可行性过滤"可以作为非凸博弈子问题的一种通用廉价求解器**，把不可控的优化时间换成可控的 GPU 批处理时间；同时它提醒我们，"最后一个行动者（last mover）优势"这类博弈结构假设，会直接写进评测数字里。

## 📍 研究全景时间线

```
规则/行为库           优化/预测控制             采样式                学习式          博弈+采样(本文)
FSM Race Stack ──► MPCC / EVO-MPCC ──► MPPI / Biased-MPPI ──► End2Race / CFM ──► SGTP
[2] 实车验证         [28] 实车验证          [22][23] 软惩罚避撞     [9][10] 不可解释   IBR + GPU采样
[27] Sampling Lattice ─┘                      │                                    │
                                              │                     [20] IBR-MPC（IBR 内嵌 MPC）──┘
                                              │                          ▲ 非凸/初值敏感/CT 1.903s
                                              └── 近距离轮对轮时出不可行机动
                                                                       
本文位置：把 IBR 的子问题求解器"MPC → 采样"，并补上 MPPI 缺的硬可行性层
本文局限：纯仿真（F1TENTH Gym）、运动学自行车模型、低速 1:10 尺度、权重手工调、
          对手由同一规划器控制（自博弈）、ego 享有额外一次 best response（last-mover 优势）、
          无感知/状态估计/执行延迟建模
未来（作者自述）：减少调参 + 引入 world-model 的对手风格识别
```

## 1 · 核心架构 / 方法总览

### 1.1 系统组件对比表

| 模块 | 输入 | 输出 | 训练/推理差异 | 备注 |
|---|---|---|---|---|
| 赛道参考 $\mathcal{G}$ | 赛道地图（左/右宽度） | 最小曲率 raceline 的路点 $\{(\mathbf{x}^r_j, w^L_j, w^R_j)\}$ + 连续插值 $\mathbf{x}^r(s), w^L(s), w^R(s)$ | 离线一次（按 [26] 生成） | 全部车辆共享同一条参考线 |
| Frenet 投影 | 状态 $\mathbf{x}_{i,t}$、$\mathcal{G}$ | 进度 $s_{i,t}$、横向偏移 $d_{i,t}$ | 推理 | 所有代价/约束都在 Frenet 里算 |
| 采样器 | 名义控制序列 $\overline{\bm U}^{\ell}_{i,t}$（上轮 warm-start） | $K$ 条扰动控制序列，投影到 $\mathcal{U}$ | 推理（无学习） | $\epsilon\sim\mathcal N(0,\mathrm{diag}(\sigma_a^2,\sigma_\delta^2))$，$\Pi_{\mathcal U}$ 只做裁剪 |
| 动力学 rollout | 采样控制 + 当前状态 | $K$ 条轨迹 $\bm\xi^{(k,\ell)}_{i,t}$，步长 $H$ | 推理，GPU 并行 | 运动学自行车模型 $\bm f(\cdot)$ [25] |
| Game-aware cost | 候选轨迹 × 对手预测轨迹 $\widehat{\bm\Xi}^{\ell}_{-i}$ × $\mathcal{G}$ | 标量 $c^{(k)}_i = c_{\text{track}} + w_{\text{game}}c_{\text{game}}$ | 推理 | 4 项：contest / long / block / safety |
| 可行性选择 | 排序后的候选 + 边界/碰撞检查 | 最低代价可行样本 $k^\star$；全不可行则走 least-violation fallback | 推理 | **硬**约束，非软惩罚 |
| IBR 循环 | 全体车辆 | 轮转更新各自 best response，共 $L_{\text{IBR}}$ 轮 | 推理 | 对手预测固定为上一轮解 |
| 额外 ego 响应 | 最终对手预测 | ego 的最终轨迹 | 推理 | 仅在 IBR 结束后给 ego 一次（last-mover 优势） |

### 1.2 关键机制

**⚡ Eureka Moment：IBR 的 best-response 子问题不需要"解"——只要"采 + 筛 + 排"就够好了。**

非凸 MPC 子问题的痛点是收敛质量与耗时都依赖初值；但若把"最优"降级为"在我的 $K$ 个样本里挑一个既可行又代价最低的"，则①耗时变成常数（$O(KH)$ GPU 批处理），②初值只影响采样中心（$K$ 个样本本身就提供了探索），③安全性不再靠软惩罚"劝"，而是靠 $h^{(k)}_i=b^{(k)}_i o^{(k)}_i$ 这个 0/1 指示器"拦"。第三个点是本文与 MPPI 的分水岭：MPPI 只有 $c_{\text{safety}}$ 这一项软惩罚，而 SGTP 在软惩罚之外还有 $h^{(k)}_i$。

第二个关键设计是 **game-aware cost 的四项"渐进塑形"**（论文原话是 progressively shape the interaction）：contest 项把轨迹**留在有意义的对抗窗口内**（$|s_{i,t+H}-s_{j,t+H}|<s_{\text{contest}}$ 时给负代价奖励），long 项推**前进优势**，block 项在"我已领先 $s_{\text{role}}$ 但仍在 $s_{\text{contest}}$ 内"时奖励**横向对齐封堵**，safety 项罚**间距不足**。四项互补，才让"封堵—轮对轮—伺机超车"这类多行为从单一代价里**涌现**出来，而不是靠 FSM 显式写状态机。

### 1.3 信息流

```
                    ┌─────────────────── 每个 planning step t ───────────────────┐
赛道地图 ──[26]──► 𝒢 ──┐                                                        │
                       │                                                        │
当前状态 X_t ──────────┼──► [初始化] 距离法避撞，无 game-aware cost             │
                       │        │                                               │
                       │        ▼                                               │
                       │   for ℓ = 1..L_IBR (=2):                               │
                       │     for each vehicle i:                                │
                       │       对手预测 ← 上一轮解 Ξ̂^ℓ_{-i}                      │
                       │       采样 K(=128) 条 Û+ε → Π_𝒰 → f(·) 并行 rollout      │
                       │       │                                                │
                       │       ├─► c_game (4项) + c_track ──► c_i^(k)  (Eq.9)   │
                       │       └─► b_i^(k) 边界 ∧ o_i^(k) 碰撞 ──► h_i^(k) 0/1  │
                       │       选 k* = argmin_{h=1} c_i^(k)                     │
                       │       选中的控制序列 warm-start 下一轮                 │
                       │        │                                               │
                       │        ▼                                               │
                       └──► ego 额外一次 best response（用最终对手预测）        │
                                  │                                             │
                                  ▼                                             │
                            纯追踪控制器 [9] 跟踪 ────────────────────────────► 下一 step
```

## 2 · 数学核心

📌 **Napkin Formula**

$$k_i^\star=\arg\min_{k\ \text{s.t.}\ h^{(k)}_i=1}\Big[\underbrace{\|\mathbf{x}^{(k)}-\mathbf{x}^r\|^2_{\mathbf Q}+\|\mathbf{u}^{(k)}\|^2_{\mathbf R}+\|\Delta\mathbf{u}^{(k)}\|^2_{\mathbf S}}_{c_{\text{track}}}+\;w_{\text{game}}\sum_{j\neq i}\underbrace{\big(c_{\text{contest}}+c_{\text{long}}+c_{\text{block}}+c_{\text{safety}}\big)_{ij}^{(k)}}_{c_{\text{game},ij}}\Big]$$

一句话：**在通过边界与碰撞硬检查的样本里，挑"跟踪代价 + 博弈代价"最低的那条**。

### 2.1 目标与分解

多车竞速被写成广义纳什均衡问题（GNEP），用 IBR 求解：固定对手策略解自己的。IBR 的第 $\ell$ 轮、车辆 $i$ 的子问题是

$$k_i^{\star,\ell}=\arg\min_{k:\ h_i^{(k,\ell)}=1} c_i\big(\bm\xi_{i,t}^{(k,\ell)},\ \widehat{\bm\Xi}^{\ell}_{-i,t},\ \mathcal G\big)$$

| 变量 | 含义 |
|---|---|
| $\mathcal I=\{1,\dots,n_v\}$，$\mathcal I_{-i}$ | 全体车辆 / 除 $i$ 外的对手集合 |
| $\mathbf x_{i,t}=[x,y,\psi,v]^\top$，$\mathbf u_{i,t}=[a,\delta]^\top$ | 状态（位置、航向、速度）/ 控制（纵向加速度、前轮转角） |
| $\mathbf x_{i,t+1}=\bm f(\mathbf x_{i,t},\mathbf u_{i,t})$ | 运动学自行车模型 [25] |
| $H=12$，$\Delta t$ | 预测步数 / 单步时长（$H\Delta t=1.2$ s） |
| $K=128$，$L_{\text{IBR}}=2$ | 每车采样数 / IBR 轮数 |
| $s_{i,t}, d_{i,t}$ | 沿 raceline 的 Frenet 进度 / 横向偏移 |
| $\alpha_{ij,t}$ | 长程项的**自适应权重**，车距越近代价越重 |

### 2.2 四项博弈代价

**① Contest（对抗窗口维持）**，$I^{(k)}_{ij,H}=\mathbb 1\big[|\Delta s^{(k)}_{ij,t+H}|<s_{\text{contest}}\big]$，$s_{\text{contest}}=8.0$ m：

$$c_{\text{contest},ij}^{(k)}=-w_{\text{contest}}I_{ij,H}^{(k)},\quad w_{\text{contest}}=1.0$$

直觉：**负代价奖励"留在可以打的范围里"**——别把对手甩开 20 m 就以为赢了，那已经不在对抗，也就学不到轮对轮。

**② Longitudinal（前进优势）**，$\Delta s^{(k)}_{ij,t+H}=s^{(k)}_{i,t+H}-\hat s_{j,t+H}$：

$$c_{\text{long},ij}^{(k)}=-w_{\text{long}}\,\alpha_{ij,t}\,\Delta s^{(k)}_{ij,t+H},\quad w_{\text{long}}=2.0$$
$$\alpha_{ij,t}=\Big(1+|\Delta s_{ij,t}|(s_{\text{contest}}+\epsilon)^{-1}\Big)^{-1}$$

直觉：terminal gap 越正代价越小；$\alpha$ 让"两车贴近时"这条奖励更值钱，"已经拉开"时自动贬值——**互动相关性门控**。

**③ Blocking（封堵对齐）**，取 horizon 尾段 $\mathcal T_{\text{tail}}$（末 $\mu_{\text{tail}}=0.3$）的平均横向偏移：

$$c_{\text{block},ij}^{(k)}=-\gamma_{\text{block},ij}\big(1+\Delta d^{(k)}_{ij,\text{tail}}\big)^{-1},\quad \Delta d^{(k)}_{ij,\text{tail}}=|\bar d^{(k)}_i-\bar d_j|$$
$$\gamma_{\text{block},ij}=w_{\text{block}}\mathbb 1[\Delta s_{ij,t}>s_{\text{role}}]\mathbb 1[\Delta s_{ij,t}<s_{\text{contest}}],\quad w_{\text{block}}=10.0,\ s_{\text{role}}=1.0$$

直觉：**只在"我领先 ≥1 m 但还没跑出 8 m"时激活**——这时把车身横向压到对手预测位置，堵死它的线；横向越贴合（$\Delta d$ 越小）罚得越重（负代价越大）。

**④ Safety（安全间距）**，$g^{(k)}_{\min,ij}=\min_{\tau}\|\mathbf p^{(k)}_{i,t+\tau}-\hat{\mathbf p}_{j,t+\tau}\|_2$：

$$c_{\text{safety},ij}^{(k)}=w_{\text{safety}}\big[\max(0,g_{\text{safe}}-g^{(k)}_{\min,ij})\big]^2,\quad w_{\text{safety}}=50.0,\ g_{\text{safe}}=1.0\text{ m}$$

直觉：二次罚，违反越多罚越狠；权重最大（50 vs 1/2/10），压过一切竞争性奖励。

### 2.3 硬可行性层（与软惩罚的区别）

| 检查 | 量 | 阈值 | 指示器 |
|---|---|---|---|
| 赛道边界 | $\rho^{(k)}_{\text{bd},i}=\min_\tau\min\big(w^R(s)+d,\ w^L(s)-d\big)$ | $m_{\text{bd}}=0.515$ m | $b_i^{(k)}=\mathbb 1[\rho_{\text{bd},i}^{(k)}\ge m_{\text{bd}}]$ |
| 车间碰撞 | $\rho^{(k)}_{\text{obs},i}=\min_{j\in\mathcal I_{-i}}g^{(k)}_{\min,ij}$ | $d_{\text{col}}=0.9$ m | $o_i^{(k)}=\mathbb 1[\rho_{\text{obs},i}^{(k)}\ge d_{\text{col}}]$ |
| 联合 | — | — | $h_i^{(k)}=b_i^{(k)}o_i^{(k)}$ |

**注意两个阈值不同**：软惩罚从 $g_{\text{safe}}=1.0$ m 就开始扣分，硬拒绝要到 $d_{\text{col}}=0.9$ m 才触发——即"劝阻区间 (0.9, 1.0) m"比"禁止区间"更宽，给规划器留了梯度但兜底在 0.9。

全不可行时走 fallback：$\nu^{(k)}_i=\nu_{\text{bd},i}^{(k)}+\nu_{\text{obs},i}^{(k)}$（各自是超出阈值的量），取 $k^\star=\arg\min_k\nu^{(k)}_i$——**最小违规**而非崩溃。

## 3 · 带数字走一遍（玩具示例，数值为演示设定）

> ⚠️ 下面是一个 **1v1 的一维 Frenet 玩具推演**，只为了让公式可手算；权重用论文给定值 $[w_{\text{contest}},w_{\text{long}},w_{\text{block}},w_{\text{safety}}]=[1.0,2.0,10.0,50.0]$、$w_{\text{game}}=60$、$s_{\text{contest}}=8.0$ m、$s_{\text{role}}=1.0$ m、$g_{\text{safe}}=1.0$ m、$d_{\text{col}}=0.9$ m、$m_{\text{bd}}=0.515$ m。

**设定**：当前 ego 落后对手 $\Delta s_{ij,t}=-1.5$ m，故

$$\alpha_{ij,t}=\big(1+1.5/8.0\big)^{-1}=1/1.1875=0.8421$$

两个候选（$H$ 步后）：

| | 候选 A：继续跟车 | 候选 B：抢线超前 |
|---|---|---|
| terminal $\Delta s^{(k)}_{H}$ | $-1.0$ m | $+3.0$ m |
| 最小间距 $g_{\min}$ | $1.20$ m | $0.95$ m |
| 尾段横向差 $\Delta d_{\text{tail}}$ | $1.50$ m | $0.40$ m |

**候选 A 逐项**（$|{-1.0}|<8$ → $I=1$；$\Delta s_t=-1.5$ 不满足 $>s_{\text{role}}$ → block 不激活；$1.20>1.0$ → safety 为 0）：

- $c_{\text{contest}}=-1.0\times1=-1.000$
- $c_{\text{long}}=-2.0\times0.8421\times(-1.0)=+1.684$
- $c_{\text{block}}=0$，$c_{\text{safety}}=0$
- $c_{\text{game}}=-1.000+1.684=0.684$ → $w_{\text{game}}c_{\text{game}}=41.05$

**候选 B 逐项**（$|3.0|<8$ → $I=1$；block 仍不激活；$0.95<1.0$ → safety 扣分）：

- $c_{\text{contest}}=-1.000$
- $c_{\text{long}}=-2.0\times0.8421\times3.0=-5.053$
- $c_{\text{safety}}=50.0\times(1.0-0.95)^2=50.0\times0.0025=0.125$
- $c_{\text{game}}=-1.000-5.053+0.125=-5.928$ → $w_{\text{game}}c_{\text{game}}=-355.7$

**结论**：若两者 $c_{\text{track}}$ 相近，B 以约 397 的加权差距胜出；再查硬可行性——$\rho_{\text{obs}}=0.95$ m $\ge d_{\text{col}}=0.9$ m ✔，边界假设也通过 ✔，故 $h=1$，**B 被选中**。

**换一个候选 C：terminal gap 冲到 $+12$ m**（甩开对手）：$\alpha=1/(1+12/8)=0.4$，$c_{\text{contest}}=0$（出窗口，$I=0$），$c_{\text{long}}=-2.0\times0.4\times12=-9.6$。可见在论文默认权重下，**long 项在出窗口后仍然继续加分**，contest 项只是一次性的 $1.0$ 级 shaping；因此 contest 的真正作用是在"多个候选 terminal gap 接近"时做 tie-break，把解**推向窗口边缘而不是无限拉开**。

**再换候选 D：最小间距 $0.80$ m**：$c_{\text{safety}}=50\times(1.0-0.8)^2=2.0$，软代价虽只 +120（加权），但 $\rho_{\text{obs}}=0.80<0.9$ → $o^{(k)}=0$，**直接出局**，无论其代价多低。这就是"软惩罚 + 硬过滤"双层设计的价值。

## 4 · 工程视角

| 项目 | 数值 | 来源 |
|---|---|---|
| 硬件 | NVIDIA GeForce RTX 4060 GPU | 论文原文（§IV-B） |
| 采样数 $K$ | 128 | 论文原文 |
| 预测步数 $H$ / horizon | 12 / 1.2 s | 论文原文 |
| IBR 轮数 $L_{\text{IBR}}$ | 2（+ ego 额外 1 次响应） | 论文原文 |
| $\sigma_a,\sigma_\delta$ | 0.335, 0.025 | 论文原文 |
| $CT_{\text{mean}}$（SGTP） | **0.095 s** | Table I |
| $CT_{\text{std}}$（SGTP） | 0.004 s | Table I |
| $CT_{\max}$（SGTP） | 0.102 s | Table I |
| 单次规划内部批次数（推导） | $L_{\text{IBR}}\times n_v+1$ 批 × $K\times H$ rollout；3 车时 = 7 批 × 1536 状态步 | 由算法 1 推导 |
| 等效规划频率（推导） | $1/0.095\approx10.5$ Hz | 由 $CT_{\text{mean}}$ 推导 |
| VRAM / 显存占用 | **论文未报告** | — |
| 吞吐（rollouts/s） | **论文未报告** | — |
| CPU-only / 嵌入式部署延迟 | **论文未报告** | — |
| 底层控制器 | 纯追踪（pure-pursuit）[9]，所有 baseline 共用 | 论文原文 |

**Trade-off 解读**：

1. **时间可控性是最大卖点**。SGTP 的 $CT_{\text{std}}=0.004$ s、$CT_{\max}=0.102$ s，几乎是常数；对照 IBR-MPC 的 $CT_{\text{mean}}=1.903$ s / $CT_{\text{std}}=1.043$ s / $CT_{\max}=4.153$ s（Table I），以及 EVO-MPCC 的 $0.860$ / $0.646$ / $3.743$ s——**采样把"最坏情况"钉死，MPC 把"最坏情况"暴露给对手**。竞速场景里 $CT_{\max}$ 才是最要命的量，因为它决定你在最需要反应的那一帧是否掉帧。
2. **样本复杂度线性于车数**。每步总 rollout = $n_v L_{\text{IBR}}K$，$n_v=10$ 时为 $10\times2\times128=2560$ 条 × 12 步。论文在 Fig. 5 右图报告"SGTP maintains low and stable computational time with small variance"以及全车数无碰撞，但**10 车时的具体 CT 数值论文未报告**（只在图中，正文无表格数字）。
3. **博弈代价是纯代数，不引入额外前向传播**：4 项全部是 Frenet 标量比较/求和，与 $K$ 条 rollout 同批完成，几乎零边际成本；真正的成本在 rollout 上。
4. **部署约束**：规划出的轨迹由纯追踪跟踪，因此**规划器的可行性检查对"实际执行的轨迹"没有约束力**（检查的是 rollout，不是 tracker 输出）——这是仿真高胜率向真机迁移时最先爆的缝。

## 5 · 数据与评测

**数据/环境组成（全部为仿真，无真实世界数据）**：

| 项 | 内容 |
|---|---|
| 仿真器 | F1TENTH Gym [9] |
| 车辆模型 | 运动学自行车模型 [25] |
| 赛道来源 | 开源 `MapZoo` 仓库（正文给出 `https://github.com/zhouhengli/MapZoo`）中的 7 条赛道 |
| 7 条赛道名 | `warehouse_v1`, `Berlin`, `f-shape`, `Brands Hatch`, `Oschersleben`, `MoscowRaceway`, `Nuerburgring` |
| 参考线 | 每赛道的最小曲率 raceline [26]，所有车辆共享 |
| 初始化 | 沿 Frenet 进度升序纵向排队，**均匀 2 m 车距**，**ego 永远放最后** |
| 对手调速 | 对手参考速度乘 **0.9** 以促成近距离交互 |
| 主实验规模 | 7 赛道 × 6 起始位置 = **42 trials**，1 ego + 2 opponents，单 trial 上限 **50 s**，ego 碰撞则终止 |
| 定性实验 | `Berlin` / `f-shape` / `Brands Hatch`，3 车，单 trial 上限 **40 s**，全部由 SGTP 控制 |
| 防御/扰动实验 | 7 赛道 × 15 位置 = **105 trials**；防御组令后车用 EVO-MPCC 且两对手 SGTP 性能降 10% |
| 扰动设置 | 用 [30] 的扰动模型；mild $(\sigma_{\text{lon}},\sigma_{\text{lat}})=(0.03,0.015)$，severe $=(0.08,0.04)$ |
| 扩展性实验 | `Brands Hatch`，车辆数 **2→10**，每 trial **11 s** |
| 对比 baseline（8 个） | Sampling Lattice [27]、FSM Race Stack [2]、End2Race [9]、CFM [10]、MPPI [22]、Biased-MPPI [23]、EVO-MPCC [28]、IBR-MPC [20] |
| 消融（2 个） | SGTP w/o GC（去掉 Eq.2 的 game-aware cost，保留可行性选择）、GA-IBR-MPPI（同一博弈代价 + 标准 MPPI 路径积分更新，无可行性选择） |
| MPC baseline 求解器 | CasADi [29] + IPOPT |

**评测指标（论文 §IV-C 定义）**：Wins（按 Frenet 进度增益判定胜出，$\epsilon_s=5\times10^{-3}$）、CFW（Collision-Free Win rate，胜出中无碰撞的比例）、FPR（Final Pass Ratio，终局超越对手的比例）、$D_{\max}$ / $D_{\text{mean}}$ / $D_{\text{ratio}}$（trial 时长统计，$D_{\text{ratio}}=D_{\text{mean}}/\text{max trial time}$）、CSD（Close-interaction Segment Duration，对手在 Frenet 中纵向 1.0 m、横向 0.5 m 内的平均时长）、$\bar v_{\text{ego}}$、MCS（Mean Control Smoothness $=\frac1T\sum\|\Delta\mathbf u_k\|_2^2$）、$CT_{\text{mean}}/CT_{\text{std}}/CT_{\max}$。

**主结果（Table I，逐字）**：

| 方法 | Wins↑ | CFW↑ | FPR↑ | CSD↑ | $D_{\text{mean}}$↑ | $D_{\text{ratio}}$ | $D_{\max}$ | $\bar v_{\text{ego}}$ | MCS↓ | $CT_{\text{mean}}$↓ | $CT_{\text{std}}$ | $CT_{\max}$ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Sampling Lattice [27] | 50.00% | 0.00% | 20.24% | 0.23 | 16.73 | 33.46% | 44.02 | 5.75 | 0.928 | 0.415 | 0.072 | 0.560 |
| FSM Race Stack [2] | 45.24% | 5.26% | 8.33% | 0.20 | 14.51 | 29.02% | 50 | 4.90 | 0.037 | - | - | - |
| End2Race [9] | 66.67% | 0.00% | 11.90% | 0.05 | 2.84 | 5.69% | 4.48 | 4.02 | 0.002 | 0.003 | 3.9e-4 | 0.004 |
| CFM [10] | 38.10% | 0.00% | 0.00% | 0.02 | 14.78 | 29.55% | 50 | 4.63 | 0.120 | 0.127 | 0.012 | 0.141 |
| MPPI [22] | 4.76% | 0.00% | 3.57% | 0.00 | 1.60 | 3.20% | 5.15 | 2.16 | 0.004 | 0.041 | 0.001 | 0.042 |
| Biased-MPPI [23] | 2.38% | 0.00% | 2.38% | 0.00 | 1.36 | 2.73% | 2.7 | 1.90 | 0.002 | 0.095 | 0.005 | 0.099 |
| EVO-MPCC [28] | 92.86% | 2.56% | 8.33% | 0.08 | 10.58 | 21.17% | 50 | 7.23 | 0.011 | 0.860 | 0.646 | 3.743 |
| IBR-MPC [20] | 85.71% | 5.56% | 10.71% | 0.07 | 12.46 | 24.91% | 50 | 7.32 | 0.012 | 1.903 | 1.043 | 4.153 |
| SGTP w/o GC | 50.00% | 14.29% | 28.57% | 0.14 | 20.10 | 40.20% | 50 | 4.87 | 0.006 | 0.116 | 0.006 | 0.123 |
| GA-IBR-MPPI | 57.14% | 0.00% | 19.05% | 0.02 | 2.22 | 4.44% | 5.21 | 2.86 | 0.007 | 0.078 | 0.003 | 0.084 |
| **SGTP (ours)** | **95.24%** | **100.00%** | **75.00%** | **0.99** | **49.67** | **99.35%** | 50 | 5.86 | 0.008 | **0.095** | **0.004** | **0.102** |

**读表要点（讲条件，不只给结论）**：
- SGTP 的 CFW 是 **100.00%**，即 42 trials 中胜出的那些全部无碰撞；而 EVO-MPCC / IBR-MPC 虽 Wins 有 92.86% / 85.71%，CFW 只有 2.56% / 5.56%——**它们的"赢"几乎都是以撞车换的**，且 $D_{\text{mean}}$ 只有 10.58 / 12.46 s（跑不满 50 s）。
- SGTP 的 $\bar v_{\text{ego}}=5.86$ m/s **低于** EVO-MPCC 的 7.23 与 IBR-MPC 的 7.32：不是"更快"，而是"更久且在对抗中"。MCS=0.008 也高于 FSM 的 0.037? ——注意 MCS 是**越低越平滑**，SGTP 的 0.008 优于 EVO-MPCC 的 0.011 但劣于 End2Race 的 0.002。
- 消融读数非常清晰：去掉 game-aware cost → Wins 掉到 50.00%、CFW 掉到 14.29%；去掉可行性选择（GA-IBR-MPPI）→ Wins 57.14%、CFW 0.00%、$D_{\max}$ 只有 **5.21 s**。**后者说明"能活过 5 秒"这件事本身主要靠硬可行性层**。

**Table II（防御与预测扰动，逐字）**：

| 设定 | $D_{\text{mean}}$ | $\Delta D_{\text{mean}}$ | CSD | $\Delta$CSD | CFW |
|---|---|---|---|---|---|
| EVO-MPCC vs SGTP（防御） | 12.00 | - | 0.06 | - | 3.88% |
| SGTP w/o noise | 49.08 | - | 1.01 | - | 96.12% |
| SGTP mild noise | 48.82 | -0.52% | 0.44 | -55.88% | 97.14% |
| SGTP severe noise | 46.91 | -4.41% | 0.36 | -63.86% | 94.12% |

**注意**：mild 扰动下 $D_{\text{mean}}$ 只掉 0.52%，但 **CSD 掉了 55.88%**——即"不撞"是稳的，"敢贴身"是不稳的。这正是 safety 项 + 可行性过滤在扰动下把行为推向保守的直接证据（论文自己也这么解释）。

> 真实世界/实车实验：**论文未报告**。所有数字均来自 F1TENTH Gym 仿真。

## 6 · 能力与失败模式

**能做（有数字/定性支撑）**：
- 产生并**平滑切换**多种对抗行为：定性上在 `Berlin` / `f-shape` / `Brands Hatch` 展示了防守封堵（O1 偏离 raceline）、跟车（trailing）、轮对轮（wheel-to-wheel）、伺机超车（opportunistic overtake）。
- **长时间对抗不撞**：$D_{\text{mean}}=49.67$ s（上限 50 s），CFW=100.00%，CSD=0.99。
- **实时**：$CT_{\text{mean}}=0.095$ s，$CT_{\text{std}}=0.004$ s，$CT_{\max}=0.102$ s。
- **可扩展到 10 车**：Fig. 5 报告 2→10 车时计算时间低且稳定、全车数无碰撞（正文无逐点数值）。
- **可防御**：后车用 EVO-MPCC、两对手 SGTP 且性能降 10%，EVO-MPCC 的 CFW 只有 3.88%。
- **对预测噪声有韧性**：severe noise 下 CFW 仍有 94.12%。

**不能做 / 明确失败模式**：
- **无可行性备份时短命**：GA-IBR-MPPI（无硬可行性层）$D_{\max}=5.21$ s、CFW=0.00%——纯软惩罚 MPPI 在近距离对抗里会给出**不可行机动**并很快撞掉。这是论文与 MPPI 系最根本的分歧点。
- **无博弈代价时不敢斗**：SGTP w/o GC 的 Wins 50.00%、CFW 14.29%、CSD 0.14——只剩"沿 raceline 跑"，对抗行为消失。
- **噪声下变保守**：CSD 在 mild noise 下 -55.88%（1.01→0.44），即安全层会牺牲贴身能力。
- **速度并非最高**：$\bar v_{\text{ego}}=5.86$ m/s 低于两个 MPC 系 baseline（7.23 / 7.32）。
- **参数全手工调**：权重 $[1.0,2.0,10.0,50.0]$ 论文明确写 "manually tuned"；作者把"reduce parameter tuning"列为 future work。
- **依赖预计算赛道几何**：需 raceline + 左右宽度函数；**开放/无边界场景无定义**。
- **无感知/无状态估计/无执行延迟**：状态直接给定，规划轨迹交给纯追踪，不建模跟踪误差。

### 隐含假设 (Hidden Assumptions)

1. **对抗的"赢"被定义为 Frenet 进度增益** $\mathbb 1[\Delta s_e>\max_{j\neq e}\Delta s_j+\epsilon_s]$。这假设"沿参考线跑得远"等于"赢"；在有超车线、多圈积分、或不同赛道长度差异时，该代理指标不必然等价于名次。
2. **对手的预测就是上一轮 IBR 的解**（算法 1 line 6）。这假设**对手的策略在相邻 IBR 轮之间变化缓慢**，即 warm-start 有效。若对手是突变型（如 learning-based、人类），第一轮预测就是错的，且只有 $L_{\text{IBR}}=2$ 轮纠偏机会。
3. **ego 独享最后一次 best response**（算法 1 line 14）。这是结构性的 last-mover 优势：**所有报告的胜率都是在"ego 走最后一步"的前提下取得的**。对手（由同一 SGTP 控制）没有这次额外更新。这是复现"95.24%"时最容易漏的一条。
4. **对手参考速度乘 0.9**。主实验主动削弱对手，让"ego 从最后起跑"的设定仍可超车——胜率的解读必须带这个条件。
5. **运动学自行车模型够用**。$\bar v_{\text{ego}}$ 在 5.86 m/s 量级、1:10 车模尺度，无轮胎饱和、无气动、无侧滑。高速/大 G 时会失效。
6. **IBR 的 2 轮迭代能收敛到有用的均衡**。非凸博弈的 IBR 无收敛保证，可能振荡或循环；本文没有报告任何收敛性诊断量。
7. **可行样本总存在**。虽然写了 least-violation fallback，但 fallback 选的是"违规最小"的样本——在有界的 $K=128$ 个样本里，"最小违规"仍可能是**真违规**（例如被两车夹死）。论文未统计 fallback 触发频率。
8. **Frenet 投影全局良定义**。所有代价与约束（$s,d$、$\rho_{\text{bd}}$）都依赖沿单条 raceline 的投影；赛道自交或 raceline 近邻处会产生投影歧义（论文所用 `f-shape` 等赛道属此类几何）。

## 7 · 与相关工作对比

| 维度 | FSM Race Stack [2] | EVO-MPCC [28] / IBR-MPC [20] | MPPI [22] / Biased-MPPI [23] | End2Race [9] / CFM [10] | **SGTP（本文）** |
|---|---|---|---|---|---|
| 交互建模 | 专家设计的模式切换 | 显式优化 + 约束 | 软惩罚隐式 | 数据驱动隐式 | **IBR + 显式博弈代价** |
| 行为多样性来源 | 手工状态机 | 优化目标/约束 | 采样分布 | 训练分布 | **4 项博弈代价塑形** |
| 安全性机制 | 规则 | 硬约束（优化内） | **仅软惩罚** | 无保证 | **软惩罚 + 硬可行性过滤** |
| 耗时特性 | 极低（未报告） | $CT_{\text{mean}}$ 0.860 / 1.903 s，$CT_{\text{std}}$ 0.646 / 1.043 s | 0.041 / 0.095 s（但 $D_{\max}$ 仅 5.15 / 2.7 s） | 0.003 / 0.127 s | **0.095 s，$CT_{\text{std}}$ 0.004 s** |
| 对手数量上限 | 未报告 | 未报告 | 论文称现有采样法限于 1–2 车 | 未报告 | **演示到 10 车** |
| Wins / CFW | 45.24% / 5.26% | 92.86% / 2.56%；85.71% / 5.56% | 4.76% / 0.00%；2.38% / 0.00% | 66.67% / 0.00%；38.10% / 0.00% | **95.24% / 100.00%** |
| 可解释性 | 高 | 高 | 中 | 低 | 高（每一项代价可读） |

> 一句话定位：**它把 IBR-MPC 的"求解器"换成采样，把 MPPI 缺的"可行性层"补上，两头各取一半。**

**🎤 面试 Tip**：被问到"SGTP 和 MPPI 到底差在哪"时，**不要回答"采样数/速度"**——两者都是 GPU 采样。正确答法是三点：①**MPPI 用路径积分做重要性加权来更新名义序列，SGTP 直接 argmin 排序并 warm-start 选中的控制序列**；②**MPPI 靠 $c_{\text{safety}}$ 软惩罚避撞，SGTP 额外加 $h^{(k)}=b^{(k)}o^{(k)}$ 硬过滤，全不可行才退到 least-violation**——Table I 里 GA-IBR-MPPI 的 $D_{\max}=5.21$ s / CFW=0.00% 就是"没有这层"的代价；③**SGTP 外面套的是 IBR + 4 项博弈代价，MPPI 没有博弈层**。如果面试官继续追问"那它比 IBR-MPC 快多少"，答"$CT_{\text{mean}}$ 0.095 s vs 1.903 s，且 $CT_{\text{std}}$ 0.004 s vs 1.043 s——**关键不是均值而是方差**，竞速里 $CT_{\max}$ 决定你会不会在最需要反应的那一帧掉帧（0.102 s vs 4.153 s）"。

## 8 · GitHub-validated pitfalls (atlas 联动, 2026-12-13)

**诚实声明**：论文正文声称 "We release our code and provide an open-source benchmark"，并给出项目页 `https://sgtp-racing.github.io/`；正文中出现的唯一 `github.com` 字符串是赛道仓库 `https://github.com/zhouhengli/MapZoo`（**且为纯文本，非可点击超链接**）。**SGTP 规划器本身的 repo URL、commit、issue 流在全文均未给出**，因此本节**不含任何 issue 编号 / commit hash / 引文**；以下 3 条 pitfall 全部由 §6 的失败模式 + 本文的具体方法约束**推导**得出（未经 issue 验证，标 `UNVERIFIED`）。

**Pitfall 1 — 边界约束 $\rho_{\text{bd}}$ 依赖"左右赛道宽度函数"，在自定义/开放场景里直接无定义。**
- *方法约束*：Eq.(10) 用 $\rho^{(k)}_{\text{bd},i,t+\tau}=\min\big(w^R(s)+d,\ w^L(s)-d\big)$，而 $w^L(s),w^R(s)$ 来自 `MapZoo` 预计算的最小曲率 raceline $\mathcal G=\{(\mathbf x^r_j,w^L_j,w^R_j)\}$（[26] 流程）。
- *失败模式*：§6 已列"依赖预计算赛道几何，开放/无边界场景无定义"。
- *工程后果*：换一条自己的地图，不是"改个路径"而是**必须先跑通 raceline + 左右宽度提取的完整预处理**；若直接喂一张无 $\pm w$ 信息的地图，$b^{(k)}_i$ 全为 0（或 NaN 传播）→ 每帧都走 least-violation fallback → 退化成"最小违规"，即 §6 的假设 7 被打破。`UNVERIFIED`

**Pitfall 2 — 全部阈值/权重是米制手工调参，整体等比缩放车辆尺度会同时打破软惩罚与硬阈值。**
- *方法约束*：$s_{\text{contest}}=8.0$ m、$s_{\text{role}}=1.0$ m、$g_{\text{safe}}=1.0$ m、$d_{\text{col}}=0.9$ m、$m_{\text{bd}}=0.515$ m、$w_{\text{game}}=60$、$[1.0,2.0,10.0,50.0]$ 全部为论文原文给出的固定米制值，并明写 "manually tuned"。
- *失败模式*：§6"参数全手工调"；作者把 reduce parameter tuning 列为 future work。
- *工程后果*：把 F1TENTH（1:10）换成 1:1 车（车宽 ~1.9 m），$d_{\text{col}}=0.9$ m 会小于车身宽度 → **碰撞检查恒为不通过**，全帧 fallback；反过来把车缩小，$g_{\text{safe}}=1.0$ m 的软惩罚永远不激活，safety 项退化为 0，§6 里"仅软惩罚会撞"的失效链条重新出现。这些阈值必须按车身长度归一化后重调。`UNVERIFIED`

**Pitfall 3 — 可行性检查作用在 rollout 上，但执行交给纯追踪，硬约束不传递到实际轨迹。**
- *方法约束*：$b^{(k)}_i,o^{(k)}_i$ 只对采样 rollout $\bm\xi^{(k)}_i$ 判定；论文 §IV-A 明写 "the planned trajectories are tracked with the same pure-pursuit controller [9]"，纯追踪的跟踪误差不在任何约束里。
- *失败模式*：§6"无感知/无状态估计/无执行延迟，不建模跟踪误差"。
- *工程后果*：$m_{\text{bd}}=0.515$ m 是一条**规划层面的**余量结论；真机上纯追踪在高速弯的横向误差会直接吃掉这 0.5 m，导致"规划里边界检查通过、实车压线/出界"。要真部署，必须把跟踪误差上界作为 $\rho_{\text{bd}}$ 的附加扣减项（或在控制器层再加一层边界约束）。`UNVERIFIED`

---

[← Back to navigation README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文（2607.25388，含 Table I / Table II 全量数值）· 无真机复现 · §8 中标注 `UNVERIFIED` 的三条 pitfall 为方法约束推导，未经 issue 验证

[//]: # "<!-- source: https://arxiv.org/abs/2607.25388 -->"
