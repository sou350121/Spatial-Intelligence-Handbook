[//]: # "<!-- ontology-5axis
problem: n/a
representation: n/a
sensor: mono
paradigm: hybrid
time: per-scene
ref: ../../cheat-sheet/ontology.md §5
-->"

# 方程，而非网络：LLM 编写机器人模型，从一段视频实现数据高效控制 (Equations, Not Networks: LLM-Written Robot Models for Data-Efficient Control from One Video)

> **发布时间**：2026 年 12 月（arXiv:2612.16265）
> **论文 / 模型名**：Equations, Not Networks（LLM-Written Robot Models）
> **核心定位**：一句话——让 LLM 把机器人动力学写成**可微 ODE 代码**，再用少量目标轨迹拟合物理常数，使标准控制器在**几千步**内逼近真物理性能，而不是像 model-free RL 那样要几亿步。

传统路线要么搭高保真 simulator（需要 CAD/惯量/执行器参数与大量工程），要么直接在真机上跑几百万步 model-free RL。本文走第三条路：LLM 看一段短视频 + 机器人 datasheet，写出紧凑的连续时间动力学方程，参数用少量轨迹做灰盒辨识，控制器（PPO / MPPI）只在写出的方程里训练。结论：6 个 locomotion/manipulation 任务中，LLM 模型内训练的控制器中位分数 0.80–1.00（真物理 0.86–1.00），target steps 3.0 k–37.5 k，比真物理 model-free RL 少 16,521–65,132 倍；同样数据上拟合的神经网络动力学最多只有 0.02。

---

## X-Ray 开场

痛点：拿到一台新机器人、想做一段新动作，最贵的往往不是控制器，而是**动力学模型本身**——写方程要专家，搭 simulator 要工程。本文的核心主张是：**LLM 可以替人写这套方程**，把"专家建模"降级为"LLM 写代码 + 少量数据拟合常数"。对 spatial AI 研究者而言，这意味着一条新范式：**LLM 不是直接输出策略，而是输出一个可微、可解释、可外推的物理 surrogate**，下游的 RL/planner 在这个 surrogate 里被"编译"出来。

---

## 📍 研究全景时间线

```
1990s ─────────── 2015 ─────────── 2020 ─────────── 2023 ─────────── 2025 ─────────── 2026
  │                 │                │                │                 │                 │
Grey-box sysID   Model-based RL   Code world      LLM reward        Equation         ★ THIS WORK
(Ljung; 多步      (MBPO/Dreamer/   models (LLM      design (LLM       discovery        LLM 写连续 ODE
 shooting)         TD-MPC)         写离散转移)       写 reward fn)     (SINDy 类)       + 灰盒辨识
  │                 │                │                │                 │                 │
 专家写方程，      黑盒动力学，     无连续参数，     仍需现成          拟合静态数据，    LLM 写方程，
 人拟合常数        需海量交互       网格/游戏         simulator         非闭环控制       少量数据拟合，
                                                                                        控制器在方程内训练
```

本文坐在灰盒辨识与 model-based RL 之间：**保留物理归纳偏置，删掉人类建模者**。局限也很清楚：全部在 MuJoCo 模拟里验证，没有真机；没和端到端 model-based RL（DreamerV3 / TD-MPC2）在同一严格步数预算下对比；reward 与 planner 仍有手工成分。

---

## 1 · 核心架构 / 方法总览

### 1.1 系统/组件对比表

| 模块 | 输入 | 输出 | 训练 / 推理差异 |
|---|---|---|---|
| 参考轨迹提取 | 演示视频（或一句话） | 冻结的运动学参考轨迹 `T` | 视频用 CoTracker3 跟踪关键点 + IK；replay check 验证后冻结；语言任务由 LLM 直接写 |
| LLM 结构搜索 | 视频/句子、datasheet、传感器布局、诊断 | 3 个候选 ODE 结构 `α`（纯 JAX 代码） | 每周期 3 个变体，六步协议强制物理可解释；禁止 learned black-box / contact schedule / hard branch |
| 参数辨识 | 记录轨迹、结构 `α` | 拟合常数 `θ` | Levenberg–Marquardt + forward-mode Jacobian；multiple shooting（先 H=10 再 H=25） |
| 变体过滤与集成 | 拟合后的 3 个变体 | 主模型 `e*` + 集成 `ℰ` | 64 条压力测试（≥95% 有限轨迹）+ held-out error 排序；≤1.5 `e*` 进集成 |
| 控制器合成 | 主模型/集成 | 策略 `π` | PPO（动态任务，15 min/周期，θ 随机化）；MPPI（抓取/堆叠，K=96 路径，H=12 步） |
| 目标执行 | 策略 `π` | 5 个 episode 记录 + 诊断 | 在 MuJoCo 目标上执行，记录进入下周期数据集 |
| 最终提交 | 各周期自身记录 | incumbent cycle | 只用自身 5-episode 记录按冻结 `T` 排序，不重新仿真 |

### 1.2 关键机制

**⚡ Eureka Moment**：**把假设空间限制在低维 ODE 流形上**——LLM 写的方程满足全局物理不变量（动量平衡、被动耗散、有界力矩、非负法向力），于是拟合参数不准时残差也是**平滑有界**的，闭环控制器在分布外状态上不会像高容量 MLP 那样"幻觉"出高奖励转移。这是"方程 vs 网络"胜负的真正原因，而不是拟合精度。

配套机制：每周期 LLM 只改**模型结构**，参考轨迹、reward/planner、超参、评估全部冻结，保证 6 个任务里唯一变量是动力学模型；周期 2 起 LLM 收到三类诊断——闭环 rollout 对比、0.1 s 开环预测偏差/RMS、拟合参数值与边界邻近度。

### 1.3 信息流 ASCII

```
   video / sentence ──► [reference extraction] ──► frozen T
                                                      │
        ┌─────────────────────────────────────────────┘
        ▼
   ┌──────────── cycle k = 1..N (N=6) ────────────────────────────┐
   │  LLM ──► 3 candidate ODE structures {α_k^(j)} + θ0^(j)      │
   │    │                                                         │
   │    ▼                                                         │
   │  LM fit on D_{k-1} (multiple shooting H=10→25)               │
   │    │                                                         │
   │    ▼                                                         │
   │  stability stress test → rank by held-out error → e*, ℰ_k    │
   │    │                                                         │
   │    ▼                                                         │
   │  PPO over ℰ_k (θ randomized)  |  staged MPPI on primary      │
   │    │                                                         │
   │    ▼                                                         │
   │  run π_k on target: 5 episodes → recordings + diagnostics    │
   │    └──────────────────────► back to LLM (cycle k+1)          │
   └──────────────────────────────────────────────────────────────┘
```

---

## 2 · 数学核心

📌 **Napkin Formula**：`ẋ = f_α(x, u; θ)` —— **α 由 LLM 从先验写、θ 从少量数据拟合、控制器只在 f_α 里训练**。结构靠先验，参数靠数据，外推靠物理不变量。

### 目标

对未知目标机器人 `x_{t+1} = F_true(x_t, u_t)`（控制周期 Δt = 0.02 s，50 Hz），找到连续时间近似 `ẋ = f_α(x, u; θ)`，使固定控制器 π 在 `f_α` 内训练/规划后，在 `F_true` 上以最少 target steps 获得高任务分。

### 公式（Eq. 1，multiple shooting 损失）

$$
\mathcal{L}(\phi)=\sum_{c,s}\sum_{t=1}^{H}\Big(\big\|W_x(\hat{x}_{c,s,t}(\phi)-x^{\mathrm{obs}}_{c,sH+t})\big\|_2^2+\sum_k\big\|W_{c,k}(h_k(\hat{x}_{c,s,t}(\phi))-y_{c,k,sH+t})\big\|_2^2\Big)+\big\|\Sigma_0^{-1}(z(\phi)-z_0)\big\|_2^2
$$

### 变量说明

- `φ`：无约束参数；`z(φ)=σ(φ)∈(0,1)^d`，用 sigmoid（线性或对数尺度）把参数平滑压进物理边界 `[θ_min, θ_max]`
- `c`：记录片段；`s`：段起点；`H`：段长（先 10 步=0.2 s，再 25 步=0.5 s）；`t`：段内步
- `W_x`：按状态特征尺度归一化 + mask 掉未观测状态（如全局 x,y）
- `h_k, y_{c,k}`：可选辅助观测及每片段权重 `W_{c,k}`
- `Σ0 = 0.3 I`：软二次先验，把归一化参数拉向 LLM 初始估计 `z0`，防止稀疏数据下漂到非物理区

### 直觉

multiple shooting 把长轨迹切成**短段、每段从实测状态起滚**，避免不稳定动力学在长开环里发散；softplus 弹簧-阻尼接触保证 touchdown/lift-off 处梯度连续；sigmoid 参数化保证 LM 始终在物理可行域内搜索。三者合起来让"从几千步数据估几十个物理常数"变成良态问题。

---

## 3 · 带数字走一遍（玩具例子，非论文真值）

设定一个一维小车：`ẋ₁ = x₂`，`ẋ₂ = (u − c·x₂)/m`，真实 `m=2.0 kg`，`c=0.5 N·s/m`，Δt=0.02 s。采集 3 条各 10 步（0.2 s）的短片段，加白噪声。

- **初始估计**（LLM 先验）：m=1.5，c=0.3
- **multiple shooting 拟合**（H=10）：LM 迭代后 m=1.98，c=0.49
- **held-out 检验**：在留出的第 2 条片段上 10 步开环误差从 0.31 降到 0.04

对比一个 3×256 SiLU MLP 拟合同样 3×10=30 个点：**训练误差更低**（拟合容量大），但把闭环控制器推到 `x₂ > 训练最大速度` 的区域时，MLP 预测开始指数发散；方程模型因 `c·x₂` 项有全局结构，外推仍单调有界。这正是论文 §5.3 的机制在低维的缩影：**训练误差低 ≠ 闭环可用**。

---

## 4 · 工程视角

> 所有数字逐字取自论文表格；论文**全部在 MuJoCo 模拟**中执行，**真机 latency 未报告**。

**硬件与总成本**（Table 9）：单个桌面 + **8 GB RTX 3070 GPU**，LLM 为 **Claude Opus 5.5**。一个完整 6-cycle run 需 **2.4–6.1 小时**计算 + **0.3–0.9 小时** LLM 生成。每 run 消耗 **147–245 k output tokens**（含 reasoning）+ **36–65 M** prompt-cached input tokens。

**吞吐**（Table 8，RTX 3070，最快 batch ≤16,384）：

| 任务 | 本文模型 steps/s | 对照 simulator | 对照 steps/s | 加速 |
|---|---|---|---|---|
| Walking | 471,652 | MJX (GPU) | 21,470 | 22× |
| Handstand | 134,626 | MJX (GPU) | 21,491 | 6× |
| Half-turn jump | 268,877 | MJX (GPU) | 21,490 | 13× |
| Pick and lift | 934,342 | MuJoCo (CPU, threaded) | 13,345 | 70× |
| Centering under shoves | 1,704,744 | MuJoCo (CPU, threaded) | 25,317 | 67× |
| Stacking | 5,534,844 | MuJoCo (CPU, threaded) | 17,263 | 321× |

**目标交互步数**（Table 4，median 及 range）：Walking 5.0 k（4.1 k–5.0 k）、Handstand 3.0 k（2.2 k–4.8 k）、Half-turn jump 3.0 k（0–4.5 k）、Pick and lift 7.5 k（6.0 k–7.5 k）、Centering 36.9 k（21.9 k–37.2 k）、Stacking 37.5 k（12.5 k–50.0 k）。

**部署约束 trade-off**：
- **吞吐 vs 保真**：模型省略碰撞网格与无关 DoF，换来 6–321× 加速，代价是 roll/pitch 等残差无法表达（§6）。
- **每周期 15 min PPO 预算**是硬约束：两个低分 run（Handstand Rep.3 = 0.00、Centering Rep.2 = 0.49）在**冻结模型**下延长训练 2 h 后恢复到 1.00 / 0.75（Table 5），说明瓶颈是算力预算而非模型误差。
- **LLM token 成本**一次性付清，物理交互被压到几千步——在真机上后者才是瓶颈，因此这对真机部署是利好方向（但论文未上真机）。
- **单卡 8 GB** 即可完成一轮，内存压力主要来自 LLM 侧而非仿真侧。

---

## 5 · 数据与评测

**平台**：**MuJoCo Menagerie** 中的 **12-DoF Unitree Go2** 四足 + **7-DoF Franka Panda** 臂（带平行夹爪），每个机器人 3 个任务。

**任务与数据来源**（Table 2）：

| 任务 | 输入 | 控制器 | Episode | 评分定义 |
|---|---|---|---|---|
| Walking | 视频（侧视，&lt;2 s Unitree 宣传片） | PPO | 4 s | 相对视频速度的前进速度；须 trot、直立、直线 |
| Handstand | 视频（手机拍摄） | PPO | 5 s | 倒立保持时长相对视频；须回到四足 |
| Half-turn jump* | 一句话（无视频） | PPO | 3 s | 顺时针 180° 完成比例（空中≥60°）；须落地站稳、位移≤0.5 m |
| Pick and lift | 视频（MuJoCo Playground） | Planner | 6 s | 末 2 s 内 cube 在目标高度 2.5 cm 内的比例 |
| Centering under shoves | 视频（实验室） | PPO | 30 s | 4 次推搡后 5 个 checkpoint 中 box 居中且对齐的比例 |
| Stacking | 视频（实验室） | Planner | 50 s | 4 块按序放置、场景静止、夹爪清空的比例 |

*星号=语言指定任务。分数 ∈[0,1]，**从 home pose 起 10 个 episode 平均**；容差从阈值满学分线性降到 2× 阈值 0 分，摔倒记 0。

**评测设置**：每任务 **3 次独立重复**（每次 6 cycle），盲 sandbox，无评估代码/隐藏分数/目标 MuJoCo XML。Target steps 计 50 Hz 控制步，评估 episode 不计。传感器视图：四足任务是带噪板载编码器/IMU（未观测全局 x,y 权重为 0），臂任务为无噪关节状态 + 理想桌面位姿。

**主结果**（Table 3，逐字）：

| 任务 | Controller | Rep.1 | Rep.2 | Rep.3 | Median | NN model | Ceiling |
|---|---|---|---|---|---|---|---|
| Walking | PPO | 0.82 | 0.82 | 0.74 | 0.82 | 0.00 | 0.93 |
| Handstand | PPO | 1.00 | 1.00 | 0.00 | 1.00 | 0.00 | 1.00 |
| Half-turn jump* | PPO | 0.89 | 0.84 | 0.87 | 0.87 | 0.00 | 0.94 |
| Pick and lift | planner | 0.94 | 1.00 | 1.00 | 1.00 | 0.00 | 1.00 |
| Centering under shoves | PPO | 0.82 | 0.49 | 0.80 | 0.80 | 0.02 | 0.86 |
| Stacking | planner | 0.94 | 1.00 | 0.97 | 0.97 | 0.00 | 1.00 |

**样本效率**（Table 4，逐字）：本文 target steps 3.0 k–37.5 k；真物理 PPO 达到同分需 **88 M–610 M** 步，即 **16,521–65,132×** 更少（RL checkpoint 每 15 min 存一次，故步数是上界）。Pick and lift / Stacking 无 model-free 训练基线（MPPI 每步都查动力学模型，无预测模型则得 0）。

**结构统计**（Table 6，范围）：36/36/36/29/29/81 状态维；19–57 个常数；290–517 行代码；每任务 1–5 个 cycle 有结构改动。

**物理常数恢复**（Table 7，walking Rep.1，LLM 初值 → 拟合值 → MuJoCo 真值）：total mass 12.6 → 14.8 → 15.2 kg（−2%）；thigh length 0.213 → 0.216 → 0.213 m（+1%）；joint damping 0.30 → 1.85 → 2.00（−7%）；motor damping 1.50 → 1.29 → 0.50（+158%，与 joint damping 只可辨识其和）；knee torque limit 45.0 → 34.9 → 45.4（−23%，trot 中膝少饱和）；foot friction 0.80 → 0.63 → 1.00（−37%，与滚动足几何 trade-off）。

**NN 基线**：MBPO 风格 3×MLP 集成（3 层 256 单元 SiLU），Adam，1 步 → 10 步开环 loss，**与本文用完全相同的传感器记录**，控制器完全一致。结论：所有 6 任务 ≤0.02。

---

## 6 · 能力与失败模式

**能做**：
- 从**一段短视频**或**一句话**起，6 cycle 内写出可用动力学，控制器接近真物理天花板（16/18 run 在 0.2 内）。
- 方程模型在**未见闭环轨迹**上外推：从训练到未见 rollout，误差中位放大 **1.2×**（NN 为 **7.3×**，最高 46×）（Figure 4）；跨任务不重拟合，20 个状态组中 19 个方程模型更优，中位优于 **11×**（Figure 5）。
- 复用早期任务的方程与记录，支持**无视频语言外推**（half-turn jump）。

**不能做 / 失败模式**：
1. **图 7 的未解决残差**：walking Rep.1 引入 rolling-ball feet 后 stance-foot slip 消失，但 **roll（0.38 rad/s RMS per 0.1 s）与 pitch（+0.6 deg 上仰偏置）残差持续存在**，v5–v6 试过的形式（abduction gains、lateral geometry、Ixz、foot rolling）都解释不了。LLM 自己列出的候选未试假设是：**joint-limit contacts、per-link rotational inertia、MuJoCo soft-contact model（solref/impedance）**。
2. **真机迁移未验证**：全部在 MuJoCo；LLM 可能带预训练先验（Table 7 多个**精确**初始猜测：Kp 50.0 vs 50.0、nominal torque limits），真机需重新验证。
3. **per-cycle 15 min PPO 预算是瓶颈**：Handstand Rep.3=0.00、Centering Rep.2=0.49 在冻结模型下延长训练恢复（1.00 / 0.75），易被误判为模型差。
4. **长程接触任务数值漂移**：30 s centering 与 50 s stacking 上，GPU 数值漂移可使同一控制器的重评分数变动"几百分之一"。
5. **动作/奖励仍需手工**：3 个任务的 reward 来自早期开发 run，MPPI planner 与 stacking 布局经人工精修，隐藏评估合同由视频测量手写。

### 隐含假设 (Hidden Assumptions)

- **假设有目标机器人平台可执行短闭环 episode 并记录板载传感器**（编码器/IMU/物体位姿）——无平台则无法辨识。
- **假设参考轨迹可从视频可靠提取**：依赖 CoTracker3 关键点 + 人工 replay check（论文报告已抓到过一次换腿标签、一次不可达 block 布局）。
- **假设接触可用平滑弹簧-阻尼 + 软 Coulomb 摩擦表达**：六步协议**禁止** hard branch / contact schedule / learned black-box layer，因此硬关节限位、每连杆转动惯量、MuJoCo soft-contact 这类效应**在当前结构里写不出来**，直接对应图 7 的持续残差。
- **假设物理常数低维可辨识**：参数被 sigmoid 压进物理边界，且只有"和为可辨识"的组合（motor damping + joint damping）能被数据分开。
- **假设 LLM 的先验与目标平台一致**：若预训练知识覆盖目标 simulator 约定/datasheet，则"LLM 写方程"部分受益于记忆而非物理推理。

---

## 7 · 与相关工作对比

| 工作线 | LLM 输出 | 物理来源 | 下游用途 |
|---|---|---|---|
| Reward design [22,38] | reward 函数 | 现成 simulator | 在该 simulator 内训策略 |
| Code world models [33,6] | 精确离散转移规则 | 精确符号规则（无连续常数） | 网格/游戏内规划 |
| Equation discovery [31] | 闭式公式拟合数据集 | 静态测量 | 数据解释，非闭环控制 |
| Grey-box identification [20,2] | 无（人写方程） | 拟合物理常数 | 控制与状态估计 |
| Simulator calibration [32,27,26] | 无 / 用 VLM 比视频调参 | 现有 simulator + 调参 | 缩小 sim-to-real gap |
| Model-based RL [7,14,11,12] | 无（黑盒学习动力学） | 交互数据 | 闭环控制 |
| **本文** | **连续机器人动力学（body/actuator/contact），来自视频** | **LLM 写方程 + 少量数据拟合常数** | **在合成模型内训练/运行标准控制器** |

**关键区分**：本文是**替代 simulator**，不是在其上调参；reward 生成类方法假设已有准确 simulator，本文假设没有。方程发现拟合静态数据，本文模型在闭环中生成新轨迹并被目标执行评分。**关于 model-based RL**：论文引用了 DreamerV3 [11]、TD-MPC2 [12]，但在 §6 明确写 **"We did not benchmark end-to-end model-based RL methods such as DreamerV3 or TD-MPC2"**——因此本文的 16,521–65,132× 是相对 **model-free RL / true-physics PPO** 的步数比，**不能**解读为相对 DreamerV3/TD-MPC2 的"高 4 个数量级"优势。这类方法学 task-specific latent dynamics 且与策略联合训练，与本文"可复用机器人模型"设定不同，公平对比仍开放。

**面试 Tip**：被问到"和 DreamerV3/TD-MPC2 比如何"——答：**论文没在相同严格步数预算下 benchmark 它们**，本文的 16,521–65,132× 是相对 **model-free PPO** 的；差异在设定——它们学 task-specific latent dynamics 并与策略联合训练，本文学**可复用的机器人物理模型**、控制器是标准 PPO/MPPI，二者互补而非直接竞品。

---

## 8 · GitHub-validated pitfalls（atlas 联动, 2026-12-12）

> **官方 repo 未在论文全文中给出**（全文无 `github.com` 链接），因此以下 pitfall **未经 issue 流验证**，由 §6 失败模式 + 方法约束推导。

**Pitfall 1 — 图 7 残差无法用被允许的结构消掉**（源自 §6 失败模式 1 + 六步协议约束）。LLM 报告的 walking 持续 roll/pitch 残差，其自列的候选未试假设是 **joint-limit contacts、per-link rotational inertia、MuJoCo soft-contact model（solref/impedance）**。但六步协议**禁止 hard branch / contact schedule / learned black-box layer**，为保 Jacobian 良定义——这意味着**硬关节限位、每连杆转动惯量这类"硬"效应在当前可写空间内表达不出**，残差可能结构性残留。工程落地时若目标机器人有显著关节限位碰撞或连杆惯量，需要先评估是否要放宽"禁止 hard branch"的约束。

**Pitfall 2 — 真机上 LLM 先验可能失效**（源自 §6 失败模式 2 + Table 7）。Table 7 显示 LLM 初值在 Kp（50.0 vs 50.0）和 nominal torque limits 上与 MuJoCo **完全一致**，说明其可能带 simulator/datasheet 先验。真机上 actuator heating、gearbox backlash、通信延迟、视觉物体位姿噪声都未建模（§6 明列）。把 pipeline 直接搬到真机会先遇到"辨识数据被真实噪声污染、初值不再精确"的双重打击，需先加固传感器模型与参数初值策略。

**Pitfall 3 — 把 per-cycle 预算误判成模型质量**（源自 §6 失败模式 3 + Table 5）。固定 15 min/cycle PPO 预算下 Handstand Rep.3=0.00、Centering Rep.2=0.49；冻结模型延长训练 2 h 后恢复到 1.00 / 0.75。复现时若照搬 15 min 预算，容易把"预算不足"错归因为"LLM 方程写错"，从而在错误的周期里改结构。建议在评估模型质量前先做一次"延长训练"消融。

---

[← Back to Spatial Intelligence Handbook](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文 · 论文全部在 MuJoCo 模拟中验证，无真机数字；真机 latency / 部署数据论文未报告，相关处未填数

[//]: # "<!-- source: https://arxiv.org/abs/2612.16265 -->"
