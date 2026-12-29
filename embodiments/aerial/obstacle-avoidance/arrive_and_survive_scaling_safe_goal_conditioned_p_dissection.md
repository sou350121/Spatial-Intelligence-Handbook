[//]: # "<!-- ontology-5axis
problem: navigation
representation: n/a
sensor: n/a
paradigm: learned
time: temporal-transformer-rolling
ref: ../../cheat-sheet/ontology.md §5
-->"

# Arrive and Survive：用一比特失败信号规模化学习安全目标条件策略 (Arrive and Survive: Scaling Safe Goal-Conditioned Policy Learning from One-Bit Failure Signals)

> **发布时间**：2026 年 8 月（arXiv:2608.26571）
> **论文 / 模型名**：Safe-CRL（Safe Contrastive Reinforcement Learning）
> **核心定位**：给「失败即终止」的目标条件任务里被 CRL 丢掉的**生存质量（survival mass）**补上，用**一比特失败信号**（没有 cost 标注、没有 CMDP）修掉 Scaling-CRL 的价值高估偏差，从而保住「越深越好」的深度可扩展性。
> **ontology 5-axis**：problem = navigation · paradigm = learned · time = temporal-transformer-rolling · representation/sensor = n/a（注：论文实际额外用了 2D lidar 观测，见 §5）

先看痛点与结论：对比强化学习（CRL）把稀疏目标奖励变成稠密自监督，但一旦环境存在失败终止，已有 CRL 只把「失败前的未来目标」重归一化成单位质量，于是把「有多少折扣未来占据被失败吃掉了」这条信息丢掉，导致目标条件价值被系统性高估——早期回放里全是短命轨迹，这些轨迹反而拿到最强正监督，形成**灾难性失败自举（catastrophic failure bootstrapping）**与**不可持续的目标到达（unsustainable goal reaching）**。Safe-CRL 只加两个最小修正（**mass-weighted InfoNCE** + **log-survival-mass** 打分），在 12 个易失败导航/运动任务上全部提升了生存时间与 goal 时间。

X-Ray 开场：这篇论文回答的是「当唯一的安全信号是『回合被打断』这一比特时，自监督目标条件策略学习还能不能既安全又可扩展」。它把失败终止写进 CRL 的占据测度理论，证明失败感知的折扣未来目标占据是**次概率测度**（总质量 Z ≤ 1），而既有方法悄悄把 Z 归一化掉了；解决方案是把 Z 用一个小网络估计出来，一项用于给 InfoNCE 的行加权（修 critic 分布畸变），一项作为 log Z 加到 actor 打分上（补回缺失质量）。对 Spatial AI 研究者而言，这意味着**「终止信号」本身就是可规模化的安全监督**，不必引入稠密 cost 或约束优化框架。

---

## 📍 研究全景时间线

```
2017 ── HER (Andrychowicz)              hindsight relabelling：稀疏目标奖励 → 稠密自监督
2021 ── C-learning (Eysenbach)          目标条件价值 = 未来状态 vs 随机状态的分类
2022 ── CRL (Eysenbach)                 InfoNCE 密度比 ↔ 折扣未来目标占据 μ_∞ = Q_g^π  [假定无失败终止]
2023 ── DDC (Akella) / USHER (Schramm)  拆分 horizon 依赖项 / 修正随机动力学下的后见选择偏差
2025 ── Scaling-CRL (Wang)             「越深越好」：CRL 的深度可扩展性验证   ← 本文的直接基线
2026 ── SVL / SRL (Tiofack 等)          目标条件的生存分析视角（time-to-event、右删失、dwell-time）
2026 ── ★ Safe-CRL (本文)               失败终止 ⇒ μ_f 是次概率测度、缺 Z(x)；
        │                               MW-InfoNCE（修 critic 畸变）+ log Z（修 actor 缺质量）
        │
        └─ 本文局限：只处理「终止型」失败（不覆盖非终止 cost / CMDP 约束）；
                      时间上限截断的右删失未修正（无失败观测即当作「存活」）；
                      继承 CRL 的探索瓶颈（难任务目标空间覆盖不均，Figure D.4）
```

---

## 1 · 核心架构 / 方法总览

Safe-CRL = Scaling-CRL 的 actor/critic/架构/超参**完全不动**，只额外挂一个 4 层 **Z-encoder**，并在两个地方各改一行。

### 1.1 系统 / 组件对比表

| 模块 | 输入 | 输出 | 训练与推理差异 |
|---|---|---|---|
| 对比 critic $f_\theta(s,a,g)$ | anchor $x=(s,a)$ + 目标 $g$ | 对比打分（校准后 $\bar f_\theta$） | 训练：被 mass-weighted InfoNCE 驱动，行权重为 $\hat Z_i$，负样本为批内其他 anchor 的目标；推理阶段用法论文未报告 |
| Z-encoder $Z_\psi(x)$（4 层） | anchor $x=(s,a)$ | $Z_\psi\in(0,1)$，实现为 $\log\sigma(z_\psi)=-\mathrm{softplus}(-z_\psi)$ | 训练：BCE，标签 $Y_t=\mathbf{1}\{T_f>H_t\}$，$H_t\sim q_\gamma$；actor 更新时**参数冻结但保留动作输入上的梯度**；推理阶段用法论文未报告 |
| Actor $\pi(a\mid s,g)$ | $s$、$g$（打分时加 $\log Z_\psi$ 修正） | 动作 $a$ | 训练：最大化 $f_\theta(s,a,g)+\log Z_\psi(s,a)$（修正后打分）；推理：论文未报告策略推理是否仍需 Z-encoder |
| 后见目标重标记 / 占据采样 | 回放轨迹 $\tau$、horizon $H\sim q_\gamma$ | 正样本 $g=\phi(s_{t+H})$、行权重 $\hat Z_i$ | 仅训练期 |
| 评测（128 并行环境） | 策略 + 环境 | time at goal / survival time / goal coverage | 仅评测，无梯度 |
| ResNet-like 骨干、log-sum-exp 分数正则 | — | — | 沿用 Scaling-CRL，未改动（训练期机制） |

### 1.2 关键机制

三条等价的「洞见链」：

1. **命题 1**：失败终止下，目标条件 Q 等于**失败感知折扣未来目标占据** $\mu_f^\pi(g\mid x)=\sum_h q_\gamma(h)\,p^\pi(\phi(s_{t+h})=g,\,T_f>h\mid x)$。
2. 但 $\mu_f^\pi$ **不是概率分布**，而是**次概率测度**：它的总质量 $Z^\pi(x)=\mathbb{E}_{H\sim q_\gamma}[\Pr^\pi(T_f>H\mid x)]\le 1$ 就是「随机抽到的 horizon 还活在失败之前」的概率，即 **survival mass**。
3. 已有 CRL 把每条轨迹的有效未来**逐轨迹归一化成单位质量**再平均，于是 $p^+_{\text{CRL}}=\mathbb{E}_{\tau\mid x}[\hat\mu_\tau/\hat Z_\tau]\ge \mu_f=Q$：**非负的高估偏差**，且放大因子 $1/\hat Z_\tau$ 在轨迹越短（越接近失败）时越大。

⚡ **Eureka Moment**：**失败终止不是「少了一些未来目标」，而是「把占据测度的总质量拿走了一部分」；CRL 的逐轨迹归一化恰好把这个质量抹成了 1，于是短命轨迹被放大 $1/\hat Z_\tau$ 倍——安全性的全部缺失只值一个标量 $Z(x)$，而它可以由一比特终止信号直接学出来。**

具体两个后果（§2.3）指向两个修正：

- **critic 侧**：逐轨迹归一化造成 **trajectory-wise normalization distortion**，学到的是 $p^+_{\text{CRL}}\neq \bar\mu_f=\mu_f/Z$（短轨迹相对权重过大）。修正 = **mass-weighted InfoNCE**：把整行 InfoNCE 乘以同一 $\hat Z_i$，期望上抵消归一化。
- **actor 侧**：即使 critic 修好了，对比打分只代表归一化占据 $\bar\mu_f$；真实值分解为 $Q=Z\cdot\bar\mu_f$，缺的正是动作相关的 $Z$（打分恰好差 $-\log Z$）。修正 = **把 $\log Z$ 加到 actor 打分上**，可恢复与 $Q_g^\pi$ 相同的动作排序。

**为什么不用「把失败当成一个吸收结局」？** 论文明确回答：那会改动 CRL 的结局空间——失败状态被很多 anchor 共享，需要在对比负采样里特殊处理，而且它不是合法的「被指令目标」，actor 无法朝它优化。Safe-CRL 选择保留原目标空间、直接补回缺失质量。

### 1.3 信息流 / 架构图

```
                         replay buffer 中的轨迹 τ（带 1-bit failure 标记）
                                        │
        ┌───────────────────────────────┼────────────────────────────────┐
        │                               │                                │
   独立采样 H ~ q_γ(h)            采样 anchor x_t=(s_t,a_t)          真实失败步 T_f
        │                               │                                │
        │                       ┌───────┴────────┐                       │
        │                       │                │                       │
        │                  Z_ψ(x_t)          f_θ(x_t,g)                  │
        │                       │                │                       │
        │                  Y_t = 1{T_f>H_t} ─────┤                       │
        │                       │                │                       │
        │                  L_Z: BCE             │                       │
        │                       │                │                       │
        │                       ├─ 逐轨迹 realized 生存质量 Ẑ_i = 1-γ^{L_τ}  │
        │                       │                │                       │
        │                       │        L_MW-NCE = (1/B) Σ Ẑ_i ℓ_i^NCE  │
        │                       │        （critic 侧修正：恢复 μ̄_f）      │
        │                       │                │
        │                       └────► f_corrected(s,a,g) = f_θ + log Z_ψ(s,a)
        │                                       │
        │                                   actor 更新
        │                       （Z_ψ 参数冻结、梯度经 a 回传）
        └──────────────────────────────────────────────────────────────┘
```

---

## 2 · 数学核心

📌 **Napkin Formula**：$Q_g^\pi(s,a)=\mu_f^\pi(g\mid x)=Z^\pi(x)\cdot\bar\mu_f^\pi(g\mid x)$；CRL 只学得到 $\bar\mu_f$，缺的标量 $Z(x)=\mathbb{E}_H[\Pr(T_f>H\mid x)]$ 就是安全信号 —— **行权重乘 $\hat Z_i$（修critic），打分加 $\log Z$（修actor）**。

### 2.1 目标：定义问题

目的：在失败终止 MDP 中恢复「正确的目标条件动作价值排序」，且只用 $F:\mathcal S\times\mathcal A\times\mathcal S\to\{0,1\}$ 这一比特信号。

$$
\hat Q^{\pi}_{\text{CRL},g}(s,a)=p^{+}_{\text{CRL}}(g\mid x)=\mathbb{E}_{\tau\mid x}\left[\frac{\hat\mu_\tau(g\mid x)}{\hat Z_\tau}\right]\ \ge\ \mathbb{E}_{\tau\mid x}[\hat\mu_\tau(g\mid x)]=\mu_f^\pi(g\mid x)=Q^{\pi}_{g}(s,a)
$$

变量：$q_\gamma(h)=(1-\gamma)\gamma^{h-1}$ 为折扣几何分布（$h\ge1$）；$\hat\mu_\tau(g\mid x)=\sum_{h=1}^{L_\tau}q_\gamma(h)\mathbf{1}\{\phi(s_{t+h})=g\}$ 为一条实现轨迹上的占据；$\hat Z_\tau=\sum_{h=1}^{L_\tau}q_\gamma(h)=1-\gamma^{L_\tau}$ 为其实现在生存质量；$L_\tau$ 为失败前有效未来步数。

直觉：$1/\hat Z_\tau$ 在 $L_\tau$ 越小时越大 ⇒ **越接近失败的轨迹，其对目标可达性的归一化"证据"被放大得越狠**，这正是失效机理。

### 2.2 两个修正（公式 → 含义）

**（a）Critic 侧：mass-weighted InfoNCE**

$$
\mathcal{L}_{\mathrm{MW\text{-}NCE}}=\frac{1}{B}\sum_{i=1}^{B}\hat Z_i\,\ell_i^{\mathrm{NCE}}
$$

$\ell_i^{\mathrm{NCE}}$ 为 anchor $i$ 的**整行** InfoNCE 损失，$B$ 为 batch size。命题 2：群体意义上诱导出 $p^{+}_{\text{W}}(g\mid x)=\mu_f^\pi(g\mid x)/Z^\pi(x)=\bar\mu_f^\pi(g\mid x)$。直觉：逐轨迹归一化是「除 $\hat Z_i$」，行权重是「乘 $\hat Z_i$」，期望上抵消。

**（b）Actor 侧：log-survival-mass 校正**

$$
f_{\mathrm{corrected}}(s,a,g)=f_{\theta}(s,a,g)+\log Z_{\psi}(s,a)
$$

推论 1：在以 $\log p^-(g)$（动作无关）为基准的校准分约定下 $\bar f^{*}_{W}(x,g)=\log\mu_f^\pi(g\mid x)-\log Z^\pi(x)-\log p^-(g)$，故

$$
\arg\max_a\left[\bar f^{*}_{W}(x,g)+\log Z^\pi(x)\right]=\arg\max_a \mu_f^\pi(g\mid x)=\arg\max_a Q^{\pi}_{g}(s,a)
$$

即加 $\log Z$ 后动作排序与真实 Q 一致；系数在推导中被固定为 **1**。

**（c）Z-encoder 的训练目标（一比特即可）**

$$
\mathcal{L}_{Z}(\psi)=-\mathbb{E}\!\left[Y_t\log Z_{\psi}(x_{t})+(1-Y_t)\log(1-Z_{\psi}(x_{t}))\right],\quad Y_t=\mathbf{1}\{T_f>H_t\},\ H_t\sim q_\gamma
$$

在未删失情形 $\mathbb{E}[Y_t\mid x_t]=Z^\pi(x_t)$，所以这是一个**单样本蒙特卡洛**的生存质量 BCE 估计；$H_t$ 超出可用轨迹而无观测失败（**含时间上限截断**）时置 $Y_t=1$。

---

## 3 · 带数字走一遍（玩具设定，非论文实验数字）

设 $\gamma=0.99$，故 $q_\gamma(h)=0.01\times0.99^{h-1}$。从同一 anchor $x$ 出发比较两个动作，二者**都在 $h=3$ 唯一一次到达目标 $g^{*}$**：

- 动作 **A（安全）**：之后稳定运行，失败前有效步数 $L_A=200$。
- 动作 **B（危险）**：到达目标后立刻失败，$L_B=4$。

目标位置的折扣权重：$q_\gamma(3)=0.01\times0.99^2=0.009801$，两者相同，故 $\hat\mu(g^{*})=0.009801$。

第一步算生存质量：

$$
\hat Z_A=1-0.99^{200}=1-0.13398=0.8660,\qquad \hat Z_B=1-0.99^{4}=1-0.96060=0.03940
$$

第二步看 CRL 的归一化正样本概率：

- A：$0.009801/0.8660=0.01132$
- B：$0.009801/0.03940=0.24873$

CRL 打分（对数密度比）给 B 比 A 高出 $\log(0.24873/0.01132)=3.09$ nats ≈ **22 倍**的偏好——尽管两个动作的「能到达 $g^*$」完全相同。这就是 §1.2 的 $1/\hat Z_\tau$ 放大。

第三步验证修正：因为 $f_{\text{corrected}}=\log\bar\mu+\log Z=\log\hat\mu$，

- A：$\log 0.01132+\log 0.8660=-4.481-0.1439=-4.625$
- B：$\log 0.24873+\log 0.03940=-1.392-3.234=-4.626$

两者**并列**，与真实 Q 相同（在这个玩具设定里，两动作的唯一差异是到达后能否存活，而 $g^*$ 的条件可达性完全一致，故正确排序应不偏好 B）。

同时看 MW-InfoNCE 的行权重效果：A 的这一行被乘 $0.866$，B 被乘 $0.0394$——**短命轨迹对 critic 梯度的贡献被压到 A 的 ~1/22**，正好抵消 CRL 的隐性放大。真实情形下 $\mu_f=\mathbb{E}[\hat\mu]$ 而 $p^+_{\text{CRL}}=\mathbb{E}[\hat\mu/\hat Z]$，两者因期望与归一化的非交换而分离，$L_\tau$ 的方差越大偏差越厚。

---

## 4 · 工程视角

**论文明确报告的开销与配置（逐字）**：

| 项目 | 论文给出的值 |
|---|---|
| Z-encoder 结构 | 4 层，固定不随 actor/critic 深度变化 |
| 参数量开销 | 增约 **4.2%**（在 64 层 actor 与 critic 时，Table D.2） |
| 训练 wall-clock 开销 | 平均增 **2.8%**（Table D.2） |
| actor/critic 深度 | 主基准 64 层（Point Goal、Car Goal 用 8 层）；深度扫描 4→64 层，Humanoid U-Maze / Humanoid Big Pitfall 进一步扫到 256 层 |
| 折扣与回合 | $\gamma=0.99$，episode time limit = 1000 步 |
| 并行评测 | 128 个并行环境；主基准与深度扫描 5 个随机种子，其余实验/消融 3 个种子 |
| 推理延迟 / FPS / 吞吐 / VRAM / 硬件型号 | **论文未报告**（`UNVERIFIED`：论文未给出任何部署侧时延或显存数字） |

**可推导的 trade-off（以下为本文档的推理，非论文实测）**：

1. **Z-encoder 的相对开销随深度下降**：4.2% 是 64 层 actor+critic 下的测量；4→16 层时 4 层 Z-encoder 占比会显著更高，但论文未报告这些深度下的开销数字。
2. **训练期多一次独立采样 $H_t$ 与一次前向**：MW-InfoNCE 需要每条轨迹的 $L_\tau$（即失败前有效步数）以算 $\hat Z_i=1-\gamma^{L_\tau}$；这与 2.8% 的 wall-clock 增幅量级一致，说明瓶颈仍在 64 层主干而非 Z-encoder。
3. **部署不确定性**：actor 打分用 $f_\theta+\log Z_\psi$，说明至少训练期 actor 更新需 Z-encoder 前向；但**策略推理时是否必须携带 Z-encoder，论文未报告**（若只需 $\pi(a\mid s,g)$，Z-encoder 可视为纯训练期辅助模块——这是推断，未验证）。
4. **深度是唯一可扩展旋钮**：论文的结论是困难任务（Humanoid）从更深网络获益，80–256 层区间的收益仍在（Humanoid U-Maze 到 256 层仍在提升），部署端的算力预算应优先投给 actor/critic 深度而不是 Z-encoder 深度。
5. **采样墙**：评测用 128 并行环境，且 MJX/Brax 后端；论文未报告单机吞吐与环境步数总量（「论文未报告」）。

---

## 5 · 数据与评测

**环境与数据来源（逐字）**：

- 12 个易失败的导航与运动任务，均构建在 **Brax**（Freeman et al., 2021）之上，使用 **MJX** 后端（Todorov et al., 2012；Zakka et al., 2025）。
- **Point Goal** 与 **Car Goal** 采用 **Safety-Gymnasium** 的 level-2 导航任务（Ji et al., 2023），环境参数相同；进入障碍、陷阱（hazard/pitfall）、移动 gremlin 区域触发失败，到达目标后目标会**重生（respawn）**。
- **Ant / Humanoid** 系列任务（Goal、Maze、Pitfall 类）采用 **Scaling-CRL**（Wang et al., 2025）的任务；Goal 与 Maze 任务中「摔倒」即失败，Pitfall 任务额外在进入 hazard 区域时终止；运动任务的目标**不重生**。
- 动力学被人为加大失败风险：降低地面摩擦，Humanoid 还降低了部分执行器 gear；**所有方法共享同一套修改后的动力学**。
- 观测：仿照 Safety-Gymnasium 的 lidar 观测风格，在观测中加入 **2D lidar** 以探测墙壁与障碍，并考虑遮挡（occlusion）。详细规格见附录 B（本截断文本未含）。
- 本截断全文中**明确点名的任务**：Point Goal、Car Goal、Ant Goal、Ant Big Maze、Ant Hardest Pitfall、Ant Big?（无）、Humanoid Goal、Humanoid Big Pitfall、Humanoid U-Maze、Humanoid Loop Pitfall；其余 3 个任务名称在提供的全文片段中**未逐字列出**（标注为「论文未报告（本截断文本）」）。

**评测设置（讲条件）**：

- 三个互补指标：(1) **time at goal**（在指令目标区域内停留的 episode 步数，同时反映到达与近目标稳定性）；(2) **survival time**（在失败终止或 time limit 之前的步数）；(3) **goal coverage**（至少一次到达指令目标的 episode 百分比）。三者结合可区分「用更少到达换更久停留」。
- 每个指标在 **128 个并行评测环境**上平均；主基准与深度扫描报告 5 个种子的 mean ± std，其余实验与消融报告 3 个种子。
- 基线：**主基线 Scaling-CRL**（直接继承其对比目标，便于控制变量）；另在附录 C 报告 **SAC-HER**（Haarnoja et al., 2018；Andrychowicz et al., 2017）。两种方法均用 64 层 actor/critic（Point Goal、Car Goal 为 8 层），Safe-CRL 额外用 4 层 Z-encoder，其余训练设置与 Scaling-CRL 完全一致。

**主基准数字（逐字，来自全文）**：

| 任务 | Scaling-CRL（time at goal, steps） | Safe-CRL（time at goal, steps） |
|---|---|---|
| Ant Goal | 276.8 | 684.0 |
| Humanoid Goal | 22.2 | 266.4 |
| Humanoid Big Pitfall | 8.2 | 474.1 |

- Safe-CRL 在 **12/12** 任务的 mean time at goal 上高于 Scaling-CRL（Point Goal、Car Goal、Ant H-Maze 上增益温和，其余 9 个任务显著）；**12/12** 的 mean survival time 更高；goal coverage 在 **7 个任务上升、5 个下降**，但在这 5 个任务上 time at goal 仍大幅提升。

**深度可扩展性（逐字）**：actor/critic 从 4 层扫到 64 层，Humanoid U-Maze 与 Humanoid Big Pitfall 再扫到 256 层；较容易的 Ant 任务常在 **8–16 层**附近饱和；Humanoid Big Pitfall 的提升到约 **64 层**仍显著；Humanoid U-Maze 到 **256 层**仍在提升。**8 层 Safe-CRL 在该深度研究中所有任务上匹配或超过 64 层 Scaling-CRL**。

**核心消融（Table 1，actor/critic 16 层、Car Goal 8 层、Z-encoder 4 层、最后 10% 训练均值、3 种子）**：

| 方法 | MW | log Z | Car Goal（时间/生存） | Humanoid Goal | Ant Big Maze | Ant Hardest Pitfall |
|---|---|---|---|---|---|---|
| Scaling-CRL | ✗ | ✗ | 2.2±0.1 / 464.9±11.2 | 13.8±1.0 / 113.9±5.3 | 89.7±34.2 / 261.1±33.1 | 98.5±17.1 / 381.1±11.6 |
| MW only | ✓ | ✗ | 2.2±0.1 / 471.4±13.3 | 28.3±0.7 / 146.1±10.2 | 91.4±31.1 / 291.6±51.6 | 113.2±19.3 / 411.0±27.1 |
| log Z only | ✗ | ✓ | 2.4±0.1 / 537.1±61.3 | 288.7±21.6 / 397.0±21.8 | 337.0±28.9 / 693.5±33.7 | 271.2±28.3 / 722.9±32.6 |
| Safe-CRL | ✓ | ✓ | 2.4±0.2 / 555.5±49.1 | 297.0±19.4 / 413.4±23.9 | 352.9±11.1 / 725.7±31.7 | 313.0±50.7 / 787.9±51.1 |

**log Z 系数消融**：比较 $\beta\in\{0.2, 1.0, 5.0\}$；$\beta$ 增大通常提升 survival time，对 goal 性能的影响依环境而异；论文固定 $\beta=1$，理由是「理论导出而非安全性 trade-off 调参」，并明确说明**不假定该值在每个环境中最大化所有经验指标**。

---

## 6 · 能力与失败模式

**能做（有证据支撑）**：

- 仅凭**一比特失败信号**（无 cost 标注、无 CMDP 约束）即可同时提升目标到达与生存；12/12 任务双指标提升。
- **保持 CRL 的深度可扩展性**：深度扫描显示更深仍更好；8 层 Safe-CRL 即匹配或超过 64 层 Scaling-CRL。
- Z-encoder 学到的 $Z_\psi$ 与评测 survival time 趋势**同向**（4 个 Humanoid 任务，128 次评测，Figure 7），说明它追踪的是轨迹质量而非常数。
- 学出**非平凡避险行为**（Figure 8，64 层策略）：Point Goal 在目标重生后**刹车并重规划 S 形轨迹**从移动 gremlin 之间穿过；Humanoid Goal **背向行走**到身后目标并从近摔与过冲中**恢复**；Humanoid Loop Pitfall **调整机体朝向**避开邻近 hazard；更难的 pitfall 任务上出现**绕远路、减速**以安全通过 hazard 之间的长程行为。
- 消融说明**两项修正的分工与可解释性**：log Z 单独即拿到主要收益（因为它直接作用在策略更新上），MW-InfoNCE 单独只有温和改善（它只修 critic 分布畸变、不补 actor 侧缺失质量）。

**不能做 / 明确失败的边界**：

1. **灾难性失败自举（论文命名的失效模式）**：早期回放里短命轨迹被反复自监督强化 ⇒ 学不出去；在更易失败的 Humanoid 任务上，Scaling-CRL 的 time at goal 与 goal coverage 增长极慢、survival time 全程偏低，与该模式吻合。
2. **不可持续目标到达（论文命名的失效模式）**：到达后立刻摔/撞/过冲；在 Ant Goal、Ant Big Maze、Ant Hardest Pitfall 上，goal coverage 差异远小于 time at goal 与 survival time 的差异，是该模式的直接证据（Figure 2 给出 (a) 到 (d) 四个可视化实例）。
3. **覆盖率的取舍**：goal coverage 在 12 个任务中有 **5 个下降**（虽然对应 time at goal 明显上升）。
4. **不覆盖非终止安全代价**：明确 limitation —— Safe-CRL 面向「失败即终止」，不直接处理非终止型 safety cost 或 constrained-RL 目标。
5. **右删失未修正**：time-limit 截断同样造成右删失；本文沿用 CRL 的有限支撑处理，并把「未见失败的 horizon」当作存活（$Y_t=1$）；作者指向 SVL（Tiofack et al., 2026）的右删失修正作为未来工作。
6. **继承 CRL 的探索瓶颈**：困难任务上目标空间覆盖不均（Figure D.4）。

### 隐含假设 (Hidden Assumptions)

1. **唯一安全信号是可观测的终止比特**：$F\in\{0,1\}$ 且失败**立即**终止回合；不包含「失败但继续跑」的软性危险。
2. **回放轨迹完整记录了 $T_f$ 与 $L_\tau$**：$\hat Z_i=1-\gamma^{L_\tau}$ 与标签 $Y_t$ 都必须从「anchor 到失败（或截断）的步数」算出；若缓冲区不区分「失败终止」与「时间上限截断」，两处修正同时失真。
3. **截断≈存活的近似**：$H_t$ 超出轨迹且无观测失败 ⇒ 置 $Y_t=1$，这在截断常见时把 $Z_\psi$ 系统性往上推。
4. **$\pi$ 是「回放诱导的轨迹分布」**：占据推导里的 $\pi$ 是产生回放数据的轨迹分布；当回放含多个指令目标时，被理解为**目标边缘化**后的分布。这隐含「数据分布足以支撑目标条件推断」。
5. **anchor 无关的负样本 $p^-(g)$**：校准分约定要求固定指令目标时负提议与动作无关，否则 $\log p^-(g)$ 不再是动作无关常数、推论 1 的 argmax 等式不成立。
6. **$\log Z$ 系数取 1** 是理论导出，不是调出来的安全权衡；环境若需要不同安全–目标权衡，需要显式引入 $\beta$（论文做的正是这个敏感性分析）。
7. **失败不是合法目标**：目标空间 $\mathcal G$ 与达成映射 $\phi$ 保持不变；因此本方法无法把「避险」表达成显式目标，只能通过 $Z$ 间接影响排序。
8. **不假设 cost 可加/可微**：与 CMDP 不同，这里没有成本约束；安全性以「不被终止」为唯一形式。

---

## 7 · 与相关工作对比

| 方法 | 核心形式化 | 面对失败终止 / 安全信号的处理 | 与 Safe-CRL 的差别 |
|---|---|---|---|
| HER / SAC-HER（Andrychowicz 2017；Haarnoja 2018） | 后见重标记 + 离策略 actor-critic | 无显式处理 | 不做占据密度比建模，无生存质量概念（附录 C 作为附加基线） |
| C-learning（Eysenbach 2021） | 目标条件价值 = 未来 vs 随机状态的分类 | 无 | 不涉及失败终止下的占据质量 |
| CRL（Eysenbach 2022） | InfoNCE 密度比 ↔ 折扣未来占据 $\mu_\infty=Q$ | 假定无限时域、无失败终止 | 失败终止下 $\mu_\infty$ 不再有效 |
| Scaling-CRL（Wang 2025） | 同 CRL，但发现「越深越好」 | 只对有效（失败前）未来做归一化 | **Safe-CRL 的直接基线**；正是其归一化造成高估偏差 |
| DDC（Akella 2023） | 拆分 horizon 依赖量与可达概率 | — | 关注 horizon 依赖；本文关注**总占据质量丢失** |
| USHER（Schramm 2023） | 修正随机动力学下的后见选择偏差 | — | 关注随机性导致的后见选择偏差；本文关注终止导致的质量丢失 |
| SVL / SRL（Tiofack 2026 等） | 用生存分析显式建模「到事件时间」、右删失、dwell-time | 期望奖励不可达 | 显式建模 time-to-event；Safe-CRL 保留 CRL 占据形式，只补缺失的 $Z$ |
| CMDP 家族（CPO Achiam 2017；Lyapunov Chow 2018；Lagrangian Stooke 2020） | 在显式 cost/约束下优化 | 需要显式 cost 信号；unsafe event **不必然终止** | Safe-CRL 只需要一比特终止信号，无约束优化问题 |

**面试 Tip**：被问到「这和 her/SAC 加个惩罚项有什么区别？」——一句话答：惩罚项需要**额外的 cost 通道**且要调权重；本文证明的是**终止比特本身就携带了被 CRL 归一化抹掉的质量**，缺的是一个标量 $Z(x)$，把 $\hat Z_i$ 当行权重乘回去（修 critic）+ 把 $\log Z$ 加到打分上（修 actor）就修完了，系数由推导定为 1，不是超参。追问「为什么不把 failure 当吸收状态？」——因为那会改动 CRL 的结局空间：失败被多个 anchor 共享需要特殊负采样，而且它不是合法的指令目标，actor 没法朝它优化。

---

## 8 · GitHub-validated pitfalls（atlas 联动，2026-12-29）

**仓库信号**：全文（正文与 project page 说明）给出代码地址 `https://github.com/RomainLITUD/safe-crl`（正文原文："The code is available via https://github.com/RomainLITUD/safe-crl"；项目页同一 URL 提供额外 rollout 可视化）。**但我无法验证该仓库的 issue 流/讨论区**，因此下面 **不含任何 issue 编号、标题、日期或引文**；三条 pitfall 全部由 §6 的失败模式 + 论文明确的方法约束**推导**，并标注 `UNVERIFIED`（未经 issue 验证）。

1. **把 time-limit 截断与失败终止混用同一个 `done` 标志 ⇒ 两处修正同时失真。**
   机制链条：§6 局限 5 明确「$H_t$ 超出轨迹且无观测失败（含时间上限截断）时置 $Y_t=1$」+ §3.3 的 Ẑ 定义 $\hat Z_\tau=1-\gamma^{L_\tau}$ 依赖「失败前有效步数」。推论：若实现把 Brax 的 time-limit `truncation` 当成「失败」喂给 $L_\tau$，则 $\hat Z_i$ 被系统性低估（行权重过小、$Y_t=0$ 过频），$Z_\psi$ 会学成「回合还活着吗」而非「还能活多久」；反之若把失败也当截断（$Y_t=1$），$\log Z_\psi\to 0$，**log Z 修正项完全消失**，退化成 Scaling-CRL 却又多背一个 Z-encoder。本文在 1000 步上限 + $\gamma=0.99$ 下 $0.99^{1000}\approx4.3\times10^{-5}$，截断影响很小，但**换成更短上限（如 200 步：$1-0.99^{200}=0.866$）时这个坑立刻放大**。
2. **Z-encoder 的动作输入被 `stop_gradient` / detach ⇒ 安全性只剩偏置、没有梯度。**
   机制链条：§3.3 明确 "During the actor update, the Z-encoder parameters are fixed **while gradients through its action input are retained**"，且 §2.3 说明缺失的 $Z$ 是**动作相关**的（"Actions with similar conditional goal distributions but very different survival masses can receive similar contrastive scores"）。推论：若实现为省事在 actor 损失里对 $Z_\psi(s,a)$ 做 `detach`，则 $f_\theta+\log Z_\psi$ 退化为一个只随 $(s,g)$ 变的常数偏置，actor 得不到「改动作以提升存活」的梯度；此时的表现恰好对应 §6 的**不可持续目标到达**（到得了、留不住）。判据：消融中「log Z only」相对 Scaling-CRL 的巨大提升（Humanoid Goal 13.8→288.7）应被复现；复现不出来先查这条。
3. **未按 `-\mathrm{softplus}(-z_\psi)` 实现 $\log\sigma$，或把 $Z$ 直接当 logit 用 ⇒ 数值 NaN / 修正项符号错。**
   机制链条：§3.3 明确实现细节「$\log\sigma(z_\psi)=-\operatorname{softplus}(-z_\psi)$ for numerical stability」，输出域 $Z_\psi(x)\in(0,1)$，而 §2.3 的修正形式是加 $+\log Z$（$Z\le1$ ⇒ 惩罚）。推论：朴素写 `log(sigmoid(z))` 在 $z\ll0$ 时下溢为 $-\infty$，会让 actor 打分出现 $-\infty$、梯度 NaN；而若误把 Z-encoder 输出当 raw logit 直接加进打分（不加 log），修正项量级与符号都不对（$\log Z$ 恒≤0，raw logit 可正可负），等价于一个未归一化的 $\beta$ 漂移——论文的 $\beta$ 消融（0.2/1.0/5.0）恰好说明这个系数对 survival 的影响是单调的，错的实现会表现为「越训越保守、goal 时间掉下去」。
4. **（附带，与消融解读相关）把 `log Z` 权重当安全 trade-off 旋钮调大 ⇒ 覆盖率塌缩。**
   论文明确「fixes $\beta=1$ because it is theory-derived rather than tuned as a safety–goal trade-off parameter」，并说增大 $\beta$ 通常提升 survival 但 goal 性能**依环境而异**；结合 §6 的「goal coverage 在 5/12 任务下降」，把 $\beta$ 调大是最容易把「安全」推成「不敢动」的方向。若要调，必须同时报 time at goal 与 goal coverage 两个指标。

---

[← Back to navigation README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文（截断版，附录 A–D 未含在提供片段内）· 未在真机复现的数字标 `UNVERIFIED`；§4 的推理延迟 / FPS / VRAM / 硬件型号与 §5 的 3 个未点名任务名称，论文（本截断文本）未报告。

[//]: # "<!-- source: https://arxiv.org/abs/2608.26571 -->"
