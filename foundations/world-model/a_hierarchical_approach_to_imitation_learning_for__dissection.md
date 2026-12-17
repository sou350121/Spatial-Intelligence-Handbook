[//]: # "<!-- ontology-5axis
problem: n/a
representation: n/a
sensor: multi-modal
paradigm: hybrid
time: filter-streaming
ref: ../../cheat-sheet/ontology.md §5
-->"

# 分层模仿学习：面向时变力操作任务 (A Hierarchical Approach to Imitation Learning for Manipulation Tasks Requiring Time Varying Forces)

> **发布时间**：2026（arXiv 2608.03103）
> **论文 / 模型名**：DPA-FTG — Diffusion Policy Augmented by Fast Trajectory Generation
> **核心定位**：把 Diffusion Policy 的“chunking”从**动作空间**搬到**隐变量空间**——5 Hz 扩散只选“技能意图”，60 Hz 轻量 GRU 在同一个 chunk 内部闭环调节力，从而让接触密集操作（凿削/撬剥）既有扩散模型的多模态规划能力，又不失 60 Hz 力反应性。

导语：扩散策略在操作任务上很强，但迭代去噪带来的 ~200 ms 推理窗口 + action chunk 的开环执行，让机器人在“突然断裂/卡死”的力瞬变面前完全失明；而时变力任务（凿、撬、剥）恰恰要求 >10 Hz 的振荡激励和 ≥60 Hz 的力闭环。本文的结论是：**慢的只该是意图，快的必须是执行**——用 VQ-VAE 学一个离散技能词表，扩散模型只在 5 Hz 下采样词表 token，GRU 在 60 Hz 下把这个 token 逐拍“展开”成关节速度，并在力尖峰出现的下一拍就改道。

---

## X-Ray 开场

这篇论文解决的是**生成式策略的推理延迟与物理交互带宽之间的频率失配**：扩散策略能在 5 Hz 上表达人类演示的多模态策略，但接触动力学在 60 Hz 尺度上演化，两者相差 ~12 倍，且 action chunk 让机器人在整个 200 ms 窗口内开环“盲走”。它的做法是把决策拆成两层——**高层扩散模型在 5 Hz 上输出一个来自离散技能词表（VQ-VAE codebook）的 latent primitive $z_k$，底层 GRU 在 60 Hz 上以实时力/位姿为条件，把这个 $z_k$ 逐拍展开成速度命令**，两层间用原子共享缓冲 + Zero-Order Hold 做异步解耦。

对 spatial AI / 机器人研究者意味着：**“chunk”不必是动作序列，也可以是语义 token**。只要意图在一个规划周期内是稳定的，就可以把高频闭环塞进 chunk 内部，从而不必为了响应性而放弃生成式策略的多模态性，也不必为了多模态性而牺牲接触稳定性。

---

## 📍 研究全景时间线

```
BC / 传统阻抗控制 · 混合力位控制（结构已知，无法表达多模态策略）
   │
   ▼
DP (Chi et al.)  扩散策略 ── 多模态 ✔ / 5–10 Hz ✘ / action chunk 开环 ✘
   │
   ├── 算法加速分支：DDIM → Consistency Policy（一步生成）→ LightDP / TUDP
   │        └─ 代价：蒸馏损失样本多样性 / mode-covering 能力（接触恢复需要它）
   ├── 架构重构分支：LWD（扩散出权重）/ RA-DP（去噪循环内重规划）/ Energy Policy
   └── 分层 slow-fast 分支：HDP / HiRT / RDP（慢 latent 扩散 + 快 tactile tokenizer）
   │
   ▼
作者前作 [45]：force-conditioned DP 做柔性薄片分离 ── 力有用 ✔ / 仍受 DP 延迟 ✘
   │
   ▼
★ 本文 DPA-FTG (2026) ★  【此处】
  动作空间 chunking → 隐变量空间 chunking
  5 Hz 扩散选 token  ‖  60 Hz GRU 在 chunk 内闭环力调节
  双 KUKA LBR iiwa 7 + ATI 力传感 + 3 视角相机；柔性铝片 + 16 磁铁代理工件
   │
   ▼
本文局限（作者自陈）：急性角（Triangle 60°）零样本外推失败 / 视觉骨干仍是冻结 ResNet-18 /
无显式 recovery primitive / 词表需人工预训练而非自动发现 / 高层仍是多步扩散（可换 Consistency Policy）
```

---

## 1 · 核心架构 / 方法总览

### 1.1 系统 / 组件对比表

| 模块 | 输入 → 输出 | 训练阶段差异 | 推理频率 / 时延 |
|---|---|---|---|
| **VQ-VAE 技能发现**（$\mathcal{E}_\phi,\mathcal{D}_\psi,\mathcal{C}$） | 轨迹窗 $\tau_t=\{(\mathbf{a}_i,\mathbf{f}_i)\}_{i=t}^{t+H}$ → 离散 code $z_q=e_k$ → 重建 $\hat{\mathbf{a}}$ + 辅助 $\hat{\mathbf{f}}$ | **仅离线预训练**；部署时不参与（且 $\hat{\mathbf{f}}$ 头被丢弃） | 不参与在线推理 |
| **高层 $\pi_{task}$**（conditional DDPM，U-Net + FiLM 条件） | $\mathbf{o}^{slow}_k=\{\mathbf{I}, \mathbf{q}, \mathbf{F}\}_{t_k-T_h:t_k}$ → $\tilde z_k\in\mathbb{R}^{D_z}$ → 最近邻量化 $z_k$ | 训练目标 = 对专家对应 $e_{n_k}$ 的噪声预测；推理 = $K$ 步反向去噪 | **5 Hz**；论文报告去噪 ≈ **200 ms** |
| **隐变量缓冲**（thread-safe atomic buffer） | 写：$z_k$（planner） / 读：$z_{curr}$（control） | 训练时不存在；部署机制 | 非阻塞，Zero-Order Hold |
| **底层 $\pi_{motion}$**（GRU + MLP 头） | $[z_k,\mathbf{F}_t,\mathbf{q}_t,\dot{\mathbf{q}}_t]$, $h_{t-1}$ → $\mathbf{a}_t=[\dot{\mathbf{q}}^{chisel}_t,\dot{\mathbf{q}}^{gripper}_t]^\top$ | 权重**从 VQ-VAE 解码器迁移**；新增传感输入层**零初始化**；输入加高斯噪声做“动力学去噪” | **60 Hz**（16 ms/tick） |
| **力传感链路** | ATI Axia M20，采样 **1 kHz** → 供底层 60 Hz 使用 | 训练/部署一致 | 传感器 1 kHz |
| **视觉链路** | 2× 全局 RealSense D415 + 抓爪腕部 D405 + 凿臂腕部 D415 → **冻结 ResNet-18** → FiLM | 仅高层消费；底层**不消费视觉** | 跟高层 5 Hz |
| **专家监督（MoCap）** | 5 标记非共面刚体簇 × 2 工具 → 6-DoF 工具位姿 | **仅训练期**用于本体感知监督；部署只用机载传感器 | — |

### 1.2 关键机制

**⚡ Eureka Moment：接触密集任务中“策略意图”的时间尺度远慢于“运动执行”的时间尺度——所以应该被 chunk 的是 latent（一次规划 200 ms 内意图稳定），而不是动作（每 200 ms 内动作必须被力反馈改写）。**

配套的三个“非显然但必需”的设计约束（论文明确列出）：

1. **词表必须离散**：$z$ 若连续，会诱导“撬”与“切”这类互斥策略发生**模式平均**（physically invalid）；故用 VQ-VAE 离散化（§4.2）。
2. **高层必须是生成式，不是分类器**：给定状态的有效策略分布本身是多峰的（ambiguous state 下多种合法恢复行为），分类器会 mode collapse；故用 conditional DDPM。
3. **底层必须“继承运动学 + 学会反应”**：从零学“既会复杂运动学又会 60 Hz 反射”太难；因此从 VQ-VAE 解码器迁移权重，新增力/本体输入用**零初始化**保证第一步精确保留原开环解码器的行为，再用**输入加噪 + 干净动作监督**逼网络真正用力信号（否则 GRU 会退化成开环驱动器）。

### 1.3 信息流架构图

```
 ┌─────────────────────── SLOW LOOP (5 Hz, planner thread) ───────────────────────┐
 │  RGB ×4 视图 ──► frozen ResNet-18 ─┐                                           │
 │  力历史 F_{t-Th:t} ──► 1D-CNN ──────┼─► FiLM 条件 ─► U-Net DDPM (K 步, ~200ms)  │
 │  关节 q ────────────────────────────┘                   │                       │
 │                                                       z̃_k (ℝ^Dz)               │
 │                                                         ▼  argmin‖z̃-e‖ (Eq.11) │
 │                                                   z_k ∈ 𝒞 (离散词表, VQ-VAE)   │
 └─────────────────────────────────────────────────────────┼──────────────────────┘
                                              atomic buffer│(thread-safe, 非阻塞读)
 ┌─────────────────────── FAST LOOP (60 Hz, control thread)─┼──────────────────────┐
 │    z_curr ─┐                                              ┘                      │
 │    F_t (ATI 1kHz 采样) ─┼─► [z_curr, F_t, q_t, q̇_t] ─► GRU ─► MLP ─► a_t       │
 │    q_t, q̇_t ────────────┘           ▲  h_{t-1}（维持振荡相位）                   │
 │   16 ms/tick，力尖峰在 t+1 拍即被改写 —— 不等下一次 200 ms 重规划                 │
 └──────────────────────────────────────────────────────────────────────────────────┘
          动作 a_t = [q̇_chisel, q̇_gripper]（关节速度，为柔顺交互服务，Eq.1）
```

---

## 2 · 数学核心

📌 **Napkin Formula**

$$\mathbf{a}_t=\pi_{motion}\!\left(\underbrace{z_k}_{\substack{z_k=\arg\min_{e\in\mathcal{C}}\|\tilde z_k-e\|_2\\ \tilde z_k\sim\text{DDPM}(\cdot\mid\mathbf{o}^{slow}_k),\ k=\lfloor t f_{plan}/f_{ctrl}\rfloor}},\ \underbrace{\{\mathbf{q}_t,\dot{\mathbf{q}}_t,\mathbf{F}_t\}}_{\text{瞬时}} \right),\qquad f_{plan}=5\text{ Hz},\ f_{ctrl}=60\text{ Hz}$$

一句话：**慢层采样一个词表 token（离散化 = 去噪残差滤波器），快层把该 token 与瞬时力一起自回归展开成速度命令**——用 GRU 隐状态 $h_{t-1}$ 代替 action chunk 来记住“这一拍应该振荡到相位哪儿”。

### 2.1 学习目标（§3.2）

- 目标：最大化专家动作似然
$$\max_\theta\ \mathbb{E}_{(\mathbf{o},\mathbf{a})\sim\mathcal{D}}\big[\log \pi_\theta(\mathbf{a}_t\mid \mathbf{o}_{0:t})\big]$$
- 变量：$\mathcal{D}$ 为专家演示集；$\mathcal{M}=(\mathcal{S},\mathcal{A},\mathcal{O},\mathcal{T})$ 是 POMDP；**$\mathcal{S}$ 含不可观测的隐藏物理参数**——空间变化的键合强度 $\beta(\mathbf{x})$、局部摩擦 $\mu$、瞬时接触模式（粘/滑），策略必须从交互历史反推。
- 直觉：这是一个“部分可观测的力交互推断”问题，不是纯运动学回归。

### 2.2 VQ-VAE 技能发现损失（Eq. 9）

$$\mathcal{L}_{VQ}=\underbrace{\mathcal{L}_{rec}(\mathbf{a},\hat{\mathbf{a}})}_{\text{动作重建}}+\underbrace{\lambda\,\mathcal{L}_{rec}(\mathbf{f},\hat{\mathbf{f}})}_{\text{辅助力重建}}+\underbrace{\| \mathrm{sg}[\mathbf{z}_e]-\mathbf{e}_k\|_2^2}_{\text{codebook loss}}+\underbrace{\beta\,\|\mathbf{z}_e-\mathrm{sg}[\mathbf{e}_k]\|_2^2}_{\text{commitment loss}}$$

| 符号 | 含义 |
|---|---|
| $\mathbf{z}_e=\mathcal{E}_\phi(\tau_t)$ | 编码器输出的连续 latent |
| $\mathbf{e}_k$，$k=\arg\min_j\|\mathbf{z}_e-\mathbf{e}_j\|_2$ | 最近的 codebook 向量（式 8） |
| $\mathrm{sg}[\cdot]$ | stop-gradient |
| $\lambda$ | 辅助力重建权重（**论文未报告具体取值**） |
| $\beta$ | commitment 权重（**论文未报告具体取值**） |

直觉：**动作与力同时进编码器**是核心——纯运动学上“自由空间前移”和“顶着键合面推进”速度曲线可能几乎一样；加了力通道输入 + 辅助力重建头（部署时丢弃）后，latent 被迫保留“这次接触是刚的还是软的”信息，这样解码器才知道自己在做哪种交互。技术上说，辅助头是**防止编码器忽略力输入的约束项**。

### 2.3 高层扩散（Eq. 10、11）

$$\mathbf{z}^{(i-1)}=\alpha_i\big(\mathbf{z}^{(i)}-\gamma_i\,\epsilon_\theta(\mathbf{z}^{(i)},i,\mathbf{o}^{slow}_k)\big)+\sigma_i\omega,\qquad \tilde z_k=\mathbf z^{(0)}$$
$$z_k=\arg\min_{e\in\mathcal{C}}\|\tilde z_k-e\|_2$$

- 训练：把 VQ-VAE 给专家该段窗分配的 codebook 向量 $e_{n_k}$ 当作 clean target，标准 DDPM 噪声预测目标。
- 推理：从 $\mathcal{N}(0,I)$ 出发 $K$ 步反向去噪，得到连续 $\tilde z_k$，再**最近邻量化**回 $\mathcal{C}$。
- 直觉：量化这一步是**去噪残差滤波器**——低层只在词表内的合法 token 上训练过，所以必须保证它永远只收到合法 token，连续扩散的残余方差被 `argmin` 抹掉。副作用（见 §6/§8）：argmin 不可微，且靠近词表决策边界时一个小误差会整窗翻意图。

### 2.4 底层控制律与训练（Eq. 12、13）

$$h_t=\text{GRU}_\pi\big([z_k,\mathbf{F}_t,\mathbf{q}_t,\dot{\mathbf{q}}_t],h_{t-1}\big),\qquad \mathbf{a}_t=\text{MLP}_\pi(h_t)$$
$$\mathcal{L}_{\text{motion}}=\sum_t\big\|\mathbf{a}_t-\mathbf{a}_t^{\text{expert}}\big\|_2^2,\qquad \text{输入加噪}:\ \mathbf{F}_{noisy}=\mathbf{F}_t+\epsilon_F,\ \mathbf{q}_{noisy}=\mathbf{q}_t+\epsilon_q,\ \dot{\mathbf{q}}_{noisy}=\dot{\mathbf{q}}_t+\epsilon_{\dot q}$$

直觉：**“动力学去噪自编码器”**读法——$z_k$ 定标称运动剖线，输入端的力扰动必须被网络“去噪”才能重建干净专家动作，因此梯度**强迫 GRU 学会用 $\mathbf{F}$ 抵消偏差**，即涌现出隐式导纳（implicit admittance）行为。这一条是“为什么底层的力通道真的会被用上”的机制答案：单纯在成功演示上回归，GRU 会直接忽略力输入、退化成开环驱动器。

---

## 3 · 带数字走一遍（玩具设定，非论文数据）

**设定（toy）**：$f_{plan}=5$ Hz → 周期 200 ms；$f_{ctrl}=60$ Hz → 16.67 ms/tick；一个规划窗内正好 $200/16.67\approx 12$ 拍。玩具词表 $K=4$：`e0=Oscillate-Insertion`、`e1=Lever-Pry`、`e2=Peel-Back`、`e3=Cornering`。

**场景 A：正常执行**

| 时刻 | planner thread | control thread |
|---|---|---|
| $t=0$ | 开始 K 步去噪 | 读 $z_{curr}=e_0$，输出第 1 拍速度 |
| $t\approx200$ ms | 去噪完，量化得 $z_1=e_0$，写缓冲 | 已跑完 12 拍，全程执行 $e_0$ |
| $t=200$–400 ms | 去噪中 | 继续用 $e_0$（Zero-Order Hold） |

**场景 B：断裂瞬变（这是论文的动机场景）**

- 第 3 拍（$t\approx 50$ ms）磁铁脱开，凿尖力从 25 N 跳到 52 N。
- **DPA-FTG**：第 4 拍（$t\approx 67$ ms）GRU 已经看到 $\mathbf{F}_4$，输出回撤/减速 → 反应延迟 ≈ **1 tick ≈ 16.7 ms**。
- **DP-Vanilla / DP w/ Force**：整个 chunk 已提交，剩余 **8 拍 ≈ 133 ms** 仍在按开环剖线推进 → 论文所说 “unbounded force growth / 工具损伤”。论文 Baseline 实测 Mean Peak $\|\mathbf{F}\|_{\max}$ = **50.5 N**（DP-Vanilla）/ **46.0 N**（DP w/ Force），而 DPA-FTG = **27.7 N** —— 与玩具模型方向一致。
- **RDP**：20 Hz 快层 → 反应延迟约 50 ms，落在论文暗示的“太慢”区间（其 Peak 44.7 N）。注意 RDP 论文原文设定“整体架构按 20 Hz 设计调优”，所以 20 Hz 是忠实复现而非削弱。

**场景 C：量化翻转（Latent Mismatch 的最小例子）**

连续扩散输出 $\tilde z$ 落在 $e_3(\text{Cornering})$ 与 $e_1(\text{Lever-Pry})$ 的中垂面附近：$\|\tilde z-e_3\|_2=0.41$，$\|\tilde z-e_1\|_2=0.39$ → `argmin` 取 $e_1$。于是接下来 **12 拍（≈200 ms）** 底层都会忠实执行“撬”，而 60 Hz 力闭环只能在这个**错误意图内部**做柔顺调节，无法纠正意图错误 → 论文观测到的 Unsafe Completion（Quality = 1，$\|\mathbf{F}\|_{\max}\ge 40$ N）。**这就是“越忠实执行越危险”的机制**：低层做得越好，错误 $z_k$ 的后果越硬。

---

## 4 · 工程视角

**论文明确报告的数字（逐字）**：

| 项 | 值 |
|---|---|
| 高层规划频率 / 单次去噪耗时 | 5 Hz / ≈ **200 ms** |
| 底层控制频率 / tick | **60 Hz** / 16 ms per tick |
| 力传感器采样 | ATI Axia M20，**1 kHz** |
| 对比基线 RDP 快层频率 | 论文实现为 **20 Hz**（按原论文设定） |
| 视觉输入 | 2× 全局 RealSense D415 + 1× 腕部 D405（gripper）+ 1× 腕部 D415（chisel）= 4 路 |
| 视觉骨干 | **冻结 ResNet-18** + 1D-CNN（力历史）+ FiLM |
| 机器人 | 2× KUKA LBR iiwa 7 + 电动转台 |
| 代理工件 | 铝片 + **16 块钕磁铁** + 手动杠杆复位机构 |

**论文未报告（写作时务必如实）**：推理硬件型号、显存占用、模型参数量（U-Net / GRU / VQ-VAE 均未给）、端到端吞吐/每秒决策数、线程实现与实时性保证（OS / RTOS / 中间件）、$K$（词表大小）、$D_z$、$H$、$T_h$、$\beta$、$\lambda$、扩散步数 $K_{\text{ddpm}}$、以及 4 路相机在 5 Hz 下的采集与预处理耗时。

**工程 trade-off 分析**：

1. **时间预算被吃满，没有余量**：planner 单次 ≈200 ms ≈ 恰好等于 5 Hz 周期。这意味着“planner 差不多刚好跟上 5 Hz”，任何排队/调度抖动都会让实际规划率掉到 5 Hz 以下。缓解路径论文自己给出了：换成 one-step Consistency Policy（§6 future work）。
2. **Zero-Order Hold 是安全机制，也是风险**：非阻塞读 + 保留上一个 $z_{curr}$ 保证控制线程永不被 planner 阻塞（这是 60 Hz 能成立的唯一理由）；但反面是——**若 planner 停滞，系统会无限期执行陈旧意图**，且没有显式陈旧度检查（未见超时/心跳逻辑描述，属设计层面观察）。
3. **输入带宽的正确切分**：底层**不消费视觉**（只用瞬时 $\mathbf{F},\mathbf{q},\dot{\mathbf{q}}$），把高维视觉完全留在 5 Hz 侧 —— 这是 60 Hz 预算能成立的核心工程决策；GRU 输入维度低、单次前向极轻（论文定性为“lightweight”，未给参数量）。
4. **力采样 1 kHz → 控制 60 Hz 的下采样**：传感器 1 kHz 给了抗混叠余量；但论文未说明 60 Hz 取的是零阶保持值、均值还是峰值（对 peak-force 指标与断裂检测影响显著）。
5. **控制模式选型**：动作空间定义为**关节速度**而非力矩，作者的理由是“让策略自然学出类阻抗行为（遇刚性约束时 $\mathbf{a}_t\approx 0$ 或 $\mathbf{a}_t<0$ 回撤），无需显式力矩控制”。工程含义：避免力矩接口的安全与带宽问题，代价是把柔顺性寄托在 60 Hz 的速度环带宽上——若遇到带宽受限的硬接触，速度环的柔顺上限即为 60 Hz 采样分辨率。
6. **部署依赖**：部署期只用机载传感器做本体感知，MoCap 仅在训练期存在 → 训练/部署存在一次传感器源切换（见 §6 隐含假设）。

---

## 5 · 数据与评测

### 5.1 数据组成（逐字）

- **51 条专家演示**：Square **17**、Circle **17**、Octagon **17**（三个训练几何各 17 条）。
- 任务由 **5 个阶段**组成（Fig. 10 分段）：Approach → Chiseling（高频振荡）→ Gripper Approach → Simultaneous Chiseling and Peeling → Separation。
- 采集方式：**直接人工操作 + MoCap**（非遥操作），理由是遥操作的通信延迟/力透明性损失/主从运动学不匹配会滤掉高频动力学。
- 几何泛化集（5 种形状）：**Octagon / Square / Circle = 训练**；**Hexagon（插值，120° 角）/ Triangle（外推，60° 角）= 未见测试**。
- 代理工件：compliant aluminum sheet 粘到 rigid base substrate；16 块钕磁铁分布于键合界面，脱开时磁铁下移，模拟化学胶的渐进断裂与 stick-slip / intermittent release。作者**明确声明该 fixture 不重现真实化学胶的率相关、温度、固化不均一性**，只保留“快速不连续接触力变化”这一控制相关挑战。

### 5.2 评测设置（讲清条件）

- **指标**：Episode Completion Rate（%）（到终态且无安全 abort）；Peak Chisel Force $\|\mathbf{F}\|_{\max}$（3 轴合力）；Execution Quality（0–3，**同一评估员**看同步多视角视频 + 力日志打分）；Task Success Rate（%）= 完成 **且** Quality ≥ 2；Execution Speed = $T_{human}/T_{robot}$。
- Quality 分档（客观力阈值）：**3** = 无可见基材划伤、无抓滑、$\|\mathbf{F}\|_{\max}<30$ N；**2** = 轻微 jerk 或 1 次短暂滑移，$30\le\|\mathbf{F}\|_{\max}<40$ N；**1** = 出现反复滑移/jerk、工具脱边或 $\|\mathbf{F}\|_{\max}\ge 40$ N（安全临界场景算失败）；**0** = 触发安全停机需人工干预。**均值统计时 abort 记 0**，Execution Speed 与 Peak Force **仅在完成试验上平均**。
- **样本规模（作者坦承受限）**：真实硬件 + 非平凡复位时间，**每方法 15 次 in-distribution 试验**（每几何 5 次）；**表 1 与表 2/3 共用同一批 15 次协议**；零样本泛化 **每未见形状 5 次、共 10 次**。

### 5.3 结果（逐字复制原文数字）

**Table 2 — 分布内总体（15 trials / method）**

| Method | Episode Comp. (%) | Task Success (%) | Mean Exec. Quality (0–3) | Mean Exec. Speed | Mean Peak $\|\mathbf{F}\|_{\max}$ (N) |
|---|---|---|---|---|---|
| DPA-FTG (Ours) | 100.0 | 100.0 | 2.73 | 0.85 | 27.7 |
| RDP | 100.0 | 33.3 | 1.33 | 0.89 | 44.7 |
| DP w/ Force | 86.7 | 20.0 | 1.13 | 0.79 | 46.0 |
| DP-Vanilla | 66.7 | 13.3 | 0.80 | 0.72 | 50.5 |
| BC | NA | NA | NA | NA | NA |

- BC 标记 NA 的原因（逐字口径）：**一致触发安全违规，导致无法有效采集数据**（preliminary rollouts 触发 safety stop）。
- **代价是速度**：RDP 的 Mean Exec. Speed 0.89 > DPA-FTG 0.85（约快 4.7%，此为对原文数字的算术），但 Task Success 33.3% vs 100.0%、Peak 力 44.7 N vs 27.7 N。作者把它表述为“speed advantage comes at the cost of safety”。

**Table 3 — 消融（同 15 trials 协议）**

| Variant | Episode Comp. (%) | Task Success (%) | Mean Exec. Quality | Mean Exec. Speed | Mean Peak $\|\mathbf{F}\|_{\max}$ (N) |
|---|---|---|---|---|---|
| Full DPA-FTG | 100.0 | 100.0 | 2.73 | 0.85 | 27.7 |
| w/o Task Selection（固定 skill token） | 100.0 | 53.3 | 1.67 | 0.87 | 41.2 |
| w/o Fast-Loop Force（$\pi_{motion}$ 无 $F_t$） | 100.0 | 73.3 | 2.13 | 0.86 | 34.5 |
| w/o VQ Quantization（连续 latent 给底层） | 93.3 | 60.0 | 1.80 | 0.83 | 38.7 |
| w/o Weight Transfer（$\pi_{motion}$ 从零训练） | 86.7 | 46.7 | 1.47 | 0.80 | 42.5 |

**Table 4 — 零样本几何泛化（10 trials；5/shape）**

| Method | Hexagon 完成% | Hexagon 成功% | Hex Quality | Triangle 完成% | Triangle 成功% | Triangle Quality |
|---|---|---|---|---|---|---|
| DPA-FTG (Ours) | 100 | 80 | 2.40 | 80 | 60 | 1.80 |
| RDP | 80 | 20 | 1.00 | 60 | 0 | 0.60 |
| DP w/ Force | 60 | 20 | 0.80 | 40 | 0 | 0.40 |
| DP-Vanilla | 40 | 0 | 0.40 | 20 | 0 | 0.20 |
| BC | NA | NA | NA | NA | NA | NA |

**Table 5 — 零样本结局分解（10 trials）**：DPA-FTG **7/10 成功、2/10 unsafe completion、1/10 abort**；RDP 1/10、6/10、3/10；DP w/ Force 1/10、4/10、5/10；DP-Vanilla 0/10、3/10、7/10。

---

## 6 · 能力与失败模式

### 能做

- **在 200 ms 规划窗内部实现力闭环**：力尖峰下一拍（60 Hz 下 ~16 ms 量级）即可改道，而不是等下一次重规划。消融证据：去掉 $\mathbf{F}_t$ 输入后 Task Success 100.0 → 73.3、Peak 力 27.7 → 34.5 N（论文称这是“高频力闭环是抑制断裂期不稳定振荡的主要机制”）。
- **多模态策略选择**：固定 skill token 会把 Task Success 打到 53.3，说明高层基于全局视觉 + 力历史（**长时程**判据，如区分“卡住”与“悬空”靠力趋势而非瞬时尖峰）的上下文相关切换是安全性的必要条件。
- **离散词表防止模式平均**：去掉 VQ 量化（连续 latent 直喂底层）Task Success 60.0、完成率 93.3。
- **权重迁移的数据效率**：从零训 $\pi_{motion}$ 时完成率掉到 86.7、成功率 46.7。
- **零样本几何泛化**：未见 Hexagon 80% 成功（4/5）；Triangle 60% 成功（3/5）、80% 完成（4/5）。
- **相比 RDP 的任务定位差异**：RDP 的快层做 **tactile 位置修正**；DPA-FTG 的快层做 **高频运动生成**（论文明确表述：目标不是到达某个笛卡尔位姿，而是施加特定力剖线）。

### 不能做（论文自陈 + 结果直接蕴含）

- **急性外推几何**：Triangle 上性能下降，失败被归因为**短暂工具滑移 + 早期 abort**，而非无法起始接触。
- **显式恢复技能**：词表里没有 recovery primitive；失接触后无法自恢复（见下 Compounding Drift）。
- **自动发现词表**：当前 VQ-VAE 词表需预训练；作者列为 future work。
- **高层延迟仍受多步扩散支配**：可换 Consistency Policy，但作者也引用了蒸馏会损失 mode-covering 能力的研究（[65]），这与其“多模态恢复行为很重要”的主张存在张力。
- **未触及的物理复杂性**：磁铁 fixture 抽象掉了真实胶的率相关、温度、固化不均一性 —— 因此**成功率不能直接外推到真实 EV 电池 / 航空除胶**。

### 失败模式 A — Latent Mismatch（2/10，Unsafe Completion）

机制链：急性角处高层把几何特征读错 → 采样到 `Prying` 而非 `Cornering` 的 code → 底层忠实执行“合法但不合情境”的运动 → 突然高力交互 → Quality = 1。作者给出两个 plausible 原因：(i) 急性角过渡的演示覆盖不足，导致分布移位下正确 cornering primitive 的后验概率低；(ii) 冻结 ResNet-18 慢层编码器的**几何敏感度有限**。

### 失败模式 B — Compounding Drift（1/10，Abort）

机制链：approach 阶段横向滑移 → 凿尖离开粘接界面 → 状态落到演示分布之外 → **词表无显式恢复技能** → 底层无法纠正位姿误差 → 误差累积直到工具顶死在基材上或漂出工作空间 → 触发自动安全停机。

### 隐含假设 (Hidden Assumptions)

1. **意图在一个 200 ms 窗口内稳定**（Zero-Order Hold 合法的前提）。若断裂动力学真的在 &lt;200 ms 内改变了“该用什么策略”（而非只是“该用多大力”），整个设计就退化为“慢意图 + 快执行但仍错意图”。论文只在力度层面验证了瞬时反应性，未验证“意图层瞬变”。
2. **演示分布是“全成功、无恢复”的**（51 条人类成功演示）。这直接假定失败恢复可由同一套 primitive “正着做”恢复 —— 与 Compounding Drift 失败正面冲突。
3. **词的离散化能消除模式平均，但代价是消除插值**。假定所有真实策略都落在预训练词表覆盖内；一旦需要词表外的复合动作（如“边振荡边绕角”），只能靠 argmin 挑一个最近的词，导致 Latent Mismatch。
4. **力通道在 60 Hz 上足以表征瞬时接触**，且底层只用瞬时 $\mathbf{F}_t$（不含力历史）：隐含假定“力的二阶/趋势信息对 16 ms 级反应不必要”，但同时也假定“卡住 vs 悬空这类长时程判据可以完全由 5 Hz 高层承担”——两层的责任划分是硬编码的，没有可学习的边界。
5. **速度控制在接触下足以学出柔顺性**：假定 $\mathbf{a}_t\to 0$ / $\mathbf{a}_t<0$ 的即时调制等价于阻抗控制，无需显式 torque 通道与接触力上限的硬约束。
6. **训练期 MoCap 本体感知 ≈ 部署期机载本体感知**。工具刚体变换只标定一次（5 标记非共面、远离接触尖端以减遮挡）并复用于所有演示；隐含假定机载关节位姿与 MoCap 推导的 6-DoF 工具位姿在同一分布内（存在未量化的标定/动力学域差）。
7. **冻结 ResNet-18 的空间精度足够**：慢层视觉不做几何微调，隐含假定已预训练特征对“急性角 / 边界走向”有判别力 —— 而失败模式 A 的第二条原因正是对这个假设的自我否定。
8. **代理工件到真实工件的可迁移性**：16 磁铁的离散脱开被假定保留了“控制相关”的全部挑战，即真实胶的连续率相关行为可被 16 个二值事件近似。

---

## 7 · 与相关工作对比

| 方法 | 快/慢分工 | 快层做什么 | 快层频率（论文口径） | 是否 chunk 开环 | 关键弱点 / 定位差异 |
|---|---|---|---|---|---|
| **DP-Vanilla** (Chi et al.) | 无 | — | ~5–10 Hz（论文口径） | 是 | 开环 chunk 对力瞬变失明；本文实测完成率 66.7% |
| **DP w/ Force** [45]（作者前作） | 无（力仅作慢层条件） | — | — | 是 | 加了力提升完成率（86.7%）但 chunk 内仍开环；本文实测 Peak 46.0 N |
| **RDP** [58] | slow latent diffusion + fast asymmetric tokenizer | **tactile 位置修正** | 20 Hz（本文忠实复现） | 否 | 面向“到位姿”，不显式建模凿削所需动态力调制；本文实测成功 33.3% |
| **BC** [34] | 无 | — | 60 Hz | 否 | 非生成式、单峰；本文实现**一致触发安全停机**→ 记 NA |
| **LWD** [16] | 扩散生成小策略的**权重** | — | — | — | 另一种“把生成结果变成反应式控制器”的思路；本文走词表 token 路线 |
| **RA-DP** [60] | 动作队列 + 去噪循环内重规划 | — | — | 部分 | 仍受去噪耗时约束；本文用独立线程 + ZOH 完全解耦 |
| **Consistency Policy** [38] / LightDP [57] | 蒸馏到一步 | — | 高频 | 视实现 | 蒸馏可能损失样本多样性 / mode-covering；作者列为 future work 但同时引 [65] 承认风险 |
| **HDP** [33] / HiRT** [64] | 高层目标/ VLM 规划 + 低层轨迹 | 轨迹生成 | — | — | 低层非力条件闭环；未针对 >10 Hz 振荡激励设计 |
| **FoAR** [15] | 反应式力策略 | — | — | — | 缺分层规划能力，难做多阶段拆解 |
| **DPA-FTG (Ours)** | slow DDPM（VQ-VAE 词表 token）+ fast GRU | **高频运动生成（参数化振荡）** | **60 Hz** | 否（chunk 内闭环） | 急性角外推失败；无 recovery primitive；词表需预训练 |

**面试 Tip（被问到“和 RDP 有什么区别”时怎么答）**：不要说“我们更快/更好”，要说**目标函数不同**——RDP 的快层是**位置修正器**（把 tactile 变形成位置修正量），DPA-FTG 的快层是**轨迹生成器**（把 latent primitive 参数化的振荡剖线逐拍展开、并在展开过程中被力改写）；因此本文的 chunking 从动作空间搬到 latent 空间，衡量指标也必须是 **peak contact force / execution quality** 而不是到位精度或成功率单一数字。补一句诚实的边界：**本文实测 RDP Mean Exec. Speed 0.89 高于本方法的 0.85，本方法是用速度换安全（Task Success 33.3% → 100.0%，Peak 44.7 N → 27.7 N）**。再补一句样本量：每方法仅 15 次 in-distribution 试验，作者自陈这是真实硬件 + 复位时间带来的约束。

---

## 8 · GitHub-validated pitfalls（atlas 联动, 2026-12-17）

**Repo 信号核查（诚实注明）**：论文全文**未出现任何 `github.com` 链接**，因此**不存在可验证的官方 repo / commit / issue 流**；文中唯一外部链接是演示视频 `https://youtu.be/5pP2cpnkbrE`（不属于代码仓库）。以下 3 条 pitfall **不是 issue 验证结果**，而是由 §6 的失败模式 + §4 的方法约束**机械推导**而来，未经社区验证。

**Pitfall 1 — 离散 argmin 导致“意图悬崖”，不是平滑退化**
- *机制来源*：§6 失败模式 A（Latent Mismatch，2/10 Unsafe Completion）＋ §2.3 式 11 的最近邻量化 $z_k=\arg\min_{e\in\mathcal{C}}\|\tilde z-e\|_2$。
- *推理*：argmin 不可微、且无距离阈值门控。连续扩散输出只要跨过词表中垂面，整段 12 拍（≈200 ms）的意图就一次性翻转，而 60 Hz 力闭环只能在**错误意图内部**做柔顺调节——低层越忠实，错误 $z_k$ 的后果越硬（原文观测到 Quality 掉到 1、$\|\mathbf{F}\|_{\max}\ge 40$ N）。工程含义：任何“多加一点角点数据 + 换更强视觉骨干”的修复都会移动词表边界，需要重新评估全部 corner 过渡；且词表利用率（某 $e_k$ 是否已被 planner 边缘化）没有任何监控量。可考虑加入 max-distance 拒绝 + 保持上一 token（fallback 到 $z_{curr}$）的门控，论文未实现。

**Pitfall 2 — “只有成功演示”＋无 recovery primitive ⇒ 失接触即不可恢复**
- *机制来源*：§6 失败模式 B（Compounding Drift，1/10 Abort）＋ §5.2 数据约束（51 条成功人类演示，17/17/17）＋ §2.4 训练目标 $\mathcal{L}_{motion}=\sum_t\|\mathbf{a}_t-\mathbf{a}_t^{expert}\|_2^2$（只在成功轨迹上回归，加噪扰动的是**输入**而非**状态**）。
- *推理*：底层 GRU 的力去噪训练让它在**演示覆盖的流形内**很稳，但一旦凿尖横向滑出粘接界面（分布外状态），没有一条正样本告诉它“滑了该怎么回去”，于是误差单调累积到顶死/超程触发停机。工程含义：**换材质、换夹具、加角点数据都不会修这条**，必须补失败恢复演示或加独立的恢复原语（作者只把“自动词表发现”列 future work，未列恢复专项目标）。

**Pitfall 3 — Planner 200 ms ≈ 5 Hz 周期，ZOH 无陈旧度超时 ⇒ 卡顿会静默变成“执行旧意图”**
- *机制来源*：§4.5 异步部署（planner thread 去噪 ≈ 200 ms；control thread 60 Hz / 16 ms tick；atomic buffer + Zero-Order Hold，“controller simply continues executing the last known valid intent until a new strategy is published”）＋ §4 时间预算无余量。
- *推理*：planner 的时延恰好等于其 5 Hz 周期，任何 GPU 抢占/视觉预处理排队都会让实际规划率跌破 5 Hz；而控制线程对 $z_{curr}$ **没有新鲜度检查**（论文未描述 token 时间戳 / 超时回退 / 心跳），所以 planner 卡住时系统不会降级报错，而是**无限期执行陈旧意图**——在刚性接触下这正是 §6 描述的“unbounded force growth”风险面。工程含义：复现时必须自加 `token_age_ms > threshold` 的降级策略（如降速/回撤/软停），并把 planner 到控制线程的时间戳一并入日志，否则压测时看到的会是“偶发力尖峰”而不是“planner 掉帧”。

---

[← Back to Manipulation Imitation Learning README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文（2608.03103，全文截断版）· §4 中论文未报告的硬件/显存/参数量均已标注，未在真机复现的数字标 `UNVERIFIED`；§8 无官方 repo 信号，pitfall 为推导而非 issue 验证

[//]: # "<!-- source: https://arxiv.org/abs/2608.03103 -->"
