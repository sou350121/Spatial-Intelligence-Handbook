[//]: # "<!-- ontology-5axis
problem: n/a
representation: n/a
sensor: RGBD
paradigm: learned
time: per-scene
ref: ../../cheat-sheet/ontology.md §5
-->"

# Sling2Sim2Real：一次非破坏性弹性系统辨识驱动的弹弓策略学习（Sling2Sim2Real: One-Shot Elastic System Identification for Non-Destructive Slingshot Policy Learning）

> **发布时间**：2026-07-25（arXiv:2607.23268v1 [cs.RO]）
> **论文 / 模型名**：Sling2Sim2Real（KAIST，Wonjae Kang\* / Geonwoo Kim\* / Minseok Song / Daehyung Park）
> **核心定位**：把"橡皮筋类弹性体"的 Real2Sim 标定从"要大量真实试射"压缩到"一次不发射的拉伸-释放"，用 DE 种群历史导出的**协方差**作为多起点 CMA-ES 的搜索各向异性先验，5 个弹性参数（含 damping）一次标定后零样本 Sim2Real。
> **Ontology**：sensor = RGBD ｜ paradigm = learned ｜ time = per-scene ｜ representation = n/a ｜ problem = n/a
>
> 弹性体的 Young's modulus 与 damping 在视觉上几乎不可分辨，此前 Real2Sim 方法要么需要大量真实交互、要么只标 2 个参数、要么在力反馈缺失时退化。本文的结论是：**"几何 + 力 + 机械功"三合一损失 + 协方差多起点优化，可以在只做一次非破坏拉伸的情况下把弹弓策略直接零样本搬到真机**（落点误差最优 7.17 cm，最差 19.00 cm 量级）。

## X-Ray 开场

弹弓任务的痛点是：橡皮筋的软硬/阻尼看不见，而真机试射既贵又"破坏性"（弹丸乱飞），所以必须先在仿真里标定弹性参数再学策略。本文提出用一个**不装弹丸的拉伸-释放动作**作为唯一真实数据，比对仿真与真实的**点云几何差 + 末端力差 + 机械功差**，用 DE 做全局探索、再用 DE 历史里的**邻域协方差**给 5 路并行 CMA-ES 做各向异性初始化，标定完在 Isaac Sim 里用 PPO 学一个"一步决策"（只决定往哪儿拉）的策略，直接部署到 Franka 上。对 spatial AI 研究者而言，它的价值不在网络结构，而在一个**可复用的范式**：把"物理参数不可辨识"问题转化为"损失要覆盖能量通路"的问题——damping 只能靠功/耗散项辨识，纯几何损失结构性失效。

## 📍 研究全景时间线

```
2018 ── DiffCloud 等可微仿真标定：用图像/点云梯度反传软体参数
         └ 只关注 Young's modulus / Poisson ratio，damping 长期缺席
2020 ── Real2Sim2Real [2]：桌面可变形物体，DE 全局搜索 2 参数
         └ 需大量真实交互；参数少；对弹性体非线性不稳
2022 ── Package SI [17]：超弹性包装，BO 最小化几何差，标 [E, damping]
         └ 纯几何损失 → 高阻尼材料下储能/耗散不可辨识
2024 ── 触觉派与混合派：真实世界直接 RL [24]、sim 学表征 + real 学策略 [10]
         └ 绕开仿真误差，但真实交互成本回来了
2026 ── ★ Sling2Sim2Real（本文）
         1 次非破坏拉伸-释放 → 5 参数（E, ν, damping, μ_dyn, damping scale）
         → DE 全局 + 协方差多起点 CMA-ES → 标定 Isaac Sim → 一步 MDP 零样本
         └ 局限：per-band 离线标定、开环单步动作、落点误差 7.17–19.00 cm 量级
未来 ── 目标相关标定 / 大规模跨目标标定（论文自陈 future work）
```

---

## 1 · 核心架构 / 方法总览

### 1.1 系统组件对比表

| 模块 | 输入 | 输出 | 训练 / 推理差异 |
|---|---|---|---|
| **① 单次数据采集**（非破坏） | Franka 抓带底点 → 拉 40 cm → 释放（**不装弹丸**）；腕部 FT 1 kHz、外部 RGB-D 30 FPS | 一次 episode $\mathcal{D}_{\text{real}}$，$T=300$（9 s），每步 $(\dot{\mathbf{x}}_{\text{ee}},\mathbf{f}_{\text{ee}},\mathbf{p}_{\text{sling}})$ | 纯采集，无学习；FT 降采样到 30 Hz 与视觉对齐 |
| **② 预处理** | 原始力/视觉 | 力：低通 0.224 rad/s；点云：SAM 分割 → 深度投影 → FPS 降采样到 $10^3$ 点 → 统计+半径离群点剔除 | 无学习（SAM 为现成模型，冻结） |
| **③ DE 全局探索** | $\mathcal{D}_{\text{real}}$ + 损失 $\mathcal{L}$ | 全部评估历史 $\mathcal{H}$ | 拉丁超立方初始化种群；每次评估 = 一次完整 Isaac Sim rollout |
| **④ NMS + 邻域协方差** | $\mathcal{H}$、$K_{\text{top}}=5$、$K_{\text{NN}}=15$、$\delta=0.1$ | 5 组 $\{(\boldsymbol{\mu}^{(k)},\boldsymbol{\Sigma}^{(k)})\}$ | 无学习，纯统计；距离型 NMS 保证 5 个"不同"盆地 |
| **⑤ 并行 CMA-ES 精化** | 5 组先验 + $\mathcal{D}_{\text{real}}$ | $\boldsymbol{\theta}^{*}$（5 弹性参数） | Cholesky $\boldsymbol{\Sigma}=\mathbf{L}\mathbf{L}^\top$，在潜空间 $\mathbf{z}\sim\mathcal{N}(0,\mathbf{I})$ 采样后映射 $\boldsymbol{\theta}=\boldsymbol{\mu}+\mathbf{L}\mathbf{z}$ |
| **⑥ 标定仿真器** | $\boldsymbol{\theta}^{*}$ | Isaac Sim 高保真弹弓（sim dt $=\frac{1}{200}$ s，solver iteration 64） | 无学习 |
| **⑦ 策略学习** | 标定仿真器 + 随机目标 $g$ | $\pi^*$（一步决策：拉拽点 $\mathbf{x}_{\text{proj}}\in\mathbb{R}^2$） | **训练在仿真**（PPO / RSL-RL，actor-critic 隐层 [256,128,64] + ELU）；**推理在真机**，零样本、无微调 |

### 1.2 关键机制

**⚡ Eureka Moment：把 DE 的"种群历史"当成 CMA-ES 的"曲率先验"——全局搜索不产出答案，产出的是局部搜索该有多各向异性的形状。**

论文的两处关键设计互为因果：

1. **损失必须覆盖能量通路**：$\mathcal{L}=\mathcal{L}_{\text{geom}}+\mathcal{L}_{\text{force}}+\mathcal{L}_{\text{work}}$。几何项（Chamfer）只约束"形变看起来对不对"，力项约束"每一时刻回弹力对不对"，而 **$\mathcal{L}_{\text{work}}$ 用梯形积分累积 $\mathbf{f}\cdot\dot{\mathbf{x}}$**，约束的是"整段动作里注入了多少机械功、耗散掉多少"——这是**唯一能约束 damping** 的项。消融里去掉 $\mathcal{L}_{\text{work}}$ 是最惨的一档（Band 1 All Targets 从 7.17 掉到 27.83 cm）。
2. **协方差即先验**：DE 收敛后保留全部历史 $\mathcal{H}$，用 $K_{\text{NN}}=15$ 近邻算经验协方差，再 Cholesky 分解把这个椭球"浇筑"进 CMA-ES 的初始分布，把原本各向同性（$\sigma_0=1.0$）的球拉成沿参数相关方向拉长的椭球——避免 5 维高度非线性空间里 5 个独立球各撞各的墙。

**次关键设计**：把弹弓问题降维成 **one-step MDP**（只决定拉拽位置，松手即终止）。这不是偷懒，而是**主动降低对物理模型精度的敏感性**——单步决策没有误差累积，所以建模残差不会像多步闭环那样被放大。

### 1.3 信息流 / 架构图

```
                ┌──────────── 真实世界（一次，非破坏）────────────┐
                │  Franka 抓→拉 40cm→释放（无弹丸），T=300 @30Hz   │
                │  腕部 FT(1kHz→30Hz) + 外部 RGB-D(30FPS)          │
                └───────────────────────┬──────────────────────────┘
                                        ▼
                        SAM 分割 → 深度→点云 → FPS 10³ → 去噪
                        力：低通 0.224 rad/s；力/速度中值滤波 win=7
                                        ▼
                                   D_real
                                        │
        ┌───────────────────────────────┴──────────────────────────────┐
        │  Stage 1  Real2Sim SI（离线，需 GPU 仿真在环）                 │
        │                                                              │
        │   DE（LHS 初始化，N_de 代）──► 历史 H ──► NMS(δ=0.1) 取 top-5 │
        │        ▲                                     │               │
        │        │                                     ▼               │
        │   L(θ)=L_geom+L_force+L_work          5×(μ⁽ᵏ⁾,Σ⁽ᵏ⁾)         │
        │        ▲                          K_NN=15 经验协方差          │
        │        │                                     │               │
        │        │                              Cholesky Σ=L Lᵀ        │
        │        │                                     ▼               │
        │        └──── 5 路并行 CMA-ES：θ=μ⁽ᵏ⁾+L⁽ᵏ⁾z, z~N(0,I)        │
        │                                                              │
        └───────────────────────────────┬──────────────────────────────┘
                                        ▼  θ* = [E, ν, damping, μ_dyn, damp_scale]
                              Isaac Sim（dt=1/200s, iter=64）
                                        ▼
        ┌──────────────────── Stage 2  Sim2Real ──────────────────────┐
        │  一步 MDP：s=(x_proj, g) → a=x_proj∈R² → R=5e^{-|y_p−g|}     │
        │  PPO(RSL-RL) 训练 π* ──► 真机零样本部署（无真实试错）        │
        └────────────────────────────────────────────────────────────┘
```

---

## 2 · 数学核心

📌 **Napkin Formula**

$$\boldsymbol{\theta}^{*}=\arg\min_{\boldsymbol\theta}\ \underbrace{\sum_t w_g\,\mathrm{CD}(\mathbf{p}^{\text{real}}_t,\mathbf{p}^{\text{sim}}_t(\boldsymbol\theta))}_{\text{形变多大}}+\underbrace{\sum_t w_f\|\mathbf{f}^{\text{real}}_t-\mathbf{f}^{\text{sim}}_t(\boldsymbol\theta)\|_2}_{\text{有多硬}}+\underbrace{w_w\Big|\sum_t \mathbf{f}\cdot\dot{\mathbf{x}}\big|^{\text{real}}-\sum_t\mathbf{f}\cdot\dot{\mathbf{x}}\big|^{\text{sim}}\Big|}_{\text{耗散多少}\Rightarrow\text{唯一能钉住 damping}}$$

再加一句搜索重参数化：$\boldsymbol\theta=\boldsymbol\mu^{(k)}+\mathbf{L}^{(k)}\mathbf{z},\ \mathbf{z}\sim\mathcal{N}(\mathbf 0,\mathbf I),\ \boldsymbol\Sigma^{(k)}=\mathbf{L}^{(k)}\mathbf{L}^{(k)\top}$。

**① 目标（系统辨识）**

$$\boldsymbol\theta^{*}=\arg\min_{\boldsymbol\theta}\ \mathcal{L}(\boldsymbol\theta),\qquad \boldsymbol\theta=[E,\ \nu,\ \zeta_{\text{damp}},\ \mu_{\text{dyn}},\ s_{\text{damp}}]$$

- $E$：Young's modulus；$\nu$：Poisson's ratio；$\zeta_{\text{damp}}$：elasticity damping；$\mu_{\text{dyn}}$：dynamic friction；$s_{\text{damp}}$：damping scale。
- 搜索是**黑盒**的：$\mathcal{L}$ 的每一次求值都必须在 Isaac Sim 里跑完整 $T=300$ 步 rollout 并渲染/导出点云，**无梯度**（对比基线 Adam$_{\mathcal{L}}$ 用有限差分近似梯度）。

**② 三项损失**

$$\mathcal{L}_{\text{geom}}=\sum_{t=0}^{T-1}w_{\text{geom}}\cdot\mathrm{CD}(\mathbf{p}^{\text{real}}_{\text{sling},t},\mathbf{p}^{\text{sim}}_{\text{sling},t})$$

$$\mathcal{L}_{\text{force}}=w_{\text{force}}\sum_{t=0}^{T-1}\|\mathbf{f}^{\text{real}}_{\text{ee},t}-\mathbf{f}^{\text{sim}}_{\text{ee},t}\|_2$$

$$\mathcal{L}_{\text{work}}=w_{\text{work}}\Big|\tfrac12\sum_{t=0}^{T-1}\big(\mathbf{f}^{\text{real}}_t\!\cdot\!\dot{\mathbf{x}}^{\text{real}}_t+\mathbf{f}^{\text{real}}_{t+1}\!\cdot\!\dot{\mathbf{x}}^{\text{real}}_{t+1}-\mathbf{f}^{\text{sim}}_t\!\cdot\!\dot{\mathbf{x}}^{\text{sim}}_t-\mathbf{f}^{\text{sim}}_{t+1}\!\cdot\!\dot{\mathbf{x}}^{\text{sim}}_{t+1}\big)\Big|$$

**③ 直觉（为什么需要三项而不是两项）**

- 只有 $\mathcal{L}_{\text{geom}}$：能看到"拉到哪儿"，看不到"需要多大力"，也**看不到能量去哪了**。对于高阻尼带（Band 1/2），几何轨迹可能很像但回弹速度完全不同 → Package SI 的结构性失效点。
- 只有 $\mathcal{L}_{\text{force}}$：逐样本比对，对**噪声与时间错位极其敏感**（论文明确指出这一点：sample-wise comparison is vulnerable to noisy force signals and temporal misalignments）。相机 30 FPS、力 1 kHz→30 Hz 降采样，任何一拍错位都会让 $\mathcal{L}_{\text{force}}$ 爆炸。
- 加 $\mathcal{L}_{\text{work}}$：把力×速度**积分**起来，等于把逐点比对换成"总注入能量比对"——对时间错位天然鲁棒（积分对相位不敏感），且阻尼正是耗散项，只能在这里被约束。

**④ 一步 MDP（策略层）**

$$s_t=(\mathbf{x}_{\text{proj},t},g),\ \mathbf{x}_{\text{proj},t}=(y_{p,t},z_{p,t})\in\mathbb{R}^2,\ a=\mathbf{x}_{\text{proj}}\in\mathbb{R}^2$$
$$R=5e^{-|y_p-g|}\quad(\text{失败发射另罚 }1),\qquad \pi^*(s)=\arg\max_{a}\mathbb{E}[R\mid s,a]$$

参考系 $\mathcal{O}$ 定在 U 形叉两尖端中点，$y$ 轴由叉中心指向目标，$z$ 轴竖直；$\Pi_\perp$ 是同时过叉中心与目标、垂直于叉平面 $\Pi_\parallel$ 的弹丸平面。动作被限制在 $\Pi_\perp$ 内（仰角与拉伸平面共面）以换取发射稳定性 —— 这是**用动作空间裁剪换鲁棒性**的工程决策，代价是斜拉/侧向发射未被验证。

---

## 3 · 带数字走一遍（玩具设定，非论文数值）

### 3.1 协方差先验如何把"球"拧成"椭球"

把 5 维参数简化成 2 维并归一化到 $[0,1]$：$\theta=[\tilde E,\tilde\zeta]$。假设 DE 历史里某个被 NMS 选中的盆地中心与 15 近邻经验协方差为

$$\boldsymbol\mu=\begin{bmatrix}0.40\\0.60\end{bmatrix},\quad \boldsymbol\Sigma=\begin{bmatrix}0.090&0.045\\0.045&0.040\end{bmatrix}$$

（注意非对角 $0.045\neq 0$：$E$ 大时 damping 也倾向变大——这正是"参数相关性"。）

Cholesky 分解：

$$\mathbf{L}=\begin{bmatrix}0.300&0\\0.150&0.132\end{bmatrix},\quad \mathbf{L}\mathbf{L}^\top=\begin{bmatrix}0.090&0.045\\0.045&0.0225+0.0174\end{bmatrix}=\begin{bmatrix}0.090&0.045\\0.045&0.0399\end{bmatrix}\approx\boldsymbol\Sigma\ \checkmark$$

抽一个标准正态样本 $\mathbf{z}=[1.0,\,-2.0]^\top$（CMA-ES 每次迭代对 5 路 solver 各采一批）：

$$\boldsymbol\theta=\boldsymbol\mu+\mathbf{L}\mathbf{z}=\begin{bmatrix}0.40\\0.60\end{bmatrix}+\begin{bmatrix}0.300\cdot 1.0\\0.150\cdot 1.0+0.132\cdot(-2.0)\end{bmatrix}=\begin{bmatrix}0.70\\0.486\end{bmatrix}$$

对比"无协方差先验"（$-\text{c}$ 消融）时 $\mathbf{L}=\mathbf{I}$：同样的 $\mathbf{z}$ 会给出 $\boldsymbol\theta=[1.40,-1.40]$ —— **完全飞出物理可行域**。这就是为什么论文的 $-\text{c}$、$-\text{m}$、$-\text{c,-m}$ 三种消融在 Band 1 上分别落到 10.00、20.33、7.83 cm（均值），而完整方法 7.17 cm：**各向异性先验省下的不是一次收敛速度，是"撞墙重来"的次数**。

### 3.2 机械功损失为什么"抗时间错位"

取 3 个时间样本，$\Delta t=1/30$ s $=0.0333$ s。

| $t$ | $\mathbf{f}^{\text{real}}\!\cdot\!\dot{\mathbf{x}}^{\text{real}}$ (W) | $\mathbf{f}^{\text{sim}}\!\cdot\!\dot{\mathbf{x}}^{\text{sim}}$ (W) |
|---|---|---|
| 0 | 5.0 | 5.5 |
| 1 | 4.0 | 4.6 |
| 2 | 1.0 | 0.2 |

梯形积分：$W^{\text{real}}=\tfrac12(5.0+4.0)(0.0333)+\tfrac12(4.0+1.0)(0.0333)=0.150+0.0833=0.2333$ J；
$W^{\text{sim}}=0.1683+0.0800=0.2483$ J；$|W^{\text{real}}-W^{\text{sim}}|=0.0150$ J。

若把真值序列**整体平移一拍**（模拟时间错位），$W^{\text{real}}$ 仍约为 $0.2333$ J 量级（端点截断只差一个 $\tfrac12(1.0\cdot 0.0333)$），但逐点 $\mathcal{L}_{\text{force}}$ 会因 $\|5.0-4.6\|,\|4.0-0.2\|$ 之类的错配而显著变大。**积分换鲁棒性**——这就是论文写"enforces consistency in the mechanical work"的实际含义。

### 3.3 落点误差的量级感（论文真实数字）

论文自陈：**"a small displacement of 1 cm in the launch pullback position can result in a landing deviation of up to 30 cm"**。即敏感度 $\approx 30{:}1$。这也解释了为什么 Band 3（最硬）的最优平均误差是 19.00 cm 而不是几厘米——硬带子对拉拽点更敏感，而策略只输出一个开环拉拽点。

---

## 4 · 工程视角

| 维度 | 论文给出的硬约束 | 工程含义 |
|---|---|---|
| 仿真步长 / 求解器 | Isaac Sim，sim dt $=1/200$ s，solver iteration 64 | 一次 9 s rollout 需 $300\times$ 的物理子步推进；**每次** $\mathcal{L}$ 求值都要付这个代价 |
| 单次数据时长 | $T=300$ for 9 s（30 Hz 对齐后） | 真实交互开销极低（一次 9 s 动作）——这是本文"one-shot"的全部含义 |
| 采集硬件 | FT 1 kHz（Aidin Robotics AFT200）、相机 30 FPS（Orbbec Femto Bolt）、7-DoF Franka Emika Panda | **必须**有腕部 6 轴力传感器，这是硬门槛 |
| 点云规模 | FPS 降采样到 $10^3$ 点 + 统计/半径离群点剔除 | Chamfer 距离成本被主动压到 $O(10^3)$ 级，使得"损失评估"不被几何项卡住 |
| 采样/滤波 | 力低通截止 0.224 rad/s；力与速度中值滤波 win = 7 | 极低的截止频率说明原始力信号噪声/振铃严重，滤波是标定成败的前提 |
| 并行度 | $K_{\text{top}}=5$ 路 CMA-ES 并行；$K_{\text{NN}}=15$；$\delta=0.1$ | 5 路并行意味着至少 5 个仿真实例/批处理队列；GPU 显存与实例数未见报告 |
| 工作站 | AMD Ryzen Threadripper Pro 5975WS + NVIDIA RTX 6000 Ada GPUs | 桌面级工作站，非机载 |
| **SI 迭代次数** | $N_{\text{de}}$、$N_{\text{cma}}$ **论文只给符号，未给数值** | 总标定 wall-clock **论文未报告** → 无法估算任务级预算 |
| **SI 总耗时 / 吞吐 / VRAM** | **论文未报告** | `UNVERIFIED`：任何"标定需 X 分钟"的说法都不能引 |
| 在线可行性 | 论文明确："Due to real-time constraints, however, we conduct SI using pre-collected interaction data rather than online estimation" | 这是 **per-scene 离线标定**，不是 online 自适应；换一根带子 = 重跑整套离线流程 |
| 策略侧推理成本 | 一步 MDP，actor-critic 隐层 [256,128,64] + ELU | 推理侧几乎零成本（单次前向给一个 2D 拉拽点）；真正的成本全在标定侧 |

**Trade-off 总结**：本文把成本从"真实交互次数"挪到"仿真 rollout 次数"。真实侧只有 1 次 9 s 非破坏动作 + 5 次试射评估；仿真侧是 $N_{\text{de}}$ 代 DE 种群 + $5\times N_{\text{cma}}$ 代 CMA-ES，每一代每一次评估都要跑一次 Isaac Sim。**如果目标是"机器人到现场 30 秒内适配一根新橡皮筋"，本文不满足**（论文自己说了不做 online）。

---

## 5 · 数据与评测

### 5.1 数据组成

| 项 | 内容（逐字取自正文） |
|---|---|
| 真实交互数据 | **每个 sling 一次**非破坏 episode：抓带底点 → 沿预定方向拉 **40 cm** → 释放，**不装弹丸**；从接近动作到释放后复位全程记录 |
| 信号 | 末端速度 $\dot{\mathbf{x}}_{\text{ee}}\in\mathbb{R}^3$、腕部 FT 力 $\mathbf{f}_{\text{ee}}\in\mathbb{R}^3$、sling 点云 $\mathbf{p}_{\text{sling}}$；$T=300$（9 s） |
| 带子（3 种） | **Band 1**：silicon rope，直径 10 mm，质量 23 g，SI 中最大力 **12.18 N**；**Band 2**：natural rubber hose，直径 8 mm，质量 17 g，最大力 **14.25 N**；**Band 3**：latex sport band，直径 10 mm，质量 21 g，最大力 **16.7 N**。三者 resting length 均 **52 cm**，各被夹在全长的一半处 |
| 真机平台 | 7-DoF Franka Emika Panda；腕部 6 轴 FT（Aidin Robotics AFT200）；外部 RGB-D（Orbbec Femto Bolt）；U 形叉两立柱间距 **27.5 cm**；弹丸 3D 打印、质量 **39 g**；**1 m × 1 m** 地面 archery target |
| 仿真模型 | sling 建模为四面体圆柱网格，长 **55 cm**（含夹持区）、直径 **1 cm**；5 个参数以仿真器默认可变形参数初值 |
| 仿真设置 | Isaac Sim，sim dt $=1/200$ s，solver iteration **64** |

### 5.2 评测设置

- **变化维度**：3 种带子 × 3 个目标位移 $g=\{172.5\text{ cm},\,192.5\text{ cm},\,212.5\text{ cm}\}$。
- **重复次数**：每个 band-target 组合、每种方法 **5 次发射试验**（"All Targets" 一列即跨 3 目标 × 5 次的汇总）。
- **指标**：落点距离误差（cm，越低越好）；另有标定损失 $\mathcal{L}$（式 2）与 5 个辨识参数值。**好成绩的判定条件**：落点在 **20 cm** 半径的靶心内。
- **N/A 语义**：''N/A'' 表示该方法得到的策略**要么因拉伸力过大无法发射、要么发射到靶区之外**，落点误差不可测——这是"失败"而非"未跑"。
- **基线 5 个**：Real2Sim2Real [2]（仅 DE 全局，标 [Young's modulus, dynamic friction]）；Package SI [17]（BO，纯几何损失，标 [Young's modulus, damping]）；DE$_{\mathcal{L}}$ / BO$_{\mathcal{L}}$ / Adam$_{\mathcal{L}}$（都标 5 参数、都用本文复合损失 $\mathcal{L}$，区别仅在优化器；Adam 用有限差分梯度，类似 DiffCloud [19]）。
- **策略训练**：PPO（RSL-RL），actor/critic 隐层 [256,128,64] + ELU。

### 5.3 关键结果（逐字保留）

**Table I 落点误差（cm，↓）**

| 材料 | 方法 | $g{=}172.5$ | $g{=}192.5$ | $g{=}212.5$ | All Targets |
|---|---|---|---|---|---|
| Band 1 (Soft) | Real2Sim2Real [2] | N/A | N/A | N/A | N/A |
| | Package SI [17] | 13.00 ± 1.87 | 1.50 ± 1.22 | **9.50 ± 2.50** | 8.00 ± 1.94 |
| | Sling2Sim2Real | **11.00 ± 2.00** | **1.00 ± 1.22** | **9.50 ± 4.30** | **7.17 ± 2.68** |
| Band 2 (Medium) | Real2Sim2Real [2] | N/A | N/A | N/A | N/A |
| | Package SI [17] | 60.00 ± 2.74 | 34.50 ± 3.32 | **11.00 ± 6.44** | 35.17 ± 4.58 |
| | Sling2Sim2Real | **15.50 ± 1.87** | **3.50 ± 2.00** | 23.50 ± 2.55 | **14.17 ± 2.16** |
| Band 3 (Stiff) | Real2Sim2Real [2] | N/A | N/A | N/A | N/A |
| | Package SI [17] | N/A | N/A | N/A | N/A |
| | Sling2Sim2Real | **35.50 ± 1.87** | **18.00 ± 1.87** | **3.50 ± 3.39** | **19.00 ± 2.47** |

**Table II 辨识参数与总损失 $\mathcal{L}$**

| 材料 | 方法 | Young's Mod. | Poisson | Elasticity Damping | Dyn. Friction | Damping Scale | Loss ↓ |
|---|---|---|---|---|---|---|---|
| Band 1 | Real2Sim2Real | 8.52E+6 | 0.45 | 5.12E-3 | 0.94 | 1.00 | 4.1798 |
| | Package SI | 7.06E+5 | 0.45 | 1.30E-2 | 0.25 | 1.00 | 2.4718 |
| | **Sling2Sim2Real** | 9.29E+5 | 0.46 | 1.11E-2 | 0.80 | 0.79 | **1.9785** |
| Band 2 | Real2Sim2Real | 1.63E+5 | 0.45 | 5.13E-3 | 0.61 | 1.00 | 4.2244 |
| | Package SI | 2.23E+6 | 0.45 | 9.38E-3 | 0.25 | 1.00 | 2.3267 |
| | **Sling2Sim2Real** | 5.01E+6 | 0.38 | 1.01E-2 | 0.28 | 0.77 | **2.1749** |
| Band 3 | Real2Sim2Real | 1.27E+5 | 0.45 | 5.13E-3 | 0.98 | 1.00 | 3.7900 |
| | Package SI | 9.56E+5 | 0.45 | 2.43E-2 | 0.25 | 1.00 | 3.4290 |
| | **Sling2Sim2Real** | 3.33E+6 | 0.40 | 7.89E-3 | 0.40 | 0.71 | **0.9416** |

论文给出的最大降幅陈述：相对次优的 Package SI [17]，$\mathcal{L}$ **max reduction 72.5%**。

**Table III / IV 消融（Band 1）**

| 方法 | $g{=}172.5$ | $g{=}192.5$ | $g{=}212.5$ | All Targets |
|---|---|---|---|---|
| DE$_{\mathcal{L}}$ | 19.00 ± 1.22 | 11.50 ± 1.22 | **3.00 ± 1.87** | 11.17 ± 0.85 |
| BO$_{\mathcal{L}}$ | 16.50 ± 1.22 | 3.00 ± 1.87 | 8.00 ± 6.00 | 9.17 ± 2.12 |
| Adam$_{\mathcal{L}}$ | 11.00 ± 2.00 | 20.00 ± 3.16 | 34.50 ± 5.79 | 21.83 ± 2.31 |
| Sling2Sim2Real | **11.00 ± 2.00** | **1.00 ± 1.22** | 9.50 ± 4.30 | **7.17 ± 2.68** |
| Sling2Sim2Real$^{-c,-m}$ | 15.00 ± 1.58 | 6.00 ± 1.22 | **0.50 ± 2.45** | 7.83 ± 5.39 |
| Sling2Sim2Real$^{-m}$ | 29.50 ± 2.92 | 15.00 ± 3.87 | 16.50 ± 2.00 | 20.33 ± 7.18 |
| Sling2Sim2Real$^{-c}$ | 22.50 ± 3.87 | **1.00 ± 1.22** | 6.50 ± 5.39 | 10.00 ± 9.91 |
| Sling2Sim2Real$^{-\mathcal{L}_{\text{work}}}$ | 33.00 ± 1.00 | 30.00 ± 1.58 | 20.50 ± 2.45 | 27.83 ± 5.62 |

**诚实读法**：完整方法的 All Targets 均值最优，但 $^{-c,-m}$ 是 7.83 ± 5.39，与 7.17 ± 2.68 的误差棒重叠；且在 $g{=}212.5$ 上 $^{-c,-m}$（0.50 ± 2.45）反而更好。论文自己也承认在 $g{=}212.5$ 上 "CMA-ES refinement initialized from DE may degrade performance"。所以消融结论应是"**去掉 $\mathcal{L}_{\text{work}}$ 是决定性伤害**（7.17 → 27.83），多起点+协方差的收益是均值改善+方差/离群风险下降"，而不是"每一项都稳定贡献 X cm"。

---

## 6 · 能力与失败模式

### 6.1 能做（有证据支撑的）

- **一次非破坏交互即可标定**：不发射弹丸、不做破坏性试射；真实数据仅一次 9 s 拉伸-释放。
- **能辨识 damping**：5 参数集里包含 elasticity damping 与 damping scale，这是作者对既有工作的核心差异化（此前多只标 Young's modulus / Poisson ratio）。
- **零样本 Sim2Real**：在 3 种带子 × 3 个目标上直接部署、无真机微调；Band 1/2/3 的 All Targets 分别为 7.17 ± 2.68 / 14.17 ± 2.16 / 19.00 ± 2.47 cm。
- **标定损失全面最优**：三个 band 的 $\mathcal{L}$ 均为最低（1.9785 / 2.1749 / 0.9416），最高降 72.5%。
- **对"视觉不可辨识的弹性"有效**：三种带子外观近似但物理不同，仅从视觉无法区分，力/功项补上了这一信息缺口。

### 6.2 不能做 / 不做（论文明确或不支持的）

| 失败模式 | 证据 / 条件 |
|---|---|
| **不开环以外的任何控制** | 一步 MDP：动作是唯一的拉拽点，松手即终止，无反馈、无二次修正 |
| **不能在线自适应** | "conduct SI using pre-collected interaction data rather than online estimation"（实时约束） |
| **越硬越差** | "The stiffer the band, the higher the landing distance error becomes"；Band 3 All Targets 19.00 cm |
| **远端目标会翻车** | Band 2 在 $g{=}212.5$ 上 23.50 ± 2.55，**劣于** Package SI 的 11.00 ± 6.44；作者归因于"CMA-ES refinement … may degrade performance"、"highly non-linear parameter space across target configurations" |
| **无 FT 传感器即退化** | 整条管线的力/功项都依赖腕部 6 轴 FT；缺失时退化为几何损失（即 Package SI 路线），而该路线在 Band 1/2 上 All Targets 为 8.00 / 35.17 cm |
| **斜拉/侧向发射未验证** | 动作被限制在 $\Pi_\perp$（拉伸平面）内"for stable launch" |
| **单一目标平面** | 只有地面 1 m × 1 m archery target 这一种布置，无高度差 / 多目标 / 障碍 |
| **标定耗时未知** | $N_{\text{de}},N_{\text{cma}}$ 未给数值，总 wall-clock 论文未报告 |

**参数层面的一个可疑点（我的分析，非论文陈述）**：Table II 里 Band 2 的 Young's modulus（5.01E+6）**高于** Band 3（3.33E+6），而 Band 3 物理上更硬（最大力 16.7 N > 14.25 N）。说明这 5 个参数在复合损失下是**行为等价而非物理可辨识**的（存在尺度规范自由度 / 参数间补偿），因此"辨识出的 E 值"不应被当作材料常数使用——它只在"能复现这段力-位移-耗散轨迹"这个意义上有效。

### 隐含假设 (Hidden Assumptions)

1. **假设单次拉伸-释放已充分激发所有模态**：$T=300$（9 s）内包含了拉 40 cm 后释放的完整回弹。若带子存在更慢的蠕变/迟滞，9 s 窗口外的行为不被约束。
2. **假设仿真器能与真实"逐点"对齐**：$\mathcal{L}_{\text{geom}}$ 与 $\mathcal{L}_{\text{force}}$ 都是逐时刻比对，隐含要求真机与仿真的时间戳、初始状态、夹持位置高度一致；论文用中值滤波（win=7）与低通（0.224 rad/s）来掩盖残差，但没有显式时间对齐（如 DTW）。
3. **假设 SAM 分割 + 深度投影的点云是可信的几何观测量**：橡皮筋直径仅 8–10 mm，"细结构 + 可能反光/与背景近色"是分割的困难区；论文未报告分割失败率。
4. **假设目标位置 $g$ 在部署时已知且精确**：MDP 状态里 $g$ 是输入，奖励用 $|y_p-g|$。真机上目标位移如何获得、精度多少，论文未给。
5. **假设夹持/固定方式与仿真一致**：真实带子"clamped at half of its full length"、静止长 52 cm，仿真网格 55 cm（含夹持区）——这 3 cm 的差被吸收进参数辨识里，属于"用参数吸收建模误差"。
6. **假设一步决策的建模残差不会致命**：这是论文明确的设计赌注（"simplifying the target EOM task as a one-step decision process, which reduces sensitivity to imperfect physics modeling"）。
7. **假设奖励对竖直方向不敏感**：$R=5e^{-|y_p-g|}$ 只罚 $y$ 向偏差，$z$ 向误差不直接进 reward（只有"发射失败"才罚 1）。所以策略可能在竖直方向系统性偏移而不被惩罚，只要落点仍在靶面内。

---

## 7 · 与相关工作对比

| 维度 | Real2Sim2Real [2] | Package SI [17] | DiffCloud [19] 类可微标定 | 真实世界触觉 RL [24] / 混合 [10] | **Sling2Sim2Real（本文）** |
|---|---|---|---|---|---|
| 标定参数 | [Young's mod., dynamic friction]（2 个） | [Young's mod., damping]（2 个） | 软体参数为主（E, ν） | 不标定 / 隐表征 | **5 个**（E, ν, damping, μ_dyn, damping scale） |
| 优化器 | DE 全局 | BO（贝叶斯） | 梯度反传（可微仿真） | — | **DE 全局 + 5 路并行 CMA-ES（协方差先验）** |
| 损失用的信号 | 几何/视觉 | **纯几何** | 图像/点云 | 触觉 | **几何 + 力 + 机械功** |
| 是否需要真机试错 | 是（大量交互） | 是 | 是 | **是**（在真实世界学） | **否**（零样本，仅 1 次非破坏采集） |
| 触觉/力反馈 | 无 | 无 | 无 | 有（触觉） | **有（腕部 6 轴 FT）** |
| 任务 | 桌面可变形物体 | 超弹性包装建模 | 通用软体标定 | 通用操作 | **弹弓（一步 MDP）** |
| 本文实测表现 | Band 1/2/3 全 **N/A** | Band 3 全 **N/A**；Band 2 All 35.17 cm | 未在本文对比 | 未在本文对比 | **7.17 / 14.17 / 19.00 cm** |

**共同短板与本文的差异化位置**：既有 Real2Sim 系方法普遍把 2 个参数（E + 一个二次项）当作足够，而**damping 只影响回弹能量、几乎不影响静态几何**，因此纯几何损失对它在数学上就是欠定的——这是本文 $\mathcal{L}_{\text{work}}$ 的直接动机，也是 Table II 里 Package SI 的两个高阻尼带（Band 1/2）损失偏高的原因。

**🎤 面试 Tip**：被问到"为什么不上端到端可微仿真/直接 RL"，标准答法是三段：(1) **参数维度低（5 个）× 单次观测有限**，黑盒无梯度搜索在 5 维上并不吃亏，而可微路线需要可微接触 + 可微 Chamfer 梯度，工程风险高；(2) 真正的瓶颈是**仿真 rollout 预算**而非梯度质量——每个 $\mathcal{L}$ 求值都是一次 9 s、dt=1/200 s、64 solver iteration 的完整 rollout，本文用 DE 历史导出的协方差先验去"少撞墙"，是把这个预算花在探索形状上而不是梯度上；(3) **一步 MDP 是刻意的降风险设计**：单步决策切断建模误差的累积通路，代价是彻底开环（1 cm 拉拽点偏差 → 最多 30 cm 落点偏差）。若追问"你怎么改进"，答"目标相关标定 / 跨目标大规模标定"正是作者自己列的 future work。

---

## 8 · GitHub-validated pitfalls (atlas 联动, 2026-12-10)

**repo 状态说明（诚实标注）**：本论文全文**未出现任何 `github.com` 链接**。arXiv HTML 版页首的 "Report GitHub Issue" 是 arXiv 平台的通用模板按钮，**不是作者仓库入口**。因此本节无 issue 流可引用，以下 4 条 pitfall 全部由 **§6 失败模式（a）** + **§1/§2 方法约束（b）** 机械推导而来，**未经任何 issue 验证**，也不含任何 commit hash / issue 编号。

### P1 · "one-shot" 指的是真实交互 1 次，不是推理 1 次 —— 换一根带子要重跑整套仿真在环搜索

- **(a) 失败模式**：§6 明确"不能在线自适应"（论文原文：conduct SI using pre-collected interaction data rather than online estimation，因为实时约束）。
- **(b) 方法约束**：Stage 1 是 DE 种群 × $N_{\text{de}}$ 代 + $K_{\text{top}}=5$ 路并行 CMA-ES × $N_{\text{cma}}$ 代，**每一次** $\mathcal{L}$ 求值都要在 Isaac Sim 里跑 $T=300$ 步（9 s、dt $=1/200$ s、solver iteration 64）并导出点云。$N_{\text{de}}$、$N_{\text{cma}}$ 论文只给符号不给数值。
- **后果**：新带子上线 = 一次 9 s 采集 + 一轮完整的 $5\times N_{\text{cma}}$ 路仿真队列搜索。总 wall-clock **论文未报告**，`UNVERIFIED`。任何"标定只需几秒"的转述都是错的；工程预算必须按"GPU 队列跑多久"来估，而不是按 MDP 推理成本来估。

### P2 · 固定欧氏 NMS 半径 $\delta=0.1$ 与 5 个量纲悬殊的参数天然冲突 —— 直接照抄会让搜索退化成"只优化 Young's modulus"

- **(a) 失败模式**：§6 指出远端目标（$g{=}212.5$）会出现性能反转（Band 2 上 23.50 劣于 Package SI 的 11.00），作者归因于 "highly non-linear parameter space across target configurations"。
- **(b) 方法约束**：算法 1 用**欧氏距离** $\|\boldsymbol\theta^{(k)}_{DE}-\boldsymbol\theta^{(i)}_{DE}\|_2>\delta$ 做 NMS，$\delta=0.1$；协方差在同一空间用 $K_{\text{NN}}=15$ 近邻经验估计，再 Cholesky。但 Table II 显示这 5 个参数的实际量级是：Young's modulus $\sim 10^5\text{–}10^7$（1.27E+5 ~ 5.01E+6）、Poisson $\sim 0.38\text{–}0.46$、elasticity damping $\sim 10^{-3}\text{–}10^{-2}$（5.12E-3 ~ 2.43E-2）、dyn. friction $\sim 0.25\text{–}0.98$、damping scale $\sim 0.71\text{–}1.00$。
- **推导后果**：未做 log/标准化的原始空间里，$\delta=0.1$ 在 Young's modulus 轴上比噪声还小（该轴跨度 $10^7$），在 damping 轴上却是量级级别的门槛。于是 ① NMS 的"5 个不同盆地"几乎只在 $E$ 轴上区分；② 经验协方差被 $E$ 一轴主导，其余 4 轴近似退化为奇异 → $\mathbf{L}$ 条件数爆炸，`Cholesky(Σ)` 数值不稳。复现时**必须**先对各参数做 log/标准化再算距离与协方差（论文未说明是否已做）。这条同时解释了为什么 $^{-c}$（去掉协方差）在 Band 1 上 std 高达 **±9.91 cm**——先验一旦退化成球，五路 solver 就在互相撞墙。

### P3 · 没有腕部 6 轴 FT ⇒ 整条管线退化为"纯几何标定"，在高阻尼带上结构性失效

- **(a) 失败模式**：§6 明确"无 FT 传感器即退化"；Package SI（纯几何损失）在 Band 1/2 的 All Targets 为 8.00 / 35.17 cm，且 Band 3 全 N/A。
- **(b) 方法约束**：$\mathcal{L}_{\text{force}}$ 直接需要 $\mathbf{f}^{\text{real}}_{\text{ee},t}$，$\mathcal{L}_{\text{work}}$ 需要 $\mathbf{f}\cdot\dot{\mathbf{x}}$；两者的真实侧数据全部来自腕部 FT（Aidin Robotics AFT200，1 kHz → 降采样 30 Hz）。几何侧则依赖 SAM 分割 + 外部 RGB-D 投影的 $10^3$ 点点云。
- **推导后果**：在只有 RGB-D 的移动平台（多数移动机械臂没有腕部 FT）上，你只剩 $\mathcal{L}_{\text{geom}}$。论文自己的论证链条是：弹性参数**视觉上不可辨识** → 纯几何欠定 → 所以必须加力/功。因此"把本文搬到无 FT 平台"不是性能下降，而是**方法前提被撤掉**：damping 方向不可辨识，辨识器会把误差塞进高阻尼带的参数里（正是 Table II 里 Package SI 在 Band 1/2 上 loss 2.4718 / 2.3267 相对本文 1.9785 / 2.1749 的差距来源）。

### P4 · 一步开环 MDP 把 30:1 的误差放大系数完全暴露给"夹持/拉拽点漂移"

- **(a) 失败模式**：§6 指出动作空间被裁到 $\Pi_\perp$ 内、无反馈；论文给出敏感度"1 cm pullback 偏差 → 最多 30 cm 落点偏差"。
- **(b) 方法约束**：$a=\mathbf{x}_{\text{proj}}\in\mathbb{R}^2$ 是**唯一**动作，松手即 `terminal state`；奖励 $R=5e^{-|y_p-g|}$ **只罚 $y$ 向偏差**，$z$ 向偏差不进 reward（只有发射失败罚 1）。
- **推导后果**：任何让"实际拉拽点 ≠ 指令拉拽点"的物理因素——橡皮筋在叉上左右错位（叉间距 27.5 cm，带子 8–10 mm 直径）、夹持点滑移、末端柔顺控制残差、不同带子横截面圆度差异——都会被 30× 放大且**没有闭环可纠正**。同时因为 reward 对 $z$ 不敏感，策略允许在竖直方向系统性偏，只要弹丸还落在靶面内（靶面 1 m × 1 m，靶心半径 20 cm）。部署验收时必须把"拉拽点重复精度"当作硬指标测，而不是只看落点均值。

---

**Status**：v0.1 · 基于 arXiv 全文（2607.23268v1）· §4 中所有 latency/VRAM/吞吐未报告项已标 `UNVERIFIED`；§8 无 repo 信号，pitfall 均为推导而非 issue 验证。

[← Back to Spatial Intelligence Handbook](./README.md)

[//]: # "<!-- source: https://arxiv.org/abs/2607.23268 -->"
