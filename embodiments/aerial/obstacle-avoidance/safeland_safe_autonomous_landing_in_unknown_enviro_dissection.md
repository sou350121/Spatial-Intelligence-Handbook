[//]: # "<!-- ontology-5axis
problem: navigation
representation: n/a
sensor: mono
paradigm: hybrid
time: filter-streaming
ref: ../../cheat-sheet/ontology.md §5
-->"

# SafeLand：未知环境中基于贝叶斯语义建图的安全自主着陆 (SafeLand: Safe Autonomous Landing in Unknown Environments with Bayesian Semantic Mapping)

> **发布时间**：2026（arXiv:2603.17430；提供文本未给具体日期）
> **论文 / 模型名**：SafeLand
> **核心定位**：在无先验地图、仅 RGB 相机 + 轻量 AGL 高度传感器的条件下，用语义分割 + 贝叶斯时序过滤 + 行为树实现未知/动态环境中的人员安全自主着陆；相比依赖先验 landing-site 数据库或 LiDAR/radar 的方案更轻、更快，面向嵌入式部署。
> **Ontology 5-axis**：problem=navigation · representation=n/a · sensor=mono（+ lightweight AGL）· paradigm=hybrid · time=filter-streaming

SafeLand 要解决的是：无人机在未知、动态、可能有人群的环境中如何“看见地面 → 判断哪里能落 → 持续验证 → 遇人暂停/爬升/改道”。论文的结论是：仅用一个下视 RGB 相机和一个轻量 AGL 传感器，不依赖先验地图，系统可在 200 次仿真和 60 次工业/城市/乡村野外飞行中达到 95% 着陆成功率、人员检测零漏检、对动态障碍的亚秒级响应。

## X-Ray 开场

SafeLand 的核心不是“更强的分割网络”，而是把**语义分割的 softmax 概率投影到米制地面栅格，再用贝叶斯递推 + 语义衰减做时序过滤**，从而在没有先验地图和重度深度传感器的条件下得到可度量、可更新的安全着陆图。行为树在这个图上做持续验证：发现人进入着陆区就暂停、爬升或改道。对 spatial AI 研究者而言，它展示了一条“轻量感知 + 概率时序融合 + 反应式决策”的工程路线，也暴露了平地假设、AGL/位姿依赖和 2 m 以下不决策等边界。

## 📍 研究全景时间线

```text
早期：marker-based SAL
  └─ 依赖 prepared landing pads / 受控基础设施；精度高但泛化差
        │
近年：vision-based SAL
  ├─ 语义分割 / 地形分类 → 选着陆区
  ├─ 许多方法依赖 prior maps / pre-selected landing sites
  ├─ 许多方法用 LiDAR/radar/depth 恢复尺度
  └─ Safe2Ditch [29]：少数完整 field validation，但依赖 pre-selected landing sites
        │
2026：SafeLand (arXiv:2603.17430)
  ├─ 无先验地图；RGB + AGL
  ├─ SegFormer MiT-B3 航拍语义分割（7 个数据集合并，20 类，70.22 mIoU）
  ├─ 米制语义地面图 + 贝叶斯过滤 + 语义衰减
  ├─ 行为树：search ≥15 m / descend / pause 5 s / climb / reroute / 2 m commit
  └─ 200 sim + 60 field；95% success；zero false negatives；sub-second response
        │
本文局限
  ├─ 平地假设 + 单应配准：非平面地形会破坏米制投影
  ├─ 依赖 AGL 与 Pixhawk EKF 位姿；通信/高度异常会中断
  ├─ 约 2 m 以下分割可靠性下降，系统选择“commit 不再决策”
  ├─ 固定 20 类；部分类在 val/test 中为 n/a；Bicycle IoU 仅 1.88
  └─ 动态障碍规模有限：sim ≤10 个，field ≤3 人
```

## 1 · 核心架构 / 方法总览

### 1.1 系统/组件对比表

| 模块 | 输入 | 输出 | 训练 / 推理差异 | 关键约束 |
|---|---|---|---|---|
| 语义分割 Φ_s | RGB 图像 **I** ∈ ℝ^&#123;M×N×3&#125; | 语义概率图 **S** ∈ ℝ^&#123;M×N×C&#125;，C=20 | 离线在 7 个公开航拍数据集上训练 SegFormer MiT-B3（47.3 million parameters）；推理用 TensorRT FP16 | standalone 吞吐 12 FPS（论文值） |
| 投影与配准 | **S**、相机内参 **K**、位姿 **T**_&#123;cam←world&#125;、AGL | 米制语义地面图 **M** ∈ ℝ^&#123;X×Y×C&#125; | 无训练；用 [K\|0]·T 投影，用 H 配准前后帧 | 假设 flat ground；AGL 提供尺度 |
| 贝叶斯过滤 / 语义衰减 | 当前 **M**_t、上一时刻后验 P(c\|M_&#123;t-1&#125;) | 过滤后语义图 **M**_filtered | 无训练；α=0.1；person 类做保守似然 | 人检测保守；person 仅在出现不同类时衰减 |
| 着陆点检测 | **M**_filtered、安全类集合 C_safe | 候选着陆点 **l**、候选历史 | 无训练；distance transform + 米制半径 r_safe=3 m | 选最大内切圆中心；需 D≥r_safe |
| 行为树 | **l**、动态障碍、高度 | pause / climb / reroute / land 指令 | 无训练；确定性反应式决策 | search ≥15 m；min radius altitude 5 m；pause ≤5 s；2 m commit |

### 1.2 关键机制

**⚡ Eureka Moment：把“语义 softmax”当作贝叶斯似然，投影到米制地面栅格后做带遗忘的时序过滤；同时对 person 类采用不对称保守更新（似然置 1、且不被无关类别轻易衰减）。这样既去掉了先验 landing-site 数据库和中间“目标地理定位”阶段，又把人员安全直接嵌入地图更新。**

### 1.3 信息流 ASCII 图

```text
RGB camera (nadir)
      │
      ▼
SegFormer MiT-B3  ──►  S ∈ R^{M×N×C}  (20 classes)
      │
      │  K, T_cam←world, AGL
      ▼
Projection [K|0]·T + Homography registration
      │
      ▼
M ∈ R^{X×Y×C}  (metric semantic ground map)
      │
      ▼
Bayesian update (Eq.4) + semantic decay α=0.1 (Eq.5)
      │  person: likelihood = 1, conservative
      ▼
M_filtered = argmax_c M_t(m,c)
      │
      ▼
C_safe → distance_transform → l = argmax D(x,y) ≥ r_safe
      │
      ▼
Behavior Tree
  ├─ Search: ≥15 m, keep history of valid spots
  ├─ Toward spot: re-evaluate during descent
  │    ├─ invalid → abort / climb / reroute
  │    ├─ person enters → pause ≤5 s
  │    └─ reach 5 m → focus on dynamic obstacles
  └─ Landing: 2 m commit
```

## 2 · 数学核心

📌 **Napkin Formula**：  
**每帧语义 softmax ≈ 似然；用 α=0.1 的指数遗忘做贝叶斯递推；person 似然强制为 1 且不被无关类别衰减；在米制距离变换上选 D≥r_safe 的最大内切圆中心。**

### 目标

从单目 RGB + AGL 得到**米制、时序稳定、对人员保守**的语义地面图，并从中选出满足 UAV 物理尺寸的安全着陆点。

### 公式与变量

1. **语义分割**  
\[
\mathbf&#123;S&#125;=\Phi_s(\mathbf&#123;I&#125;),\quad \mathbf&#123;S&#125;\in\mathbb&#123;R&#125;^&#123;M\times N\times C&#125;
\]
其中 **I** 是图像，Φ_s 是 SegFormer，C=20 类。

2. **投影到地面**  
\[
\mathbf&#123;s&#125;=[K\mid \mathbf&#123;0&#125;]\cdot \mathbf&#123;T&#125;_&#123;\text&#123;cam&#125;\leftarrow\text&#123;world&#125;&#125;\cdot \tilde&#123;\mathbf&#123;m&#125;&#125;
\]
**K** 是相机内参，**T** 是平面世界坐标到相机坐标的刚性变换；AGL 提供高度尺度。该式假设地面为平面。

3. **帧间配准**  
\[
\mathbf&#123;M&#125;_t(\mathbf&#123;m&#125;_&#123;t-1&#125;)=\mathbf&#123;M&#125;_&#123;t-1&#125;\left(\mathbf&#123;H&#125;_&#123;t\leftarrow(t-1)&#125;\cdot \mathbf&#123;m&#125;_&#123;t-1&#125;\right)
\]
**H** 由前后时刻相机外参计算，把上一帧地图 warp 到当前帧。

4. **贝叶斯更新**  
\[
P(c\mid \mathbf&#123;M&#125;_t)=\frac&#123;P(\mathbf&#123;M&#125;_t\mid c)\cdot P(c\mid \mathbf&#123;M&#125;_&#123;t-1&#125;)&#125;&#123;P(\mathbf&#123;M&#125;_t)&#125;
\]
论文把分割 softmax 输出当作未归一化条件概率，作为似然项的代理；先验初始化为 uniform；证据项通过归一化显式计算以保证数值稳定。

5. **语义衰减**  
\[
\mathbf&#123;M&#125;_t(\mathbf&#123;m&#125;,c)=\alpha\cdot \mathbf&#123;M&#125;_&#123;t-1&#125;(\mathbf&#123;m&#125;,c)+(1-\alpha)\cdot P(c\mid \mathbf&#123;M&#125;_t(\mathbf&#123;m&#125;,c))
\]
α=0.1。论文指出：若某位置连续 α^&#123;-1&#125;=10 次没有更新，语义估计会衰减到 0，从而遗忘陈旧证据。

6. **person 保守更新**  
对预测为 person 的位置，论文设置
\[
P(\mathbf&#123;M&#125;_t\mid c)=1,\quad c=\text&#123;person&#125;
\]
并且 person 的语义衰减只在同一位置预测到不同语义类时才应用，避免“没人更新时 person 概率衰减到 0”。

7. **最终类别**  
\[
\mathbf&#123;M&#125;_&#123;\text&#123;filtered&#125;&#125;(\mathbf&#123;m&#125;)=\arg\max_c \mathbf&#123;M&#125;_t(\mathbf&#123;m&#125;,c)
\]

8. **安全类过滤与距离变换**  
\[
\mathbf&#123;M&#125;_&#123;\text&#123;safe&#125;&#125;=\&#123;\mathbf&#123;M&#125;_&#123;\text&#123;filtered&#125;&#125;(c)\mid c\in\mathcal&#123;C&#125;_&#123;\text&#123;safe&#125;&#125;\&#125;
\]
\[
\mathbf&#123;D&#125;=\text&#123;distance\_transform&#125;(\mathbf&#123;M&#125;_&#123;\text&#123;safe&#125;&#125;)
\]
\[
\mathbf&#123;l&#125;=\arg\max_&#123;\mathbf&#123;D&#125;(x,y)\geq r_&#123;\text&#123;safe&#125;&#125;&#125;\mathbf&#123;D&#125;(x,y)
\]
r_safe=3 m（实验中）。选最大距离值对应的位置作为着陆点中心。

### 直觉

- 单帧分割会有噪声和 dataset bias，所以用贝叶斯递推把多帧证据累积起来。
- α=0.1 让地图“记住近期、遗忘陈旧”，适应动态环境。
- person 类采用**不对称保守策略**：宁可误报导致等待，也不漏报导致危险。
- 距离变换在米制地图上做，所以 r_safe 直接对应 UAV 物理尺寸，不需要先验 marker。

## 3 · 带数字走一遍（玩具例子，非论文实验）

> 以下数字是**玩具设定**，用于说明 Eq.4/Eq.5 的更新方向，不是论文报告值。

设一个地面栅格单元只有 3 类：Grass（安全）、Road（不安全）、Person。上一时刻后验为：

| 类别 | 先验 P(c\|M_&#123;t-1&#125;) |
|---|---:|
| Grass | 0.60 |
| Road | 0.20 |
| Person | 0.20 |

当前帧分割 softmax 给出：Grass 0.08、Road 0.02、Person 0.90。按论文对 person 的保守处理，把 person 似然置为 1。证据为：

\[
P(\mathbf&#123;M&#125;_t)=0.6\times0.08+0.2\times0.02+0.2\times1=0.252
\]

贝叶斯后验：

| 类别 | 后验 P(c\|M_t) |
|---|---:|
| Grass | 0.048 / 0.252 = 0.1905 |
| Road | 0.004 / 0.252 = 0.0159 |
| Person | 0.200 / 0.252 = 0.7937 |

再做 α=0.1 的语义衰减：

\[
\begin&#123;aligned&#125;
M_t(\text&#123;Grass&#125;) &= 0.1\times0.6+0.9\times0.1905=0.2315\\
M_t(\text&#123;Road&#125;) &= 0.1\times0.2+0.9\times0.0159=0.0343\\
M_t(\text&#123;Person&#125;) &= 0.1\times0.2+0.9\times0.7937=0.7343
\end&#123;aligned&#125;
\]

结果 person 仍占主导。若下一帧没有 person、而是 Grass 高置信，person 似然项会降低；由于此时预测了不同类别，person 才会按 Eq.5 衰减。若一直没有任何更新，论文的规则使 person 不会简单衰减到 0——这正是“保守安全”的代价：**假阳性 person 会持续造成等待或改道**。

距离变换玩具：假设 1 m 栅格上有一块 7 m×7 m 的 Grass 方形区域，中心到边界的最大距离约 3.5 m，满足 r_safe=3 m，因此中心点可选；若只有 5 m×5 m，最大内切半径约 2.5 m &lt; 3 m，则被拒绝。这说明 r_safe 是米制安全半径，不是像素半径。

## 4 · 工程视角

| 项目 | 论文值 / 状态 | 说明 |
|---|---|---|
| 机载计算 | NVIDIA Jetson AGX Orin | §4.2 硬件配置 |
| 飞控 / 位姿 | Pixhawk Cube Orange，EKF 融合 IMU、GNSS、AGL | 位姿来自飞控 EKF |
| 相机 | FLIR Blackfly S-PGE-31S4C-C | 下视 RGB |
| 高度传感器 | Lightware SF11/C | AGL |
| GNSS | SimpleRTK2B Pro | 与 Pixhawk 通过 UART |
| 分割模型 | SegFormer MiT-B3，47.3 million parameters | TensorRT FP16 优化 |
| 分割 standalone 吞吐 | 12 FPS | 论文值 |
| 端到端处理率 | 1.3 Hz（30 W）、2.0 Hz（50 W）、3.2 Hz（MAXN mode） | 论文值；模式/功耗越高越快 |
| 动态障碍响应延迟 | sub-second；精确毫秒数论文未报告 | 与 Safe2Ditch 对比为图形 digitization |
| 内存 / VRAM | 论文未报告 | 不能从论文给出 |
| 安全半径 | r_safe=3 m | §3.5 |
| 搜索高度 | ≥15 m | §3.6 |
| 最小半径高度 | 5 m | 此后主要监控动态障碍 |
| 遇人暂停 | 最长 5 seconds | 超时则 abort / return to search altitude |
| 着陆 commit 高度 | 2 m | 低于约 2 m 分割可靠性下降，且地面效应增强 |
| 通信链路 | Jetson ↔ Pixhawk 通过 UART uXRCE-DDS Bridge | 野外 3 次失败均归因于该链路瞬断 |

**Trade-off 解读**：

- **功耗 vs 更新率**：30 W 下 1.3 Hz，50 W 下 2.0 Hz，MAXN 下 3.2 Hz。系统不是“网络跑 12 FPS 就端到端 12 Hz”，从分割到投影、过滤、距离变换、行为树还有明显管线开销。
- **高度 vs 地图覆盖**：论文说明地图是固定米制尺度；高度越低，相机 FOV 覆盖面积越小，地图也越小。低空时系统不再反复评估周边地形，而聚焦动态障碍。
- **安全 vs 流畅**：person 保守更新会带来假阳性延迟；2 m 以下 commit 减少决策点，换取低空稳定性和避免分割不可靠区。
- **轻量 vs 假设**：去掉 LiDAR/radar 和先验地图，但换来对 AGL、EKF 位姿、平地假设和通信链路的依赖。

## 5 · 数据与评测

### 数据组成

- 论文合并 **7 个开源航拍语义分割数据集**，引用编号为 [39, 47, 24, 51, 30, 9, 6]；**提供文本未列出这 7 个数据集的名称**，因此不在这里补写。
- 标签统一为 **20 个类别**。
- 训练模型：**SegFormer MiT-B3**，**47.3 million parameters**。
- 分割精度：**70.22% mIoU**（20 类平均）。
- 论文保留原始数据集的 train/val/test splits；部分类别只出现在训练集、在 val/test 中缺失，因此表中标为 **n/a**，并通过定性评估和真实野外着陆确认其可用性。
- 论文 Table 1 明确给出的部分 IoU：Road **92.85**、Grass **89.18**、Vegetation **96.41**、Tree **81.52**、Obstacle **39.14**、Animal **81.74**、Person **70.09**、Bicycle **1.88**、Vehicle **69.18**、Water **83.30**、Wall **83.49**、Roof **81.05**、Sky **97.40**、Drone **35.49**、Train-Track **50.61**；Dirt/Gravel/Rock/Boat 为 **n/a**。论文明确指出 Bicycle 低分与其在数据中稀疏出现一致。

### 仿真评测设置

- 框架：**OCTAS v1.0**，集成 **ROS2 Humble** 与 **PX4 v1.15.4**，软件栈尽量贴近真实飞行。
- 规模：**200 次独立着陆试验**，初始高度 **50 m**。
- 动态障碍：每次最多引入 **10 个非合作动态障碍**（如人）。
- 安全语义类：仿真中定义 **“grass”** 为 C_safe。
- 重要条件：分割模型只在真实图像上训练，不针对合成数据优化；仿真中使用**模拟器的语义 ground-truth 标注**，以隔离 sim-to-real 域差，专门评估 landing framework。
- 结果：论文称 200 次全部成功，无 failed landing 或 incorrect rerouting。

### 野外评测设置

- 规模：**60 次自主着陆飞行**，工业、城市、乡村各 **20 次**。
- 高度：**25 m、50 m、100 m**。
- 安全语义类：定义 **“grass”** 和 **“gravel”** 为 C_safe。
- 动态障碍：最多 **3 名参与者**主动进入指定着陆区。
- 结果：**57/60 成功**，对应 **95%** 着陆成功率；其余 3 次因 Pixhawk 与 Jetson 之间瞬态通信故障安全中止，论文称该故障外在于感知与决策框架。
- 人员安全：整个实验 campaign **zero false negatives**，即进入着陆区的每个人都被检测到。
- 假阳性：**2 次飞行**中分割模型在着陆区产生临时 false-positive human detections，导致保守延迟；随后被贝叶斯时序过滤和语义衰减纠正，两次均成功完成。

### Baseline 对比条件

- 主要 baseline：**Safe2Ditch [29]**，论文认为它是唯一同时具备完整自主着陆系统与 comprehensive field validation 的工作，尽管它依赖 pre-selected landing sites 数据库。
- 响应延迟定义：非合作障碍进入当前选定着陆区 → 触发安全干预之间的时间。
- 对比条件：Safe2Ditch 只以图形形式报告延迟，作者**digitize published plots**；对两种方法采用相同聚合：仿真在 1–10 个障碍场景上平均，野外在所有报告高度上平均。结果只写“SafeLand 亚秒级、显著更低”，论文未给出 Safe2Ditch 的具体毫秒数。
- 失败率：仿真中两者均“effectively zero failures”；野外 Safe2Ditch 报告 **1 failure in sixteen flights**（障碍误分类），SafeLand 为 **3 failures in sixty flights**（全部归因于通信故障）。

## 6 · 能力与失败模式

### 能做

- **无先验地图**：不依赖 pre-existing maps、landing markers 或受控 landing pads。
- **轻量传感器**：仅下视 RGB + AGL；不依赖 LiDAR/radar。
- **米制着陆点**：AGL + 相机位姿 + 平面投影得到米制地面图；distance transform 直接使用 r_safe=3 m。
- **人员安全**：person 类保守贝叶斯更新；野外 60 次飞行零漏检。
- **动态障碍反应**：行为树可在下降中暂停（≤5 s）、爬升、改道或重新搜索。
- **嵌入式部署**：Jetson AGX Orin 上 1.3–3.2 Hz 端到端；TensorRT FP16 分割 12 FPS。
- **野外验证**：200 sim + 60 field，工业/城市/乡村，25–100 m。

### 不能做 / 明确失败模式

- **非平坦地形**：投影与配准用平面 homography；坡地、台阶、屋顶边缘、沟渠会破坏米制几何。
- **约 2 m 以下不决策**：论文明确 segmentation 在约 2 m 以下可靠性下降，且地面效应增强；系统在 2 m 选择 commit。
- **语义类别有限**：固定 20 类；部分类在 val/test 中为 n/a；Bicycle IoU 仅 1.88，说明稀疏/小目标类不可靠。
- **人员假阳性会拖慢**：保守 person 更新使临时误检可能持续，导致 pause/abort；论文野外观察到 2 次延迟。
- **依赖 AGL 与 EKF 位姿**：AGL 异常、GNSS/EKF 漂移或 Pixhawk–Jetson 通信故障会破坏投影/配准或直接中止。
- **动态障碍规模有限**：仿真最多 10 个、野外最多 3 人；不是任意密集人群的 proof。
- **搜索策略简单**：找不到着陆点时沿当前航向继续飞，论文称可替换为更复杂探索/规划，但当前不是完整探索规划器。

### 隐含假设 (Hidden Assumptions)

1. **地面近似平面**：Eq.2/Eq.3 的投影与单应配准假设 flat ground；AGL 只给高度，不给地形起伏。
2. **AGL 与位姿可信**：米制尺度来自 AGL，帧间配准来自相机外参/位姿；Pixhawk EKF 融合 IMU、GNSS、AGL，任一源异常都会传导。
3. **C_safe 可预先定义**：grass/gravel 等安全类由任务设定；不同任务需要改类集合。
4. **person 检测“宁误报不漏报”**：似然置 1 且不因无更新衰减；安全收益以延迟/改道为代价。
5. **低空不再需要完整场景评估**：5 m 以下假设投影安全半径已覆盖 FOV；2 m 以下假设着陆点已持续有效。
6. **通信链路可靠**：Jetson 与 Pixhawk 的 UART/uXRCE-DDS 链路是系统级单点；论文 3 次野外失败均由此引起。
7. **训练分布覆盖部署地形**：7 个航拍数据集统一为 20 类，但部分类无 val/test 指标；对未见地形/光照/低空纹理的泛化未被完全量化。

## 7 · 与相关工作对比

论文 Table 2 用 5 个要求对比：**No Prior**（无需先验）、**Metric**（米制）、**No Lid./Rad.**（不用 LiDAR/radar）、**People**（显式人员安全）、**Field**（野外端到端验证）。✓ 表示满足。

| 方法 / 组别 | No Prior | Metric | No Lid./Rad. | People | Field |
|---|---:|---:|---:|---:|---:|
| [57, 56, 38] | ✗ | ✓ | ✗ | ✗ | ✗ |
| [26] | ✗ | ✗ | ✓ | ✗ | ✗ |
| [37] | ✗ | ✓ | – | ✗ | ✗ |
| [43, 5] | ✗ | ✓ | ✓ | ✗ | ✗ |
| [3, 16, 8] | ✓ | – | ✓ | ✗ | ✗ |
| [36] | ✓ | ✗ | ✓ | ✗ | ✗ |
| [4, 25, 21] | ✓ | ✗ | ✓ | ✗ | ✗ |
| [32, 28] | ✓ | ✓ | ✗ | ✗ | ✗ |
| [2] | ✓ | ✓ | – | ✗ | ✗ |
| [55, 15, 23, 60, 52] | ✓ | ✓ | ✓ | ✗ | ✗ |
| [44, 7] | ✗ | ✓ | ✓ | ✓ | ✗ |
| [48] | ✓ | ✓ | ✗ | ✗ | ✓ |
| [17] | ✓ | ✗ | ✓ | ✓ | ✗ |
| [18, 54, 34, 11] | ✓ | ✓ | ✓ | ✓ | ✗ |
| Safe2Ditch [29] | ✗ | ✓ | ✓ | ✓ | ✓ |
| **SafeLand (ours)** | **✓** | **✓** | **✓** | **✓** | **✓** |

论文的结论是：据其所知，SafeLand 是第一个同时满足这 5 项的方法。Safe2Ditch 是最强 baseline，但它依赖 pre-selected landing sites 数据库；SafeLand 直接在语义地面图上评估安全，不需要“把障碍物先地理定位到数据库坐标”的中间阶段，因此响应延迟更低。

**面试 Tip**：如果被问“SafeLand 为什么能亚秒响应？是不是网络特别快？”——不要只答 12 FPS。要答：**架构上删掉了先验 landing-site database 和 target geolocation 中间阶段，安全评估直接在语义地面图上做，行为树就地触发 pause/climb/reroute；代价是平地假设、AGL/EKF 依赖和 2 m 以下不决策。** 再补一句：论文的 12 FPS 是分割 standalone，端到端是 1.3–3.2 Hz，二者不要混淆。

## 8 · GitHub-validated pitfalls (atlas 联动, 2026-12-19)

论文摘要与 §1 给出官方 repo：**https://github.com/markus-42/SafeLand**，并称将分割模型作为 plug-and-play ROS package 发布。**提供材料未包含该 repo 的 README、issue、commit 或 release 内容**，因此无法核实社区 issue 流；以下 3 条 pitfalls 均由 §6 失败模式 + 方法约束推导，标注 **UNVERIFIED-by-issue**，不是对具体 issue 的引用。

1. **平地假设 + 单应配准在非平面地形失效**（UNVERIFIED-by-issue）  
   - 机制：Eq.2 用 [K|0]T 把像素投到平面，Eq.3 用 homography 配准前后帧；两者都假设地面平面。坡地、台阶、屋顶边缘、沟渠会让投影点偏离真实米制位置。  
   - 后果：distance transform 的 D 不再等于真实内切半径，r_safe=3 m 可能把实际不安全区域判为安全。  
   - 来源：§3.3 方法约束 + §6 “非平坦地形”失败模式。

2. **AGL / EKF 位姿是隐藏输入，通信中断直接中止**（UNVERIFIED-by-issue）  
   - 机制：米制尺度来自 AGL；位姿来自 Pixhawk EKF（IMU + GNSS + AGL）；Jetson 与 Pixhawk 通过 UART/uXRCE-DDS 通信。AGL 噪声/dropout、EKF 漂移或链路瞬断都会使投影/配准错位或触发安全中止。  
   - 论文证据：野外 3/60 失败均归因于 Pixhawk–Jetson 通信故障；论文称其外在于感知框架，但对系统集成而言仍是单点。  
   - 来源：§4.2 硬件/通信 + §6 隐含假设 2/6。

3. **person 保守贝叶斯更新会把假阳性拖成延迟**（UNVERIFIED-by-issue）  
   - 机制：person 似然置 1，且 person 只在同一位置预测到不同类时才衰减；草/石/阴影若被误判为 person，person 后验会持续占优。  
   - 后果：行为树可能 pause 最长 5 s 或 abort/reroute；论文野外已观察到 2 次 false-positive human detections 导致保守延迟。  
   - 叠加风险：Bicycle IoU 仅 1.88，部分类 val/test 为 n/a，说明稀疏类/域外纹理更容易触发误检。  
   - 来源：§3.4 Eq.4/Eq.5 + §4.2 野外结果 + §5 Table 1。

---

[← Back to Navigation README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文 · 论文数字均按原文摘录；未在真机复现的部分与由方法约束推导的 pitfalls 标 `UNVERIFIED`

[//]: # "<!-- source: https://arxiv.org/abs/2603.17430 -->"
