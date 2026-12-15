[//]: # "<!-- ontology-5axis
problem: navigation
representation: n/a
sensor: n/a
paradigm: hybrid
time: filter-streaming
ref: ../../cheat-sheet/ontology.md §5
-->"

# 面向 Formula Student Driverless 的 MPC 路径跟踪增强车辆预测模型 (Vehicle Prediction Model for Enhanced MPC Path Tracking in Formula Student Driverless)

> **发布时间**：2026 年（arXiv:2606.10732；©2026 IEEE，DOI: 10.1109/IV66570.2026.11624038）
> **论文 / 模型名**：Vehicle Prediction Model（nominal + offline BLR + online SGPR 三层级联残差模型）
> **核心定位**：把"物理名义模型 + 离线 BLR 残差 + 在线 SGPR 残差"三层相加，做到**第 1 圈起**既有高精度预测又有定量不确定性，比纯物理模型预测误差改善最高 57%、比 GPR 修正模型改善 32%

自动驾驶方程式赛车贴近操控极限行驶，轮胎大滑移、动态强非线性，MPC 路径跟踪的成败几乎完全取决于预测模型的质量；而现有纯物理模型无法适应天气/路面变化，纯在线 GP 模型要跑完一圈才有精度。本文的答案是：把可用数据按"是否需要泛化"分成两段用——前一圈的历史数据用线性 BLR 抽象成静态修正，当前这一圈用稀疏 GP 做非参数贴合，二者叠在运动学自行车模型之上。

## X-Ray 开场

**问题**：MPC 里预测模型错了，控制就会抖、会振荡，赛车在 1 圈就可能冲出锥桶赛道。**提出的方案**：一个预测模型由三个连续子模型相加组成——(1) 运动学自行车模型给出可解释的物理基线；(2) 离线 BLR 从历史圈数据里学残余速度残差，同时给出协方差，**开跑第一米就有精度和不确定性**；(3) 在线 SGPR 用打分维护的字典补偿当前环境（雨、不同沥青）带来的剩余残差。**对 spatial AI 研究者意味着**：这是"物理先验 → 离线线性可解释补偿 → 在线非参数流式补偿"的**残差级联范式**的一个完整落地样本，且把**不确定性直接喂进 MPC 的机会约束**（chance constraint）里，构成"预测 → 不确定性 → 安全边界"闭环。

## 📍 研究全景时间线

```
2018  Kabzan et al.  ── 物理模型 + SGPR 残差字典(打分维护)   ── 精度高但需 1 圈在线数据
2019  Pinho et al.   ── 同类 SGPR 残差字典思路
2022~ Cataffo et al. ── Dynamic Bicycle Model 用于赛车 MPC
      Tang et al.    ── 改进型 Kinematic Bicycle Model
      (纯物理模型: 算得快、可解释, 但无法适应环境变化, 误差受建模假设限制)
2026  ★ 本文 (IV 2026) ── 三层级联: KBM(nominal) + BLR(offline) + SGPR(online)
                            + 协方差传播 + 机会约束 MPC + 真车 MF17 验证
      └─ 关键增量: 用"前一轮已跑数据"把 BLR 离线固化 → 第 1 圈即获得精度与不确定性
      └─ 局限: 仍需有历史圈数据字典; 离线 SGPR 在少数据下过拟合(Table I);
              残差只在速度空间学习; 全部阈值(η_insertion / ξ_outlier / ξ_time / τ)经验选取
```

## 1 · 核心架构 / 方法总览

### 1.1 系统/组件对比表

| 模块 | 输入 | 输出 | 训练/推理差异 | 关键约束 |
|---|---|---|---|---|
| State Estimation（外部输入，Fig. 2） | 传感器 | 当前状态 $\bm{\mu}_t=[x,y,\varphi,v_x,v_y,r,\delta,\Theta]^T$ | 论文未涉及 | 假定状态可用 |
| **Nominal Model**（Kinematic Bicycle Model，Eq. 3） | $\bm{\mu}_t,\;\bm{u}_t=[\dot\delta,\dot\Theta]$ | $\bm{\mu}^{\text{nom}}_{t+1}$ | **无需数据**，纯物理 | 低速有效；高速因轮胎滑移假设失效 |
| **Offline Model**（BLR，Eq. 5） | 特征 $\bm{s}_t=[\bm{\mu},\bm{u}]^T_t$（速度、转角、控制量） | 速度残差 $\bm{\mu}^{\text{off}}_{t+1}$ + 协方差 $\bm{\Sigma}^{\text{off}}_{t+1}$ | 字典 $\{\langle\bm{s}_t,\bm{\epsilon}^{\text{off}}_t\rangle\}_{n=1}^{N}$ **每轮仅更新一次（赛前）** | 线性 → 需 trust region clamp，$\bm{\tau}$ 取残差 99th 分位 |
| **Online Model**（SGPR + RBF kernel，Eq. 8） | 同一特征 $\bm{s}_t$，加诱导点 $\bm{P}_t$ | 剩余残差 $\bm{\mu}^{\text{on}}_{t+1}$ + 协方差 $\bm{\Sigma}^{\text{on}}_{t+1}$ | **在线增量学习**，字典大小上限 $M$，按打分插入/驱逐 | $\lambda_{\max}(\bm{\Sigma}^{\text{on}}_{t+1})>\eta_{\text{insertion}}$；离群条件 $\|\bm{\epsilon}^{\text{on}}_t\|^2\le\xi_{\text{outlier}}$ |
| **Uncertainty**（Eq. 2） | $\bm{\Sigma}_t$、雅可比 $\bm{J}$、两个残差协方差 | $\bm{\Sigma}_{t+1}$ | 预测期递推 | 线性化传播 |
| **MPC + SQP**（Eq. 12） | 参考路径 $\bm{\Gamma}_k$、$\bm{o}_t$ | 控制序列 $\bm{U}=[\bm{u}_1,\dots,\bm{u}_K]$ | 在线优化，只施加首个转角命令 | 机会约束限制横向误差，$\eta_p=0.95$ |

> 关键结构点：$\bm{B}=[\bm{0}_{3\times3},\bm{I}_{3\times3},\bm{0}_{3\times2}]$ 把状态投影到**速度三元组**——三个残差模型**只学速度残差**，位置/朝向误差通过积分间接被修正（论文明确说明这样做足以补偿所有模型误差，见 §6 隐含假设）。

### 1.2 关键机制

**⚡ Eureka Moment：不要让在线学习从零开始，也不要让离线学习承担全部泛化——把误差拆成"需要泛化的"（离线 BLR，线性 + 信任域）和"只需贴合当下的"（在线 SGPR，允许过拟合）两段，二者的协方差一起传播进 MPC 的机会约束。**

支撑这条洞见的两个实证细节：
- Table I 显示 **离线** 用 SGPR 反而更差（KBM+SGPR median 0.550 vs 纯 KBM 0.445）——少数据下非线性模型无法泛化；而 **在线** 用 SGPR 持续变好（Fig. 3，跑 10 圈，BLR 到第 3 圈就饱和，SGPR 继续提升），因为在线模型"只需要在当下条件下精确"。
- 同一套字典维护机制（打分 + 年龄衰减驱逐）被复用于在线侧，使运行时上界可控。

### 1.3 信息流

```
                      ┌─────────────── 离线(赛前更新一次) ───────────────┐
                      │  历史圈数据 ⟨s_t, ε_off⟩, N tuples              │
                      │            │                                   │
                      │        [BLR]  ──► μ^off , Σ^off （+clamp τ）    │
                      └────────────────────────────────────────────────┘

 μ_t ──► [Nominal: KBM] ──► μ^nom ──(+)──► μ^nom+off ──(+)──► μ_{t+1} (=Eq.1)
   ▲                                                                 │
   │                                                    Σ_{t+1}=J Σ_t Jᵀ+Σ^off+Σ^on (Eq.2)
   │                                                                 ▼
   │   ┌─────────────── 在线(每步更新) ──────────────┐        [MPC / SQP, K=10, Δt=0.1s]
   └───┤ 残差 ε_on = B(o_{t+1} − μ^nom+off)          │◄──────  机会约束: e_c² ≤ (Γ_w − √(χ²(η_p)·λ_max(Σ)))²
       │ 字典(≤M) 打分插入 / 最老最不确定者驱逐      │
       │ [SGPR+RBF] ──► μ^on , Σ^on                   │
       └──────────────────────────────────────────────┘
```

## 2 · 数学核心

📌 **Napkin Formula**：

$$\bm{\mu}_{t+1}=\underbrace{\bm{\mu}^{\text{nom}}_{t+1}}_{\text{物理}}+\underbrace{\bm{\mu}^{\text{off}}_{t+1}}_{\text{历史的、线性的}}+\underbrace{\bm{\mu}^{\text{on}}_{t+1}}_{\text{当下的、非参数的}},\qquad \bm{\Sigma}_{t+1}=\bm{J}\bm{\Sigma}_{t}\bm{J}^{T}+\bm{\Sigma}^{\text{off}}_{t+1}+\bm{\Sigma}^{\text{on}}_{t+1}$$

一句话：**误差不是被"修正"一次，而是被两级残差依次削减；方差同步相加，并用来收紧赛道边界。**

**目标**：给定 $\bm{\mu}_t$ 与 $\bm{u}_t$，预测 $\bm{\mu}_{t+1}$ 及其协方差，并在 MPC 中把协方差转成硬约束。

**① 级联相加（Eq. 1）与方差传播（Eq. 2）**
- $\bm{\mu}_t=[x,y,\varphi,v_x,v_y,r,\delta,\Theta]^T_t$：位置/朝向、纵向/横向/横摆速度、转角、加速度指令。
- $\bm{u}_t=[\dot\delta,\dot\Theta]_t$：转角变化率与加速度指令变化率（注意 Eq. 3 中 $v_x$ 的增量就是 $\Theta$，故 $\Theta$ 实际是**纵向加速度指令**而非速度）。
- $\bm{J}$：预测模型在当前点的雅可比；$\bm{\Sigma}^{\text{off}},\bm{\Sigma}^{\text{on}}$ 由各自模型从残差得出。
- 直觉：级联结构使总模型 = 三个子模型**直接求和**（这点让 MPC 的梯度链可复用）。

**② 名义模型（Eq. 3）**：$\bm{\mu}^{\text{nom}}_{t+1}=\bm{\mu}_t+\big[v_x\cos\varphi-v_y\sin\varphi,\;v_x\sin\varphi+v_y\cos\varphi,\;r,\;\Theta,\;(\dot\delta v_x+\delta\dot v_x)\frac{l_R}{l_R+l_F},\;(\dot\delta v_x+\delta\dot v_x)\frac{1}{l_R+l_F},\;\dot\delta,\;\dot\Theta\big]^T_t\cdot\Delta t$
- $l_R,l_F$：重心到后/前轴距离，**这是唯一需要标定的车辆几何参数**（参数少 = 可解释、可快速改车）。
- 注意中间两行：$(\dot\delta v_x+\delta \dot v_x)$ 就是 $\frac{d}{dt}(\delta v_x)$，即运动学自行车模型里 $v_y\approx\delta v_x\frac{l_R}{l_R+l_F}$、$\dot r\approx\frac{\delta v_x}{l_R+l_F}$ 的微分形式。

**③ 离线残差（Eq. 4–5）**：$\bm{\epsilon}^{\text{off}}_t=\bm{B}\big(\bm{o}_{t+1}-\bm{\mu}^{\text{nom}}_{t+1}\big)$；$\bm{\mu}^{\text{off}}_{t+1}=\bm{B}^T\mathrm{clamp}\big(\mathrm{BLR}_\mu(\bm{s}_t\mid\{\langle\bm{s}_t,\bm{\epsilon}^{\text{off}}_t\rangle_n\}_{n=1}^N),\bm{\tau}\big)$，$\bm{\Sigma}^{\text{off}}_{t+1}=\bm{B}^T\mathrm{BLR}_\Sigma(\cdot)\bm{B}$。
- $\mathrm{clamp}(\bm{x},\bm{\tau})=\min(\max(\bm{x},-\bm{\tau}),\bm{\tau})$，$\bm{\tau}$ = 残差的 **99th 分位数**（假设残差正态）。存在的理由：线性模型无法保证整个状态空间都可靠，需要一个信任域。

**④ 在线残差（Eq. 7–8）**：$\bm{\epsilon}^{\text{on}}_t=\bm{B}\big(\bm{o}_{t+1}-(\bm{\mu}^{\text{nom}}_{t+1}+\bm{\mu}^{\text{off}}_{t+1})\big)$，$\bm{\mu}^{\text{on}}_{t+1}=\bm{B}^T\mathrm{SGPR}_\mu(\bm{s}_t\mid\{\langle\bm{s}_t,\bm{\epsilon}^{\text{on}}_t\rangle_m\}_{m=1}^M,\bm{P}_t)$；诱导点 $\bm{P}_t$ 应贴近期望状态（例如取上一轮 MPC 预测）。**每个目标变量单独一个 SGPR**。

**⑤ 字典维护（Eq. 9–10）**：插入条件 $\lambda_{\max}(\bm{\Sigma}^{\text{on}}_{t+1})>\eta_{\text{insertion}}$（不确定性大 = 此处数据更有价值）；满员时驱逐
$$\hat m=\arg\min_m\Big(\exp\big(-\tfrac{(t-t_m)^2}{2\eta_{\text{time}}}\big)\cdot\lambda_{\max}(\bm{\Sigma}^{\text{off}}_m)\Big)$$
即"又老又确定"的点优先被淘汰。离群保护：$\|\bm{\epsilon}^{\text{on}}_t\|^2\le\xi_{\text{outlier}}$。

**⑥ MPC（Eq. 11–12）**：误差 $\begin{bmatrix}e_l\\e_c\end{bmatrix}_k=\bm{R}(\Gamma_{\varphi,k})\begin{bmatrix}\mu_x-\Gamma_x\\\mu_y-\Gamma_y\end{bmatrix}_k$（旋转到路径坐标系），目标 $\min_{\bm{U}}\frac1K\sum_{k=1}^K(\eta_c e_{k,c}^2+\eta_l e_{k,l}^2+\eta_s\dot\delta_k^2)$，约束包含式 (1)(2) 递推、转角限幅 $\delta_{\min}\le\mu_{k,\delta}\le\delta_{\max}$，以及**机会约束** $e_{k,c}^2\le\big(\Gamma_{k,w}-\sqrt{\chi^2_2(\eta_p)\,\lambda_{\max}(\bm{\Sigma}_k)}\big)^2$——不确定性越大，允许的横向偏移越小（$\eta_p$ = 允许越界的最大概率，实验中取 0.95）。求解器：SQP。

## 3 · 带数字走一遍（玩具设定，非论文数据）

取论文的采样时间 $\Delta t=0.1\,\mathrm{s}$、$K=10$（预测时域 1.0 s），并自设一辆与 MF17 同量级的车：$l_R=l_F=0.8\,\mathrm{m}$（轴距 1.6 m）。

**状态**：$x=10,\;y=5,\;\varphi=0.1\ \text{rad},\;v_x=20\ \mathrm{m/s}\ (72\ \mathrm{km/h}),\;v_y=0.3,\;r=0.2,\;\delta=0.05,\;\Theta=2\ \mathrm{m/s^2}$；**控制**：$\dot\delta=0,\;\dot\Theta=0$。

**Step 1 — 名义模型（Eq. 3）**
- $\dot x=v_x\cos\varphi-v_y\sin\varphi=20(0.9950)-0.3(0.0998)=19.87\Rightarrow\Delta x=1.987\Rightarrow x=11.987$
- $\dot y=v_x\sin\varphi+v_y\cos\varphi=20(0.0998)+0.3(0.9950)=2.295\Rightarrow\Delta y=0.230\Rightarrow y=5.230$
- $\dot\varphi=r=0.2\Rightarrow\varphi=0.12\ \text{rad}$
- $v_x{:}\;+\Theta\Delta t=+0.2\Rightarrow v_x=20.2$
- 关键项 $\dot\delta v_x+\delta\dot v_x=0+0.05\times2=0.10$
  - $\dot v_y=0.10\cdot\frac{l_R}{l_R+l_F}=0.05\Rightarrow v_y=0.305$
  - $\dot r=0.10\cdot\frac{1}{l_R+l_F}=0.0625\Rightarrow r=0.20625$
- $\delta,\Theta$ 不变（$\dot\delta=\dot\Theta=0$）。

**Step 2 — 离线 BLR 修正**（假设 BLR 在 $\bm{s}_t$ 处输出 $\Delta v_x=-0.02,\ \Delta v_y=+0.08,\ \Delta r=-0.006$，$\bm{\tau}=0.5$，均未超阈）
$\Rightarrow$ 修正后 $v_x=20.18,\ v_y=0.385,\ r=0.2003$。注意：**位置/朝向未被直接改动**（$\bm{B}$ 只投影速度），位置修正只通过下一步积分体现——这正是论文"速度残差足以补偿"的假设。

**Step 3 — 在线 SGPR 修正**：若当前为雨天，SGPR 再从字典里给出 $\Delta v_y=+0.05$ 之类的小补偿；若某点 $\|\bm{\epsilon}^{\text{on}}_t\|^2>\xi_{\text{outlier}}$（例如过锥桶时的估计跳变），该点被拒收，不进字典。

**Step 4 — 不确定性如何收紧赛道**（玩具算例）
取 $\chi^2_2(0.95)\approx5.991$，赛道半宽 $\Gamma_{k,w}=1.5\ \mathrm{m}$：
- 若 $\lambda_{\max}(\bm{\Sigma}_k)=0.01\ \mathrm{m^2}$：$\sqrt{5.991\times0.01}=0.245\ \mathrm{m}$ → 允许 $|e_c|\le1.255\ \mathrm{m}$
- 若 $\lambda_{\max}(\bm{\Sigma}_k)=0.04\ \mathrm{m^2}$：$\sqrt{5.991\times0.04}=0.490\ \mathrm{m}$ → 允许 $|e_c|\le1.010\ \mathrm{m}$

**直觉**：第 1 圈时在线字典空、$\bm{\Sigma}^{\text{on}}$ 大，但因为 BLR 从第 0 步就提供了 $\bm{\mu}^{\text{off}}$ 与 $\bm{\Sigma}^{\text{off}}$，约束收紧到合理区间而**不是崩溃式收缩**；对照组（纯 SGPR，字典空）在第 1 圈只能输出近乎先验的残差，于是振荡（论文 Fig. 4/5 中在 $(-10,40)\,\mathrm{m}$ 处加速出弯后即出现振荡）。

## 4 · 工程视角

| 项 | 论文给的值 |
|---|---|
| 采样时间 | $\Delta t=0.1\,\mathrm{s}$（即 10 Hz 控制） |
| 预测步数 / 时域 | $K=10$ → 1.0 s |
| 控制器权重 | $\eta_c=100,\ \eta_l=30,\ \eta_s=10$，$p=0.95$ |
| 计算平台 / CPU / GPU | **论文未报告** |
| 单步预测耗时（ms / µs） | **论文未报告**（Fig. 6 只有累积运行时间的相对分布，纵轴 0–250、横轴 0–0.05–0.2，正文未给出数值与单位） |
| 字典规模 $N$（离线）/ $M$（在线） | **论文未报告**（仅以符号 $N$、$M$ 表示） |
| 运行时相对次序 | 纯物理模型 &lt; 本文模型 &lt; GPR 修正模型（Fig. 6） |
| 车辆平台 | MF17：**195 kg**，纯电后驱，最高速度 **137 km/h** |
| 在线训练开销 | 每步至多一次 SGPR 字典插入/驱逐判定（Eq. 9/10） |

**Trade-off 解读（工程侧，定性）**
1. **运行时结论不是"模型更轻"，而是"优化更少"**：论文把本文模型快于 GPR 修正模型归因于*无振荡*——振荡会把系统推进模型未覆盖的高度非线性区，使 SQP 更难收敛；由于 MPC 用上一轮解作热启动，预测准 → 迭代少 → 总耗时低。这是一个**间接但结构化**的工程收益：**预测质量 → 优化器迭代次数**的反向耦合。
2. **字典上限 $M$ 是实时性的旋钮**：SGPR 查询复杂度随 $M$ 增长（SGPR 标准复杂度，论文未给具体量级，属实现常识 UNVERIFIED），因此必须有插入/驱逐规则；代价是**丢弃历史信息**，且两个阈值（$\eta_{\text{insertion}},\xi_{\text{outlier}}$）与年龄因子（文中公式写 $\eta_{\text{time}}$、正文写 $\xi_{\text{time}}$）需经验调参。
3. **三层求和让 MPC 的梯度链保持可导/可微结构**：$\bm{\mu}_{k+1}=\bm{\mu}^{\text{nom}}+\bm{\mu}^{\text{off}}+\bm{\mu}^{\text{on}}$ 使 SQP 里各子模型的贡献可分别追溯——可解释性（论文反复强调：神经网络等"黑箱"在临时改车场景下不安全）。
4. **离线字典"赛前更新一次"** 意味着：赛前需要**一轮（或几轮）可用数据**；没有历史数据时系统退化为纯 KBM（可运行，但精度退化到 Table I 的 0.445 中位误差量级）。

## 5 · 数据与评测

**数据来源（逐字来自全文）**
- §V-A（子模型评估）："real-world vehicle data"，训练与测试数据来自 **different weather conditions, racetracks, and asphalt types**。具体赛道名、圈数、样本量：**论文未报告**。
- §V-B（MPC 路径跟踪）：**仿真，2 圈**，**刻意设置低轮胎-路面摩擦系数**以制造最困难工况；与纯物理模型 [14]、GPR 修正模型 [18] 对比。
- §V-C（真车）：**MF17 实车 1 圈**。
- Fig. 3（在线模型对比）：**10 圈**，在线候选 BLR vs SGPR，名义+离线为 KBM+BLR，指标为相对纯 KBM 的 $e_{\text{pred}}$ 改善百分比。

**指标定义（Eq. 13–14）**
- $e_{\text{pred}}=|\bm{B}(\bm{o}_{t+1}-\bm{\mu}_{t+1})|$（速度三元组残差的范数）
- $e_{\text{path}}=\sqrt{(o_{t,x}-\Gamma_{t,x})^2+(o_{t,y}-\Gamma_{t,y})^2}$（到参考路径最近点的欧氏距离）
- 评价准则：prediction accuracy + runtime。

**Table I：离线模型预测误差对比（原文数字照抄，单位全文未标注，按速度残差口径推断为 m/s）**

| Model | Median | Max | $Q_{0.75}$ |
|---|---|---|---|
| Kinematic Bicycle Model | 0.445 | 2.439 | 0.117 |
| Kinematic Bicycle Model + BLR | 0.186 | 4.134 | 0.084 |
| Kinematic Bicycle Model + SGPR | 0.550 | 5.282 | 0.328 |
| Dynamic Bicycle Model | 0.244 | 2.437 | 0.148 |
| Dynamic Bicycle Model + BLR | 0.149 | 3.875 | 0.101 |
| Dynamic Bicycle Model + SGPR | 0.420 | 6.139 | 0.253 |

**结论与条件**：离线场景下 **DBM+BLR 中位最优（0.149）**，KBM+BLR（0.186）紧随且优于纯 DBM（0.244）；离线 SGPR 反而更差（0.550 / 0.420），原因是少数据下**过拟合、泛化能力弱**，测试条件与训练条件不同时预测变差（Max 也最高：5.282 / 6.139）。因此作者虽承认 DBM+BLR 略优，仍选 **KBM**（低速定义更好）。

**在线模型对比（Fig. 3）**：BLR 到第 **3 圈**达到学习上限后不再改善；SGPR **持续改善**（线性表示 vs 可继续贴合当下数据）。图中未给出逐圈数值。

**MPC 级对比（Fig. 4/5，仿真 2 圈，低摩擦）**
- 预测误差降低：**57 %** 相对 physical model [14]，**32 %** 相对 GPR 模型 [18]（结论段亦重申 "up to 57 %"）。
- 行为：名义模型在 $(-10,40)\,[\mathrm{m}]$ 出弯加速上长直道时开始振荡；GPR 模型第 1 圈同样振荡、第 2 圈起明显改善；本文模型**从开始就稳定**，第 2 圈仍略优。

**真车（Fig. 7，MF17，1 圈）**：本文模型路径误差自始至终显著低于两基线；GPR 修正模型需运行一段时间才追平；纯物理模型持续更差。**具体数值未在正文给出（图轴 0–0.7），标 `UNVERIFIED`**。

## 6 · 能力与失败模式

**能做**
- 第 1 圈即有预测精度**与定量不确定性**（区别于仅靠在线字典的 SGPR 方案，后者"从第 2 圈起才有高精度"，第 1 圈可能触发紧急停车）。
- 少量需要标定的参数（$l_R,l_F$）+ 线性可解释残差 → 现场改车、硬件缺陷时的安全可接受性。
- 环境自适应（雨、不同沥青）：仿真低摩擦系数场景 + 真车各 1 次验证。
- 不确定性进入 MPC 机会约束，形成安全裕度自动调节。
- 实时可行（10 Hz、$K=10$），且比 GPR 修正基线更快。

**不能做 / 失败模式（具体）**
1. **离线线性模型的状态空间覆盖有限**：论文自己的话——高速强非线性下"线性模型只能可靠修正有限范围"，所以必须 clamp；$\bm{\tau}$ 由离线残差 99th 分位确定，若离线数据速度分布窄，高速区残差被截断 → 欠补偿。
2. **离线非参数化会崩**：Table I 显示 KBM+SGPR 中位 0.550、Max 5.282，比不修正的 KBM（0.445 / 2.439）更差 → 少数据 + 分布外条件时"更复杂"反而是负收益。
3. **第 1 圈仍依赖离线字典的质量**：如果赛前没有该赛道/该天气的数据，$\bm{\mu}^{\text{off}}$ 本质上是外推，$\bm{\Sigma}^{\text{off}}$ 会大 → 机会约束把 $e_c$ 上限压得很紧（§3 算例）→ 控制器保守或不可行。
4. **残差仅存在于速度空间**：$\bm{B}=[\bm{0}_{3\times3},\bm{I}_{3\times3},\bm{0}_{3\times2}]$ 意味着位置/朝向误差只能靠积分间接修正；若误差源本身是位置级偏差（定位/地图/赛道边界提取误差），三层模型**无渠道**吸收。
5. **在线字典是有限容量缓存**：驱逐准则偏向保留"新且不确定"的点，长时间运行或大范围工况切换后早期高价值数据会被挤出；论文未报告 $M$ 的取值与敏感性分析。
6. **阈值全部经验化**：$\eta_{\text{insertion}}$（"empirically chosen threshold"）、$\xi_{\text{outlier}}$、$\xi_{\text{time}}$/$\eta_{\text{time}}$、$\bm{\tau}$（统计分位）——跨车/跨赛道迁移需要重新标定。
7. **依赖准确的状态估计**：Fig. 2 把 State Estimation 画成上游输入；本文未评估估计误差对残差学习的影响（残差定义直接用 $\bm{o}_{t+1}$）。

### 隐含假设 (Hidden Assumptions)

- **A1｜残差是特征 $\bm{s}_t=[\bm{\mu},\bm{u}]^T_t$ 的静态函数**：即"同样的速度/转角/控制量 ⇒ 同样的残差"，不显含时间、温度、轮胎磨耗历史、赛道位置（锥桶识别）。
- **A2｜一轮之内环境条件平稳**：SGPR 字典用年龄衰减（$\exp(-(t-t_m)^2/2\eta_{\text{time}})$）来"遗忘"，但若中途下雨，模型只有被动滞后适应，没有显式变化检测。
- **A3｜"速度残差足以补偿所有模型误差"**（论文原话："These residuals sufficiently compensate for all model errors through the integrated prediction of position and orientation"）——等价于假设误差源是速度级而非位置级。
- **A4｜执行器理想**：Eq. 3 直接把 $\dot\delta$、$\Theta$ 积分进状态，未建转角伺服延迟、轮胎松弛长度；观察到的这类偏差必须由残差模型吸收。
- **A5｜测量与预测同步可得**：$\bm{\epsilon}^{\text{off}}_t,\bm{\epsilon}^{\text{on}}_t$ 都需要 $t+1$ 时刻的 $\bm{o}_{t+1}$，即在线学习天然延迟一步。
- **A6｜协方差传播线性化充分**：$\bm{\Sigma}_{t+1}=\bm{J}\bm{\Sigma}_t\bm{J}^T+\dots$ 在极限工况（大滑移、强非线性）下 $\bm{J}$ 的线性化可能失真，而机会约束完全依赖 $\lambda_{\max}(\bm{\Sigma})$ 的正确性。
- **A7｜残差近似正态**（用于把 $\bm{\tau}$ 取成 99th 分位）与 **误差近似高斯**（用于 $\chi^2_2$ 约束）——赛车极限工况下的滑移残差往往重尾。

## 7 · 与相关工作对比

| 方案 | 物理先验 | 历史数据复用 | 在线自适应 | 第1圈精度 | 不确定性 | 可解释性 |
|---|---|---|---|---|---|---|
| 改进 KBM（Tang et al. [13]） | ✔ 运动学 | ✘ | ✘ | 低（高速滑移未建模） | ✘ | 高 |
| Dynamic Bicycle Model（Cataffo et al. [14]，本文"physical model"基线） | ✔ 动力学 | ✘ | ✘ | 低 | ✘ | 高 |
| 物理模型 + SGPR 残差字典（Kabzan et al. [18]、Pinho et al. [19]，本文"GPR 模型"基线） | ✔ | ✘（需大量在线数据） | ✔ | **差：从第 2 圈起才有精度，第 1 圈可能紧急停车** | ✔（在线学到） | 中 |
| 神经网络端到端 | ✘ / 弱 | 需大而多样的数据集（论文认为不可行） | 视方案 | — | 难 | **低 → 判为不安全** |
| Iterative Learning Control [11,12] | 依赖重复圈 | ✔ | 需多圈 | 差（少圈数不适用） | ✘ | 中 |
| **本文** | ✔ KBM | ✔ **离线 BLR（+ 协方差）** | ✔ SGPR（+ 协方差） | **✔ 开跑即有** | ✔ 且**进 MPC 机会约束** | ✔（参数少 + 线性残差） |

**面试 Tip（被问到"这篇和 Kabzan 2018 的 GP-MPC 有什么区别？"）**
答三点，顺序别乱：① **数据分层的思路不同**——Kabzan 把全部希望压在在线 SGPR 字典上，所以第 1 圈只能用先验；本文把"需要跨条件泛化的部分"交给**离线 BLR**（线性、少数据、自带协方差），把"只需当下贴合的部分"交给**在线 SGPR**，因此第 1 圈就有精度和方差。② **误差被拆成两级残差相加**（Eq. 1），这让每个子模型的贡献可追溯、可 clamp（信任域），避免纯数据驱动进入不可解释区。③ **不确定性不是副产品而是控制器的一部分**：协方差直接生成 $e_c^2\le(\Gamma_w-\sqrt{\chi^2_2(\eta_p)\lambda_{\max}(\Sigma)})^2$ 的机会约束；注意代价是"更准的模型反而让 SQP 迭代更少"，所以它的运行时优势是**间接**的。

## 8 · GitHub-validated pitfalls (atlas 联动, 2026-12-15)

**repo 信号检查**：论文全文（含脚注、图注）**未出现任何 github.com 链接**，也无代码可用性声明。因此**官方 repo 未在论文中给出**，无社区 issue 流可查；以下 pitfall **由 §6 失败模式 + 方法约束推导，未经 issue 验证**。

1. **离线残差字典 "训练/测试条件不同" 就直接劣化，而 BLR 的 trust region 掩盖不了它。**
   机制链：§6 失败模式 1（线性模型覆盖有限 → 需 clamp，$\bm{\tau}$ 取离线残差 99th 分位）× 方法约束（Eq. 5 的离线字典**每轮仅更新一次**，Table I 的测试集来自不同 weather/racetrack/asphalt）。若赛前字典来自干地、当日下雨：BLR 输出接近 0（因为特征 $\bm{s}_t$ 里根本没有"天气"这一维），$\bm{\Sigma}^{\text{off}}$ 也偏乐观，于是 ① 第 1 圈欠补偿、② 机会约束过松（$\lambda_{\max}$ 小 ⇒ 允许更大 $e_c$）——两头都偏乐观。**可落地缓解**：把 $\bm{\Sigma}^{\text{off}}$ 按当前环境做保守膨胀（如加性 inflation），或在雨天/湿地赛前重跑一次离线字典更新。

2. **驱逐打分里出现了 $\bm{\Sigma}^{\text{off}}_m$ 而非 $\bm{\Sigma}^{\text{on}}_m$，照抄会退化为 FIFO。**
   机制链：方法约束——Eq. 9 的插入条件用 $\lambda_{\max}(\bm{\Sigma}^{\text{on}}_{t+1})$（在线不确定性），而 Eq. 10 的驱逐打分写的是 $\lambda_{\max}(\bm{\Sigma}^{\text{off}}_m)$（离线协方差）；同时 Eq. 10 公式里写 $\eta_{\text{time}}$、正文解释写 $\xi_{\text{time}}$。由于离线模型在整圈内固定，$\bm{\Sigma}^{\text{off}}_m$ 对同一批离线残差是**常量**，驱逐退化为纯粹按年龄 $\exp(-(t-t_m)^2/2\eta_{\text{time}})$ 淘汰 → 字典变成时间窗，一旦工况切换后长时间处于同一区域（如长直道），有价值的高曲率带数据会被挤出。**复现时必须显式决定**：插入与驱逐是否都该用 $\bm{\Sigma}^{\text{on}}$，并把年龄因子与不确定性因子的量纲/权重做归一化（$\lambda_{\max}$ 与 $\exp(\cdot)$ 量纲不同，直接相乘对尺度敏感）。

3. **残差只在速度空间学，导致位置级误差对三层模型"不可见"。**
   机制链：§6 失败模式 4（$\bm{B}$ 只投影速度）× 方法约束（Eq. 4 / Eq. 7 / Eq. 13 全用 $\bm{B}$）。若真车上的主要误差源是赛道边界/参考路径提取偏差，或状态估计 $x,y$ 的偏置，那么 $\bm{\epsilon}^{\text{off}},\bm{\epsilon}^{\text{on}}$ 都学不到它，$e_{\text{path}}$ 的该分量无法被任何一层补偿，只能靠 MPC 反馈慢慢纠。**自检**：把 $e_{\text{pred}}$ 与 $e_{\text{path}}$ 分开作图（论文 Fig. 4 正是这么做的）；若 $e_{\text{pred}}$ 很小而 $e_{\text{path}}$ 系统性偏大，问题在投影矩阵之外，不在模型。

4. **机会约束的可行性在"方差膨胀"时最先崩，而不是"精度变差"时。**
   机制链：方法约束（Eq. 12 末行 $e_{k,c}^2\le(\Gamma_{k,w}-\sqrt{\chi^2_2(\eta_p)\lambda_{\max}(\bm{\Sigma}_k)})^2$，$p=0.95$）× §6 隐含假设 A6/A7（线性化 + 高斯性）。按 §3 玩具算例：$\lambda_{\max}$ 从 0.01 涨到 0.04 m²，允许 $|e_c|$ 从 1.255 m 缩到 1.010 m；若某步 $\sqrt{\chi^2_2(0.95)\lambda_{\max}}\ge\Gamma_{k,w}$，右端变负、平方后**符号信息丢失**，约束变成对 $e_{k,c}^2$ 的不可行/错误约束。**工程上必须实现**：在 SQP 前检查 $\sqrt{\chi^2_2(\eta_p)\lambda_{\max}(\bm{\Sigma}_k)}<\Gamma_{k,w}$，否则松弛或回退到无机会约束的保守限幅。

---

[← Back to Formula Student Driverless / MPC path tracking README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文（截断版）· 未在真机复现的数字标 `UNVERIFIED`（§5 Fig. 7 真车路径误差数值、§4 运行时间/single-step latency/硬件平台/字典规模 $N,M$、Table I 误差单位均为「论文未报告」）

[//]: # "<!-- source: https://arxiv.org/abs/2606.10732 -->"
