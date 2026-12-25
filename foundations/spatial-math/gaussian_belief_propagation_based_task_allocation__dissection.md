[//]: # "<!-- ontology-5axis
problem: navigation
representation: n/a
sensor: n/a
paradigm: hybrid
time: filter-streaming
ref: ../../cheat-sheet/ontology.md §5
-->"

# 高斯信念传播驱动的多机器人任务分配 (Gaussian Belief Propagation-based Task Allocation, GBPTA)

> **发布时间**：2026-12-23（arXiv:2612.39551v1）  
> **论文 / 模型名**：Gaussian Belief Propagation-based Task Allocation (GBPTA)  
> **核心定位**：把 one-to-one multi-robot task allocation 写成连续可微的 GBP 因子图，在噪声状态估计下做 fully distributed 分配，并与碰撞避免/轨迹规划耦合；相比分布式 Hungarian / CBBA / DANCeRS 更接近 centralized 最优。  
> **Ontology**：problem=navigation · representation=n/a · sensor=n/a · paradigm=hybrid · time=filter-streaming

多机器人系统在真实环境里最难的不是“算一个分配”，而是**在状态估计有噪声、通信受限、任务动态变化时，仍然分布式地做 one-to-one 分配**。GBPTA 的结论是：把 task utility、regret、mutual exclusion、assignment 和 convergence 全部塞进同一个 GBP 因子图，就能在分配的同时做状态估计与轨迹规划，并在 PE/MRPD 两类任务上达到接近 centralized 的效果。

## X-Ray 开场

GBPTA 解决的是**分布式 one-to-one MRTA 在不确定观测下缺少统一推理框架**的问题：传统 Hungarian 是 centralized，CBBA 需要全局 Winning Bids List，DANCeRS 不强制 one-to-one。  
它提出一个**端到端可微 GBP 因子图**，用五个因子把任务成本、后悔值、任务冲突、分配信念和收敛性连在一起，再用阈值把连续信念还原成离散分配。  
对 spatial AI 研究者来说，这意味着：**组合分配不必外挂离散求解器，可以像 SLAM/规划一样作为 Gaussian factor graph 的一部分做消息传递**。

## 📍 研究全景时间线

```text
1955 Hungarian
  └─ 2009 CBBA
      └─ 2011 ADMM
          └─ 2017 Distributed Hungarian
              └─ 2022 FutureMapping 2 (GBP) / GBPPlanner
                  └─ 2023 Robot Web
                      └─ 2024 GBP exploration + consensus
                          └─ 2026 DANCeRS
                              └─ 2026 GBPTA (本文)
```

**本文位置**：首次把 one-to-one assignment 的五个因子统一进连续 GBP 因子图，并与 state estimation / collision-free planning 同图求解。  
**本文局限**：GBP 无一般 loopy 收敛保证；one-to-one 仍靠阈值 τ + 收敛判据 ε 软约束；p/β/τ/ε 需要调；通信退化只实测到 30% drop、5–15 s delay 量级。

## 1 · 核心架构 / 方法总览

### 1.1 系统 / 组件对比表

| 组件 / 因子 | 输入 → 输出 | 作用 | 训练 / 推理差异 |
|---|---|---|---|
| 任务评估因子 \(f_t^&#123;ci&#125;(c_t^i)\) | 观测 \(z_t^&#123;ci&#125;\)、成本向量 \(c_t^i\) → 残差 | 把机器人对任务状态的观测建模为 Gaussian likelihood | 无训练；在线推理 |
| 后悔评估因子 \(f_t^&#123;ri&#125;(r_t^i)\) | 成本 \(c_t^i\) → 后悔向量 \(r_t^i\) | 计算 opportunity cost，避免只看当前最低成本 | 无训练；在线推理 |
| 任务碰撞避免因子 \(f_t^&#123;ij&#125;(c^i,c^j,r^i,r^j)\) | 两机器人效用 → \(\pi,\kappa,w\)、惩罚项 | 用 softmin + cosine 匹配分数惩罚“抢同一个任务” | 无训练；在线推理 |
| 分配因子 \(f_t^&#123;ai&#125;(c_t^i,a_t^i)\) | 成本 \(c_t^i\)、信念 \(a_t^i\) → \(h_a=\psi(c_t^i)-a_t^i\) | 把连续信念拉向 softmin 目标；阈值 τ 得离散 \(s_t^i\) | 无训练；在线推理 |
| 收敛因子 \(f_t^&#123;v,ij&#125;(a_t^i,a_t^j)\) | 两机器人信念、冲突变量 \(v_t^&#123;ij&#125;\) → \(h_v=-v+(a^i)^\top a^j\) | 推动分配向量正交、判定全局收敛 | 无训练；在线推理 |
| GBP 分布式求解器 | 因子图 → 线性化消息 / belief | 局部消息传递、迭代更新 \(a_t^i\) | 无训练；迭代优化 |
| PE / MRPD 应用层因子 | 位姿、任务、观测、障碍 → 运动/测量/规划/避障 | 把分配嵌入 SE(2) 状态估计与轨迹规划 | 无训练；在线推理 |

### 1.2 关键机制

**⚡ Eureka Moment：离散 one-to-one 分配不必用外部 Hungarian/auction 求解器；把 cost、regret、mutual exclusion、assignment、convergence 全部写成连续可微因子，在同一个 GBP 图中与状态估计/规划联合推理，再用阈值还原离散分配。**

核心设计不是“先分配再规划”，而是：

1. 每个机器人维护连续分配信念 \(a_t^i\in[0,1]^&#123;N_q&#125;\)；
2. 用 softmin 把成本变成概率偏好 \(\psi(c_t^i)\)；
3. 用 pairwise collision factor 做局部互斥；
4. 用 convergence factor 检查 \(\|a_t^i\|\) 之间的重叠是否降到 \(\epsilon\) 以下；
5. 最后 \(s_&#123;ij&#125;=1\) 当 \(a_&#123;ij&#125;>\tau\)。

### 1.3 信息流 ASCII

```text
Robot i observations
        │
        ▼
  c_t^i (task cost) ─────┐
        │                │
        ▼                ▼
 [task eval f^ci]   [regret eval f^ri]
        │                │
        └───────┬────────┘
                ▼
   [task collision f^ij] <──── π_t^i, κ_t^{ij} ────> neighbor j
                │
                ▼
   [assignment f^ai] ──> a_t^i ──> s_t^i = 1[a_t^i > τ]
                │
                ▼
   [convergence f^v,ij] ──> v_t^{ij} ≤ ε ?
                │ yes
                ▼
   planning / avoidance factors ──> collision-free trajectory
```

## 2 · 数学核心

📌 **Napkin Formula**：

\[
\boxed&#123;
\min_&#123;\&#123;a_t^i\&#125;&#125;\sum_f \|z_f-h_f(a)\|_&#123;\Omega_f&#125;^2,
\qquad
s_&#123;ij&#125;=\mathbf&#123;1&#125;[a_&#123;ij&#125;>\tau],
\qquad
\min_&#123;\&#123;s_t^i\&#125;&#125;\sum_i (c_t^i)^\top s_t^i
&#125;
\]

直觉：**把离散分配松弛成连续信念 \(a\)，用 GBP 最小化因子残差，再阈值化回离散 \(s\)**。

### 2.1 原始分配目标

\[
\min_&#123;\&#123;s_t^i\&#125;&#125; \sum_&#123;i=1&#125;^&#123;N_p&#125; (c_t^i)^\top s_t^i
\]

约束：

\[
\sum_&#123;j=1&#125;^&#123;N_q&#125;s_&#123;ij&#125;\le 1,\quad
\sum_&#123;i=1&#125;^&#123;N_p&#125;s_&#123;ij&#125;\le 1,\quad
s_&#123;ij&#125;\in\&#123;0,1\&#125;.
\]

变量说明：\(N_p\) 机器人，\(N_q\) 任务，\(c_t^i\in\mathbb&#123;R&#125;^&#123;N_q&#125;\) 是机器人 \(i\) 对任务的成本向量，\(s_t^i\in\&#123;0,1\&#125;^&#123;N_q&#125;\) 是选择向量。不等式允许 \(N_p\ne N_q\) 的不平衡场景：机器人可空闲，任务可未分配。

### 2.2 连续信念与阈值

\[
a_t^i\in[0,1]^&#123;N_q&#125;,\qquad
s_&#123;ij&#125;=1 \text&#123; if &#125; a_&#123;ij&#125;>\tau.
\]

初始信念均匀：

\[
a_0^&#123;ik&#125;=\frac&#123;1&#125;&#123;N_q&#125;.
\]

### 2.3 Gaussian 因子形式

GBP 中每个 Gaussian 因子写作：

\[
f(x;z)\propto
\exp\left[-\frac12(z-h(x))^\top\Omega_s(z-h(x))\right],
\quad \Omega_s=\Sigma^&#123;-1&#125;.
\]

\(z\) 是观测，\(h(x)\) 是测量函数，\(\Omega_s\) 按观测不确定度加权残差。

### 2.4 五个因子

**任务评估因子**：

\[
h_c(c_t^i)=c_t^i.
\]

观测 \(z_t^&#123;ci&#125;\) 是带噪任务状态；残差 \(z_t^&#123;ci&#125;-c_t^i\) 由 \(\Omega_s\) 加权。

**后悔评估因子**：

\[
h_r(r_t^i)=r_t^i,
\qquad
z_&#123;t,ij&#125;^&#123;r&#125;=-\sum_&#123;k\ne j&#125;c_t^&#123;ik&#125;.
\]

直觉：若机器人选任务 \(j\)，后悔值是“放弃其他任务 \(k\ne j\)”的总机会成本。

**任务碰撞避免因子**：

\[
u_t^\ell=c_t^\ell+r_t^\ell,\qquad
\pi_t^\ell=\operatorname&#123;SM&#125;(u_t^\ell),
\]

\[
\operatorname&#123;SM&#125;(x)_i=\frac&#123;e^&#123;-x_i&#125;&#125;&#123;\sum_j e^&#123;-x_j&#125;&#125;,
\qquad
\kappa_t^&#123;ij&#125;=(\pi_t^i)^\top\pi_t^j.
\]

\[
w_t^\ell=\kappa_t^&#123;ij&#125;\cdot
\frac&#123;e^&#123;\beta u_t^\ell&#125;&#125;
&#123;e^&#123;\beta u_t^i&#125;+e^&#123;\beta u_t^j&#125;&#125;,
\qquad \ell\in\&#123;i,j\&#125;.
\]

论文 Eq. (13) 用 \(p\) 作为惩罚缩放，测量目标为零向量：

\[
h_t^&#123;ij&#125;(c^i,c^j,r^i,r^j)
=
p\,(w_t^i c_t^i-w_t^j c_t^j),
\qquad z_t^&#123;ij&#125;=0.
\]

直觉：\(\kappa\) 衡量两个机器人偏好分布的重叠；重叠越高，惩罚越强，推动其中一个转向次优任务。

**分配因子**：

\[
h_a(c_t^i,a_t^i)=\psi(c_t^i)-a_t^i,
\qquad
\psi^k=
\frac&#123;e^&#123;-\beta c_t^&#123;ik&#125;&#125;&#125;
&#123;\sum_&#123;j=1&#125;^&#123;N_q&#125;e^&#123;-\beta c_t^&#123;ij&#125;&#125;&#125;.
\]

测量 \(z_t^&#123;ai&#125;=0\)，所以最小化残差就是让 \(a_t^i\) 逼近 \(\psi(c_t^i)\)。

**收敛因子**：

\[
h_v^&#123;ij&#125;(a_t^i,a_t^j)
=
-v_t^&#123;ij&#125;+(a_t^i)^\top a_t^j,
\qquad z_t^&#123;v,ij&#125;=0.
\]

当所有 \(v_t^&#123;ij&#125;\le\epsilon\) 时认为收敛；此时分配向量近似正交，表示机器人选择了不同任务。

### 2.5 分布式 GBP 求解

每个机器人迭代执行：

1. 观测环境，得到 \(c_t^i,r_t^i\)，初始化 \(a_t^i=[1/N_q,\dots,1/N_q]^\top\)；
2. 对连接因子在当前 belief 附近线性化；
3. 向邻居发送投影偏好 \(\pi_t^i\)，邻居计算 \(\kappa_t^&#123;ij&#125;\)；
4. 聚合 unary/pairwise 消息，更新 \(a_t^i\)；
5. 检查全局 convergence factor，\(v_t\le\epsilon\) 后阈值化输出 \(s_t^i\)。

论文给出每机器人复杂度：

\[
O(N_p K N_q),
\]

其中 \(K\) 为迭代次数；实验上 \(K\le N_p-1\) 足够。当 \(N_p=N_q=N\) 时约为 \(O(N^3)\)，与 CBBA 和 centralized Hungarian 同阶。

## 3 · 带数字走一遍

论文玩具例：\(N_p=2\)，\(N_q=3\)。

\[
c_t^1=
\begin&#123;bmatrix&#125;
5.2\\12.0\\3.5
\end&#123;bmatrix&#125;,
\qquad
c_t^2=
\begin&#123;bmatrix&#125;
8.4\\2.1\\10.9
\end&#123;bmatrix&#125;.
\]

假设分配为：

\[
s_t^1=
\begin&#123;bmatrix&#125;
0\\0\\1
\end&#123;bmatrix&#125;,
\qquad
s_t^2=
\begin&#123;bmatrix&#125;
0\\1\\0
\end&#123;bmatrix&#125;.
\]

总成本：

\[
(c_t^1)^\top s_t^1+(c_t^2)^\top s_t^2
=3.5+2.1=5.6
\]

（论文示例把成本单位写作 `hr`）。

约束检查：

- 机器人 1：\(\sum_j s_t^&#123;1j&#125;=1\le1\)；
- 机器人 2：\(\sum_j s_t^&#123;2j&#125;=1\le1\)；
- 任务 1：未分配，\(\sum_i s_t^&#123;i1&#125;=0\le1\)；
- 任务 2/3：各被一个机器人选中，\(\sum_i s_t^&#123;ij&#125;=1\le1\)。

这是合法的 partial matching，也说明 \(N_p\ne N_q\) 时允许空闲/未分配。

机器人 1 的后悔向量：

\[
z_t^&#123;r1&#125;=
\begin&#123;bmatrix&#125;
-(12.0+3.5)\\
-(5.2+3.5)\\
-(5.2+12.0)
\end&#123;bmatrix&#125;
=
\begin&#123;bmatrix&#125;
-15.5\\
-8.7\\
-17.2
\end&#123;bmatrix&#125;.
\]

任务 3 成本最低，但其后悔绝对值最大（\(-17.2\)），因为选它意味着放弃另外两个任务。

若 \(\beta=1.0\)，softmin 目标约为：

\[
\psi(c_t^1)\approx
\begin&#123;bmatrix&#125;
0.15\\0.00\\0.85
\end&#123;bmatrix&#125;.
\]

初始 \(a_0^1=[1/3,1/3,1/3]^\top\approx[0.33,0.33,0.33]^\top\)；优化推动 \(a_t^1\) 向 \(\psi\) 靠近。任务 3 分量超过 \(\tau=0.5\) 后：

\[
s_t^1=
\begin&#123;bmatrix&#125;
0\\0\\1
\end&#123;bmatrix&#125;.
\]

冲突示例：若

\[
a_t^1=
\begin&#123;bmatrix&#125;
0.1\\0.1\\0.8
\end&#123;bmatrix&#125;,
\qquad
a_t^2=
\begin&#123;bmatrix&#125;
0.0\\0.2\\0.8
\end&#123;bmatrix&#125;,
\]

则

\[
(a_t^1)^\top a_t^2
=(0.1)(0)+(0.1)(0.2)+(0.8)(0.8)
=0.66>\epsilon.
\]

两机器人都在抢任务 3。协商后若：

\[
a_t^2=
\begin&#123;bmatrix&#125;
0.1\\0.8\\0.1
\end&#123;bmatrix&#125;,
\]

则

\[
(a_t^1)^\top a_t^2
=(0.1)(0.1)+(0.1)(0.8)+(0.8)(0.1)
=0.17,
\]

重叠显著下降，接近正交。

## 4 · 工程视角

> 以下数字均为论文报告，未在真机复现，按 `UNVERIFIED（原文报告）` 处理。

| 维度 | 论文报告 | 工程解读 |
|---|---|---|
| 单次分配计算时间 | Table I：GBPTA `2.33 ± 1.04 ms`；Dist. Hungarian `2.42 ± 0.05 ms`；ADMM `2.34 ± 0.15 ms`；CBBA `5.95 ± 1.22 ms`；Centralized Hungarian `0.9 ± 7.7 ms` | GBPTA 与 ADMM/Dist. Hungarian 同量级，低于 CBBA；Hungarian 更快但 centralized 且假设 perfect information |
| 复杂度 | 每机器人 \(O(N_p K N_q)\)；实验 \(K\le N_p-1\)；\(N_p=N_q=N\) 时 \(O(N^3)\) | 与 CBBA/Hungarian 同阶，不是线性扩展 |
| 迭代次数 | 实验显示 \(K\le N_p-1\) 足够；平均收敛迭代数见论文 Fig. 9，正文未给逐项数值 | 论文未报告完整平均迭代数值 |
| 硬件 | 硬件测试使用 `Intel i7-11700K CPU (8 cores, 16 threads)`；仿真用 Python + Pygame | GPU / VRAM 未报告 |
| VRAM / FPS / 吞吐 | **论文未报告** | 不能从论文推断 |
| 通信 | 大规模实验通信半径 `100 m (cr=100)`；30% 丢包仍稳健；异步消息使总距离增加 `7%`；延迟 `5/10/15 s` 分别使总距离增加 `1.6% / 3.8% / 6.5%` | 通信退化有实测，但超出范围未报告 |
| 实机 | 8-vs-8，noisy odometry，仅初始位置已知；机器人在 `63 seconds` 内到达分配任务；DANCeRS 同时间仅完成 `four tasks` | 论文报告；未复现 |
| 参数敏感性 | 扫描 `p ∈ {10^2, 10^2.5, ..., 10^10}`、`β ∈ {10^-2, ..., 10^8}`；357 组中仅 61 组在 20 maps 上全部 conflict-free | 调参是部署成本；Pareto 前沿 5 个设置，全部 `β ∈ [10^1.5, 10^3]` |

**Trade-off 总结**：GBPTA 的工程卖点是 fully distributed、无需全局 assignment state、可把 energy/capacity 等属性直接加进 factor；代价是每机器人仍需 \(O(N_p K N_q)\) 计算、需要调 \(p/\beta/\tau/\epsilon\)，且没有一般 loopy 收敛保证。

## 5 · 数据与评测

> 以下数据名/指标/数字均照录论文原文；未在真机复现，标 `UNVERIFIED（原文报告）`。

### 5.1 数据与场景组成

论文**未报告公开数据集名称**；评测由自建仿真 + 物理机器人实验组成。

- 仿真：Python + Pygame；`100 simulated runs`。
- 基础对比：`four robots and four tasks`，`1920 × 1080 pixel environment`。
- 场景尺寸：`150m × 150m`。
- PE：`30 pursuers` 和 `30 evaders`；平均行驶 `182 m`（论文 PE 示例）。
- MRPD：package weights 和 robot capacities 为 `25–50 kg`。
- 大规模通信受限：通信半径 `100 m (cr=100)`；team sizes 包含 `4/4, 8/8, 16/16, 32/32`，正文还报告 `64 robots and tasks` 的结果。
- 障碍/密集场景：8 robots 8 packages；`10–50 obstacles`；`250 m × 250 m` 到 `1000 m × 1000 m`。
- 实机：8-vs-8，noisy odometry，仅初始位置已知，存在 obstacles；结论称 ROS2-based hardware trials。

### 5.2 评测指标

- Average total robot–task distance：

\[
D_&#123;\text&#123;avg&#125;&#125;=\frac1N\sum_&#123;i=1&#125;^&#123;N_p&#125;\sum_&#123;k=1&#125;^&#123;N_q&#125;
\|x^&#123;p_i&#125;-x^&#123;q_&#123;ai&#125;&#125;\|.
\]

- Makespan；
- Computation time (ms)；
- Total distance；
- Repeated assignment rate；
- Utilized energy；
- Convergence iterations / conflict measure \(v_t\)。

### 5.3 Table I：4 robots / 4 tasks，100 simulations

| Method | Avg Distance (m)↓ | Computation Time (ms)↓ |
|---|---:|---:|
| GBPTA (ours) | `1458 ± 423` | `2.33 ± 1.04` |
| Dist. Hungarian | `1917 ± 568` | `2.42 ± 0.05` |
| ADMM | `2119 ± 532` | `2.34 ± 0.15` |
| CBBA | `1506 ± 442` | `5.95 ± 1.22` |
| PDAGA | `1420 ± 420` | `61.5 ± 0.87` |
| Hungarian | `1419 ± 420` | `0.9 ± 7.7` |
| MRMTA | `2265 ± 482` | `0.2 ± 0.02` |
| Market-based | `1531 ± 448` | `31 ± 4.6` |
| Hybrid SUS | `1467 ± 498` | `836 ± 123` |

论文结论：GBPTA 在非 centralized 方法中距离最低；相对 Dist. Hungarian 改善 `23.95%`，相对 CBBA 改善 `3.18%`；与 centralized Hungarian 和 PDAGA 差距在 `3%` 以内。

### 5.4 其他关键评测结果

- Makespan：相对 Sequential Greedy，在 4 和 8 robots 下分别降低 `8.9%` 和 `19.3%`；相对 DANCeRS 分别降低约 `52%` 和 `63.5%`。
- 大规模通信受限：GBPTA 在所有 team sizes 下 total travel distance 最低；在 `64 robots and tasks` 时相对 CBBA 降低 `0.9%`，相对 DANCeRS 降低 `8.06%`。
- 能量/多属性：加入 remaining energy、package weight、robot capacity 后，100 次实验中 4 和 8 robots 的 energy usage 分别降低 `6.4%` 和 `20%`。
- 丢包：4 robots 4 packages，`20 iterations per timestep`；最多 `30%` 消息丢失时 makespan 仅 modest increase。
- 异步/延迟：4 pursuers 4 evaders；异步消息使总距离增加 `7%`；延迟 5/10/15 s 分别增加 `1.6% / 3.8% / 6.5%`。
- 密集障碍：8 robots 8 packages，`250 m × 250 m`；makespan 从 10 obstacles 的 `0.20 s` 增至 50 obstacles 的 `0.99 s`。
- 消融：8 robots 8 tasks；去掉 task evaluation factor 使 total distance 相对最佳配置增加 `134.01%`；去掉 task collision factor 或设 \(\epsilon=1\) 时 repeated assignment 分别为 `69%` 和 `38.87%`。
- 实机：GBPTA 在 `63 seconds` 内完成 8-vs-8 任务；DANCeRS 同时间仅完成 `four tasks`，且无法做到 one-to-one。

## 6 · 能力与失败模式

### 能做什么

- **one-to-one / unbalanced partial matching**：允许 \(N_p\ne N_q\)，机器人可空闲、任务可未分配。
- **多属性分配**：distance、payload capacity、energy 等可直接作为 task state / cost 进因子图。
- **分布式通信**：局部消息传递；通信半径 100 m、30% 丢包、异步、5–15 s 延迟下有实测。
- **分配 + 估计 + 规划耦合**：PE 中处理动态 evader 运动；MRPD 中处理静态 package 和 capacity 约束。
- **噪声状态估计**：实机仅初始位置已知、noisy odometry 下仍能完成 8-vs-8。

### 不能做什么 / 失败模式

- **不是硬 one-to-one 保证**：最终离散分配靠 \(a_&#123;ij&#125;>\tau\) 阈值和 \(v_t\le\epsilon\) 收敛判据；若阈值/收敛参数不当，可能 repeated assignment。
- **去掉 collision factor 或放松 convergence**：论文消融显示 repeated assignment 可达 `69%`（去 collision）或 `38.87%`（\(\epsilon=1\)）。
- **去掉 task evaluation factor**：total distance 增加 `134.01%`，说明 cost residual 是分配质量的核心。
- **dense loopy factor graph**：GBP 无一般 loopy convergence guarantee；论文只在 sparse graph 理论和有限密集场景中验证。
- **通信退化超出测试范围**：30% drop、15 s delay 之外未报告；不能外推。
- **参数敏感**：357 组 \((p,\beta)\) 中仅 61 组在 20 maps 全部 conflict-free；\(p=10^8\) 最快但 optimality gap 更高，\(p=10^&#123;5.5&#125;\) gap 更低但更慢。

### 隐含假设 (Hidden Assumptions)

1. **Gaussian / unimodal belief 足够**：每个因子用 Gaussian likelihood，softmin 因子线性化；若任务效用高度多峰或对称，连续 belief 可能收敛到错误局部解。
2. **因子图足够稀疏、消息可局部交换**：GBP 的收敛性依赖稀疏图；稠密 loopy graph 只有经验验证。
3. **阈值 τ 可把连续信念转成合法分配**：论文示例用 \(\tau=0.5\)，但未给跨规模/跨成本尺度的 τ 自适应机制。
4. **通信退化在测试范围内**：30% 丢包、5–15 s 延迟、异步消息可接受；更强退化未建模。
5. **任务状态可由同图估计**：PE 需要 evader 运动模型；MRPD 需要 package 静态假设与 \(L_i\ge W_j\) 容量约束；若任务动态模型失配，分配质量下降。
6. **参数可离线调好**：\(p,\beta,\epsilon,\tau\) 对场景规模/成本尺度敏感；论文只给有限 sweep。
7. **比较基线在 perfect information 下**：Table I 为公平比较假设 robot poses 和 task positions 已知；真实部署中这些量本身有噪声。

## 7 · 与相关工作对比

| 方法 / 家族 | 架构 | one-to-one | 不确定性 / 状态估计 | 运动规划 | 关键限制 |
|---|---|---|---|---|---|
| Hungarian [9] | centralized | 是 | 假设 perfect information | 无 | 单点故障、扩展性瓶颈 |
| PDAGA [10] | centralized | 是 | 否 | 无 | centralized；计算时间 `61.5 ± 0.87 ms` |
| CBBA [15] | decentralized / consensus | 任务分配 | 否 | 无 | 每机器人需维护完整 Winning Bids List；非 fully local |
| Distributed Hungarian [14] | distributed | 是 | 否 | 无 | 仍依赖分配逻辑；无状态估计/规划耦合 |
| ADMM [30] | distributed optimization | 非严格整数保证 | 否 | 无 | 需分解全局目标；无 one-to-one 因子图 |
| DANCeRS [6] | distributed swarm consensus | **不强制 one-to-one** | 有 occupancy weighting | 外部空间搜索结构 | 论文实测中无法 one-to-one，8-vs-8 同时间仅完成 4 任务 |
| **GBPTA (本文)** | **fully distributed GBP factor graph** | **阈值 + 收敛软保证** | **Gaussian 因子显式建模** | **与 planning/avoidance 同图** | 无一般 loopy 收敛保证；p/β/τ/ε 需调；one-to-one 非硬约束 |

**面试 Tip**：被问“GBPTA 和 CBBA/DANCeRS 本质区别”时，答：**CBBA 是 auction + consensus，DANCeRS 是 swarm consensus + occupancy，GBPTA 是把 assignment 的 cost、regret、mutual exclusion、assignment、convergence 全部写成可微 GBP 因子，和 state estimation/planning 放在同一个 factor graph 里**。代价是它没有一般 loopy 收敛保证，且 one-to-one 是“阈值 + 收敛”的软保证，不是 Hungarian 那种硬整数解。

## 8 · GitHub-validated pitfalls (atlas 联动, 2026-12-25)

**Repo 状态**：论文全文未给出代码仓库链接；只给出项目 demo / video 页面，无 issue 流。以下不是 issue 复现，而是由 §6 失败模式 + 方法约束推导，**未经 issue 验证**。

| Pitfall | 机制推导 | 论文证据 / 约束 |
|---|---|---|
| 把 \(\tau=0.5\)、\(\epsilon\) 当固定常量直接跨规模复用 | 分配因子用 \(s_&#123;ij&#125;=1[a_&#123;ij&#125;>\tau]\)；收敛因子用 \(v_t^&#123;ij&#125;\le\epsilon\)。成本尺度或 \(N_q\) 改变后，belief 分布会漂移，可能不触发阈值或误触发 | 论文示例固定 \(\tau=0.5\)；消融显示 \(\epsilon=1\) 时 repeated assignment `38.87%` |
| 为省消息删掉 task collision factor，或把 convergence 放松 | collision factor 是唯一的 pairwise mutual-exclusion 机制；去除后两机器人可同时选同一任务 | 消融：去 collision 后 repeated assignment `69%`；去 task evaluation 后 total distance `+134.01%` |
| 用极端 \(p/\beta\) 追求快速收敛 | \(p\) 控制 collision penalty，\(\beta\) 控制 softmin 锐度；过强会牺牲最优性，过弱无法解冲突 | 357 组参数仅 61 组在 20 maps 全部 conflict-free；\(p=10^8\) 最快但 gap 更高；Pareto 设置全部 \(\beta\in[10^&#123;1.5&#125;,10^3]\) |
| 在稠密 loopy graph 中假设 GBP 必收敛 | 论文明确说 GBP 无一般 loopy convergence guarantee；\(K\le N_p-1\) 只是实验观察 | 密集障碍场景仅做有限经验验证；8 robots/8 packages 下 makespan 随障碍从 `0.20 s` 到 `0.99 s` |
| 把 30% 丢包 / 15 s 延迟当作通信下界 | 通信退化只在这些范围内实测；更大丢包、更长延迟、拓扑断裂未报告 | 30% drop 稳健；delay 5/10/15 s 总距离增加 `1.6%/3.8%/6.5%`；异步 `+7%` |

---

[← Back to navigation README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文 · 论文报告数字照录；未在真机复现的数字标 `UNVERIFIED`（原文报告）

[//]: # "<!-- source: https://arxiv.org/abs/2612.39551 -->"
