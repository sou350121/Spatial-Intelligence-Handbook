[//]: # "<!-- ontology-5axis
problem: navigation
representation: n/a
sensor: n/a
paradigm: learned
time: incremental
ref: ../../cheat-sheet/ontology.md §5
-->"

# 信任感知的多机器人序贯决策与 Rollout 规划 (Trust-Aware Sequential Decision Making and Rollout Planning for Resilient Multi-Robot Systems)

> **发布时间**：2026（arXiv:2608.25690）
> **论文 / 模型名**：Trust-Aware Sequential Decision Making and Rollout Planning for Resilient Multi-Robot Systems；文中提出的是 **Trust-Aware Sequential Planning Framework**（信任感知序贯规划框架），不是单一网络模型
> **核心定位**：在存在定位欺骗（localization spoofing）的在线多机器人路径/任务分配中，把“信任”从检测分数变成**构造可信规划状态**的算子，移除被判定为对抗的智能体，从而修复 rollout 的 planner-execution mismatch。

在线多机器人路由通常假设两点：规划器看到的状态可靠，且智能体会执行规划器假定的动作。定位欺骗会同时破坏这两点：被攻击智能体可以伪造位置吸引任务，却不提供服务，使规划模型与物理执行脱节。本文的结论是：仅做定位检测不够；必须把定位证据与执行行为证据融合，并用信任结果改写后续规划所用的智能体集合，rollout 才能恢复其相对 IA-RA 基策略的经验优势。

## X-Ray 开场

这篇论文解决的是：当多机器人路由系统里有智能体伪造定位、并且不执行被分配的服务时，集中式序贯规划器会基于一个“错误的系统模型”做决策，导致请求积压、取消和路由失稳。作者提出一个闭环信任感知框架：用真实 GPS 欺骗数据标定定位信任，用任务执行结果构造行为信任，把两者融合为 cooperative / suspect / adversarial 分类，并把 adversarial 智能体从后续规划状态中移除。对 spatial AI / 多机器人研究者而言，关键不是“又做了一个欺骗检测器”，而是指出 **model-based rollout 的前提是 planner-execution consistency**；信任必须进入规划状态构造，而不是停留在旁路告警。

## 📍 研究全景时间线

```text
[早期] 协作多机器人在线路由与稳定性
  - IA-RA / 即时分配 + 重分配
  - 假设所有智能体协作、状态可靠
        │
        ▼
[邻近工作] 非协作/故障智能体对路由的影响
  - 有界服务延迟、故障、拒绝服务
  - 定位欺骗可破坏重分配型策略
  - 但攻击模型多不考虑“监控感知”的距离约束
        │
        ▼
[邻近工作] 定位完整性/欺骗检测
  - 统计推断、传感器融合、学习式检测
  - 检测与下游规划通常分离
        │
        ▼
[邻近工作] Rollout / 近似动态规划
  - 用有限时域 Monte Carlo lookahead 改进基策略
  - 成本改进论证依赖“预测模型≈执行系统”
        │
        ▼
[本文 2026] 信任感知序贯规划 + 信任感知 rollout
  - 监控感知的距离约束欺骗模型
  - 分层二分匹配攻击：影响最大化 vs 可检测性
  - 定位信任 + 行为信任融合
  - 信任用于构造 trusted planning state / trusted active fleet
  - 恢复 rollout 在对抗环境下的经验优势
        │
        ▼
[本文局限]
  - 不允许 Sybil / 身份切换 / 监控器被攻破
  - 只考虑“不服务”或“完全协作”，未覆盖部分合规对抗
  - 永久移除，非可逆隔离
  - 稳定性与 rollout 改进均为经验结果，无一般解析保证
```

## 1 · 核心架构 / 方法总览

### 1.1 系统/组件对比表

| 模块 | 输入 | 输出 | 训练与推理差异 |
|---|---|---|---|
| 感知状态构造 | 上报位置 $\hat{\boldsymbol{\nu}}_t$、上报行程时间 $\hat{\boldsymbol{\tau}}_t$、未完成请求 $\bar{\mathcal{R}}_t$ | 感知状态 $\hat{x}_t$ | 不适用；在线运行 |
| 监控感知距离约束欺骗 | 真实位置 $\nu_t^a$、图距离、$d_{\max}$ | 上报位置 $\hat{\nu}_t^a$，满足 $d_{\mathcal{G}}(\nu_t^a,\hat{\nu}_t^a)\le d_{\max}$ | 无训练；每个 decision epoch 在线求解攻击匹配 |
| 分层目标选择与协调匹配 | outstanding requests、$\mathcal{R}_t^{\mathrm{cf}}$、分层距离 $\varepsilon_r(t)$、可行性边 | 对抗者—请求匹配 $x_{ar}(t)$ | 无训练；在线加权二分匹配 |
| 定位信任离线标定 | 真实 GPS 欺骗数据、信号特征 $s$、类别 $y$ | 类条件高斯、QDA 后验、类特定 Beta 分布 | **离线训练/标定**：估计 $\{\varpi_k,\mu_k,\Sigma_k\}$ 与 Beta 参数；在线只查用/采样/聚合 |
| 在线定位信任 | 归一化定位偏差 $\Delta_{i,t}$、标定后的协作/对抗 Beta 矩 | 定位信任观测 $z_{i,t}^{\mathrm{loc}}$、滑动窗口均值、局部类别 $\chi_i^{\mathrm{loc}}(t)$ | 无在线训练；在线插值与阈值分类 |
| 行为信任 | 请求分配历史 $\mathcal{H}_r$、pickup / expiration / churn 事件 | Beta 参数 $\alpha_i^{\mathrm{beh}},\beta_i^{\mathrm{beh}}$、局部类别 $\chi_i^{\mathrm{beh}}(t)$ | 无训练；在线事件驱动更新 |
| 信任融合与分类 | $\chi_i^{\mathrm{loc}}(t)$、$\chi_i^{\mathrm{beh}}(t)$ | 融合类别 $\chi_i(t)\in\{\mathsf{C},\mathsf{S},\mathsf{A}\}$ | 不适用；在线规则融合 |
| 可信规划状态 / 可信活跃编队 | $\hat{x}_t$、$\boldsymbol{\chi}_t$、$\mathcal{L}_t$ | $\tilde{x}_t$、$\mathcal{L}_{t^+}$、$\hat{x}_{t^+}$ | 不适用；在线过滤 |
| IA-RA 基策略 | $\hat{x}_{t^+}$、eligible agents $\mathcal{E}_{t^+}$、未取货请求 | 最小成本二分匹配分配 | 无训练；在线求解匹配 |
| One-at-a-time rollout | $\hat{x}_{t^+}$、基策略 $\pi^{\mathrm{IA\text{-}RA}}$、采样需求场景、$H,M$ | $\hat{Q}_H$、信任感知 rollout 指令 $u_t^{\mathrm{TA\text{-}roll}}$ | 无训练；推理时在线 Monte Carlo lookahead |

### 1.2 关键机制

核心机制不是“检测到攻击再报警”，而是三步闭环：

1. **定位信任**：用真实 GPS 欺骗数据标定 cooperative 与 spoofing 的置信分布，再根据归一化定位偏差 $\Delta_{i,t}$ 在协作分布与最隐蔽攻击分布之间插值。
2. **行为信任**：不看位置本身，而看请求最终是成功 pickup、过期，还是发生了有害的 reassignment churn；按请求完整分配历史归因。
3. **信任进入规划**：融合分类为 adversarial 的智能体从 $\mathcal{L}_t$ 中移除，得到 $\mathcal{L}_{t^+}$ 和 $\hat{x}_{t^+}$；rollout 只在这个可信状态上做 lookahead。

**⚡ Eureka Moment：信任最有用的地方不是给出一个检测分数，而是改写规划器所看到的“系统中有哪些可用智能体”——只有移除不可靠智能体，rollout 的模拟轨迹才重新与物理执行对齐。**

### 1.3 信息流 / 架构图

```text
真实系统 x_t ──执行──> 请求结果 / pickup / expiration / churn
   │                         │
   │ 定位欺骗报告             ├──> 行为信任 Beta 更新
   ▼                         │
感知状态 xhat_t ──> 定位信任观测 ──> 局部类别
   │                         │
   │                         ├──> 融合 χ_i(t) ∈ {C,S,A}
   │                         │
   └──> 可信过滤 F(xhat_t, χ_t) ──> 可信规划状态 xhat_{t+}
                                   │
                                   ├──> IA-RA 基策略
                                   └──> one-at-a-time rollout
                                           │
                                           ▼
                                   指令 u_t^{TA-roll}
                                           │
                                           ▼
                                   物理执行 u_t^{exec} ──> x_{t+1}
```

## 2 · 数学核心

📌 **Napkin Formula**：先把信任写成规划状态算子，再在过滤后的状态上做 rollout：

$$
\tilde{x}_t=\mathcal{F}\left(\hat{x}_t,\boldsymbol{\chi}_t\right),\qquad
u_t=\pi_t\left(\tilde{x}_t\right),\qquad
u_t^{\mathrm{TA\text{-}roll}}=\operatorname{Rollout}\left(\pi^{\mathrm{IA\text{-}RA}},\hat{x}_{t^+},H,M\right)
$$

本质上一句话：**信任不是加在奖励上的惩罚项，而是把“不可靠智能体”从规划状态里删掉的过滤器。**

### 2.1 真实状态 vs 感知状态

目标：显式区分“规划器看到的状态”和“物理执行的状态”。

论文定义真实状态与感知状态：

$$
x_t=\left(\boldsymbol{\nu}_t,\boldsymbol{\tau}_t,\bar{\mathcal{R}}_t\right),
\qquad
\hat{x}_t=\left(\hat{\boldsymbol{\nu}}_t,\hat{\boldsymbol{\tau}}_t,\bar{\mathcal{R}}_t\right)
$$

其中 $\boldsymbol{\nu}_t$ 是真实位置，$\hat{\boldsymbol{\nu}}_t$ 是上报位置，$\boldsymbol{\tau}_t$ 是剩余行程时间，$\bar{\mathcal{R}}_t$ 是未完成请求集合。协作智能体满足 $\hat{\nu}_t^i=\nu_t^i$，对抗智能体可满足 $\hat{\nu}_t^a\neq \nu_t^a$。

规划器基于 $\hat{x}_t$ 计算指令 $u_t=\pi_t(\hat{x}_t)$，但真实系统按实际执行动作 $u_t^{\mathrm{exec}}$ 演化：

$$
x_{t+1}=f\left(x_t,u_t^{\mathrm{exec}},\eta_t,\boldsymbol{\rho}_t,\boldsymbol{\delta}_t\right)
$$

其中 $\eta_t$ 是新请求数量，$\boldsymbol{\rho}_t,\boldsymbol{\delta}_t$ 是 pickup / drop-off 位置。直觉：**如果 $u_t^{\mathrm{exec}}\neq u_t$，或者 $\hat{x}_t$ 被伪造，那么规划器内部模型与真实系统就不一致。**

### 2.2 监控感知的距离约束欺骗

目标：刻画攻击者的“影响—可检测性”权衡。

论文限制对抗者上报位置位于真实位置的图邻域内：

$$
\hat{\nu}_t^a\in\mathcal{B}_t^a(d_{\max})
\quad\Longleftrightarrow\quad
d_{\mathcal{G}}\left(\nu_t^a,\hat{\nu}_t^a\right)\le d_{\max}
$$

$d_{\max}$ 越小，攻击者越难把位置伪装到远处请求的 pickup 点，定位偏差也越小；$d_{\max}\ge D(\mathcal{G})$ 时退化为无约束欺骗。

对抗团队用分层二分匹配选择目标。对每个可被协作智能体服务的请求 $r\in\mathcal{R}_t^{\mathrm{cf}}$，定义协作接近度：

$$
\varepsilon_r(t)=\min_{c\in\mathcal{C}_t}d_{\mathcal{G}}\left(\nu_t^c,\rho_r\right)
$$

按 $\varepsilon_r(t)$ 排序得到层级 $\alpha_r(t)$。匹配目标按字典序：

$$
\operatorname{lexmin}_{x_{ar}(t)}
\left(
-\sum_{a,r}x_{ar}(t),\ 
\sum_{a,r}\alpha_r(t)x_{ar}(t),\ 
\sum_{a,r}d_{\mathcal{G}}\left(\nu_t^a,\rho_r\right)x_{ar}(t)
\right)
$$

约束为每个对抗者至多匹配一个请求、每个请求至多被一个对抗者匹配，且只允许 $d_{\mathcal{G}}(\nu_t^a,\rho_r)\le d_{\max}$ 的边。直觉：**先最大化可干扰请求数，再优先干扰“协作智能体马上就能服务”的请求，最后才最小化定位位移以降低暴露。**

### 2.3 定位信任

目标：把定位偏差转成连续的信任观测。

归一化偏差：

$$
\Delta_{i,t}=\frac{d_{\mathcal{G}}\left(\nu_t^{i,\mathrm{ref}},\hat{\nu}_t^i\right)}{D(\mathcal{G})}\in[0,1]
$$

其中 $\nu_t^{i,\mathrm{ref}}$ 是可信/独立验证的定位参考。论文用协作分布与最隐蔽攻击分布的两个端点插值：

$$
\mu_{i,t}^{\mathrm{loc}}=\left(\mu_l-\mu_a\right)\left(1-\Delta_{i,t}\right)+\mu_a
$$

$$
v_{i,t}^{\mathrm{loc}}=\left(v_l-v_a\right)\left(1-\Delta_{i,t}\right)+v_a
$$

再用矩匹配得到 Beta 参数：

$$
\alpha_{i,t}^{\mathrm{loc}}
=
\mu_{i,t}^{\mathrm{loc}}
\left[
\frac{\mu_{i,t}^{\mathrm{loc}}\left(1-\mu_{i,t}^{\mathrm{loc}}\right)}{v_{i,t}^{\mathrm{loc}}}-1
\right]
$$

$$
\beta_{i,t}^{\mathrm{loc}}
=
\left(1-\mu_{i,t}^{\mathrm{loc}}\right)
\left[
\frac{\mu_{i,t}^{\mathrm{loc}}\left(1-\mu_{i,t}^{\mathrm{loc}}\right)}{v_{i,t}^{\mathrm{loc}}}-1
\right]
$$

直觉：$\Delta=0$ 时接近协作分布；$\Delta$ 增大时分布向攻击分布移动。监控器对滑动窗口内观测取均值后，与 $\kappa_{\mathrm{adv}}^{\mathrm{loc}}$、$\kappa_{\mathrm{coop}}^{\mathrm{loc}}$ 比较。

### 2.4 行为信任与融合

目标：当定位欺骗很隐蔽、定位证据不足时，用任务执行结果补足证据。

请求 $r$ 的分配历史为：

$$
\mathcal{H}_r=\left\{\left(i_m,t_{\mathrm{assign}}^m,\hat{t}_{\mathrm{pickup}}^m,t_{\mathrm{unassign}}^m\right)\right\}_{m=1}^{M_r}
$$

成功 pickup 给服务智能体增加 $\alpha_i^{\mathrm{beh}}\leftarrow\alpha_i^{\mathrm{beh}}+w_{\mathrm{pick}}$；请求过期给最后分配者增加 $\beta_{i_{\mathrm{last}}}^{\mathrm{beh}}\leftarrow\beta_{i_{\mathrm{last}}}^{\mathrm{beh}}+w_{\mathrm{exp}}$；对“预计 pickup 时间早于请求终止时间但没有完成服务”的智能体集合 $\mathcal{Q}_r$，增加 churn 惩罚 $\beta_i^{\mathrm{beh}}\leftarrow\beta_i^{\mathrm{beh}}+w_{\mathrm{churn}}$。后验均值：

$$
\bar{z}_i^{\mathrm{beh}}(t)=\frac{\alpha_i^{\mathrm{beh}}(t)}{\alpha_i^{\mathrm{beh}}(t)+\beta_i^{\mathrm{beh}}(t)}
$$

融合规则为：

$$
\chi_i(t)=
\begin{cases}
\mathsf{A}, & \chi_i^{\mathrm{loc}}(t)=\mathsf{A}\ \lor\ \chi_i^{\mathrm{beh}}(t)=\mathsf{A}\\
\mathsf{C}, & \chi_i^{\mathrm{loc}}(t)=\mathsf{C}\ \land\ \chi_i^{\mathrm{beh}}(t)=\mathsf{C}\\
\mathsf{S}, & \text{otherwise}
\end{cases}
$$

直觉：**任一分支给出强对抗证据即可移除；要判为 cooperative 必须两分支都同意；不确定就保持 suspect。**

### 2.5 信任感知 rollout

目标：只在可信活跃编队上做有限时域 lookahead。

过滤后活跃编队：

$$
\mathcal{L}_{t^+}=\mathcal{L}_t\setminus\left\{i\in\mathcal{L}_t:\chi_i(t)=\mathsf{A}\right\}
$$

可信规划状态为 $\hat{x}_{t^+}=\hat{x}_t|_{\mathcal{L}_{t^+}}$。对第 $m$ 个需求场景，rollout 从当前候选动作 $u_t$ 开始，后续阶段使用 IA-RA：

$$
u_{t+h}^m=\pi^{\mathrm{IA\text{-}RA}}\left(\hat{x}_{t+h}^m\right),\qquad h=1,\ldots,H-1
$$

有限时域成本与 Monte Carlo 估计：

$$
J_H^m\left(\hat{x}_{t^+},u_t\right)
=
\sum_{h=0}^{H-1}g_{t+h}\left(\hat{x}_{t+h}^m,u_{t+h}^m,\eta_{t+h}^m,\boldsymbol{\rho}_{t+h}^m,\boldsymbol{\delta}_{t+h}^m\right)
+g_T\left(\hat{x}_{t+H}^m\right)
$$

$$
\widehat{Q}_H\left(\hat{x}_{t^+},u_t\right)=\frac{1}{M}\sum_{m=1}^M J_H^m\left(\hat{x}_{t^+},u_t\right)
$$

one-at-a-time rollout 对每个保留智能体逐步选动作：

$$
a_i^*=\underset{a_i\in\mathcal{U}_i(\hat{x}_{t^+})}{\arg\min}\ \widehat{Q}_H\left(\hat{x}_{t^+},u_t^{[i]}(a_i)\right)
$$

直觉：**rollout 仍然假设 $\mathcal{L}_{t^+}$ 中每个智能体都会执行命令；所以只要还有未检测出的对抗者留在 $\mathcal{L}_{t^+}$，模拟轨迹就可能继续偏离真实执行。**

## 3 · 带数字走一遍（玩具例子，非论文实验数字）

> 以下用极小图说明机制方向；数字是玩具设定，不声称对应论文中的任何实验结果。

设图直径 $D(\mathcal{G})=10$，当前有一个对抗智能体 $a$，真实位置在某节点。请求 $r$ 的 pickup 点距 $a$ 的图距离为 $2$，距某个协作智能体为 $0$。若攻击半径 $d_{\max}=2$，则 $d_{\mathcal{G}}(\nu_t^a,\rho_r)=2\le d_{\max}$，边可行；若 $d_{\max}=1$，则不可行，攻击者不能把位置直接报成 pickup 点。

假设协作定位信任 Beta 分布均值为 $\mu_l=0.8$，最隐蔽攻击分布均值为 $\mu_a=0.4$。当 $a$ 上报 pickup 点，归一化偏差为：

$$
\Delta=\frac{2}{10}=0.2
$$

插值后的定位信任均值为：

$$
\mu^{\mathrm{loc}}=(0.8-0.4)(1-0.2)+0.4=0.72
$$

直觉：攻击者只“移动”了全图直径的 $20\%$，定位信任从 $0.8$ 降到 $0.72$，仍然接近协作分布；如果 $d_{\max}=2$ 且图直径更大，$\Delta$ 更小，定位分支更难检出。这就是 influence-detectability trade-off。

再设该请求被分配给 $a$，但 $a$ 不服务，请求最终过期。行为信任初始 $\alpha=\beta=1$，按论文权重 $w_{\mathrm{exp}}=0.25$，一次过期后：

$$
\alpha=1,\qquad \beta=1.25,\qquad
\bar{z}^{\mathrm{beh}}=\frac{1}{1+1.25}=0.444
$$

这只是单次事件；论文要求累计足够行为证据和足够后验置信才判为 adversarial。玩具例子的重点不是“立刻检出”，而是：**定位偏差很小、定位分支犹豫时，过期与 churn 会持续给行为分支积累负证据。**

## 4 · 工程视角

- **延迟 / 吞吐 / 硬件**：论文未报告 wall-clock latency、FPS、VRAM、吞吐或具体硬件型号。论文报告的是仿真设置，不是真机部署性能；任何“可跑多少 Hz”的数字都应标 `UNVERIFIED`，不能从本文推出。
- **计算结构**：one-at-a-time rollout 的在线开销来自 $N_{t^+}$ 个保留智能体 × 每个智能体的候选动作数 × $M$ 个 Monte Carlo 场景 × 时域 $H$，每个场景内部还要用 IA-RA 做匹配。论文未给出计算复杂度公式或实测耗时，这里只是由算法 3 的结构推导出的开销形状。
- **仿真节拍**：每个仿真时间步对应 `1 minute`；每次实验跑 `2880` 时间步，对应两天；结果对 `100` 个独立需求实现取平均。
- **规划深度配置**：名义 rollout 配置为 $H=10,M=100$；另评估 $(H,M)=(20,200)$ 与 $(H,M)=(30,300)$。这说明计算预算与恢复能力直接耦合：短时域可能即使检测成功也压不住已经积累的取消量。
- **监控窗口**：定位信任使用 $W_{\mathrm{loc}}=67$ 时间步滑动窗口；行为信任只在请求终端事件后更新。因此检测延迟不只来自阈值，也来自窗口填充和“必须等请求终止才能归因”的事件驱动结构。
- **移除的容量代价**：误报会把协作智能体永久移出 $\mathcal{L}_{t^+}$，减少可用运力；系统接近最小稳定编队时，这种容量损失可能比攻击本身更致命。这是典型的“检测灵敏度 vs 编队容量”trade-off。
- **部署前提**：定位信任的 $\Delta_{i,t}$ 需要一个独立于上报位置的参考；仿真里用真实位置作参考，部署时必须由独立定位完整性机制、冗余传感或可信来源提供。论文未报告该外部参考的工程延迟和可用性。

## 5 · 数据与评测

### 5.1 数据组成

论文使用两类数据：

1. **San Francisco taxicab dataset [19]**：用于估计请求到达分布 $p_\eta$、pickup 位置分布 $p_\rho$、drop-off 位置分布 $p_\delta$，沿用 [14] 的需求估计过程，用经验相对频率估计。
2. **两组 real-world GPS spoofing datasets**：
   - 第一组约 `158,000` 条 nominal 与 spoofed observations，来自 autonomous aerial vehicle，包含不同隐蔽程度的攻击 [62]。
   - 第二组约 `62,000` 条 nominal observations 与 `6,900` 条 adversarial observations，来自 autonomous ground vehicles，覆盖多种环境与欺骗条件 [61]。

论文未给出 GPS 数据集的专有名称，只以 [61]、[62] 指代；不要替换成其他公开数据集名。

### 5.2 仿真环境与实验设置

- 路网：以 San Francisco financial district 为中心、半径 `1500 m` 的区域；图包含 `1026` 个 intersections、`2300` 条 directed road segments。
- 仿真长度：除非另述，`2880` time steps，对应 two simulated days；结果对 `100` 个独立需求实现取平均。
- 协作编队：除非另述，$|\mathcal{C}_0|=35$，对应 [14] 中考虑的 stable cooperative fleet configuration。
- 对抗编队：通过 $|\mathcal{A}_0|$ 或初始对抗比例 $F_0=|\mathcal{A}_0|/(|\mathcal{C}_0|+|\mathcal{A}_0|)$ 变化；论文报告“一个对抗智能体即可使名义稳定编队失稳”。
- 欺骗半径：除非另述，$d_{\max}\in\{0.1D(\mathcal{G}),0.5D(\mathcal{G})\}$。
- 监控参数：$\kappa_{\mathrm{adv}}^{\mathrm{loc}}=0.6729$，$\kappa_{\mathrm{coop}}^{\mathrm{loc}}=0.7629$；$W_{\mathrm{loc}}=67$。行为信任初始化 $\alpha_i^{\mathrm{beh}}(0)=\beta_i^{\mathrm{beh}}(0)=1$，$w_{\mathrm{pick}}=w_{\mathrm{exp}}=w_{\mathrm{churn}}=0.25$，$\theta_{\mathrm{adv}}^{\mathrm{beh}}=0.1$，$\theta_{\mathrm{coop}}^{\mathrm{beh}}=0.6$，$\gamma_{\min}^{\mathrm{beh}}=0.6$。
- Rollout：名义 $H=10,M=100$；另评估 $(H,M)=(20,200)$、$(H,M)=(30,300)$；候选当前动作使用相同采样需求场景比较。
- 高容量实验：额外使用 `49` 个 cooperative agents、一个 adversarial agent、$H=30$。

### 5.3 评测指标

监控侧指标：detected adversaries 数、remaining active adversaries 数、cooperative-agent false positives 数、adversarial detection time。路由侧指标：outstanding requests 数、cumulative canceled requests 数、stage cost $g_t=|\bar{\mathcal{R}}_t|+|\mathcal{R}_{0:t}^{\mathrm{can}}|$。

### 5.4 结论性观察（不补造数字）

论文没有给出可逐项复述的单一检测率或路由成本数值；以下均为文中定性结论：

- 无监控时，不同对抗规模与欺骗半径下 policy cost 持续增长，符合失稳；距离约束不能消除路由层影响。
- 定位信任能区分较大的欺骗偏差；但增大隐蔽性会缩小与协作分布的间隔。
- localization-only、behavioral-only、fused monitor 的消融表明两者互补；fused monitor 在评估配置中给出最低 routing cost 与最少 remaining active adversaries，同时保持低 cooperative false-positive；文中称 behavior-only monitor 在报告的消融中产生 no cooperative false positives。
- 未监控 rollout 会让未检测对抗者继续被当作协作资源，导致 backlog 和 cancellations 积累；监控移除后，trust-aware rollout 可恢复，但短时域 $H=10$ 可能仍不稳定；更长时域和额外协作容量下，trust-aware rollout 可优于 monitored IA-RA。
- 由于 $g_t$ 包含累计取消项，早期检测延迟造成的取消会在移除后继续留在成本中；因此“当前 backlog 已恢复”不等于“总成本已恢复”。

## 6 · 能力与失败模式

### 6.1 能做

- 在在线 pickup-and-delivery 路由中，同时建模“位置信息被伪造”和“服务动作不被执行”两类 planner-execution mismatch。
- 用真实 GPS 欺骗数据标定定位信任，使定位证据随偏差连续变化，而不是二值规则。
- 用请求分配历史做行为归因，覆盖 pickup、expiration 和 harmful reassignment churn。
- 将定位与行为证据融合为三态分类，并显式保留 suspect，避免证据不足时强行二分类。
- 把 adversarial 分类转化为规划状态过滤，使 rollout 的 lookahead 只覆盖可信活跃编队。
- 在经验上展示：未检测对抗者可使 rollout 失去相对 IA-RA 的优势；移除后，在足够时域与协作容量下可恢复。

### 6.2 不能做 / 失败模式

- **不能处理 Sybil、身份切换、监控器被攻破、额外状态变量被篡改**：论文明确不覆盖这些攻击面。
- **不能处理“部分合规”对抗者**：当前对抗者要么不服务请求，要么按协作模型执行；策略性混合成功与失败来操纵行为信任的对手未覆盖。
- **不能保证检测后立刻恢复**：检测有延迟；移除后，此前积累的 backlog 和 cancellations 仍在成本中；短时域 rollout 可能仍不稳定。
- **不能保证 rollout 在每个决策 epoch 都优于基策略**：论文只主张恢复经验优势，且依赖时域、Monte Carlo 场景数和剩余协作容量。
- **不能把非对抗性故障与对抗行为可靠区分**：拥塞、硬件故障、通信丢失也可能导致过期和 churn；当前行为归因规则会把这些结果计入负证据。
- **不能在缺少独立定位参考时维持定位信任分支**：部署中若没有可靠参考，$\Delta_{i,t}$ 无法可靠构造，定位证据会退化，检测更依赖较慢的行为证据。
- **误报移除会降低编队容量**：永久移除协作智能体会减少服务能力，尤其在接近最小稳定编队时可能直接导致路由恶化。
- **分布偏移下标定可能失效**：GPS 欺骗数据标定的 Beta 分布可能随传感硬件、环境、地区或未见攻击策略变化。

### 隐含假设 (Hidden Assumptions)

1. **存在独立于上报位置的定位完整性参考**：仿真中 $\nu_t^{i,\mathrm{ref}}=\nu_t^i$，但真实部署需要独立机制；如果该参考本身被欺骗或不准确，定位信任分支的输入假设被破坏。
2. **身份不可变**：对抗者不能创建 Sybil 身份或切换身份；因此“移除一个智能体”等价于永久移除一个物理资源。
3. **行为归因可重建**：监控器能可靠保存请求的完整分配历史，并观察到 pickup / expiration / churn 终端事件；通信丢包或记录缺失会破坏 $\mathcal{H}_r$。
4. **对抗者不服务被分配请求**：行为负证据的核心来源是“吸引任务但不执行”；若对手策略性完成一部分任务，行为信任的区分边界会变模糊。
5. **集中式监控与路由服务器可信**：论文假设监控器和路由服务器未被攻破，信任分类在中心侧完成。
6. **Beta 标定可迁移**：从特定 GPS 欺骗数据集估计的协作/攻击分布，被用于在线定位信任插值；跨硬件、跨环境时需要重标定或在线适应。
7. **Monte Carlo 场景共享不改变动作排序**：rollout 对每个决策 epoch 的候选动作使用相同采样需求场景以降低方差，但这仍是有限样本近似，不保证精确 cost-to-go。

## 7 · 与相关工作对比

| 方向 / 方法 | 是否建模信息伪造 | 是否利用执行行为 | 是否改写规划状态 | 对 rollout 一致性的处理 | 主要局限 |
|---|---|---|---|---|---|
| 协作 IA-RA / 稳定路由分析 | 否 | 否 | 否 | 默认模型一致 | 假设智能体协作、状态可靠 |
| 有界服务延迟 / 故障路由 | 部分：执行失败 | 否 | 否 | 不涉及 | 不处理分配前的状态信息操纵 |
| 定位欺骗 / 定位完整性检测 | 是 | 否 | 通常否 | 检测与规划分离 | 隐蔽攻击下定位证据不足 |
| 传统 rollout / 近似动态规划 | 否 | 否 | 否 | 依赖预测模型≈执行系统 | 未考虑被攻陷智能体使模型失真 |
| 本文威胁模型（monitor-aware spoofing） | 是，且距离约束 | 否 | 否 | 用于压力测试 | 不允许 Sybil、部分合规等 |
| 本文信任感知序贯规划 | 是 | 是 | **是** | 移除 adversarial 后恢复一致性 | 永久移除、经验结果、需外部定位参考 |

**面试 Tip**：如果被问“这和普通欺骗检测器有什么区别”，不要答“我们融合了两个特征所以更准”。要答：**本文把信任作为规划状态构造算子 $\mathcal{F}$，直接改变 rollout 的 active fleet；它解决的是 planner-execution mismatch，而不是只输出一个 attack label。** 再补一句：定位证据负责早发现大偏差，行为证据负责补足隐蔽偏差，但移除后的恢复仍受检测延迟、时域长度和协作容量限制。

## 8 · GitHub-validated pitfalls（atlas 联动，2026-12-29）

论文全文未出现 `github.com` 链接，也没有给出官方 repo、commit hash 或 issue 编号。因此本节不能引用社区 issue 流；以下 pitfall 由 §6 的失败模式与论文方法约束推导，**未经 issue 验证**。

1. **接近最小稳定编队时，误报移除会被永久放大**  
   机制来源：§6 的“永久移除”与“误报降低容量”；论文使用 `35` 个 cooperative agents 作为 stable cooperative fleet configuration，并指出一个对抗智能体即可使 IA-RA 失稳。派生风险：定位阈值或行为阈值偏激进时，一个协作智能体被误判为 $\mathsf{A}$ 后会满足 $\chi_i(t)=\mathsf{A}\Rightarrow i\notin\mathcal{L}_{t'},\forall t'>t$，运力不可逆下降；在接近容量边界时，移除造成的服务损失可能超过被移除攻击者的收益。

2. **短 rollout 时域下，检测成功也不等于路由恢复**  
   机制来源：§6 的“短时域可能仍不稳定”与 §2.5 的有限时域 Monte Carlo rollout；论文明确报告 $H=10$ 时即使有监控，cancellations 仍可能继续积累，而更长时域可稳定。派生风险：如果工程部署为了算力把 $H$ 压到很短，即使 monitor 已经移除全部对抗者，rollout 仍可能无法清掉检测窗口内积累的 backlog；并且因为 $g_t$ 含累计取消项，早期损害会在成本中持续可见。

3. **非对抗性拥塞/硬件故障会被行为分支当成 churn 证据**  
   机制来源：§6 的“行为归因不能唯一识别服务失败原因”与行为规则 $\beta_i^{\mathrm{beh}}\leftarrow\beta_i^{\mathrm{beh}}+w_{\mathrm{churn}}$；论文在 §IX-B 明确承认 congestion、hardware faults、communication loss 可能产生相似结果。派生风险：在通信丢包或局部拥塞场景中，行为信任会把这些非对抗失败累计到智能体账上；由于移除是永久且不可逆的，一次环境扰动可能被固化为对协作智能体的错误清除。

4. **缺少独立定位参考时，定位分支会退化为“等行为事件”**  
   机制来源：§6 的隐含假设“$\Delta_{i,t}$ 需要独立参考”与在线定位信任公式；仿真中可用真实位置作参考，但部署中若没有独立完整性机制，$\Delta_{i,t}$ 无法可靠计算，定位证据只能保持 suspect 或缺失。派生风险：监控器将主要依赖请求终端后的行为证据，检测延迟至少增加一个请求生命周期；在请求快速过期或高负载时，planner-execution mismatch 会在检测前持续放大。

---

[← Back to navigation README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文 · 未在真机复现的数字标 `UNVERIFIED`

[//]: # "<!-- source: https://arxiv.org/abs/2608.25690 -->"
