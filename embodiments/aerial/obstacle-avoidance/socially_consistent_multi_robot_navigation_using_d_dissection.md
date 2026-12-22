[//]: # "<!-- ontology-5axis
problem: navigation
representation: n/a
sensor: mono
paradigm: hybrid
time: incremental
ref: ../../cheat-sheet/ontology.md §5
-->"

# 社会一致的多机器人导航：解耦规划与轨迹协调 (Socially Consistent Multi-Robot Navigation Using Decoupled Planning and Trajectory Coordination)

> **发布时间**：2026（arXiv:2607.20772）
> **论文 / 模型名**：Socially Consistent Multi-Robot Navigation Using Decoupled Planning and Trajectory Coordination
> **作者**：Matthew M. Sato, Kincho H. Law（Stanford University）
> **核心定位**：把社会规范从“局部感知反应”提升到“全局、传感无关的路径规划”，并用 shared social graph 把车队路线收敛成道路网，使多机器人轨迹协调退化为少量 encounter window 上的 MICP 排序问题。
> **Ontology 5-axis（题设）**：problem=navigation · representation=n/a · sensor=mono · paradigm=hybrid · time=incremental（注：论文硬件实际为 2D LiDAR + RGB-D；`sensor=mono` 为 atlas 标签。）

痛点很直接：局部 social planner 只能围绕当前感知到的人做短时域反应，长时域路线不一致；多机器人协调又随冲突数组合爆炸。本文的结论是：先把社会规范写进全局 A* 的边代价、让全队共享同一张社会图，再把协调问题压缩成少数“路口/对向/同向 encounter window”的到达时间排序，就能同时得到可重复的社会路径和可 tractable 的多机器人轨迹。

---

## X-Ray 开场

这篇论文问的不是“机器人如何绕开眼前的人”，而是“机器人能否在出发前就按社会规范选一条长期路线，并让整个车队走同一套路”。它把右行、贴右墙、留缓冲等社会规则嵌入全局 A*，用全队广播路径形成的 social graph 固化“道路”，再把多机器人协调写成混合整数凸规划：每个冲突窗口只选“谁先过”，而不是逐格搜索。对 spatial AI 研究者，这意味着社会导航不只是局部反应，也可以是地图级、可复用、可协调的全局结构。

---

## 📍 研究全景时间线

```text
2010s ── A* / RRT* / PRM 全局最短路
   │
   ├─ MAPF：CBS / Priority Planning / ORCA 多机器人协调（无社会规范）
   │
   ├─ 局部社会导航：proxemics / social force / TEB / SA-CADRL（感知驱动、短时域）
   │
   ├─ 扩展视野社会导航：social cost layer 等（仍依赖实时人感知，单机器人）
   │
   ├─ 学习型多机器人社会导航：MSA3C / SAMARL / MultiSoc / CEMRRL（端到端策略，缺全局一致性）
   │
2026 ── 本文：sensing-independent global social A* + fleet social graph + MICP
   │      局限：手工右行/墙距规则；依赖走廊结构；中等车队；无人类舒适度实测；MICP 无可行性保证
```

---

## 1 · 核心架构 / 方法总览

### 1.1 系统/组件对比表

| 模块 | 输入 | 输出 | 训练/推理差异 |
|---|---|---|---|
| 地图与 C-space | 已知静态 2D occupancy grid；机器人半径 | 膨胀后的 C-space 网格 | 无训练；一次性预处理 |
| Social A* | C-space、起终点、社会代价权重 | 社会 compliant 几何路径 | 无训练；推理时 A* 搜索 |
| Social Graph | 全队广播的成功路径；8 方向 heatmap | 有向子图 \(H(V_H,E_H)\) | 无学习；在线增量构建、周期提取、剪枝 |
| MICP 轨迹协调 | 各机器人路径、event waypoints、encounter windows | 到达时间 \(t_r\)、二值排序 \(z_&#123;rs&#125;\) | 无训练；集中式 MILP 求解 |
| 分布式约束生成 | 各机器人路径 | encounter windows / 冲突约束 | 无训练；按车队分布式并行检查 |
| 临时障碍 overlay | local planner 检测到的新静态物体 | 临时 occupancy overlay + temporary heatmap | 无训练；用于未来全局路径更新，不用于途中动态重规划 |

### 1.2 关键机制

**⚡ Eureka Moment：把社会规范放进全局 A* 的边代价，并让全队共享同一张 social graph；路径先收敛到少数“道路”，多机器人协调就退化成少量 encounter window 上的到达时间排序，而不是逐格 MAPF 搜索。**

具体拆成三件事：

1. **Social A***：边代价从“最短路”变成“距离 + 社会罚”：
   \[
   c(x',x)=\|x-x'\|_2+\phi(x',x)
   \]
   其中 \(\phi\) 可替换为任意 sensing-independent 社会成本。
2. **Social Graph**：每条成功路径广播到全队，按 8 个方向累计 heatmap；周期提取有向边、剪枝小连通分量。之后 A* 对图内边只付距离，对图外边付原社会代价 \(+\varepsilon\)，形成“利用已有社会道路 / 探索更优新路”的 trade-off。
3. **MICP**：只优化 event waypoints 的到达时间。每个 encounter window 用 1 个 binary 变量决定先后；同向窗口用同一 binary 维持 leader-follower 顺序。目标是最小化 sum of completion times（SOC）。

### 1.3 信息流 / 架构图

```text
静态地图 ──> C-space 膨胀 ──> Social A* ──路径──> 8 方向 heatmap
                                      │                 │
                                      │                 ├─ 子图提取（邻接 + 阈值）
                                      │                 └─ 剪枝（弱连通分量节点数）
                                      ▼
                               Social Graph H
                                      │
                     Eq.4 偏置：H 内边 = 距离；H 外边 = 社会代价 + ε
                                      │
路径集合 ──> 冲突段检测 ──> encounter windows ──> event waypoints
                                      │
                         分布式约束生成（O(R²) 检查拆给车队）
                                      │
                                      ▼
                               MICP / MILP（集中求解）
                                      │
                        到达时间 t_r + 排序 z_rs
                                      │
                              轨迹线性插值 / 执行

local planner / 传感器：动态人 + 新静态障碍 ──> 临时 overlay ──> 未来全局路径更新
```

---

## 2 · 数学核心

### 📌 Napkin Formula

\[
\boxed&#123;\text&#123;路径代价&#125;=\text&#123;距离&#125;+\text&#123;社会罚&#125;;\quad
\text&#123;协调代价&#125;=\text&#123;在少量 encounter window 上选“谁先走”&#125;&#125;
\]

### 目标

- 单机器人：在 C-space 上找一条既短又符合社会规范的路径。
- 车队：给每条路径分配到达时间，使任意两机器人不在同一时间占据同一空间。
- 协调目标：最小化所有机器人完成时间之和（SOC），保持线性目标。

### 公式

**1）Social A* 边代价**

\[
c(x',x)=\|x-x'\|_2+\phi(x',x)
\]

\[
\phi(x',x)=w_&#123;\text&#123;right&#125;&#125;C_&#123;\text&#123;right&#125;&#125;(x',x)
+w_&#123;\text&#123;const&#125;&#125;C_&#123;\text&#123;const&#125;&#125;(x',x)
+w_&#123;\text&#123;buf&#125;&#125;C_&#123;\text&#123;buf&#125;&#125;(x',x)
\]

其中论文给出的示例社会项：

\[
C_&#123;\text&#123;right&#125;&#125;(x',x)=d_&#123;\text&#123;right&#125;&#125;(x)
\]

\[
C_&#123;\text&#123;const&#125;&#125;(x',x)=d_&#123;\text&#123;right&#125;&#125;(x)-d_&#123;\text&#123;right&#125;&#125;(x')
\]

\[
C_&#123;\text&#123;buf&#125;&#125;(x',x)=\max(0,d_&#123;\text&#123;buf&#125;&#125;-d_&#123;\text&#123;left&#125;&#125;(x))
\]

**2）Social Graph 偏置后的边代价**

\[
c_H(x',x)=
\begin&#123;cases&#125;
\|x-x'\|_2, & (x',x)\in E_H \\
c(x',x)+\varepsilon, & (x',x)\notin E_H
\end&#123;cases&#125;
\]

**3）MICP 运动学约束**

\[
t_r^&#123;k+1&#125;-t_r^k \ge \frac&#123;\ell_r^k&#125;&#123;v_&#123;\max&#125;&#125;,
\quad k=1,\dots,K_r-1,\quad t_r^1=0
\]

**4）Intersection / Opposite Direction 的 Big-M 约束**

\[
t_r^&#123;k^&#123;exit&#125;_r&#125;+\delta \le t_s^&#123;k^&#123;entry&#125;_s&#125;+M z_&#123;rs&#125;
\]

\[
t_s^&#123;k^&#123;exit&#125;_s&#125;+\delta \le t_r^&#123;k^&#123;entry&#125;_r&#125;+M(1-z_&#123;rs&#125;)
\]

**5）Same Direction 的 leader-follower 约束**

对每个 \((k_r,k_s)\in K_&#123;rs&#125;\)：

\[
t_r^&#123;k_r&#125;+\delta \le t_s^&#123;k_s&#125;+M z_&#123;rs&#125;
\]

\[
t_s^&#123;k_s&#125;+\delta \le t_r^&#123;k_r&#125;+M(1-z_&#123;rs&#125;)
\]

同一 encounter window 内复用同一个 \(z_&#123;rs&#125;\)，保证全程顺序一致。

**6）目标函数**

\[
\min \sum_r t_r^&#123;K_r&#125;
\]

即最小化各机器人到达 goal event waypoint 的时间之和（SOC）。论文明确说不用 makespan，是为了保持线性。

### 变量说明

| 符号 | 含义 |
|---|---|
| \(x',x\) | C-space 网格上的相邻节点 |
| \(d_&#123;\text&#123;right&#125;&#125;(x)\) | 节点到右侧最近障碍的距离 |
| \(d_&#123;\text&#123;left&#125;&#125;(x)\) | 节点到左侧最近障碍的距离 |
| \(d_&#123;\text&#123;buf&#125;&#125;\) | 期望留给对向交通的缓冲宽度 |
| \(w_&#123;\text&#123;right&#125;&#125;,w_&#123;\text&#123;const&#125;&#125;,w_&#123;\text&#123;buf&#125;&#125;\) | 社会项权重，手工/环境相关 |
| \(H(V_H,E_H)\) | 全队共享的 social graph |
| \(\varepsilon\) | 离开 social graph 的小惩罚，控制探索/利用 |
| \(W_r\) | 机器人 \(r\) 的 event waypoint 集合：起点、终点、各 encounter window 的 entry/exit |
| \(K_r\) | \(|W_r|\) |
| \(t_r^k\) | 机器人 \(r\) 到达第 \(k\) 个 event waypoint 的时间 |
| \(\ell_r^k\) | 第 \(k\) 与第 \(k+1\) 个 event waypoint 之间的弧长 |
| \(v_&#123;\max&#125;\) | 最大速度 |
| \(\delta\) | 时间安全裕度 |
| \(z_&#123;rs&#125;\in\&#123;0,1\&#125;\) | encounter window 的先后排序 binary |
| \(M\) | Big-M 常数；论文按总轨迹时域上界动态计算，量级约为单机器人最大完成时间的两倍 |

### 直觉

- 社会项 \(\phi\) 不是“预测人会去哪”，而是“在没有实时人感知时，机器人应该偏向哪一侧、离墙多远、是否留对向缓冲”。
- Social graph 是“路线记忆”：全队反复走出的社会路径变成图边；图内边走距离、图外边付社会代价和 \(\varepsilon\)。这样既保持一致性，又保留探索新路的能力。
- MICP 的关键不是“优化整条轨迹的每个点”，而是只优化少量 event waypoints 的到达时间；中间点用常速度假设线性插值。binary 数量随 encounter window 增长，而不是随路径长度或网格分辨率增长。

---

## 3 · 带数字走一遍（玩具例子，不是论文实验）

> 以下数字是自造的低维示范，用于说明机制；不是论文实验参数。

### 3.1 Social A* 的“多走 2 米，但更靠右”

设一条东西向走廊，网格 \(x=0,\dots,9\)，两行可选：

- \(y=1\)：中间车道，离南侧右墙 \(d_&#123;\text&#123;right&#125;&#125;=2\) m；
- \(y=0\)：右侧车道，离南侧右墙 \(d_&#123;\text&#123;right&#125;&#125;=1\) m。

机器人从 \((0,1)\) 到 \((9,1)\)，向东走，右侧是南侧。玩具设定：
\(w_&#123;\text&#123;right&#125;&#125;=1,\ w_&#123;\text&#123;const&#125;&#125;=0,\ w_&#123;\text&#123;buf&#125;&#125;=0\)，起点/终点附近社会代价置零（按论文做法）。

- **最短路（中间直行）**：9 条边，长度 9 m。中间 7 条边每条代价 \(1+2=3\)，首尾边代价约 1：
  \[
  7\times 3+2\times 1=23
  \]
- **社会路径（先下到右车道，再走，再回到中间）**：长度 11 m。右车道 9 条边每条代价 \(1+1=2\)，两次上下移动首尾约 1：
  \[
  9\times 2+2\times 1=20
  \]

结果：社会路径多走 2 m，但总代价从 23 降到 20，因为每走一格都更贴近右墙。这就是“路径长度换社会规范”的直观机制。

### 3.2 MICP 的“谁先过路口”

两机器人 \(R_1,R_2\) 在十字路口冲突，玩具设定：
\(v=1\) m/s，冲突段长 2 m，\(\delta=1\) s。

| 机器人 | start→entry | entry→exit | exit→goal | 无冲突完成时间 |
|---|---:|---:|---:|---:|
| \(R_1\) | 5 s | 2 s | 3 s | 10 s |
| \(R_2\) | 4 s | 2 s | 4 s | 10 s |

- 若 \(R_1\) 先过：\(R_1\) 在 \(t=7\) 离开冲突；\(R_2\) 最早 \(t=8\) 进入，\(t=10\) 离开，\(t=14\) 到 goal。
  \[
  \text&#123;SOC&#125;=10+14=24
  \]
- 若 \(R_2\) 先过：\(R_2\) 在 \(t=6\) 离开；\(R_1\) 最早 \(t=7\) 进入，\(t=9\) 离开，\(t=12\) 到 goal。
  \[
  \text&#123;SOC&#125;=10+12=22
  \]

MICP 选 \(R_2\) 先过。Big-M 约束的作用就是把这个“二选一”写成 \(z_&#123;rs&#125;=0/1\)：一个约束激活，另一个被 \(M\) 放宽。

---

## 4 · 工程视角

| 维度 | 论文报告 / 做法 | 工程含义 |
|---|---|---|
| 硬件 | NVIDIA Jetson Orin Nano 8 GB Developer Kit；2D LiDAR + RGB-D；最大速度 0.7 m/s | 边缘端部署；不是高算力服务器 |
| 地图 | Env3 为 Stanford Y2E2 二层；分辨率 0.05 m / occupancy grid point；典型走廊约 1.5 m 宽 | 室内走廊级地图；C-space 膨胀后通道更窄 |
| 通信 | Wi-Fi DDS 发布/订阅；记录到通信延迟小于 100 ms | 低延迟假设对分布式约束生成很关键 |
| 单对碰撞检查 | 生成一对机器人的冲突约束通常大于 200 ms，取决于路径长度 | 通信 &lt;100 ms 小于单对检查 >200 ms，分布式才有收益 |
| 分布式约束生成加速 | 3 台：55.1% ± 13.2%；4 台：67.2% ± 6.9%；5 台：78.4% ± 1.8%（Table 4） | 硬件上至少 50% 改进；随车队增大而增大 |
| MICP 求解时间 | 仿真中“on the order of one second”；且求解时间不含社会路径规划和约束生成时间 | 求解器不是唯一瓶颈；约束生成可能是更大头 |
| Social planner 计算时间 | Env1：20.7 ± 18.0 s；Env2：56.8 ± 51.7 s；Env3：30.6 ± 22.6 s（Table 2，均值±标准差） | 纯社会 A* 很贵；需要 social graph 摊销 |
| Social graph 后规划时间 | 论文称 Env1/Env2 降到低于 vanilla A* baseline（Fig. 8；正文未给逐点数值） | 先冷启动、后利用图；图形成后显著降搜索空间 |
| 内存 / VRAM | **论文未报告** | 不能从本文得出 Jetson 内存占用 |
| FPS / 吞吐 | **论文未报告** | 论文给的是规划/求解时间，不是控制频率 |
| 最大车队规模 | 论文未报告精确最大规模；硬件验证到 3–5 台（Table 4），仿真覆盖“moderate fleet sizes” | 不是 swarm-scale 评估 |
| 部署约束 | 需要静态已知地图；需要 human-aware local planner；MICP 集中求解；MICP 无可行性回退 | 完整系统仍需 local planner 与人感知模块 |

**Trade-off 总结**：

- 社会路径比最短路长，但换来实现一致、可协调、可重复的路线。
- Social graph 把社会规划从“每次全图搜索”变成“先探索、后利用”，但需要冷启动和阈值设计。
- MICP 把 binary 数量压到 encounter window 数，但仍是集中式 MILP；约束生成可分布式，通信延迟必须小于检查计算。
- 常速度假设 + \(\delta\) 缓冲能容忍有限加减速误差，但不能替代真正的局部控制/避障。

---

## 5 · 数据与评测

论文没有使用外部标准数据集；评测全部基于自建仿真环境和 Stanford Y2E2 二层真实地图。

| 实验 | 环境 / 数据 | 设置 | 指标与结果 |
|---|---|---|---|
| Social planner 合规性 | Env1、Env2、Env3；Env1/2 为人工走廊/房间布局，Env3 为 Stanford Y2E2 二层地图 | 每个环境 500 trials，随机 start/goal；对比 A*、RRT* | 平均路径长度、平均右侧墙距离、计算时间；Table 2 |
| Social graph 一致性 | Env1、Env2 | 同一组 100 个随机 start/goal；每个格子至少被 3 条路径访问；8-bin 方向直方图 | Shannon entropy，0–3；Table 3 |
| MICP vs CBS / PP | Env1 | 每个方法 25 trials；solver 限时 120 s；CBS/PP 地图下采样 factor 4 | success rate、solver runtime、makespan；Fig. 10（正文未给逐点数值） |
| 约束生成可扩展性 | Env2 | 增加车队规模；比较集中式 vs 分布式约束生成 | 集中式近似 \(O(R^2)\)，分布式线性增长；Fig. 12（正文未给逐点数值） |
| 硬件实验 | Env3：Stanford Y2E2 二层；GMapping SLAM + AMCL；差分平坦控制器 | 3/4/5 台机器人；head-on hallway、intersection crossing；DDS/Wi-Fi | 通信延迟 &lt;100 ms；单对约束生成 >200 ms；分布式改进 Table 4 |

**Table 2（原文数字，均值 ± 标准差）**

| 环境 | 算法 | Mean Path Length (m) | Mean Right Distance (m) | Mean Computation Time (sec) |
|---|---|---:|---:|---:|
| Env1 | A* | 64.3 ± 33.3 | 8.31 ± 8.49 | 0.348 ± 0.697 |
| Env1 | RRT* | 68.1 ± 37.0 | 27.3 ± 38.1 | 0.764 ± 1.126 |
| Env1 | Social Planner | 74.0 ± 37.4 | 2.64 ± 5.95 | 20.7 ± 18.0 |
| Env2 | A* | 77.5 ± 36.6 | 12.6 ± 14.5 | 6.40 ± 8.39 |
| Env2 | RRT* | 89.4 ± 48.2 | 24.7 ± 26.2 | 31.0 ± 35.7 |
| Env2 | Social Planner | 94.1 ± 44.4 | 9.69 ± 15.2 | 56.8 ± 51.7 |
| Env3 | A* | 46.6 ± 26.0 | 2.43 ± 2.21 | 3.78 ± 5.19 |
| Env3 | RRT* | 49.7 ± 28.1 | 10.1 ± 20.0 | 6.36 ± 12.18 |
| Env3 | Social Planner | 52.9 ± 29.8 | 1.17 ± 1.12 | 30.6 ± 22.6 |

**Table 3（Mean Entropy，越低越一致）**

| 算法 | Environment 1 | Environment 2 |
|---|---:|---:|
| A* | 0.654 ± 0.431 | 0.807 ± 0.345 |
| RRT* | 0.855 ± 0.493 | 0.919 ± 0.483 |
| Social A* without Social Graph | 0.054 ± 0.213 | 0.115 ± 0.300 |
| Social A* with Social Graph | 0.039 ± 0.179 | 0.049 ± 0.197 |

论文特别指出：加 social graph 后 Env2 熵降低 57%。这说明“社会路径本身”能提高一致性，但“车队级一致性”仍依赖 social graph。

**Table 4（硬件上分布式约束生成相对集中式的平均改进）**

| 机器人数 | Mean Improvement |
|---:|---:|
| 3 | 55.1% ± 13.2% |
| 4 | 67.2% ± 6.9% |
| 5 | 78.4% ± 1.8% |

**评测条件说明**：

- 社会 planner 的 500 trials 是每个环境同一组随机起终点分别跑各方法。
- Entropy 只统计被至少 3 条路径访问的格子，避免冷门格子噪声。
- MICP 对比中 CBS/PP 为了可运行做了 factor 4 地图下采样；本文方法不需要该下采样。
- 硬件实验的车队规模是 3–5 台，不是大规模 swarm。
- 论文没有直接测量“人类舒适度/接受度”；entropy 只是行为可重复性的代理指标。

---

## 6 · 能力与失败模式

### 能做到

| 能力 | 具体表现 | 证据 |
|---|---|---|
| 生成 sensing-independent 社会路径 | 仅用静态地图和固定社会代价；不依赖规划时实时人位置 | §3.2.1；Env1/2/3 Table 2 |
| 编码可替换社会规则 | \(\phi\) 是插件式边代价；右行/贴墙/缓冲只是示例 | §1、§3.2.1 |
| 车队路线一致性 | 8 方向 heatmap → social graph；带 social graph 熵进一步降低 | Table 3；Env2 降 57% |
| 降低社会规划计算 | social graph 形成后，Env1/Env2 规划时间低于 A* baseline | §4.2、Fig. 8 |
| 多机器人无碰撞排序 | 支持 intersection / opposite / same-direction 三类 encounter | §3.3；硬件 head-on / intersection |
| 顺序/同时/统一规划 | 同一约束结构适配 sequential / simultaneous / unified | §3.3.3 |
| 分布式约束生成 | 车队并行做 \(O(R^2)\) 冲突检查；硬件 3–5 台改进 55.1%–78.4% | §3.4.2、Table 4 |
| 临时/永久静态障碍适应 | 临时 overlay + temporary heatmap；可恢复或提升为永久图更新 | §3.4.1 |
| 全局层面无经典死锁 | 中央先排顺序再执行；局部层才可能死锁 | §3.3.3 |

### 不能做 / 失败模式

1. **不处理动态人**：全局社会代价不依赖实时人感知；行人和动态障碍完全交给 local planner。论文没有集成/验证 human-aware local planner。
2. **社会规则很窄**：只演示美国右行、贴右墙、留缓冲；不处理 pedestrian interaction、group behavior、文化差异。
3. **依赖走廊/几何结构**：开放 atrium、plaza、open floor plan 可能无法把社会路径分成清晰 lane，MICP 依赖的“道路化冲突压缩”会失效。
4. **不适用于 swarm-scale**：只评估 moderate fleet；高密度、窄走廊、高 encounter window 密度可能让 MICP 不可行。
5. **MICP 无可行性保证 / 无自动回退**：论文明确说窄走廊或高度拥堵可能无解；缓解手段（放松时间、分流）未实现。
6. **常速度 + \(\delta\) 是近似**：有限加减速、定位噪声、执行误差会偏离常速度轨迹；\(\delta\) 只是缓冲，不是硬保证。
7. **集中式 MICP 仍是瓶颈**：约束生成可分布式，但 MILP 本身集中求解；大规模通信/求解仍可能成为限制。
8. **Social graph 冷启动与污染**：没有足够路径时图为空；临时路径若未正确标记会污染主 heatmap。论文用 temporary heatmap 和阈值缓解，但参数敏感。
9. **人类舒适度未实测**：论文承认没有直接评估人类感知的 comfort/acceptance；entropy 只是 repeatability proxy。

### 隐含假设 (Hidden Assumptions)

- **静态已知地图**：假设地图已由 SLAM 先验构建；社会代价一次算好，不在执行中随人更新。
- **环境有走廊结构**：social graph 能形成“道路”的前提是空间有明确几何约束；开放空间不一定成立。
- **机器人近似圆形/点质量**：C-space 按机器人半径膨胀；非圆形机器人或高精度贴边需要更复杂配置空间。
- **A* 邻域与启发式匹配**：论文用 Manhattan 距离并声称 admissible/consistent；这依赖网格连通性定义。若实际是 8 邻接/斜向边，Manhattan 可能高估，需要核对实现。
- **社会代价非负**：A* 最优性依赖边权非负。但论文写 \(C_&#123;\text&#123;const&#125;&#125;=d_&#123;\text&#123;right&#125;&#125;(x)-d_&#123;\text&#123;right&#125;&#125;(x')\) 是有符号差：向右侧靠近时可能产生负项。复现时要确认代码是否取绝对值/截断，否则可能影响 A* 行为。
- **权重是可示例超参，不是通用最优**：Table 1 给出 \(w_&#123;\text&#123;right&#125;&#125;=1.0,\ w_&#123;\text&#123;const&#125;&#125;=2.0,\ w_&#123;\text&#123;buf&#125;&#125;=5.0\)，而正文说 \(w_&#123;\text&#123;right&#125;&#125;\) 与 \(w_&#123;\text&#123;buf&#125;&#125;\) 权重最高、随后是 \(w_&#123;\text&#123;const&#125;&#125;\)；复现时应按环境重新校准。
- **MICP 的 big-M 数值稳定**：\(M\) 必须足够大以放松非激活约束，又不能大到造成求解器数值问题；论文用动态上界缓解，但没有给出通用闭式保证。
- **通信延迟可忽略**：分布式约束生成假设通信延迟相对碰撞检查可忽略；硬件测到 &lt;100 ms vs 单对 >200 ms，但大规模 Wi-Fi 退化时不一定成立。
- **Social graph 阈值/剪枝稳健**：边阈值、最小连通分量节点数、临时路径提升阈值都影响一致性；论文未给自动调参方法。
- **人类接受度可由路线重复性代理**：论文明确说 entropy 只是 repeatability 的 proxy，不是人类舒适度的 validated measure。

---

## 7 · 与相关工作对比

| 维度 | 传统全局 / MAPF | 局部社会导航 | 扩展视野社会导航 | 学习型多机器人社会导航 | 本文 |
|---|---|---|---|---|---|
| 代表 | A*、RRT*、PRM、CBS、Priority Planning、ORCA | social force、TEB、SA-CADRL | social cost layer 等 | MSA3C、SAMARL、MultiSoc、CEMRRL | Social A* + Social Graph + MICP |
| 社会规范 | 无 | 有，但局部/短时域 | 有，但依赖实时人感知 | 从 reward/策略中涌现 | 显式嵌入全局边代价；sensing-independent |
| 全局路线一致性 | 无社会一致性 | 不保证 | 单机器人，不保证车队一致 | 端到端策略，缺显式地图级一致性 | social graph 强制全队路线一致 |
| 多机器人协调 | CBS/PP/ORCA 有，但不利用社会结构 | 通常单机器人 | 通常单机器人 | 有，但局部/学习策略 | MICP 利用 encounter window 排序 |
| 计算结构 | CBS 随冲突增长；PP 顺序规划；ORCA 局部 | 局部优化 | 固定区域 cost layer | 神经网络推理 | binary 数随 encounter window，不随路径长度/分辨率 |
| 可解释性/保证 | CBS 最优但复杂；PP 次优；ORCA 无全局保证 | 局部规则可解释 | 依赖感知 | 黑盒、难保证 | 规则可解释；MICP 有线性约束；无 formal feasibility |
| 车队规模 | 可大规模但无社会 | 单机器人 | 单机器人 | 中等/学习评估 | moderate fleet；硬件 3–5 台 |
| 主要短板 | 忽略社会规范 | 无长时域一致性 | 感知依赖、单机器人 | 缺全局结构利用 | 手工规则、走廊依赖、MICP 无回退 |

**面试 Tip**：如果被问“这和 local social planner 什么关系？”，答：**互补，不是替代**。Local planner 处理动态人；Global social planner 处理长时域、传感无关的路线规范；Social graph 把路线收敛成“道路”；MICP 只解 encounter window 的先后。再补一句“为什么 tractable”：social graph 把任意格子重叠压缩成少量路口/对向/同向窗口，binary 数随 encounter window 增长，而不是随路径长度或分辨率增长。

---

## 8 · GitHub-validated pitfalls (atlas 联动, 2026-12-22)

论文正文 §4.4 给出实现与视频地址（纯文本）：`https://github.com/satomm1/path_planning`。按本笔记的判定规则，纯文本 URL 不足以核验 issue 流、commit 或活跃度；因此以下 **不是 issue 引文**，而是由 §6 失败模式 + 方法约束推导的工程 pitfall（未经 issue 验证）。

| Pitfall | 机械推导链 | 工程后果 | 规避 |
|---|---|---|---|
| \(C_&#123;\text&#123;const&#125;&#125;\) 有符号差导致边权可能为负 | §6 隐含假设：式 (3) 写 \(d_&#123;\text&#123;right&#125;&#125;(x)-d_&#123;\text&#123;right&#125;&#125;(x')\)；§2 A* 依赖非负边权与 admissible heuristic | 向右侧靠近时社会代价下降，可能抵消 \(C_&#123;\text&#123;right&#125;&#125;\)，甚至出现负边权；A* 最优性/收敛行为异常 | 实现时取绝对值或截断负增量；预计算每条边的 \(\phi\) 并检查非负 |
| Social graph 冷启动 / 临时路径污染 | §3.2.2 需要足够路径才形成图；§3.4.1 临时路径必须单独 heatmap | 图空时退化为昂贵 Social A*（Table 2 中 20.7–56.8 s 量级）；临时绕行若误入主图，障碍移除后路线不恢复 | 设 warm-up 阈值；严格标记 temporary；剪枝小连通分量；监控图边数 |
| MICP 在窄走廊/高密度 encounter 下不可行 | §3.3.3 明确无 feasibility guarantee；§6 失败模式：窄走廊、拥堵、紧时序 | 集中求解器返回 infeasible，系统无自动回退；机器人可能停等或无法调度 | 动态放宽 \(\delta\) / \(v_&#123;\max&#125;\)；sequential 重规划；准备 priority/ORCA 回退；提前检测窄通道容量 |
| 分布式约束生成依赖低通信延迟 | §3.4.2 假设通信延迟相对碰撞检查可忽略；§4.4.3 硬件 &lt;100 ms vs 单对 >200 ms | Wi-Fi 拥塞或车队增大时，分布式收益被通信拖垮；同步 planning 可能超时 | 限制单轮广播频率；压缩路径/约束消息；必要时退回集中式或分层检查 |

---

[← Back to navigation README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文 · 论文报告数字均按原文抄录；本文未在真机复现，推导性结论标 `UNVERIFIED`。

[//]: # "<!-- source: https://arxiv.org/abs/2607.20772 -->"
