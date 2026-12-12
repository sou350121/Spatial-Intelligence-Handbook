[//]: # "<!-- ontology-5axis
problem: tracking
representation: n/a
sensor: n/a
paradigm: learned
time: feed-forward
ref: ../../cheat-sheet/ontology.md §5
-->"

# CanonMimic：面向未见人形机器人的零样本运动跟踪规范接口 (CanonMimic: A Canonical Interface for Zero-Shot Motion Tracking on Unseen Humanoids)

> **发布时间**：2026-12（arXiv 2612.17317）
> **论文 / 模型名**：CanonMimic
> **核心定位**：把「机器人之间的差异」显式拆成"约定差异"与"物理属性差异"，用共享规则消掉前者、用程序化身体生成覆盖后者，从而让**一个** motion tracker 零样本落到从未训练过的人形机器人上（16 台未见人形 94.4% vs 形态条件基线 69.9%）。

人形硬件正在快速碎片化，但 SOTA 全身运动跟踪器仍是"一机一策"：新机器人要么重训专家策略，要么把新机并入共享策略重训。近期跨具身方法试图用"一个形态条件策略吞下所有差异"，却把 action scale、参考系、默认姿态这些**可任意选定、与动力学无关的接口约定**和真正的物理差异缠在一起学。CanonMimic 的结论是：先把约定对齐成统一规则，再让策略只学物理——泛化才真正发生。

## X-Ray 开场

现有跨具身跟踪器把"约定"和"物理"混在一个网络里学：同一份策略输出，在 A 机器人上让腕滚转 0.06 rad，在 B 机器人上却是 1.54 rad（论文 Fig.1a 原例），网络必须同时吸收这种"名义差异"和真正的质量/连杆/力矩差异，零样本自然崩。CanonMimic 提出**规范接口（canonical interface）**四条规则，把所有机器人的观测/动作/身体描述映射到同一物理语义下，再配一个**程序化身体生成器**填满物理属性空间，用**一个形态条件策略 + 一个可微世界模型 + 一个 critic** 在 300 个身体上联合训练。对 spatial AI 研究者的意义：这不是又一个 tracking pipeline，而是把"具身差异如何分解"这件事做成了可复用的工程范式——约定是设计自由度，物理才是学习目标。

---

## 📍 研究全景时间线

```
单机跟踪                    跨具身（吞下全部差异）              差异分解（本文）
──────────────────────────────────────────────────────────────────────────────►
SONIC (2025)           MorphMimic (2025)              CanonMimic (2026-12)
700h mocap             1 policy + morphology desc     canonical interface (4 rules)
21,000 GPU-hours       仅 3 台人形上验证              + body generator (71 arrangements)
单机器人                约定仍各机各异                  + 共享 policy/WM/critic @ 300 bodies
                                                     16 台未见人形 94.4%

SuperMimic (2025)      MimicAll (2025)                ▲ 本文位置
可微世界模型反传        16 个 family 生成身体          
~1000× 更少 GPU-hour   未见 family ≤28.2%（口径不同）   局限：全部在仿真；多个结果单 seed；
单机器人                                                真机部署列为 future work
```

本文在演进中的位置：**第一次把"约定 vs 物理"作为一等公民显式拆分**，并给出可量化的消融（接口单独 +16.6 点，身体生成单独 +18.6 点）。局限也很明确——没有真机，没有 latency 报告，部分结论单 seed。

---

## 1 · 核心架构 / 方法总览

### 1.1 系统组件对比

| 模块 | 输入 | 输出 | 训练/推理差异 |
|---|---|---|---|
| **Canonical interface**（4 条规则） | 原始 obs / action / 模型文件 | 统一语义的 obs、action、描述 $d_b$ | 训练与评测**用同一套规则，不学习**；纯确定性映射 |
| **Body generator** | 15 台 template robots | 285 个生成身体（+15 = 300） | 仅训练期使用；评测期不存在 |
| **Policy** $\pi_\theta$ | $o_{t-k:t}$, 参考帧 $g_t$, 逐关节描述 $d_b$（27 entries × 29 slots） | 每 slot 一个动作 $a_j$ | 训练：世界模型内想象反传；推理：直接前向 |
| **World model** $f_\omega$ | 状态 + 动作 + 形态向量 $m_b$（154 维） | 下一状态预测 | 训练期拟合 simulator transition；推理期冻结/不用 |
| **Critic** | 同上 $m_b$ | 回报估计 | 只用于算 rollout 末端 bootstrap |

### 1.2 关键机制

**⚡ Eureka Moment：把"人形之间的差异"切成「可自由选定的约定 $c_b$」与「不可选定的物理属性 $p_b$」，对前者用统一规则 $c^*$ 直接抹平，让策略只面对后者。**

这个切分是整篇的支点。论文的反例极其锋利：在业界最常用的 action scale 约定 $\alpha_j = 0.25\,\tau_j^{\max}/k_j^p$ 下，同一个策略输出在模板机器人上造成的关节角可以差 25 倍。这类差异**不携带任何动力学信息**，却强迫网络去拟合它——纯属浪费容量且破坏泛化。

四条规则（Table I）：

| Rule | 约定 | 常见做法 | CanonMimic 规范 |
|---|---|---|---|
| 1 | Action scale $\alpha_j$ | $0.25\,\tau_j^{\max}/k_j^p$（逐机不同） | **每个 joint role 一个常数** = 模板机器人上该值的中位数 |
| 2 | IMU 连杆 / 关节角原点 | pelvis / 模型文件默认姿态 | pelvis / **canonical zero** |
| 3 | Base-frame 原点 | root-link 原点 | **两髋关节中点**（朝向仍取 pelvis） |
| 4 | $d_b$ 的单位 | 模型文件原始单位 | 长度 / $L$，力矩、刚度 / $MgL$，阻尼 $(k^d_j+d_j)/k^p_j$，转子惯量 $I^r_j/(I^r_j+I^\ell_j)$ |

Rule 4 是"让描述无量纲化"的关键：不同质量的机器人除以 $MgL$ 之后，力矩极限才可比。

### 1.3 信息流 / 架构图

```
                    ┌──────────── Canonical Interface (固定规则 c*) ────────────┐
  raw obs ──────────┤ Rule2: IMU=pelvis, joint angle rel. canonical zero        │
  raw action ◄──────┤ Rule1: q_j^sp = q_j^ref + α_j·a_j,  α_j = const per role   │
  model file ───────┤ Rule3: base frame origin = hip midpoint                   │
                    │ Rule4: d_b 无量纲化 (/L, /MgL, ratios)                    │
                    └───────────────────────┬──────────────────────────────────┘
                                            │
   ┌──────────────┐        ┌────────────────▼─────────────────┐
   │ Body Gen     │        │  Shared Motion Tracker            │
   │ 15 templates │        │                                   │
   │  ↓ Gaussian  │  300   │  Policy π_θ(o_{t-k:t}, g_t, d_b)  │──► a_t (per joint slot)
   │  ↓ 71 arrang.│ bodies │   29 tokens, 1 self-attn layer    │
   │  =285 gen    │───────►│   + kinematic-tree bias           │
   └──────────────┘        │   + memory tokens                 │
                           │                                   │
                           │  World Model f_ω(·, m_b)  154-d    │◄──┐
                           │  Critic(·, m_b)                   │   │ 想象 rollout
                           └───────────────────────────────────┘   │ 反传更新 π
                                    ▲                              │
                           simulator transitions ──────────────────┘
```

训练循环三阶段（沿用 SuperMimic 的 model-based RL 形式）：① 策略在仿真器采样进 replay buffer；② 用 buffer 拟合可微世界模型 $f_\omega$；③ 在冻结世界模型的想象 rollout 上反传梯度更新策略，critic 负责 rollout 末端 bootstrap。

---

## 2 · 数学核心

📌 **Napkin Formula**：一条公式抓本质——

$$q_j^{\mathrm{sp}} = q_j^{\mathrm{ref}} + \alpha_j\, a_j,\qquad \alpha_j = \operatorname{median}_{\text{template robots}}\!\left(0.25\,\frac{\tau_j^{\max}}{k_j^{p}}\right)\ \text{（每个 joint role 一个常数）}$$

**目标**：训练一个策略 $\pi_\theta$，在具身分布 $\rho$ 上的期望回报最大，且对 $\rho$ 支撑之外的 $b$ 也能工作。

$$J(\theta) = \mathbb{E}_{b\sim\rho}\,\mathbb{E}\Big[\sum_{t\ge 0}\gamma^t r_{t+1}\,\Big|\,b\Big]$$

这是标准 MDP 回报（式 2）在具身维度上多取一层期望（式 3）。

**变量说明**

| 符号 | 含义 |
|---|---|
| $b=(c_b, p_b)$ | 具身向量；$c_b$ 为约定，$p_b$ 为物理属性（式 4） |
| $c^*$ | 规范接口固定的约定值（四条规则） |
| $d_b = d(p_b)$ | 逐关节物理描述，27 entries × 29 slots |
| $m_b$ | 154 维形态向量（MorphMimic descriptor + 29 presence flags），给 world model / critic |
| $a_j$ | 策略对第 $j$ 个 joint slot 的输出（无量纲） |
| $\alpha_j$ | 动作尺度，规范化为每个 joint role 的常数 |
| $q_j^{\mathrm{ref}}$ | 参考运动中该关节角 |
| $\mathrm{SR}(b)$ | 机器人 $b$ 上通过成功判据的 clip 比例 |

**直觉**：应用 $c^*$ 后，任意两台机器人的观测/动作**语义相同**，因此 $b$ 之间的残余差异只剩 $p_b$——全部是"动力学上真会改变运动结果"的差异，正是策略该学的东西。$\alpha_j$ 取中位数而非均值，是为了对模板集中出现极端 $\tau^{\max}/k^p$ 的机器人鲁棒（中位数不被尾部拉走）。

---

## 3 · 带数字走一遍（玩具设定）

设 5 台模板机器人的腕滚转关节（同一 joint role）给出

$$\alpha = \left\{0.06,\ 0.11,\ 0.30,\ 0.85,\ 1.54\right\}\ \text{rad/unit}$$

（这两个端点 0.06 / 1.54 取自论文 Fig.1a 的真实示例。）

**旧约定**：策略输出 $a_j=1$ 时，A 机转 $0.06$ rad，B 机转 $1.54$ rad——同一输出物理意义差 25.7 倍。网络必须靠"记住这台机器是哪台"来补偿，本质是隐式 one-hot，遇到第二种组合就失效。

**规范约定**：取中位数 $\alpha_j^{*} = 0.30$。于是 $a_j=1$ 在所有机器人上都是 $0.30$ rad。极端机器人（0.06 / 1.54）付出的代价是：专家动作幅值需要缩到约 $0.06/0.30 = 0.2$ 倍，或放大到 $1.54/0.30 \approx 5.1$ 倍——策略输出层是连续的，这个尺度差异完全在其动态范围内，**不构成语义歧义**。

**成功判据的数值直觉**（论文 §V-A）：一个 clip 失败当且仅当 pelvis 相对参考的高度偏差 > $0.25$ m，或倾角偏差 > $0.8$（在单位重力向量上度量）。也就是说高度容差约两个手掌厚度、倾角容差约 45°——这是相当宽松的判据，因此 90%+ 的成功率并不等于"动作精细复现"，而是"没摔倒且大体跟上"。

> 以上 5 个 $\alpha$ 数值与中位数为**玩具示范**，非论文报告。

---

## 4 · 工程视角

| 项 | 论文报告值 |
|---|---|
| 单次训练时长 | 约 **1 小时** |
| 硬件 | **两张 GPU**：一张 **L40S** 训练，一张 **A40** 做在线 retargeting |
| 策略更新步数 | **3,000 updates**（延伸实验：20,000 updates 达 96.1%） |
| 训练身体数 | **300**（15 template + 285 generated） |
| 训练 clip 数 | **120,700** clips（**246 小时**），为 BONES-SEED 的 93% |
| 评测 clip 数 | **9,049** held-out clips / 每台机器人 |
| 推理 latency | 「论文未报告」 |
| VRAM / 显存占用 | 「论文未报告」 |
| FPS / 实时性 | 「论文未报告」 |
| 真机部署 | **未做**（论文明确列 future work） |

**Trade-off 解读（基于论文给出的结构，非数字估算）**：

- **世界模型 vs 纯 PPO**：本文走 SuperMimic 的可微世界模型路线，论文引述其"比 SONIC 少 1000 倍以上 GPU-hours"。代价是必须有一个**可微**的仿真器转移——这对真实机器人/真实物理引擎是硬约束，且论文明确**关闭了随机执行器延迟（random actuator delay is off）**，说明这套 recipe 对不可微的时延建模不友好。
- **Retargeting 在线化**：GPU IK retargeter 与训练共用一小时的墙钟，意味着 retarget 已经和策略更新流水线耦合；换机器人时 retarget 吞吐会成为新的瓶颈点（论文未报告其耗时占比）。
- **描述双轨制**：policy 读 $27\times29$ 的逐关节描述，world model / critic 读 154 维整体形态向量。这个不对称是**故意的**——但意味着一套系统要维护两套 body description 生成逻辑，工程上多一处易错面（见 §8）。
- **单机一小时的部署含义**：如果一台新机器人只需要"跑一遍生成器 + 一小时双卡训练"，跨具身就从"重训项目"降级为"例行开销"——这是本文最有落地吸引力的一句，但它**仍以新机器人进入仿真器为前提**。

---

## 5 · 数据与评测

**数据组成（逐字来自全文）**

- 动作来源：**BONES-SEED**，用 **SONIC** 开源代码中的 keyword list 过滤。
- 随机取 **7%** 的采集 clip 作为 held-out，剩 **120,700** 训练 clip（**246 h**）。
- 训练身体：**15 台现有商业/研究人形**（template robots）。
- 评测身体：**16 台未见人形**（$\mathcal{B}_{\mathrm{unseen}}$），其中
  - **8 台 validation robots**：用于在训练 recipe 之间做选择 → T2, K1, R1, H1, IGRIS-C, JAKA Pi, DR02, LUS2
  - **8 台 test robots**：未参与方法开发 → Bumi, TRON 2, Q1, K1\*(ROBOTIS K1), Roban, N2, Kuavo 5, Elf 2
- 参考运动：用 GPU IK retargeter **在线**、逐 body retarget；评测只用"能 retarget"的 **9,049** held-out clips。

**评测设置**

- 全部实验**在仿真中**完成（"All experiments are currently in simulation"）。
- 成功判据（沿用 SuperMimic）：pelvis 高度偏差 > **0.25 m** 或倾角偏差 > **0.8**（单位重力向量上度量）即该 clip 失败。
- 每次 run **3,000 policy updates**（除非另述）。
- $\mathrm{SR}(b)=N_{\mathrm{pass}}(b)/N$，报告在 16 台未见上的平均 $\overline{\mathrm{SR}}$。

**主结果（Table II，三 seed 均值，逐字数字）**

| 行 | 网络 | 训练身体数 | 规则 | Seeds | 16 台未见 All | 15 台模板 All |
|---|---|---|---|---|---|---|
| 1 | MorphMimic | 15 | — | 3 | **53.4** | 98.6 |
| 2 | MorphMimic | 300 | — | 3 | **69.9** | 95.7 |
| 3 | MorphMimic | 15 | 1–3 | 1 | 63.0 | 98.6 |
| 4 | MorphMimic | 300 | 1–3 | 1 | **90.2** | 97.0 |
| 5 | CanonMimic | 15 | — | 2 | 56.1 | 98.7 |
| 6 | CanonMimic | 300 | — | 1 | 77.8 | 96.5 |
| 7 | CanonMimic | 15 | 1–4 | 1 | 75.8 | 98.6 |
| 8 | **CanonMimic（完整）** | 300 | 1–4 | 3 | **94.4** | 97.5 |

**消融的关键数字（全文逐字）**

- 接口单独贡献：行 6→8，**77.8 → 94.4**；行 5→7，**56.1 → 75.8**。四组配对中接口**全部**提升。
- 生成身体单独贡献：行 7→8，**75.8 → 94.4**（模板机器人代价 98.6 → 97.5，让 1 分）。
- 接口增益集中于三台：**LUS2 1.8 → 97.3**、**IGRIS-C 13.4 → 94.7**、**T2 50.6 → 98.4**。
- 生成身体增益集中在五台：N2 **3.1 → 94.8**、H1 **23.2 → 90.3**、Elf 2 **35.2 → 90.4**、TRON 2 **34.5 → 76.7**、Kuavo 5 **74.0 → 85.9**。
- 仅变尺寸/质量/电机、**保留模板关节排布**的 300-body 运行（单 seed）达 **86.4%**，介于行 7 与行 8 之间；三台单轴踝机器人仍低于行 8：**N2 15.2%**、**H1 56.1%**、**TRON 2 61.3%**。
- 训练更久：**20,000 updates / 单 seed → 96.1%**。
- test robots 上接口增益更小：**87.6 → 92.3**；MorphMimic 网络仅用模板机器人时 test robots **无增益**（53.6 vs 52.2）。

---

## 6 · 能力与失败模式

**能做**

- 在 **16 台从未训练过**的人形上零样本跟踪，平均 **94.4%**（三 seed），最差两台 **TRON 2 76.7%**、**Kuavo 5 85.9%**。
- 仅用 template robots 训练时也有 **75.8%**（单 seed），说明规范接口本身吃掉了大部分零样本失败。
- 保持模板机器人性能基本不掉：**97.5%**（对比基线同条件 95.7%）。
- 对**关节排布差异**（单轴踝、少自由度腕/肘）有实质收益：新关节排布贡献了 N2 的大部分增益（3.1 → 94.8）。

**不能做 / 失败模式（每条都对应具体机制）**

1. **关节排布偏离枚举集合时明显掉点。** 论文对 285 个生成身体只用了 71 种排布中的 **51** 种；把排布固定回模板后 N2 掉到 **15.2%**、H1 掉到 **56.1%**。→ 失败模式：$p_b$ 的"拓扑"维度被离散枚举覆盖不全。
2. **单轴踝（fewer-joint arrangement）是风险最高的结构。** 三台单轴踝机器人在关节排布固定运行中全部低于行 8。→ 失败模式：29 个 joint slot 的固定映射遇到"该 slot 不存在/被简化"时，token 语义错位。
3. **对接口规则极度敏感。** 同一网络、同 300 bodies，去掉接口 LUS2 从 97.3 崩到 **1.8**、IGRIS-C 从 94.7 崩到 **13.4**。→ 失败模式：约定错配不是"性能略降"，而是**整体失效**，且失败不体现在模板机器人上（97.5 vs 96.5 几乎无差），排查时极易漏诊。
4. **test robots 上的泛化弱于 validation robots。** 接口增益 **87.6 → 92.3**（vs 16 台整体 94.4），且 MorphMimic 网络在 test robots 上接口**零增益**。→ 失败模式：validation 集被用于选 recipe，存在轻微选择偏差。
5. **无真机。** 论文自述 "All experiments are currently in simulation"，真机列为 future work。
6. **单 seed 结果占比高。** 行 3/4/6/7 与 86.4%、96.1% 均为单 seed，论文自述 "several of our results use a single seed"。

### 隐含假设 (Hidden Assumptions)

- **假设约定可以被"取中位数"式地无损统一。** Rule 1 用模板中位数作常数 $\alpha_j$；这隐含"每个 joint role 存在一个对所有机器人都不算太坏的尺度"。对 $\tau^{\max}/k^p$ 落在模板区间外的机器人（超大力矩或超软关节），常数会系统性把动作幅值压得过小/放得过大——论文未做"模板集外推"实验。
- **假设 29 个 joint slot + 27 entry 描述足以表达任何真实人形。** 对多余自由度、并联机构、非标准拓扑（论文只枚举 71 种排布）无覆盖论证。
- **假设仿真器动力学可微且足够忠实。** 世界模型拟合的是 simulator transition；论文明确"random actuator delay is off"，即**执行器时延这一真机主导误差源被主动移除**。这条对真机迁移是一级风险，但仿真内无法暴露。
- **假设高斯拟合 + 1.5 倍宽化 + 二倍标准差截断能覆盖物理属性空间。** 截断意味着远离模板的极端身体被**拒绝采样**——它们恰好是零样本最需要覆盖的区域。
- **假设 retarget 后的参考运动对每台身体都物理可行。** 评测只保留"能 retarget"的 9,049 clips，这个筛选本身可能剔除了对某些身体最难的那部分动作。
- **假设 $d_b$ 与 $m_b$ 双轨描述彼此一致。** policy 读逐关节描述、world model 读整体 154 维向量，两套描述由不同代码路径生成，论文未报告一致性校验。

---

## 7 · 与相关工作对比

| 方法 | 机器人数量 | 约定处理 | 泛化到未见身体 | 关键数字 |
|---|---|---|---|---|
| **SONIC** (2025) | 1 | — | 不适用 | 700 h mocap，21,000 GPU-hours |
| **SuperMimic** (2025) | 1 | — | 不适用 | 比 SONIC 少 1000× 以上 GPU-hours；本文沿用其 model-based RL 形式 |
| **MorphMimic** (2025) | 3（训练集内） | **各机保留**自身约定 | 未在未见身体上验证 | 本文唯一的开源跨具身基线；本文用其网络在本 pipeline 复现 |
| **MimicAll** (2025) | 16 个 family（生成） | 各机保留 | **≤28.2%**（论文注明判据与本文不同） | PPO 训练 |
| **CanonMimic** (本文) | 15 template + 285 gen = 300 | **统一为 $c^*$（4 条规则）** | **16 台未见，94.4%** | 同 pipeline 下 MorphMimic 网络 53.4% / 69.9% / 90.2% |

注意第三列是本文的**核心论点载体**：MorphMimic 与 MimicAll 都"let each robot keep conventions such as the action scale"，于是策略必须同时拟合约定差异 + 物理差异；本文把前者从学习目标中**移除**。在同一个 300-body pipeline 下逐步加装（69.9 → 90.2 → 94.4），这四行本身就是论文最强的因果链条。

**面试 Tip**：如果被问"为什么零样本跟踪难、这篇到底新在哪"，不要答"用了世界模型/形态条件策略"（那是 MorphMimic 已有的）。要答：**"人形之间的差异有两类，约定差异是名义的、可自由选定的，物理差异才是动力学相关的；现有方法把两类混在一个网络里学，所以一旦未见机器人的约定组合没出现过就整体失效。本文把约定用 4 条固定规则抹平（其中 action scale 取模板中位数），再用程序化身体生成覆盖物理属性，消融显示接口单独值 +16.6 点、生成身体单独值 +18.6 点。"** 顺手补一句局限：全部在仿真、部分单 seed、真机未做——显得读过原文而非只看摘要。

---

## 8 · GitHub-validated pitfalls (atlas 联动, 2026-12-12)

**Repo 状态核查**：全文只出现项目主页 `https://canonmimic.github.io/`（纯文本，非可点击超链接），**未出现任何 `github.com` 仓库链接**。文中提到的开源项目均为**他人**仓库：MorphMimic（被明确称为 "the only open-source cross-embodiment humanoid motion tracker"）、SONIC（"the released code of SONIC"）、PartyMimic（"an open-source single-robot motion tracker"，本文沿用其 reward/optimizer）。**CanonMimic 自身的代码仓库未在论文中给出。**

因此以下 pitfall **由 §6 失败模式 + 方法约束推导，未经任何 issue 流验证**——不要当成社区已报告的问题引用。

1. **Rule 4 与整体形态向量不兼容，导致两套 descriptor 必须手工对齐。**
   *来源*：§6 隐含假设「$d_b$ 与 $m_b$ 双轨描述彼此一致」+ 方法约束「policy 读 $27\times29$ 逐关节描述，world model / critic 读 154 维 $m_b$」。论文自述 Rule 4 "is not directly compatible with it (MorphMimic's network), because it reads one morphology vector for the whole body and not the per-joint description $d_b$"。→ 工程后果：任何想复用 MorphMimic 网络或复用其 descriptor 代码的人，会在 Rule 4 处断链，必须自己写一层 154 维 → 逐关节的拆分；这一层错了不会报错，只会静默掉点（对应 §6 失败模式 3：约定错配表现为整体失效而非局部退化）。

2. **29 joint slot 的固定映射遇到"缺关节"身体会静默错位。**
   *来源*：§6 失败模式 2「单轴踝 … 全部低于行 8」+ 方法约束「Every joint is assigned to one of 29 shared joint slots … 每个 slot 一个动作 $a_j$」。生成器会用概率 0.1 把髋/踝/腕/肩/肘替换为**更少关节**的排布，但策略输出维度固定为 29。→ 工程后果：需要额外的 slot 掩码/无效 slot 处理；否则"不存在的关节"仍会收到 action，在真机上表现为该 slot 目标被静默丢弃或误写给邻近关节。论文给了 15.2% / 56.1% / 61.3% 这三个掉点数字作为该风险的下界。

3. **执行器时延被主动关闭，真机部署前必须自建时延随机化。**
   *来源*：§6 失败模式 5「无真机」+ 方法约束原文「Its termination and domain randomization are kept with two changes … the random actuator delay is off」。→ 工程后果：沿用本文 recipe 直接上真机会缺一项主导的 domain randomization；而本文的 world model 又从 simulator transition 拟合，一旦你在仿真侧打开时延随机化，world model 的拟合目标就变了（转移不再由单一状态-动作决定），需要重新验证整条 model-based 循环的收敛性。这条对任何"照抄 PartyMimic recipe + CanonMimic 接口"的复现者都是直接踩坑点。

---

[← Back to humanoid motion tracking README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文 · 论文全部实验在仿真中完成，无真机数字；推理 latency / VRAM / FPS 论文未报告，未做估算；§3 玩具例子中的 $\alpha$ 取值与中位数为示范设定，非论文数据

[//]: # "<!-- source: https://arxiv.org/abs/2612.17317 -->"
