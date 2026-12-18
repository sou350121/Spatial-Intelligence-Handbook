[//]: # "<!-- ontology-5axis
problem: VSLAM
representation: pointmap
sensor: mono
paradigm: 3R-SLAM-hybrid
time: incremental
ref: ../../cheat-sheet/ontology.md §5
-->"

# Coop3rSLAM：无基础设施的协作 SLAM，以 feed-forward 三维重建先验为驱动 (Coop3rSLAM: Infrastructure-less Cooperative SLAM with Feed-forward 3D Reconstruction Priors)

> **发布时间**：2026-12（arXiv:2612.25705）
> **论文 / 模型名**：Coop3rSLAM
> **核心定位**：把多智能体 C-SLAM 里"稀疏特征 + 耦合全局 PGO"的脆弱范式，换成"用 MASt3R 稠密先验把对端关键帧直接重定位进本地地图，从而让地图对齐退化成一次直接对应（direct correspondence）配准"——单目、去中心化、无需服务器，全局 ATE 5.80 cm。

去中心化 C-SLAM 长期卡在两件事上：稀疏 2D 特征跨视角匹配不出足够好的跨智能体约束；所有约束又被塞进一个耦合的全局 PGO，一个智能体的误差会拉到所有人。Coop3rSLAM 的做法是**解耦**：本地轨迹优化归本地，跨智能体只做"重定位→对应→对齐"，并靠 FSQ 把每帧压缩到 ~19 KB 才能在 P2P 链路上跑。

---

## X-Ray 开场

三个拿着手机/XR 头显的人在同一间屋子里各自跑单目 SLAM，想让彼此的轨迹落到同一个全局坐标系里。传统做法是互换 ORB/SIFT 描述子、靠稀疏特征算相对位姿、再一起解一个联合位姿图——视角一变就匹配不上，且全局 PGO 一冷启动就扭曲地图。本文的答案是：**让接收方用自己的 3D 重建先验，把对方的"影子帧"直接重定位进自己的地图**；一旦重定位成功，同一个物理关键帧在两个坐标系里的位姿就成了天然的一对一对应点，地图对齐就变成 Umeyama + 两阶段 PGO 的配准问题，而不再是全局联合优化。对于 Spatial AI 研究者，这意味着 **feed-forward 3D foundation model（MASt3R）的 pointmap 先验本身就可以当作跨智能体的几何约束源**，单智能体 SLAM 的"重定位"能力可以横向复用成协作的"通信原语"。

---

## 📍 研究全景时间线

```
2010 ───────────────────────────────────────────────────────────────────► 2026
 │
 ├─ 2010  Cunningham et al.: 分布式 PGO 的早期形态
 ├─ 2018  PCM (Mangelson) / 2020 GNC (Yang): 跨智能体 outlier 剔除工具箱
 ├─ 2019  CCM-SLAM (Schmuck & Chli): 集中式服务器 + 子地图合并
 ├─ 2020  DOOR-SLAM (Lajoie) ── CarMap (Ahmad): 去中心化/云拼接两条线
 ├─ 2021  Kimera-Multi (Chang): stereo+IMU, PCM+GNC, 分布式闭环
 ├─ 2022  SwarmMap / Edge-SLAM / Cappella(UWB)
 ├─ 2023  COVINS-G (Patel): 通用集中式后端, VIO/IMU 版
 ├─ 2023  ARKit P2P (Apple): 商业 P2P，但 upfront transfer + 无法对齐后续区域
 ├─ 2024  Swarm-SLAM (Lajoie & Beltrame): 稀疏预算闭环, stereo
 ├─ 2024  DUSt3R → MASt3R (Leroy): 前馈稠密 pointmap + 局部特征匹配头
 ├─ 2025  MASt3R-SLAM (Murai) / MASt3R-SfM / VGGT-SLAM: 单智能体 3R-SLAM 兴起
 ├─ 2025  Google Cloud Anchors: 商业集中式云锚点
 │
 └─► ★ 2026  Coop3rSLAM（本文）: 首个把 3R 先验用于去中心化 C-SLAM
             解耦 "local PGO ↔ inter-agent alignment"，输出直接对应
             单目 / 5.80 cm ATE / 1.73 MB TX / Wi-Fi Direct 实机 8.62 FPS
             △ 局限: ≤4 智能体、静态场景、单目无绝对尺度、无重叠区 ≥6 cm 误差
```

**本文局限（论文 §6 自陈）**：（1）重定位精度强依赖视角重叠，跨弱重叠轨迹（MH04/MH05 与 MH01/MH02）误差 ≥6 cm（Table 4），"用户从未共同观测的区域无法对齐"；（2）单目导致每个智能体地图尺度各自任意，跨智能体相对尺度只能从重定位中估计，所以 Table 5 里 stereo 的 Swarm-SLAM（7.5 cm）略优于本文（7.8 cm）；（3）仅在静态场景、最多 4 个智能体验证；（4）Wi-Fi Direct 的 client-to-client 流量要经 Group Owner 中继，已成双跳。

---

## 1 · 核心架构 / 方法总览

Coop3rSLAM 是**在现有单智能体 3R-SLAM（MASt3R-SLAM）之上做加法**：本地建图沿用 MASt3R 的视觉里程计 + 本地 PGO，新增协作层包含四个模块。

### 1.1 模块 / 组件对比表

| 模块 | 输入 | 输出 | 训练/推理差异 | 备注 |
|---|---|---|---|---|
| **Local Mapping**（复用 MASt3R-SLAM） | 单目 RGB 帧、内参/畸变（论文 §5.1 说明已提供） | 本地关键帧位姿 `T`（Sim(3)）、pointmap、置信度、本地因子图 | ViT encoder + cross-attn decoder 推理（FP16）；retrieval head FP32 | 论文未报告其自身训练细节，直接复用 |
| **Orchestration** | 周期 beacon、成功重定位 ID、对齐后的 peer 位姿 | 连接建立（UDP beacon + WebSocket）、发送调度 | 纯推理，无需训练 | 5 GHz Wi-Fi Direct，一个 Group Owner + wpa_supplicant 客户端；NTP 时钟同步 |
| **Shadow Frame Relocalization** | 收到的 shadow frame（仅编码特征 + positional encoding，**不含位姿**） | 该帧在本地位图里的 Sim(3) 位姿（成功则入 Shadow Cache） | 推理；本地 Gauss-Newton 二阶优化 | 候选发现（扩展窗口 w）+ match fraction 打分 + 重定位 |
| **Admission Control** | 重定位结果 | 接受 / 拒绝 / 下行对齐专用的降权约束 | 纯规则，无参数需环境调参 | step guard（发散检测）+ depth guard（相对 pointmap 深度）+ 重试缓冲 |
| **Shadow Map Alignment** | 已接受的重定位对、对端 shadow map 消息 | 对齐后轨迹，供 selective sharing 用 | 推理（Umeyama 闭式解 + 两段 GTSAM PGO） | ① Umeyama → ② Joint Alignment（刚性）→ ③ Deformable Alignment（变形） |
| **Map-aware Selective Sharing** | 已对齐 peer 位姿、已发送 shadow 帧的覆盖点 | 决定本轮发哪个候选关键帧（或跳过） | 纯几何推理 | novel overlap > covered overlap 才发；peer chaining 限 ≤1 跳 |
| **FSQ Codec** | MASt3R 1024-D encoder token | 192 bit/token 的整数码流 | **需要训练**：FSQ 自编码器 + 两个蒸馏目标 | 训练数据：室内 (Dai 2017; Yeshwanth 2023) + 室外 (Geiger 2012; Sun 2020; Caesar 2020; Wu* 2026) |

### 1.2 关键机制

**⚡ Eureka Moment：同一个物理关键帧，在两个智能体的地图里应当占据同一个位姿——所以"重定位"直接给出 `I ∈ Sim(3)` 的恒等约束，多智能体合并就退化成了带已知一对一对应的配准问题，而不再是耦合全局 PGO。**

围绕这个不变量的三处实现要点：

1. **Shadow frame 不带位姿发出**（§3.5）：发送方只打包编码特征（可选内参、可选时间戳），因为接收方会自己赋新位姿。这把"通信代价"从带宽转移成了接收端的推理代价（§6 原话：*the cost of cooperation shifts from the network to receiver-side inference, and where relocalizations land in a peer's map matters more than how many frames are sent*）。
2. **候选发现必须扩展窗口**：单智能体 SLAM 的候选检索假设连续帧视角变化小，跨智能体视角差大时初始 top-k 常常"看不到同一个物体"（Figure 3 的工业储罐例子）。Coop3rSLAM 用 w=3 的前后邻域扩展候选池，再以 match fraction `m(i,j)` 选最优并卡阈值 τ_match=0.3。
3. **两级 PGO 而非一次冷启动联合优化**：Joint Alignment 保持每张地图刚性、只解相对 Sim(3)，并用 Cauchy 权重压掉坏约束；Deformable Alignment 才放开每个关键帧位姿去吸收残留漂移与尺度差。这样避免"冷启动耦合 PGO 造成严重地图扭曲"（§1 原文表述）。

### 1.3 信息流 / 架构图

```
        ┌────────────── 智能体 A（ego）───────────────┐
        │                                             │
 RGB ──► Local Mapping (MASt3R-SLAM 复用)             │
        │    ├─ 本地关键帧 + pointmap + 本地 PGO       │
        │    └──────────────► Local Keyframe Cache ───┼──┐
        │                                             │  │
        │  Orchestration ◄─── beacon / success IDs ───┼──┼── P2P (Wi-Fi Direct)
        │    │                                        │  │       │
        │    ├─ Shadow Map 消息 ───────────────────────┼──┼───────┤
        │    └─ 选中的 shadow frame (FSQ, ~19 KB) ─────┼──┼───────┤
        │                                             │  │       │
        └─────────────────────────────────────────────┘  │       ▼
                                                          │   智能体 B 发来的
                                                          ▼   shadow frame
                          ┌─── Shadow Frame Relocalization ───────────────┐
                          │ ① 检索种子候选 top-k (k=3)                     │
                          │ ② 扩展窗口 w=3 → k 个候选池                     │
                          │ ③ 池内按 match fraction m(i,j) 选最佳          │
                          │ ④ Gauss-Newton 本地 PGO 优化 shadow pose        │
                          └───────────────┬──────────────────────────────┘
                                          ▼
                          ┌─── Admission Control ────────────────────────┐
                          │ step guard（零更新 / 发散 / inf）              │
                          │ depth guard（位移 ≳ 候选 pointmap 中位深度 1 个量级）│
                          │ 通过 → Shadow Cache；未过严格阈值但部分支撑 →    │
                          │   仅下行对齐用降权约束（不扰动本地地图）        │
                          │ 失败 → retry buffer（新关键帧到来时重打分最多重试一次）│
                          └───────────────┬──────────────────────────────┘
                                          ▼
                          ┌─── Shadow Map Alignment ─────────────────────┐
                          │ Umeyama (闭式 Sim(3))                         │
                          │   → Joint Alignment  (刚性，Cauchy-LM)        │
                          │   → Deformable Alignment (全帧可变，Sim(3) log) │
                          └───────────────┬──────────────────────────────┘
                                          ▼
                          已对齐 shadow map ──► Map-aware Selective Sharing
                          （几何 view-overlap + novel overlap 打分）
                                          │
                                          └──► 回馈 Orchestration，决定下一帧发谁
```

---

## 2 · 数学核心

📌 **Napkin Formula**

> **恒等不变量 + 最小二乘**：若 `T_a` 是智能体 a 的关键帧位姿，`T_b` 是同一帧在智能体 b 地图里重定位后的位姿，`T_a^b` 是 a→b 的 Sim(3) 对齐，则
> `r = log_Sim(3)((T_b)^{-1} · T_a^b · T_a) → 0`
> 而 `T_a^b` 由 Umeyama 闭式解给出；带宽预算则是 `640 tokens × 192 bits ≈ 15 KB`（实测 ~19 KB 含封装）。

### 2.1 目标：把多智能体协作变成"对齐"而非"联合优化"

传统 C-SLAM 解的是所有智能体位姿 + 所有跨智能体约束的联合 PGO；Coop3rSLAM 拆成两步：
（a）本地 PGO 只优化本地关键帧 + 被重定位的 shadow frame；
（b）对齐阶段只解相对 Sim(3)（刚性子阶段）和每个地图内部的变形（第二子阶段）。

### 2.2 候选打分：match fraction（对称匹配率）

$$m(i,j)=\frac{1}{2}\left(\frac{|\mathcal{V}_{i\to j}|}{N_{i}}+\frac{|\mathcal{V}_{j\to i}|}{N_{j}}\right)$$

- `i`：shadow frame；`j`：候选本地关键帧；
- `N_i, N_j`：两帧总像素数；
- `𝒱_{i→j}, 𝒱_{j→i}`：由特征 + pointmap `X` + 置信度 `C` 导出的"几何有效且高置信"像素对应集合。

**直觉**：双向归一化，避免"一方向匹配多、另一方向无支撑"的假匹配；`m` 超过 τ_match=0.3 才允许进入重定位/重试。

### 2.3 本地重定位：本地 PGO

$$\{\mathbf{T}_{i}^{\star}\}_{i\in\mathcal{V}}=\arg\min_{\{\mathbf{T}_{i}\}_{i\in\mathcal{V}}}\sum_{(i,j)\in\mathcal{E}} r_{i,j}(\mathbf{T}_i,\mathbf{T}_j)$$

- 优化变量是 Sim(3) 位姿集合 `{T_i}`，边集 `ℰ` 由候选帧指向 shadow frame；
- 有内参 `K` 时 `r_{i,j}` 是像素重投影误差；无标定时退化为 ray projection error；
- 求解器：二阶 Gauss-Newton（配合阻尼以对抗 Cholesky 数值不稳定）。

### 2.4 初始对齐：Umeyama

$$\mathbf{T}_a^b=\arg\min_{s,\mathbf{R},\mathbf{t},\ \mathbf{R}\in SO(3)}\sum_{k=1}^{N}\left\|\mathbf{q}_k-\left(s\mathbf{R}\mathbf{p}_k+\mathbf{t}\right)\right\|_2^2$$

- `p_k`：来自智能体 a 关键帧位姿 `T_a` 的 3D 位置；`q_k`：来自 b 中对应 shadow frame 位姿 `T_b` 的 3D 位置；
- `s ∈ ℝ⁺`（单目 → 必须有尺度）、`R ∈ SO(3)`、`t ∈ ℝ³`，既得矩阵形式 `T_a^b = [sR  t]`；
- 闭式解，对应点成对来自**双向**池化（ego 侧重定位 + peer 侧重定位都收）。

### 2.5 Joint Alignment 的跨智能体残差

$$\mathbf{r}^{a\rightarrow b}=\log_{\mathrm{Sim}(3)}\!\left((\mathbf{T}_b)^{-1}\mathbf{T}_a^b\mathbf{T}_a\right)\in\mathbb{R}^7$$

- 7 维 = 3 旋转 + 3 平移 + 1 尺度；`T_a` 是 a 的本地关键帧，`T_b` 是 b 地图里对应的 shadow frame；
- 内部约束（同智能体内关键帧–shadow frame）把地图"钉成刚体"，跨智能体边只允许改变 `T_a^b`；
- 用 Cauchy 加权代价 + 鲁棒 Levenberg-Marquardt，**降权坏约束**而非硬剔除。

### 2.6 Deformable Alignment 的两个残差

内部（保持轨迹形状）：

$$\mathbf{Z}_{ji}^a=(\mathbf{T}_j^a)^{-1}\mathbf{T}_i^a,\qquad \mathbf{r}_{ji}^a=\log_{\mathrm{Sim}(3)}\!\left((\mathbf{Z}_{ji}^a)^{-1}(\mathbf{T}_j^a)^{-1}\mathbf{T}_i^a\right)$$

跨智能体（用重定位时测得的候选–shadow 相对位姿 `Z_{a,i}^{b,c}` 作为观测）：

$$\mathbf{r}_{a,i}^{b,c}=\log_{\mathrm{Sim}(3)}\!\left((\mathbf{Z}_{a,i}^{b,c})^{-1}(\mathbf{T}_c^b)^{-1}\mathbf{T}_i^a\right)$$

**直觉**：内部残差惩罚"轨迹变形"、外部残差惩罚"对应点没对齐"，两者拉扯的平衡点就是"吸收残留漂移但仍保持轨迹形状"的解。每个关键帧最多连 k=3 条跨智能体边。

### 2.7 通信压缩：FSQ

- 每个 MASt3R encoder token `f ∈ ℝ^{1024}` 经 MLP 编码到 `D=64` 维潜变量；每维被约束并取整到 `L=8` 个格点；
- 代价：`D log₂L = 64 × 3 = 192 bits / token`（对比原始 1024 FP32 = 32,768 bits，压缩 >100×）；
- 无 codebook（与 K-means VQ 的本质区别），梯度用 straight-through estimator 穿过取整；
- 训练目标：

$$\mathcal{L}=\mathcal{L}_{\mathrm{recon}}+\lambda_{\mathrm{ret}}\mathcal{L}_{\mathrm{ret}}+\lambda_{\mathrm{dist}}\mathcal{L}_{\mathrm{dist}},\qquad \lambda_{\mathrm{ret}}=\lambda_{\mathrm{dist}}=0.5$$

其中 `L_recon = ‖f̃ − f̂̃‖²₂ + (1 − cos(f, f̂))`（`·̃` 表示逐维标准化）。**论文明确说单靠重建目标不够**：平均重建好的 token 仍可能丢掉 MASt3R 检索/匹配依赖的信息，所以额外把原始 token 与重建 token 都送进冻结的 MASt3R 组件——`L_ret` 对齐 whitened retrieval descriptor 与检索注意力权重，`L_dist` 对齐解码出的 pointmap / descriptor / confidence。

---

## 3 · 带数字走一遍（玩具设定）

> 以下数值为**人为构造的低维玩具示例**，用于演示公式行为，非论文实测数据。

### 3.1 两智能体、4 对对应点（含 1 个坏重定位）

设真实相对变换为：尺度 `s=1.7`、`R` 为绕 z 轴 90° 旋转（`R p = (−y, x, z)`）、`t=(0.5, −0.3, 0.2)`。
智能体 a 的关键帧位置 `p_k` 与 b 中 shadow frame 位置 `q_k = sR p_k + t`：

| k | `p_k` | `q_k`（理想） | 若重定位失败 |
|---|---|---|---|
| 1 | (1, 0, 0) | (0.5, 1.4, 0.2) | — |
| 2 | (0, 1, 0) | (−1.2, −0.3, 0.2) | — |
| 3 | (1, 1, 0) | (−1.2, 1.4, 0.2) | **坏：误配到 (−1.2, 5.4, 0.2)** |
| 4 | (2, 0, 0) | (0.5, 3.1, 0.2) | — |

- 只用 (1,2,4) 三个好点时，Umeyama 恰好恢复 `s=1.7, R=90°, t=(0.5,−0.3,0.2)`，理想残差 `r = log(I) = 0`。
- 把坏点 3 也喂进去：因为 `‖q₃−q̂₃‖ = 4.0`，而好点残差为 0，Umeyama 的闭式解会被拉偏（`s`、`t` 都偏），**这就是论文说 Umeyama "把每一对都当成同样正确、且保持地图刚性"的问题**。
- Joint Alignment 用 Cauchy 权重：残差 4.0 的边权重 ≈ `1/(1+(4.0/c)²)`，若 `c` 取与 good residual 同量级（如 0.3），权重 ≈ `1/(1+178) ≈ 0.0056`，基本被剔除；好边权重 ≈ 1，于是 `T_a^b` 回到真值。**结论：Cauchy 加权不是锦上添花，是把"重定位一旦误判就毁整张图"的风险压下去的必要手段。**

### 3.2 字节预算核对（这组数字与论文完全一致）

- 一张 `320×512` 的 EuRoC 图像 → `640` tokens × `1024` 维；
- 未压缩 FP32：`640 × 1024 × 4 B = 2,621,440 B = 2.62 MB`（论文 §3.5 写 "2.62 megabytes (MB)"；§5.4 报 FP32 包体为 "2.64 MB"，差异来自封装/内参等额外字段）；
- FSQ：`640 × 192 bit = 122,880 bit = 15,360 B ≈ 15 KB`，加上 positional encoding / frame ID 等封装后实测 **19.4 KB**（Table 6）。
- 与 Table 6 的对照：`2.64 MB → 1.32 MB（FP16 对折）→ 494 KB（K-means VQ）→ 19.4 KB（FSQ）`，四智能体 ATE 反而从 5.95/7.89/7.10/7.52 降到 **5.33/6.16/6.17/6.42**。

### 3.3 有限状态机的"代价感知"

论文 §5.5 报：selective sharing 决策 + shadow map alignment 平均只需 **35–40 ms**，而单次 shadow frame relocalization 要 **0.3 s**——但因为它是**异步**且**间歇**执行，不阻塞本地建图与本地 PGO。所以"接收端推理代价"并非均摊到每帧，而是按重定位到达率摊。这就是窗口从 `w=0` 涨到 `w=5`、FPS 只从 17.87 降到 15.62 的原因（Table 7，四智能体双桌面配置）。

---

## 4 · 工程视角

以下数字**全部逐字取自论文**，未报告项明确标注。

| 维度 | 论文报告值 | 备注 |
|---|---|---|
| 端到端吞吐（桌面，两智能体） | **38.93 FPS** 平均 | §5.5 |
| 端到端吞吐（笔记本原型，两智能体） | **9.18 FPS** | RTX 4060 laptop, 8 GB |
| 端到端吞吐（笔记本原型，四智能体） | **8.62 FPS**（摘要写作 8.6 FPS） | 相对单智能体最多降 2 FPS |
| 窗口敏感性吞吐 | `w=0: 17.87±2.95` → `w=1: 17.06±2.72` → `w=3: 16.22±2.56` → `w=5: 15.62±2.50` FPS | 四智能体跑在两台桌面机上（脚注说明因此低于 §5.5 的两智能体桌面 FPS） |
| Selective sharing + map alignment 计算开销 | **35–40 ms** 平均 | §5.5 |
| 单次 shadow frame relocalization | **0.3 s** | 异步、间歇，不阻塞其他模块 |
| GPU 内存（笔记本）Reserved | Coop3rSLAM **2.63 GB** vs MASt3R-SLAM **2.31 GB**，+0.32 GB (**+13.9%**) | Table 8 |
| GPU 内存（笔记本）Peak | **5.79 GB** vs **5.10 GB**，+0.69 GB (**+13.5%**) | 摘要写"0.7 GB more"，在 8 GB 笔记本上限内 |
| 每帧包体 | FSQ **19.4 KB**（摘要/§5.5 写 ~19 KB）；FP16 **1.32 MB**；K-means VQ **494 KB**；无压缩 **2.64 MB** | Table 6 |
| 单次运行每智能体总发送量 | **1.73 MB** | Table 1, TX |
| 端到端 shadow frame 延迟（2 智能体） | FSQ 中位 **47 ms**，p90 **96 ms**；None(2.6 MB) 中位 **318 ms**；FP16(1.3 MB) **159 ms**；FP16+Codebook **181 ms** | Figure 11 |
| 端到端延迟（3 / 4 智能体） | FSQ 中位 **54 ms / 58 ms**；p90 **205 ms / 267 ms**；基线中位 **295–596 ms**（3）/ **276–585 ms**（4） | FSQ p90 仍低于所有基线的中位数 |
| 信道占用 | FSQ 空中时间中位 **10–14 ms**；重叠传输率 **26–43%**（None 为 71–80%）；经 GO 中继附加 **3–9 ms**（None/FP16 为 **234–290 ms**） | 4 智能体最忙一秒 FSQ 峰值 **1.4 Mbps**，None 峰值 **82 Mbps** |
| 可靠性 | **993** 帧全部到达，**无丢帧**；链路层 Wi-Fi 丢包 ≤ **0.14%**，TCP 重传 ≤ **1.6%** | WebSocket over TCP |
| 训练/推理精度策略 | ViT encoder + cross-attn decoder **FP16**；dense prediction heads **FP16/TF32 混合算、FP32 I/O**；retrieval head **FP32** | §4；固定 shape TensorRT engine + CUDA Graph replay |
| 硬件 | trace-driven：桌面 **RTX 4090 24 GB**；real-world：商用笔记本 **RTX 4060 8 GB**；XR 头显/RealSense 经 serial 接入 | §5.1 |
| 网络 | **5 GHz Wi-Fi Direct**（1 个 Group Owner + wpa_supplicant 客户端），UDP beacon，持久 WebSocket 传帧与因子图更新，**NTP** 同步时钟 | §4 |
| 关键超参 | `w=3`，`k=3`，`τ_match=0.3`（后两者继承 MASt3R-SLAM），FSQ `D=64, L=8`，`λ_ret=λ_dist=0.5` | §4 |
| 内存工程 | shadow cache 数据**多数生命周期留在 CPU**，shadow frame 重定位时**搬家一次**到 GPU，shadow map 对齐时**短暂**上 GPU 再搬回；周期性释放 CUDA memory cache | §5.5 |

**Trade-off 总结（可面试复述）**：
- **带宽 ↔ 精度**：None→FSQ 包体降 ~136×，ATE 反而在四个四智能体序列上都略优（Table 6），所以"少发但发对地方"优于"多发"；真正约束不再是包体而是**重定位落点分布**。
- **窗口 w ↔ 吞吐**：w 从 0→5 精度单调改善（四序列中三个在 w=5 最低），代价是 FPS 从 17.87→15.62；作者选 w=3 而非 w=5，是"精度已足够 + 计算可接受"的折中。
- **中继跳数 ↔ 拓扑**：Wi-Fi Direct client-to-client 要经 Group Owner，等于每帧两跳；这使 FSQ 的"短空中时间"收益被放大（None 中继附加 234–290 ms）。
- **peer chaining ↔ 误差累积**：Sim(3) 逐跳复合会累积旋转/平移/尺度误差，因此**显式限制最多 1 个中间智能体**。

---

## 5 · 数据与评测

### 5.1 数据集（逐字）

| 数据集 | 用途 | 构型 | 采集/真值 |
|---|---|---|---|
| **EuRoC** (Burri et al., 2016) machine hall (MH) 轨迹 | 精度主评测 | 两智能体：`MH12`（MH01+MH02）、`MH45`（MH04+MH05）；四智能体：`MH1235`、`MH1245`、`MH1345`、`MH2345`（命名规则：MH1234 = 四智能体分别跑 MH01/02/03/04） | 标准 EuRoC |
| **ARCore**（自定义真实基准） | 精度对比（对标商业方案） | 三智能体（1 leader + 2 peers），`x + y + z` 表示各自轨迹；三种运动模式 **f**orward-and-backward、**c**ircle、**l**ong-horizon（l 会离开再返回、造成视觉重叠暂时丢失与更大累积漂移） | **Pixel 10** 手机录制 camera + IMU 轨迹；真值来自 **8 摄像头 Vicon** 动捕棚 |
| **Office**（自定义真实基准） | 系统评测 / 部署可行性 case study | 最多 **4** 个用户自由移动 | XR 头显第一人称视频经 serial 传给笔记本（论文说明为 case study，未报告其 ATE 数值） |
| FSQ codec 训练数据 | 离线训练自编码器 | 室内（Dai 2017；Yeshwanth 2023）+ 室外（Geiger 2012；Sun 2020；Caesar 2020；Wu* 2026） | — |

### 5.2 基线（逐字，含传感器配置）

- **集中式**：`COVINS-G`（Stereo 与 Mono+IMU 两版，Patel et al. 2023）、`CarMap`（Stereo，ORB 前端，Ahmad et al. 2020）、`Cloud Anchor`（Google 2025，商业 ARCore SDK，单目+IMU，集中式）。
- **去中心化**：`Kimera-Multi`（Stereo+IMU，Chang et al. 2021）、`Swarm-SLAM`（Stereo，Lajoie & Beltrame 2024）。
- 论文强调："**All baselines use stereo and/or IMU sensors**"，而 Coop3rSLAM 是纯单目。

### 5.3 指标与评测条件

- 指标：**ATE RMSE**，$e_{ATE}=\sqrt{\tfrac{1}{K}\sum_{k=1}^{K}\left\|\mathbf{x}_k\boxminus\hat{\mathbf{x}}_k^{+}\right\|_2^2}$，其中 `x_k` 为真值位姿、`x̂_k⁺` 为对齐后的估计位移、`K` 为位姿/关键帧数。
- 评测方式：**把所有智能体的估计轨迹拼成一张 combined map**，再按标准单目/立体 SLAM 评测流程算 ATE（即度量的是"共同全局坐标系的精度"而非单智能体轨迹精度）。
- 重复性：EuRoC 每个配置跑 **5** 次，报 mean ± std；ablation 每个配置跑 **3** 次（四序列共 12 个 agent 实例）。
- 感知条件：**camera intrinsics 与 distortion coefficients 已提供给每个 agent**（即非完全无标定）。
- 补充对照：Table 5 的"约束估计方法替换"实验在 MH12 与 MH45 上，用**同一批 query/candidate 帧**，并让各基线使用其自身 rejection policy，公平对比"谁来估计跨智能体约束"。

### 5.4 关键结论（数字逐字）

- EuRoC 总平均 ATE **5.80 ± 0.11 cm**（Table 1），对比 `COVINS-G (Stereo)` **6.71 ± 0.35**、`COVINS-G (Mono+IMU)` **7.91 ± 5.63**、`CarMap` **9.14 ± 1.18**、`Kimera-Multi` **16.92 ± 3.24**、`Swarm-SLAM` **8.57 ± 1.66**。
- 分序列：MH12 **2.35 ± 0.05**、MH45 **8.34 ± 0.12**、MH1235 **5.33 ± 0.22**、MH1245 **6.16 ± 0.14**、MH1345 **6.17 ± 0.07**、MH2345 **6.42 ± 0.03**；摘要/引言写"**2.35 to 8.34 cm** global map error on the EuRoC dataset"。
- 摘要/引言/结论口径：**32.3%–65.7%** better accuracy over decentralized baselines；匹配或超过集中式，同时 **2.7×–43.2×** 更低数据传输。Table 1 caption 的口径是"transmitting **2.7–5×** less data than the distributed baselines"（TX 1.73 MB vs Swarm-SLAM 8.67 MB / Kimera-Multi 4.59 MB；集中式为 74.78 / 56.75 / 30.25 MB）。
- ARCore（Table 2）：Cloud Anchor 平均 **36.9 cm** → Coop3rSLAM 平均 **5.2 cm**，减小 **85.9%**，逐组合范围 **74.2%**（c+c+l）到 **93.3%**（c+f+f）；Coop3rSLAM 最低 **2.7 cm**（c+c+f）与 **4.4 cm**（c+f+f），长组合维持 **5.6–6.5 cm**。
- 单对重定位精度（Table 4）：全部被评测 shadow relocalization 平均 **7.32 ± 3.05 cm**；MH01↔MH02 之间约 **2.53 cm** / **2.61 cm**；MH03→MH02 **1.87 cm**；其余多数 **≥6 cm**（如 MH05→MH01 **10.68 ± 3.1**）。
- Ablation（Table 3，四序列 ATE / 成功率）：完整系统 **5.33 / 6.16 / 6.17 / 6.42 cm，全部 100%**；`− Extended Window` 成功率最低仅 **16.7%–25.0%**；`− Damping` 在 MH2345 达 **265.23 cm**；`− Rejection Guards` MH2345 **100.76 cm**；`− Selective Sharing` 使 MH1245 成功率 **41.7%**、MH2345 ATE **78.00 cm**。
- 约束估计器替换（Table 5）：Kimera-Multi **25.0 → 9.4**，CarMap **16.0 → 9.4**，COVINS-G **7.0 → 6.8**，Swarm-SLAM **7.5 → 7.8**（**唯一略优于本文者，但需 stereo**）。

---

## 6 · 能力与失败模式

### 能做

- 纯**单目**、**无服务器**、**点对点**下建立共享 6-DoF 参考系；5.80 cm 平均 ATE 达到集中式水准。
- 在**任意单目尺度**下工作：尺度由 Umeyama + Joint Alignment 相对估计；depth guard 因基于候选 pointmap 深度而**自适应每个智能体的地图尺度、无需按环境调参**（§3.2 明说）。
- 运行中**迟到加入 / 掉线重连**的潜力：论文指出"agents need only shadow frames rather than the session history"，视作自然扩展（§6，属 future direction，非已验证能力）。
- 跨视角重定位优于稀疏描述子：Table 5 显示在相同 query/candidate 帧上，Coop3rSLAM 的约束估计器显著好于 Kimera-Multi（25.0→9.4）与 CarMap（16.0→9.4）。
- 低带宽下的**运行间一致性**：论文强调 Coop3rSLAM 除 MH1235 外在所有配置中 std 最低（COVINS-G Mono+IMU 在 MH1245 std 高达 16.98 cm，而 Coop3rSLAM ≤ **0.22 cm**）。

### 不能做 / 失败模式（机制明确）

1. **视角不重叠区域无法对齐**：论文直接写 "Coop3rSLAM cannot align regions that users never co-observe"；MH04/MH05 与 MH01/MH02 互换的 shadow frame 误差 ≥6 cm（Table 4）。可靠降权能限制影响，但限制不住"没有约束"。
2. **尺度无绝对锚**：单目 → 每张地图尺度各自任意，"the relative scale between agents is estimated only from relocalizations"；因此 stereo 的 Swarm-SLAM 在约束估计精度上略优（7.8 vs 7.5）。论文建议加 stereo 或 IMU 提供绝对尺度。
3. **Gauss-Newton 零更新静默失败**：Cholesky 分解数值不稳定 → 优化收敛到零更新 → shadow frame 位姿**原样保留种子位姿**（"retains its seed pose from the candidate frame"）。这是最阴险的模式：不报错，但产生一个看似合理的假位姿。论文用阻尼缓解但明说"not always effective"，因此需要显式 step guard（零更新 / inf / undefined / 最后一步更新大于第一步=发散）。
4. **收敛但漂远的假阳性匹配**：需要 depth guard——"a relocalization is rejected whose pose moved an order of magnitude of the pointmap's depth from its seed pose"。
5. **候选检索的视角差失效**：初始 top-k 候选可能根本看不到 shadow frame 里的物体（Figure 3 工业储罐）；关掉扩展窗口后成功率跌到 16.7%–25.0%。
6. **动态场景未处理**：论文明确列为 future direction——"More agents moving through the scene motivate masking dynamic content before relocalization"；当前未做 masking。
7. **规模与拓扑**：仅在**静态场景、最多 4 个智能体**上验证；client→client 已经要经 Group Owner 中继；更大规模需要 per-peer sharing budget 与 relay-aware topology。
8. **transitive chaining 误差累积**：Sim(3) 复合累加旋转/平移/尺度误差，故**限制 ≤1 个中间智能体**；更长的链就没有对齐手段了。

### 隐含假设 (Hidden Assumptions)

1. **"同一物理帧在两个地图里位姿相同"是恒等约束的前提，但它依赖双方各自局部轨迹无偏**。若发送方的关键帧位姿本身错了（例如模式 3 的零更新），shadow frame 的重定位仍然"成功"（因为对端看到的是真实的当前视角图像），于是恒等约束**把一个正确的观测和一个错误的位姿绑在一起**，只会在 Joint/Deformable 阶段表现为一条大残差边——靠 Cauchy 降权止损，而不是修复。
2. **每对对应是"一对一"的**：一个 shadow frame 配一个候选关键帧（虽允许"up to k constraints per keyframe"，但 `Z_{a,i}^{b,c}` 结构仍以单候选为观测来源）。多候选观测冲突时没有显式的内点模型。
3. **视角重叠即可用、重叠不足即不可用**——这是硬几何假设：跨智能体的 3D 先验只负责"配对"，不负责"补覆盖"；因此任一层（检索 → 扩展窗口 → 重定位 → guards）失败都会导致某个区域完全没有约束，而 Deformable Alignment 无法在无约束区凭空修复。
4. **静态刚性场景**：Deformable Alignment 的 `r_{ji}^a` 惩罚轨迹变形，本质是"场景几何在生成时保持刚性"的假设；运动物体既会污染 pointmap（深度），也会污染 match fraction（高置信但语义漂移的对应）。
5. **通信前提**：beacon 式隐含握手假设"收到 beacon 即双向可通信"（"the assumption is that there is at least a chance that these two users can hear each other"）；Wi-Fi Direct 假设存在**单一 Group Owner**（星型，非真 mesh）；NTP 时钟同步假设可达。
6. **无标定退路存在但未被主评测覆盖**：§3.2 提到"若无标定信息则 `r_{i,j}` 用 ray projection error"，但 §5.1 明确"Camera intrinsics and distortion coefficients are provided to each agent"，即所有主结果都在有内参条件下取得。
7. **FSQ codec 与 MASt3R encoder 强绑定**：codec 是用 MASt3R 的冻结组件做 distillation 训练出来的，编码器换版本 / 换模型 → codec 必须重训；且 TensorRT engine 是**固定 shape** 的，输入分辨率改变会改变 token 数（`640` 这一数字直接来自 320×512 的图像 patch 网格）。
8. **"成功"的定义依赖 100% 全 agent 完成对齐**（ablation 的 Success 指标），但 Table 1 的 ATE 只统计成功运行——所以低成功率配置的 ATE 是在"幸存者"上算的，需结合成功率一起看。

---

## 7 · 与相关工作对比

| 系统 | 架构 | 传感器 | 跨智能体约束来源 | 全局优化形态 | 数据规模/传输 | 关键差异 |
|---|---|---|---|---|---|---|
| **CarMap** (2020) | 云拼接 | Stereo | ORB 特征，地图片段差量上传 | 服务器端 | TX **30.25 MB** | ORB 前端；假设本地有全局地图副本 |
| **COVINS-G** (2023) | 集中式后端 | Stereo / Mono+IMU | 通用后端，轨迹对齐 | 服务器端全局 | TX **74.78 / 56.75 MB** | 通用性最强，但 std 可达 16.98 cm（MH1245, Mono+IMU） |
| **CCM-SLAM / SwarmMap / Edge-SLAM** | 集中式 | — | 子地图上传/流式观测 | 服务器端 | — | 论文归类为集中式，均需 server |
| **Cloud Anchor / ARKit P2P** | 商业集中式 / 商业 P2P | Mono+IMU | 云锚点 / upfront transfer | 云端 / 无 | — | ARCore 基准平均 **36.9 cm**；ARKit 无法对齐初次传输之外探索的区域 |
| **DOOR-SLAM** (2020) | 去中心化 | — | PCM 剔除 | 分布式 PGO | — | 仅 outlier 过滤，不提供稠密几何 |
| **Kimera-Multi** (2021) | 去中心化 | Stereo + IMU | PCM + GNC | 分布式 PGO | TX **4.59 MB** | **16.92 cm** 平均 ATE；约束估计在替换实验中 25.0 cm |
| **Swarm-SLAM** (2024) | 去中心化 | Stereo | 稀疏预算闭环（connectivity maximization） | 分布式 PGO | TX **8.67 MB** | 平均 **8.57 cm**；约束估计 **7.5 cm**（略优于本文 7.8，但需 stereo） |
| **MASt3R-SLAM** (2025) | 单智能体 | Mono | — | 单机本地 PGO | 无跨智能体传输 | Coop3rSLAM 本地建图直接复用其 3R 先验 |
| **VGGT-SLAM 2.0** | 单智能体 | Mono | — | — | — | 同 GPU 级 **3.3 FPS**；MASt3R-SLAM 同 GPU 级 **2 FPS** 或耗尽内存（据 Pang 2026 / Hu 2026 引用） |
| **Coop3rSLAM（本文）** | 去中心化 P2P | **Mono** | **shadow frame 重定位 → 恒等 Sim(3) 对应** | **解耦**：Umeyama → Joint（刚性）→ Deformable | TX **1.73 MB**（每智能体每次） | 平均 **5.80 cm**；唯一实现"重定位即约束"；但 ≤4 智能体、静态场景 |

**面试 Tip（被问到"这和 Kimera-Multi / Swarm-SLAM 到底差在哪"怎么答）**：
> "差别在**约束的语义**，不在优化器。Kimera-Multi 和 Swarm-SLAM 交换的是稀疏描述子，然后用 PCM / GNC 去剔错——约束是'我估计出来的相对位姿'，本身带着估计误差，且要和所有智能体一起进耦合全局 PGO。Coop3rSLAM 交换的是**编码后的关键帧本身**，由接收方用自己的 3D 先验把它重定位进自己的地图；一旦成功，那对帧在共同坐标系下应当完全重合，所以约束是**恒等 Sim(3)**，误差主要来自重定位而非相对位姿估计，且天然一对一，可以直接喂 Umeyama 闭式解。于是全局联合 PGO 被拆成'刚性的相对 Sim(3) 求解 + 局部的变形精修'。代价是——它需要接收端有 3D foundation model 的算力，而且**只在有视角重叠的地方才存在约束**，这是它和稀疏闭环法各自的天花板。"

---

## 8 · GitHub-validated pitfalls（atlas 联动, 2026-12-18）

**关于 repo 的诚实声明**：本文全文**未出现任何 `github.com` 链接**（在正文中检索 community / code availability 段落亦无 repository 声明）。因此本节**没有**经过 issue 流验证的失败记录；以下 3 条 pitfall **完全由 §6 的失败模式 + §2/§4 的方法约束机械推导**，未经真实 issue 验证。

### Pitfall A｜depth guard 的阈值是"候选 pointmap 深度的 1 个数量级"，在深度退化处会误杀/误放

- **来源失败模式（§6.4）**：论文规定"rejects a relocalization whose pose moved an order of magnitude of the pointmap's depth from its seed pose"，其中深度取"candidate frame pointmap 的点的中位距离"。
- **方法约束（§3.2 + §2.2）**：候选帧是由 match fraction `m(i,j)` 选出的，`m` 只统计"几何有效且高置信的像素对应"，**不约束该候选帧的深度分布是否良态**。
- **推导**：若最优候选恰好是贴墙/近距离观测（pointmap 中位深度很小），guard 阈值随之变得极小 → 一次本来正确的、因单目尺度误差而位移略大的重定位被拒；反之若候选是远距离（中位深度很大）→ 阈值过松，一次漂移了数米的假阳性被放行，直接成为 Joint Alignment 里的大残差边（要靠 Cauchy 权重兜底，见 §3.1 玩具例）。**复现建议**：记录每次 guard 决策时的"候选中位深度 / 位移 / 比值"，排查比值是否被压在阈值附近的边界带上；对低深度候选考虑改用分位数深度或要求候选 pointmap 深度分布不退化。

### Pitfall B｜本地 PGO 的"零更新静默失败"会污染恒等不变量，且不会报错

- **来源失败模式（§6.3）**：论文明确列出"iterative Gauss-Newton optimization fails and converges on a zero-update, i.e., the shadow frame's pose retains its seed pose from the candidate frame"，归因于 Cholesky 数值不稳定；阻尼"not always effective"。
- **方法约束（§2.5/§2.6）**：Joint 与 Deformable 两阶段都以"关键帧与其 shadow frame 是同一物理位姿"为观测来源构造 `Z_{a,i}^{b,c}`；且 ablation（Table 3）显示去掉 damping 后 MH2345 ATE 从 **6.42** 跳到 **265.23 cm**、成功率降至 **75.0%**。
- **推导**：一个"看似接受（未触发发散判据）、实则保留了种子位姿"的 shadow frame 会作为一条**几何上合理的错误跨智能体边**进入 Joint Alignment；因为它的残差与好边同量级（种子位姿就在候选邻域内，位移 ≈ 0），step guard 的发散判据（inf / 最后一步 > 第一步）**抓不到它**，Cauchy 权重也不足以降权。**复现建议**：额外记录"优化后位姿与种子位姿的差值 == 0"作为一级拒绝条件，并监控每帧的优化步长序列（首步/末步/总步数）；对 Mahalanobis 条件数差的关键帧先做纯平移初始化。

### Pitfall C｜FSQ codec 与固定 shape TensorRT engine 把"输入分辨率 / 编码器版本"变成硬耦合

- **来源失败模式（§6.7）**：codec 用**冻结的 MASt3R retrieval head 与 decoder** 做 distill 训练（`L_ret` + `L_dist`，§2.7）；§4 明确"all MASt3R components are compiled into **fixed shape** TensorRT engines with fixed address CUDA Graph replay"。
- **方法约束（§3.5 + §4）**：token 数由输入分辨率决定——`320×512` → `640` tokens；codec 的比特预算 `D=64, L=8 = 192 bit/token` 与"每 shadow frame ~19 KB"都是按 `640` 这个数推出来的（§3.5 明写 640 tokens × 1024 维 = 2.62 MB）。
- **推导**：换成 `384×512` 或 `320×640` 输入 → token 数变化 → TensorRT engine 需重编译、CUDA Graph 需重捕获、包体大小与 §5.5 的延迟/信道占用结论（47 ms 中位、1.4 Mbps 峰值）全部失效；换 MASt3R 版本（或换用 VGGT 类先验）→ 冻结蒸馏目标不再匹配 → 必须重训 FSQ 自编码器，否则 `L_dist` 所保护的 pointmap/descriptor/confidence 一致性会被破坏（论文明确指出单靠 `L_recon` 不足以保证"可被检索 + 可被匹配"）。**复现建议**：把输入分辨率、token 数、codec checkpoint 版本、TensorRT engine profile 一并写入配置文件并做启动期断言；跨版本升级时先跑"tokens→pointmap/distribution"一致性回归，再看 ATE。

---

[← Back to VSLAM README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文（正文 + 图表 caption）· 全文未出现 GitHub 链接，§8 三条 pitfall 为推导项、未经 issue 验证 · 复现类数字（改分辨率后的 token 数、guard 边界行为）标 `UNVERIFIED`，论文明确报告的数值均逐字引用

[//]: # "<!-- source: https://arxiv.org/abs/2612.25705 -->"
