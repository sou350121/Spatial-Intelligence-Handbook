[//]: # "<!-- ontology-5axis
problem: navigation
representation: n/a
sensor: multi-modal
paradigm: learned
time: temporal-transformer-rolling
ref: ../../cheat-sheet/ontology.md §5
-->"

# 面向智慧港口的 IoT 自主海事导航：课程引导的共享策略学习框架 (IoT-Enabled Autonomous Maritime Navigation in Smart Ports: A Curriculum-Guided Shared Policy Learning Framework)

> **发布时间**：arXiv 2608.11597（2026）
> **论文 / 模型名**：Curriculum-Guided Shared Recurrent PPO（正文简称 SR-PPO / Proposed PPO）
> **核心定位**：不发明新 RL 算法，而是把「共享 LSTM 循环策略 + 三阶段地理化课程 + COLREGs 感知奖励」打成一个**可批量部署到同构 IoT 边缘船端**的离线训练/在线执行框架；在密集、部分可观测的港口交通里比 SAC、DDPG、以及不带课程与记忆的标准 PPO 更稳、碰撞更少。

导语：智慧港口的 IoT 自主水面艇（USV）只能在船端传感器范围内做决策——没有全局态势、没有稳定通信带宽。本文用 Unity ML-Agents 搭了三个真实港口（洛杉矶 / 新加坡 / 鹿特丹）的仿真梯队，证明「一个共享循环策略 + 渐进式课程」在 Stage 3 密集+风浪条件下仍保持 85.6% 成功率、6.3% 碰撞率（论文 Table III）。

---

## X-Ray 开场

港口自主导航的难，不在于「会不会避碰」，而在于**部分可观测下的时序推理 + 高密度交通 + 规则合规 + 批量部署**四件事同时成立。本文的做法是：用一个 LSTM 记住历史观测以推断隐状态，用三阶段课程把「单船空水 → 双船窄道 → 混编密集+风浪」逐级抬难度，用**一个共享策略**覆盖所有同构船（集中训练、分散执行，无通信协调），并把 COLREGs 遭遇语义写进船域（anisotropic ship domain）内的奖励整形。

对 Spatial AI 研究者而言，它的价值不在于 SOTA 数字，而在于：**这是一份把「几何抽象（船域 + 雷达扇区）+ 规则语义 + 课程化 RL」组合成可落地边缘策略的工程样本**；同时它也暴露了这类工作典型的口径问题——声称「嵌入硬性 COLREGs 约束」，实现却是软的奖励项。

---

## 📍 研究全景时间线

```
经典控制时期
  PID / MPC 航迹跟踪与艏向控制 [11-13]
        │  局限：模型依赖强、难以处理多船交互与规则语义
        ▼
DRL 单船期
  A2C / A3C 在随机扰动与部分可观测下稳定学习 [6,14,15]
        │  局限：单船、简化交互
        ▼
规则奖励期
  COLREGs 通过手工奖励项 / 启发式惩罚编码 [19-21]
        │  局限：对新交通模式、新环境适应性差
        ▼
结构化奖励 + 注意力期 [22,23]
        │
        ├── 循环 PPO：LSTM/GRU 进 PPO 策略，记忆感知决策 [25-29]
        ├── 课程学习：设计者课程 / 自定步调 / 逆向课程 [30-38]
        ▼
【本文 2026】SR-PPO：共享循环策略 + 地理化三阶段课程 + 船域内 COLREGs 奖励
        │  局限：全仿真（Unity 物理）、同构平台假设、
        │        对手船只全部「守规脚本化」、无真机/无 onboard 时延数据
        ▼
论文自陈的下一步：视觉+雷达融合 [49]、场景多样性 [50,51]、
受限通信协作 [52,53]、仿真/模仿学习先验 [54,55]、HIL 与实船验证
```

---

## 1 · 核心架构 / 方法总览

### 1.1 系统组件表

| 模块 | 输入 | 输出 | 训练期 | 推理/部署期 |
|---|---|---|---|---|
| 观测构造 | 本船 x,z,v（x/z 分量）、目标点、邻船相对位置、雷达扇区 (d_i, θ_i) | 归一化后的 body-fixed 观测向量（式 3） | ✅ | ✅ |
| MLP 编码器 | 观测向量 | 特征 | ✅ | ✅ |
| LSTM 记忆（hidden size 128） | 特征序列 | 时序隐状态 h_t | ✅ 序列更新 | ✅ **滚动维护 hidden state** |
| Actor 头（2 线性层） | LSTM 输出 | 高斯分布参数 → 采样 [r, u] | ✅ | ✅ 输出控制量 |
| Critic 头（共享循环骨干） | LSTM 输出 | 状态价值 V | ✅ 仅训练用 | ❌ 部署丢弃 |
| 共享策略参数 | 多船并行经验轨迹 | 单一共享 π_θ | ✅ CTDE 集中训练 | ✅ 各船独立执行，无通信 |
| 课程调度器 | 滑动窗口成功率 | 当前 Stage / 进阶信号 | ✅ 仅训练期 | ❌ |
| 船域与奖励 | 遭遇几何 | r_t = r_yaw+r_dist+r_reg+r_prox + 终端项 | ✅ | ❌（环境侧） |

> ⚠️ 文本内部小不一致：§II-B 说「LSTM 层 + 两个线性层」，§III-C 说「MLP 编码器 + LSTM 模块」；论文未给 MLP 层宽与输入维度（**论文未报告**）。

### 1.2 关键机制

**⚡ Eureka Moment：把「规则合规」从手写机动规则降维成「船域内扇区遭遇语义 × 连续整形信号」，再用课程逐级放开船数、遭遇随机性与环境扰动，使得同一个 LSTM 策略能把「早期保守、晚期高效」这两套行为在同一套参数里对齐。**

三个机制咬合点：

1. **各向异性船域**（前/后/左/右半径 $R_{\text{fore}}, R_{\text{aft}}, R_{\text{port}}, R_{\text{starb}}$）同时充当**感知抽象 + 安全抽象 + 规则分区几何**：谁进了哪个方位的域，就对应哪种 COLREGs 遭遇（对遇/交叉让路/交叉直航/追越/并行）。
2. **LSTM 只吃几何观测**，却被要求推断被遮挡/超距的目标——这是 POMDP 化的直接产物（§II-A 明确列出传感器量程、遮挡、带宽、流与风）。
3. **课程三轴**同时缩放：部署规模（1 船 → 多船）、交通交互复杂度（确定性 → 随机混合遭遇）、环境复杂度（无障碍 → 密障 + 风浪）。进阶条件是「成功率 ≥ 80%」或固定 episode 预算。

**注意（口径矛盾，值得在面试里点出）**：贡献清单第 3 条写「embedding COLREGs as **hard regulatory constraints** within the IoT environment and reward formulation」，但 §II-D 明写「**Rather than encoding explicit maneuvering rules**, the reward function provides continuous guidance signals」。实现层面是**软奖励整形**，不是硬约束——碰撞从不被物理 запрет，只是被 −1.0 与 r_prox 惩罚。

### 1.3 信息流 ASCII 图

```
                 ┌──────────── 训练期（离线、集中）────────────┐
 8 个并行 Unity 环境 × 多船（脚本化守规 ASV + 密障 + 风浪）
        │  观测 o_t (body-fixed: 本船/目标/邻船/雷达扇区)
        ▼
  MLP encoder ──► LSTM(128, 滚动 h_t) ──┬─► Actor: Gaussian(r, u)
        ▲                               └─► Critic: V(s)  ← 仅训练
        │                                        │
        └── 课程调度器（成功率 ≥80% 才进阶）      ▼
                                    PPO-clip + GAE 更新共享参数 θ
                                                 │
                 └────────────── 部署期（船端、分散）──────────┘
                    每船：本地观测 → 同一 θ → [yaw rate r, surge u]
                          无通信、无显式协同、各自维护 hidden state
```

---

## 2 · 数学核心

📌 **Napkin Formula**：
$$\max_\theta\ \mathbb{E}_{\pi_\theta}\Big[\sum_t \gamma^t \big(\underbrace{\cos(\psi_t-\psi_d)}_{r_{\text{yaw}}}+\underbrace{\lambda_{\text{dist}}\Delta \text{Dist}_t}_{r_{\text{dist}}}+\underbrace{r_{\text{reg}}(o_t)}_{\text{船域内遭遇语义}}+\underbrace{r_{\text{prox}}(o_t)}_{<d_{\min}\text{惩罚}}\big)\Big],\quad \pi_\theta(a_t\mid o_{\le t})\ \text{由 LSTM 隐状态实现}$$

**目标（式 1–2）**：任务建模为 POMDP $\mathcal{P}=\langle\mathcal{S},\mathcal{A},\Omega,\mathcal{T},\mathcal{O},\mathcal{R},\gamma\rangle$，学随机策略 $\pi_\theta(a|o)$ 最大化期望折扣回报。
- $\mathcal{S}$ 真状态、$\mathcal{A}$ 动作集、$\Omega$ 观测集、$\mathcal{T}(s'|s,a)$ 转移、$\mathcal{O}(o|s,a)$ 观测函数、$\mathcal{R}(s,a)$ 奖励、$\gamma\in[0,1)$。
- 直觉：船端拿不到 $s_t$（量程/遮挡/带宽），所以只能对 $o_{\le t}$ 做推断 → 记忆不是「加分项」，是形式化的必需项。

**动作空间（式 4）**：$[\text{angular}_z,\ \text{linear}_x]=[r,\ u]$ —— 指令化艏摇角速度与前向速度；底层由差动推力映射到左右推进器力（含惯性、转向延迟、速度相关动力学）。好处：把决策与螺旋桨/舵机细节解耦。

**观测（式 3）**：$[\,\underbrace{x_o,z_o,v_{ox},v_{oz}}_{\text{本船}},\ \underbrace{x_t,z_t}_{\text{目标}},\ \underbrace{x_{a_1},z_{a_1},x_{u_1},z_{u_1},\dots}_{\text{邻船}},\ \underbrace{d_1,\theta_1,d_2,\theta_2,\dots}_{\text{雷达障碍}}\,]$，全部相对本船、按传感器与速度上限归一化。

**奖励（式 5–9）**：
- $r_{\text{yaw}}=\cos(\psi-\psi_d)$：艏向对齐。
- $r_{\text{dist}}=\lambda_{\text{dist}}(\text{Dist}_{t-1}-\text{Dist}_t)$：接近进度。
- $r_{\text{reg}}=\sum_{j\in\mathcal{T}}\big(\mathcal{T}_{\text{head-on}}f_{\text{head-on}}+\mathcal{T}_{\text{cross-give}}f_{\text{cross-give}}+\mathcal{T}_{\text{overtake}}f_{\text{overtake}}+\mathcal{T}_{\text{cross-stand}}f_{\text{cross-stand}}+\mathcal{T}_{\text{parallel}}f_{\text{parallel}}\big)$，仅当邻船进入各向异性船域才激活。
- $r_{\text{prox}}=-\lambda_{\text{prox}}(1-d/d_{\min})$ 若 $d<d_{\min}$，否则 0。
- 终端：到达 $+1.0$、碰撞/越界 $-1.0$、超时 $-0.6$；$r_t=r_{\text{yaw}}+r_{\text{dist}}+r_{\text{reg}}+r_{\text{prox}}$。

**优化（论文仅点名、未给公式）**：PPO clipped surrogate + GAE；clip range 0.2、GAE λ 0.95、γ 0.99。

**⚠️ 复现阻塞点**：$\lambda_{\text{dist}}$、$\lambda_{\text{prox}}$、$d_{\min}$、各 $f_{\cdot}$ 的**符号与数值**、船域四个半径、雷达扇区数量——**论文未报告**。

---

## 3 · 带数字走一遍（玩具设定，非论文数值）

> 以下是**玩具推导**，用于感受奖励尺度；$\lambda_{\text{dist}}=\lambda_{\text{prox}}=1$、$d_{\min}=5$（米）等均为主观假设，论文未给出这些系数。

**设定**：本船 $\psi=90^\circ$，目标方位 $\psi_d=60^\circ$；上一步到目标归一化距离 0.80，本步 0.79；一艘邻船进入前向域，$r_{\text{reg}}$ 该步取 $+0.05$（假定为鼓励性信号）；邻船距离 $d=4.5<d_{\min}=5$。

- $r_{\text{yaw}}=\cos(30^\circ)=0.866$
- $r_{\text{dist}}=1\times(0.80-0.79)=0.01$
- $r_{\text{reg}}=+0.05$
- $r_{\text{prox}}=-(1-4.5/5)=-0.10$
- $r_t=0.866+0.01+0.05-0.10=\mathbf{0.826}$

**尺度直觉（关键）**：Stage 1 的 episode 时长约 82.4 步（Table III）。若每步 $r_t\approx 0.8$、$\gamma=0.99$，
$$\sum_{t=0}^{81}0.99^t\cdot 0.8 \approx 0.8\cdot\frac{1-0.99^{82}}{1-0.99}\approx 0.8\times 56.2 \approx \mathbf{45}$$
而终端「到达 $+1.0$」折扣后仅 $0.99^{82}\approx\mathbf{0.44}$。

→ **推论**：在这套权重下，密集整形项的总量级约为终端项的两个数量级，`碰撞 −1.0` 相对「多绕行 50 步赚到的 $r_{\text{yaw}}$」几乎可以忽略。这解释了为什么论文必须额外依赖 $r_{\text{prox}}$ 与 $r_{\text{reg}}$ 来兜住安全，也解释了失败模式里「高密度下为了 $r_{\text{yaw}}/r_{\text{dist}}$ 而挤压间距」的动机来源。论文未报告任何奖励权重，因此无法验证其实际量级——标 `UNVERIFIED`。

---

## 4 · 工程视角

| 项目 | 论文给出的值 |
|---|---|
| 训练硬件 | NVIDIA RTX 4080 GPU + Intel i7 CPU |
| 单次训练步数 | 5 million（5M interaction steps） |
| 单次训练耗时 | 6–8 hours |
| 并行环境数 | 8 parallel simulations |
| batch size / buffer | 2048 steps / 40960 |
| learning rate | $3\times10^{-4}$ |
| γ / GAE λ / clip | 0.99 / 0.95 / 0.2 |
| LSTM hidden size | 128 |
| 课程进阶门槛 | 成功率 ≥ 80%（§II-E：滑动评估窗口；§IV-A：100 个评估 episode） |
| 船端推理时延 / FPS / 吞吐 | **论文未报告** |
| 船端显存 / 内存 / 模型参数量 | **论文未报告** |
| 导出格式（ONNX / TensorRT）与推理框架 | **论文未报告** |
| 真实硬件（HIL / 实船）验证 | **论文未做**（结论列为 future work） |

**Trade-off 解读**：

1. **共享策略是部署侧的核心收益**：同一份参数复用于所有同构船 → 版本管理、OTA、验证成本按「1 份」而不是「N 份」计；代价是异构船（不同尺寸/吃水/动力学）必须各自训练。
2. **LSTM 的代价是状态**：推理必须滚动维护 $h_t$；episode 边界/reset 时机错误会直接污染决策。论文未讨论 hidden state 的初始化与重置策略（**论文未报告**）。
3. **算力账在训练侧，不在推理侧**：5M 步 / 6–8 小时 / 单张 4080，属于「一天内可完成一次迭代」的档位；而部署侧网络是 LSTM(128)+两层线性，量级很小——但**论文没有给任何时延数字**，所以「能否上嵌入式边缘芯片」在本文内是未验证命题（标 `UNVERIFIED`）。
4. **CTDE 但无通信**：论文强调「不依赖持续云端通信」，但同时意味着**放弃显式协同**——多船之间只通过「互相观察对方轨迹」隐式协同，密集场景下这是性能上限的主要来源。
5. **课程 + 8 并行环境** 是训练稳定性来源，也是复现成本来源：需要 Unity ML-Agents 物理仿真栈与三个港口场景资产（基于 OpenSeaMap 布局重建）。

---

## 5 · 数据与评测

**数据来源**：**全部为 Unity ML-Agents 仿真**（Unity PhysX 物理、差动推力船体模型、惯性/转向延迟/速度相关动力学）。没有真实数据集、没有真实 AIS/雷达录制数据。

**三个评测环境**（布局参考 OpenSeaMap 的真实港口水域，再重建为仿真场景）：

| 阶段 | 场景 | 论文描述 |
|---|---|---|
| Stage 1 | Port of Los Angeles | Open, Low-Traffic Waters；单艘邻船执行**确定性**守规遭遇（对遇/交叉/追越/并行）；稀疏障碍、无天气 |
| Stage 2 | Singapore Pasir Panjang Container Terminal | Semi-Structured, Dense Traffic；窄航道、**2 艘随机化**守规邻船、中等/密集障碍 |
| Stage 3 | Port of Rotterdam | Hybrid, Complex Transitions；窄航道 + 开阔水域、**4+ 艘**、混合随机遭遇、密集障碍、**Wind + Waves** |

交通密度梯度（§IV-C，轨迹分析）：Stage 1 用 `1vs4`（1 本船 × 4 类遭遇）；Stage 2 用 `2vs2` / `2vs4`；Stage 3 用 `4vs4` / `6vs6` / `12vs12`。

**评测指标**（Table III 五列）：Success Rate (%)、Collision Rate (%)、Min. Passing Dist. (m)、Episode Duration (steps)、Generalization Score (%)。
> ⚠️ **Generalization Score 的定义/公式在论文全文中未给出（论文未报告）**，仅作为表格列名出现。

**Table III 原始数值（逐字照抄，含 ±）**：

| 算法 | Success Rate (%) | Collision Rate (%) | Min. Passing Dist. (m) | Episode Duration (steps) | Generalization Score (%) |
|---|---|---|---|---|---|
| **Stage 1: Los Angeles (Open Water)** | | | | | |
| Proposed PPO | 96.2 ± 2.1 | 2.1 ± 1.0 | 2.2 ± 0.4 | 82.4 ± 6.7 | 91.3 ± 3.2 |
| SAC | 94.1 ± 2.8 | 2.3 ± 1.4 | 2.2 ± 0.4 | 80.5 ± 7.1 | 89.4 ± 4.2 |
| DDPG | 87.9 ± 4.5 | 8.9 ± 3.1 | 2.5 ± 0.7 | 102.3 ± 10.1 | 76.2 ± 6.3 |
| PPO | 90.6 ± 3.8 | 6.4 ± 2.9 | 2.8 ± 0.5 | 93.7 ± 7.9 | 81.1 ± 4.6 |
| **Stage 2: Singapore (High Traffic)** | | | | | |
| Proposed PPO | 90.5 ± 3.3 | 4.0 ± 1.8 | 2.8 ± 0.3 | 96.7 ± 7.5 | 88.9 ± 3.9 |
| SAC | 87.3 ± 4.1 | 4.2 ± 3.1 | 2.7 ± 0.5 | 100.2 ± 8.6 | 80.6 ± 5.5 |
| DDPG | 68.5 ± 5.7 | 21.3 ± 6.4 | 2.1 ± 0.6 | 126.1 ± 11.8 | 60.9 ± 7.3 |
| PPO | 83.7 ± 4.6 | 12.1 ± 4.3 | 2.5 ± 0.5 | 108.5 ± 8.6 | 74.4 ± 6.1 |
| **Stage 3: Rotterdam (Hybrid Conditions)** | | | | | |
| Proposed PPO | 85.6 ± 4.0 | 6.3 ± 2.2 | 3.5 ± 0.4 | 109.9 ± 9.1 | 85.2 ± 4.7 |
| SAC | 78.2 ± 6.2 | 18.1 ± 5.4 | 2.5 ± 0.6 | 121.8 ± 10.4 | 69.8 ± 7.9 |
| DDPG | 55.7 ± 7.1 | 34.5 ± 7.3 | 1.9 ± 0.5 | 139.6 ± 12.7 | 49.3 ± 8.4 |
| PPO | 70.2 ± 5.7 | 16.8 ± 4.7 | 2.4 ± 0.5 | 123.1 ± 9.4 | 66.7 ± 7.4 |

**评测条件（公平性设置）**：所有算法共享**相同观测、动作、奖励与网络容量**，差异仅来自学习范式（on/off-policy）、是否含循环记忆、是否含课程调度。论文自陈目标「不是超越算法 SOTA，而是验证可部署的共享船端策略框架」。

**热力图口径（Fig. 14 文字描述）**：Stage 1 >96% 成功率、&lt;2.5% 碰撞、规则合规近乎完美；Stage 2 在 `2vs2` 维持 ~90%，`2vs4` 降至 **87.3%**；Stage 3 从 **83.5% → 80.1%**（密度上升），但最小通过距离改善、COLREGs 遵循稳定。

> 注意：Table III 的 Stage 3 Proposed = 85.6%，Fig. 14 描述的 Stage 3 为 83.5%→80.1%，两者是**不同切片**（Table III 为阶段总体，Fig. 14 为密度细分）；论文未给二者的聚合说明（**论文未报告**）。

**消融设置（§IV-B）**：前 6 个配置走完整课程并在 Stage 3 评估；后 3 个仅在单一 Stage 内训练+评估。变体包括：Proposed、Individual-policy PPO、No-Curriculum PPO、COLREGs-only 奖励、Distance-only 奖励、Stage 1/2/3-only。
消融结论以**近似百分比**给出（论文原文用 "approximately"）：成功率相对 Individual-policy PPO / No-Curriculum PPO 提升约 **10–15%**；奖励消融变体降幅 **6–12%**；Stage 3-only 训练降幅 **>20%**；Individual-policy PPO 碰撞增加约 **40%**；最小通过距离比奖励消融变体高约 **25%**；Episode 时长为 **+15%** 量级，Stage 3-only **超过 120 steps**；规则合规方面，Rule 14（对遇右转）、Rule 13（追越间距）、Rule 15（交叉向右让路）、并行安全距离均以 Proposed 最高。

---

## 6 · 能力与失败模式

**能做（有证据支持）**：
- 三阶段内维持高成功率与低碰撞（Stage 1 96.2% → Stage 3 85.6%，Table III）。
- 四类 COLREGs 遭遇的**行为定性复现**：对遇双方右转 5–10°、追越从 $<22.5^\circ$ 方位接近并走安全侧、交叉时让路船向右前、并行保持横距（Fig. 11–13 的文字描述）。
- **密度外推**：在 `12vs12` 场景下仍描述为「提前预判冲突、维持分隔带、规则合规、振荡减少」。
- 无通信条件下的多船隐式协同（共享策略 + 各自观测）。
- 训练稳定性优于无课程、无记忆的同容量基线。

**不能做 / 会退化**：
- 高密度下性能单调下降（Stage 3 从 83.5% → 80.1%，Stage 2 从 ~90% → 87.3%），论文自陈「性能退化凸显自适应安全裕度与保守操纵的重要性」。
- 无真实传感器噪声模型、无真实硬件验证、无 HIL 数据；结论明确把「real-time performance」留给 future work。
- 无跨船型迁移：船域半径与动作空间都是单船型参数化。
- 无显式协同/通信（论文把「受限通信策略」列为未来工作）。
- 无视觉输入：只有扇区化的 (d, θ) 与几何量，论文把「视觉+雷达融合」列为未来工作。

### 隐含假设 (Hidden Assumptions)

1. **对手守规假设**：所有 surrounding vessels 都是「scripted」且「regulation-consistent / COLREGs-compliant」（§III-B/§III-C 反复强调）。训练分布里**从不出现违规船、失控船、渔船群、非合作小艇**——策略学到的是「对方也会让」，而非「对方可能不让」。
2. **同构平台假设**：单一共享策略 + 相同的 [r, u] 动作空间 + 相同的船域参数，隐含所有 IoT 设备动力学一致。
3. **几何即感知假设**：观测式 (3) 中邻船位置是**直接给出的相对坐标**（$x_{a_i}, z_{a_i}, x_{u_i}, z_{u_i}$），只有静态障碍走雷达扇区化的 $(d_i,\theta_i)$。也就是说「动态目标跟踪」这一环在本文里被环境直接完成了，不是策略自己从雷达数据里推出来的——这与「雷达感知 + 遮挡 + 有限带宽」的 POMDP 叙事存在落差。
4. **无传感器噪声/丢检假设**：观测只做了「归一化」，没有显式噪声、量化、扇区间遮挡建模（遮挡被当作 POMDP 的动机提及，但未进入观测模型）。
5. **平面 3-DOF 假设**：忽略垂向动力学，同时也没有吃水/浅水效应/靠泊接触力学的显式建模（浮力与边界由 PhysX 处理）。
6. **离线可训练假设**：CTDE 允许在离线设计期集中训练；假设上线后无需在线自适应或再训练。
7. **规则可软化假设**：把 COLREGs 变成连续整形项即视为「合规可学」，隐含「奖励学到的近似合规」=「可接受的监管合规」。

---

## 7 · 与相关工作对比

| 维度 | 经典控制（PID/MPC）[11-13] | 启发式规则奖励 DRL [19-21] | 注意力/结构化奖励 [22,23] | 循环 PPO [25-29] | 课程 RL 海洋应用 [36-38] | **本文 SR-PPO** |
|---|---|---|---|---|---|---|
| 部分可观测处理 | 状态估计器外挂 | 通常无记忆 | 注意力隐式 | ✅ LSTM/GRU | 视实现 | ✅ LSTM（actor+critic 共享循环骨干） |
| COLREGs 接入方式 | 硬编码规则 | 手工奖励/启发惩罚 | 结构化奖励 | 规则感知 | 规则感知 | **船域扇区语义 → 连续 $r_{\text{reg}}$** |
| 训练课程 | 无 | 无 | 无 | 无 | ✅ 渐进难度 | ✅ 三轴缩放 + 地理化三港口 |
| 多船规模 | 1 | 1~少量 | 少量 | 少量 | 少量 | 共享策略覆盖多船（`12vs12` 场景测试） |
| 部署形态 | 模型/参数依赖强 | 船端 | 船端 | 船端 | 船端 | 船端，无通信、无中心调度 |
| 定量基线 | — | — | — | — | — | DDPG / SAC / 标准 PPO（同容量同奖励） |

**差距诚实定位**：相对 SAC / 标准 PPO，在 Stage 3 上分别高 7.4 与 15.4 个百分点成功率（85.6 vs 78.2 / 70.2，Table III）。论文自己声明「目标不是超越算法 SOTA」——因此在面试里把它当作 **系统/框架性贡献** 而非算法贡献来答。

**🎤 面试 Tip**：被问到「这不就是 PPO + LSTM + 课程吗，新在哪？」——答三件事：
① **贡献在组合与部署语义**：一个共享策略 + 完全船端执行 + 无通信，是 IoT 规模化的接口设计，而非新梯度估计器；
② **船域是本文真正的设计枢纽**：它同时是感知抽象、安全抽象和 COLREGs 遭遇分区几何，把一个符号规则体系压成一个可微的连续奖励，这是工程上最可复用的 trick；
③ **要主动指出口径矛盾**：「hard regulatory constraints」在实现里是软奖励，所以它的"合规"是统计性的、可以被密集奖励尺度淹没的——这一点决定了它离监管认证还有多远。

---

## 8 · GitHub-validated pitfalls (atlas 联动, 2026-12-21)

**Repo 信号检索结果**：论文全文（arXiv 2608.11597 截断全文）**未出现任何 `github.com` 链接、无 code/数据集发布声明、无官方实现仓库**。因此本节**无任何社区 issue 流可引用**——以下 3 条 pitfall 全部由 §6 失败模式 + 方法自身约束**机械推导**，未经 issue 验证，也**不标注任何 repo / issue 编号**。

**Pitfall 1 · 「物理即感知」的通道替换会直接让策略失能**
- 触发机制（§6 隐含假设 3）：观测式 (3) 中邻船位置是环境直给的相对坐标，只有静态障碍走扇区化 $(d_i,\theta_i)$。
- 方法约束：全部观测在 body-fixed 系下「按传感器与速度上限归一化」。
- 后果：换真实雷达 / 换传感器量程 / 换坐标系（Unity 的 x–z 平面 → 船体 ENU 的 x–y）都要重训，不是重标定；移植时若只替换输入拼接而不改归一化常数，行为会崩。
- 规避：把「邻船坐标」在自建环境里也强制走扇区化通道（同分布），再训练。

**Pitfall 2 · 宣称硬约束、实现软奖励，`d_min` 与权重又未公开**
- 触发机制（§6 失败模式 + 隐含假设 7）：Stage 3 高密度下成功率 83.5%→80.1%，证明安全裕度会被密集奖励挤压。
- 方法约束：$r_{\text{yaw}}=\cos(\psi-\psi_d)$ 是**有界但不为零**的稠密项，episode 82–110 步累积量级可达几十（见 §3 玩具推导），而碰撞终端惩罚只有 $-1.0$；同时 $\lambda_{\text{prox}}$、$d_{\min}$、$f_\cdot$、船域四半径全部**论文未报告**。
- 后果：无法复现「安全裕度」的实现数值，也**无法验证违规是否物理不可行**——按 §II-D 原文，"Rather than encoding explicit maneuvering rules"，碰撞从不被环境禁止。
- 规避：复现时先做奖励尺度归一（终端惩罚放大到与稠密和同量级），并把船域半径/权重当作被调超参显式记录下来。

**Pitfall 3 · 共享策略在异构船队上零收益、且课程进阶门槛是「噪声可触发」的**
- 触发机制（§6 隐含假设 2）：共享 θ、共享动作空间 $[r,u]$、共享船域半径，隐含同构平台；一旦混编不同船长/动力学，需按船型分策略。
- 方法约束：进阶判据是「滑动窗口成功率 ≥ 80%」。但 Table III 显示 Stage 2 之后 Proposed 也只有 90.5%/85.6%，Fig. 14 的 Stage 3 密度切片已跌到 80.1%——**门槛与性能曲线贴得很近**，评估采样抖动即可误触发进阶或卡死；论文亦未报告各 Stage 的训练步数分配（仅总额 5M），无法判断课程是否按预算推进。
- 规避：把进阶判据改为「成功率下界（均值 − 标准差）≥ 阈值」并记录每 Stage 消耗步数；多船型时按动力学簇分组维护策略。

---

[← Back to navigation README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文（摘要 + §I–§V，含 Table I–III、Fig. 1–14 图注）· 未在真机复现的数字标 `UNVERIFIED`；论文未报告的项已逐处标注「论文未报告」（含船端时延、显存、参数量、奖励权重 $\lambda_{\text{dist}}/\lambda_{\text{prox}}/d_{\min}/f_\cdot$、船域半径、Generalization Score 定义、各 Stage 训练步数分配）

[//]: # "<!-- source: https://arxiv.org/abs/2608.11597 -->"
