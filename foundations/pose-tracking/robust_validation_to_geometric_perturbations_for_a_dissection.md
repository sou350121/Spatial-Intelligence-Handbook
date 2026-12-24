[//]: # "<!-- ontology-5axis
problem: pose
representation: n/a
sensor: mono
paradigm: geometric
time: per-scene
ref: ../../cheat-sheet/ontology.md §5
-->"

# 面向自主位姿估计的几何扰动鲁棒性验证 (Robust Validation to Geometric Perturbations for Autonomous Pose Estimation)

> **发布时间**：2026-08（arXiv:2608.21066；年份依据 arXiv 编号推断，正文未给日期）
> **论文 / 模型名**：无独立框架名；作者给出的开源工程名为 `Relai_Geometric_Robustness`（方法名沿用 GeoRobust + GLO 表述）
> **核心定位**：把"几何鲁棒性验证"从单阶段图像分类扩展到 **YOLOv8-Pose → PnP 的端到端 6-DoF 位姿链路**，并证明在这个连续回归 + 几何求解器场景里，一阶梯度攻击（APGD）会失效到**不如随机采样**，必须换成全局 Lipschitz 优化（DIRECT / GeoRobust）。
> **本体标签（5-axis）**：`problem=pose · representation=n/a · sensor=mono · paradigm=geometric · time=per-scene`

导语：安全关键领域需要的不是 $L_p$ 像素噪声下的鲁棒性，而是对**物理上可能发生的几何扰动**（相机滚转、光照变化）的可证明鲁棒性。本文发现第一阶空间攻击在这种串联感知链上会陷入局部极值，遂用黑盒全局 Lipschitz 优化替代，在 10 次迭代内就把最坏情况搜索空间剪掉 80% 以上，并在 2.0 s 预算内于 2D 扰动空间里找到超过 1000 m 的安全阈值违例。

---

## X-Ray 开场

自动驾驶/航空的视觉导航链路是**多级串联**的：神经网络输出 2D 关键点 → 几何求解器（PnP）反解 3D 位姿。作者问的问题是：给定一个有界、物理可解释的扰动参数域（如滚转角 $\phi$、对比度因子 $\alpha$），这个链路**最坏情况**会不会破安全边界？答案是不能用梯度法找——因为目标函数在低维参数空间里高度非凸、还被"取最高置信度候选"的 argmax 和 PnP 的条件数引入不连续与病态，一阶方法实测**打不过随机搜索**。作者改用带 Lipschitz 收敛保证的 DIRECT 全局优化（GeoRobust），只查询函数值、不需梯度，因此对部署常用的不可微 OpenCV PnP 同样可用。对 spatial AI 研究者的意义：**位姿链路的安全验证，瓶颈不在于攻击多强，而在于"用什么优化器在这个低维非光滑景观里找全局最坏"**；并且 GLO 的剪枝结果可以当作后续精确验证器的输入。

---

## 📍 研究全景时间线

```
（年份 UNVERIFIED，仅按本文引用体系 [n] 排列）

 L_p 对抗鲁棒（分类为主，像素级有界噪声）[8]
        │
        ▼
 空间/几何扰动攻击被提出：一阶空间攻击在分类上已显失效 [5] ─────────┐
        │                                                        │
        ▼                                                        │
 AutoAttack = APGD + FAB + Square Attack，成为 L_p 基准 [3]      │
        │                                                        │
        ▼                                                        │
 BPnP：隐函数定理让 PnP 端到端可微 [2]                            │
        │                                                        │
        ▼                                                        │
 GeoRobust：DIRECT 全局 Lipschitz 优化，仅用于「分类」worst-case  │
 misclassification [15]                                           │
        │                                                        │
        ▼                                                        ▼
 LARD / LARDv2 跑道接近-着陆航拍数据集 [16] ──► 【本文 · 2026】端到端 VBL 链路
        （YOLOv8-Pose 四角点 + PnP → 3D 平移误差）上的几何鲁棒性验证
        · 一阶 APGD 失败（弱于随机搜索）→ 换 GLO (GeoRobust/DIRECT)
        · 1D 滚转 φ + 2D (φ, α) 扰动；空间预算 & 时间预算两种协议
        · 10 次迭代剪枝 >80% 搜索空间；2D 下 2.0 s 内跨过 1000 m 阈值

 本文局限（作者自陈 + 文本可推出）────────────────────────────────┐
  · 只评估静态单帧，无时序/视频流一致性（作者列为 future work (i)）│
  · 只覆盖 roll + contrast；明确声明不覆盖会引起候选切换的平移类变换 │
  · 未做 exact verifier 闭环、未上 flight-certified 目标架构 (ii)(iii) │
  · 无真机/飞行验证；实验为 LARDv2 上的离线审计                  │
 └──────────────────────────────────────────────────────────────┘
```

---

## 1 · 核心架构 / 方法总览

### 1.1 系统/组件对比表

| 模块 | 输入 → 输出 | 训练 / 推理差异 | 在本框架中的角色 |
|---|---|---|---|
| 变换算子 $T(\mathbf{x};\boldsymbol\theta)$ | 图像 $\mathbf{x}$ + $\boldsymbol\theta$ → 扰动图像 $\mathbf{x}'$ | 无训练参数 | 参数化物理扰动；1D 时 $\boldsymbol\theta=[\phi]^\top$，2D 时 $[\phi,\alpha]^\top$；用 **reflection padding** 避免黑边伪影 |
| 检测器 $g_{\text{detector}}$（YOLOv8-Pose） | $\mathbf{x}'$ → $\{(\mathbf{b}_m, c_m, \mathbf{K}_m)\}_{m=1}^{M}$，回归 4 个跑道角点 | **唯一被训练组件**（在 LARDv2 上训练）；审计时冻结、仅被查询 | 感知前端；黑盒可查（GLO 路线不需要梯度） |
| 选择算子 $\sigma_{\text{select}}$ | 候选集 → 最高置信度键点张量 $\hat{\mathbf{k}}=\mathbf{K}_{m^*}$，要求 $c_{m^*}\ge\tau_{\text{conf}}$ | 无训练 | 关键不连续源：$\arg\max$ 在候选切换时产生跳跃 |
| PnP 求解器 $f_{\text{PnP}}$ | $\hat{\mathbf{k}}$ + 已知 3D 跑道坐标 $\mathbf{K}_{3D}$ → 3D 位置 $\hat{\mathbf{y}}_{3D}(\boldsymbol\theta)$ | 白盒路线换用 **BPnP**（可微）；黑盒路线用任意求解器（如 OpenCV Iterative PnP） | 非线性几何桥段；GLO 对其"零要求"，只需能调用 |
| 端到端误差 $\mathcal{L}_{\text{E2E}}$ / 安全裕度 $l(\boldsymbol\theta)$ | $\hat{\mathbf{y}}_{3D}$ → 平移误差(m) / 裕度(m) | — | $\mathcal{L}=\epsilon_{\text{safe}}-l$，符号翻转，二者等价 |
| 优化器 A：APGD（AutoAttack 改编） | $\boldsymbol\theta$ → 沿 $\partial\mathcal{L}/\partial\boldsymbol\theta$ 上升 | 需要全链路梯度 $\partial/\partial\boldsymbol\theta$（式 8） | **白盒基线**；去掉 Square Attack（局部 patch 不反映全局相机运动）与 FAB（面向离散分类边界投影） |
| 优化器 B：GeoRobust（DIRECT） | $\boldsymbol\theta$ → 只用函数值 $l(\boldsymbol\theta)$ | 无梯度、无训练 | **主方法**：超矩形划分 + 保留 Potentially Optimal (PO) 子空间 |

### 1.2 关键机制

**⚡ Eureka Moment：** 在"低维几何参数 + 下游非线性几何求解器"的目标上，**一阶梯度信息本身是不可靠的优化信号**（APGD 会陷局部极值、甚至不如随机搜索），所以问题的正解不是把梯度法调得更好，而是把鲁棒性验证**重新表述为一个只需函数值、且具 Lipschitz 收敛保证的全局极小化问题**（DIRECT/GeoRobust），并把目标函数写成"到安全边界的裕度" $l(\boldsymbol\theta)=\epsilon_{\text{safe}}-\|\hat{\mathbf{y}}_{3D}-\mathbf{y}_{3D}\|_2$，令 $l<0$ 等价于安全违例。

第二个隐藏洞见（工程上更重要）：**GLO 天然黑盒，所以它绕开了"PnP 不可微"这一部署现实**。白盒 APGD 必须用 BPnP 替换迭代 PnP，作者为此专门做了 1000 张图的等价性验证，把"APGD 弱"的结论与"可微代理不准"这个替代解释解耦。

### 1.3 信息流 / 架构图

```
                       ┌─── 白盒路线（APGD）───────────────────────────┐
                       │  需要 ∂/∂θ 全链路：式(8) 链式法则            │
                       │  → f_PnP 必须换成 BPnP（可微）               │
                       └───────────────────────────────────────────────┘
                                        ▲
   θ ∈ Θ ⊂ ℝ^d                          │ 梯度
   (1D: [φ]                             │
    2D: [φ, α])                         │
      │                                 │
      ▼                                 │
┌───────────────┐   x'   ┌───────────────┴───────────┐   {b_m,c_m,K_m}   ┌────────────────┐
│ T(x; θ)       │──────► │ g_detector: YOLOv8-Pose   │─────────────────► │ σ_select       │
│ roll /        │        │ (冻结, 4 个跑道角点)      │                   │ argmax c_m     │
│ contrast      │        └───────────────────────────┘                   │ s.t. c≥0.25    │
│ reflection pad│                                                       └───────┬────────┘
└───────────────┘                                                               │ k̂ (N×2)
                                                                                ▼
                                                                   ┌──────────────────────────┐
                                                                   │ f_PnP(k̂, K_3D)            │
                                                                   │ 白盒: BPnP（可微）        │
                                                                   │ 黑盒: OpenCV IterPnP 等   │
                                                                   └───────────┬──────────────┘
                                                                               │ ŷ_3D
                                                                               ▼
                                              ℒ_E2E(θ)=‖ŷ_3D(θ)−y_3D‖₂  ──►  l(θ)=ε_safe−ℒ_E2E(θ)
                                                                               │
                                    ┌──────────────────────────────────────────┴───────────────────┐
                                    ▼                                                              ▼
                    白盒：APGD 梯度上升 max ℒ_E2E                       黑盒：GeoRobust/DIRECT 划分 Θ，
                                                                        仅查 l(θ)，保留 PO 超矩形，
                                                                        迭代追踪 RA(k) 与 |PO_k|
```

---

## 2 · 数学核心

📌 **Napkin Formula**

$$\boldsymbol\theta^{*}=\arg\max_{\boldsymbol\theta\in\boldsymbol\Theta}\;\big\|\,f_{\text{PnP}}\big(\sigma_{\text{select}}(g_{\text{detector}}(T(\mathbf{x};\boldsymbol\theta))),\mathbf{K}_{3D}\big)-\mathbf{y}_{3D}\,\big\|_2,\qquad \boldsymbol\Theta\subset\mathbb{R}^{d},\ d\in\{1,2\}$$

用一个只需要 **函数值** 的全局划分器（DIRECT）去逼近它；收敛性依赖 $L_{\text{E2E}}\le L_{\text{loss}}\cdot L_{\text{PnP}}\cdot L_{k}$。

### 目标 → 公式 → 变量 → 直觉

**① 判定定义（式 5/6）**：给定 $\mathbf{x}$、$\mathbf{y}_{3D}$、有界域 $\boldsymbol\Theta$、安全阈值 $\epsilon_{\text{safe}}>0$，系统 $\mathcal{F}$ 在 $(\mathbf{x},\boldsymbol\Theta)$ 上是 $\epsilon_{\text{safe}}$-robust 当且仅当

$$\max_{\boldsymbol\theta\in\boldsymbol\Theta}\mathcal{L}_{\text{E2E}}(\boldsymbol\theta)\le\epsilon_{\text{safe}};\qquad \text{违例}:\ \exists\,\boldsymbol\theta^*\ \text{s.t.}\ \mathcal{L}_{\text{E2E}}(\boldsymbol\theta^*)>\epsilon_{\text{safe}}$$

**② 误差定义（式 4）**：$\mathcal{L}_{\text{E2E}}(\boldsymbol\theta)=\|\hat{\mathbf{y}}_{3D}(\boldsymbol\theta)-\mathbf{y}_{3D}\|_2$（欧氏平移误差）。

**③ 最坏情况问题（式 7）**：$\boldsymbol\theta^{*}=\arg\max_{\boldsymbol\theta\in\boldsymbol\Theta}\mathcal{L}_{\text{E2E}}(\boldsymbol\theta)$ —— 全局**非凸**优化。

**④ GLO 的改写（式 9）**：让 DIRECT 做极小化，于是定义"到安全边界的裕度"

$$l(\boldsymbol\theta)=\epsilon_{\text{safe}}-\|\hat{\mathbf{y}}_{3D}(\boldsymbol\theta)-\mathbf{y}_{3D}\|_2$$

$l(\boldsymbol\theta)<0$ 即刻触发安全违例。**符号翻转只是形式，真正变化是"求解范式"：从梯度上升换成超矩形划分 + Lipschitz 上界推理。**

**⑤ 白盒基线所需的链式法则（式 8）**：

$$\frac{\partial\mathcal{L}_{\text{E2E}}}{\partial\boldsymbol\theta}=\underbrace{\frac{\partial\mathcal{L}_{\text{E2E}}}{\partial\hat{\mathbf{y}}_{3D}}\cdot\frac{\partial f_{\text{BPnP}}(\hat{\mathbf{k}},\mathbf{K}_{3D})}{\partial\hat{\mathbf{k}}}\cdot\frac{\partial\sigma_{\text{select}}}{\partial g_{\text{detector}}}\cdot\frac{\partial g_{\text{detector}}(\mathbf{x}')}{\partial\mathbf{x}'}\cdot\frac{\partial T(\mathbf{x};\boldsymbol\theta)}{\partial\boldsymbol\theta}}_{\text{任一环断裂/病态，APGD 即失效}}$$

⚠️ 注意这里的 $\partial\sigma_{\text{select}}/\partial g_{\text{detector}}$ 在 $\arg\max$ 处形式上是**跳跃不连续**的——论文明确指出这正是"框架不覆盖平移类变换"的原因。

**⑥ 收敛保证（Property 1，式 10/11）**：在三个条件下——(i) **Invariant Selection**：$\sigma_{\text{select}}$ 在 $\boldsymbol\Theta$ 上给出恒定主候选索引 $m^*(\boldsymbol\theta)\equiv m^*$；(ii) **Lipschitz Keypoint Extraction**：$\boldsymbol\theta\mapsto\hat{\mathbf{k}}(\boldsymbol\theta)$ 全局 $L_k$-Lipschitz（论文称对 YOLO 架构成立）；(iii) **Non-Degenerate PnP**：键点构型严格非退化，使 $f_{\text{PnP}}$ 由隐函数定理 $\mathcal{C}^1$——则

$$L_{\text{E2E}}\le L_{\text{loss}}\cdot L_{\text{PnP}}\cdot L_{k}$$

从而 $\lim_{k\to\infty}\max_{\boldsymbol\theta\in\mathcal{P}_k}\mathcal{L}_{\text{E2E}}(\boldsymbol\theta)=\mathcal{L}_{\text{E2E}}(\boldsymbol\theta^*)$，且**不需要已知 $L$**：DIRECT 通过对 $L\in(0,\infty)$ 的隐式扫描放松了经典 Lipschitz 优化的前提。

**⑦ 指标（式 12/13）**

$$S_{\text{rate}}(\boldsymbol\theta)=\frac{1}{N}\sum_{i=1}^{N}\mathbb{I}\big(\mathcal{L}_{\text{E2E}}^{(i)}(\boldsymbol\theta)\le\epsilon_{\text{safe}}\big)\times 100\%$$

$$\mathrm{RA}(k)=\frac{\sum_{i\in \mathrm{PO}_k}\mathrm{Vol}(S_i)}{\mathrm{Vol}(\mathcal{S})}\times 100\%$$

变量说明：$\boldsymbol\theta$ 扰动参数向量，$\boldsymbol\Theta$ 紧凑凸参数域，$T$ 变换算子，$g_{\text{detector}}$ 关键点检测器，$\sigma_{\text{select}}$ 最高置信度选择，$f_{\text{PnP}}$ 位姿求解器，$\mathbf{K}_{3D}\in\mathbb{R}^{N\times3}$ 已知 3D 跑道地理坐标（$N=4$ 个角点），$\epsilon_{\text{safe}}=1000\,\text{m}$，$\tau_{\text{conf}}=0.25$，$\mathrm{PO}_k$ DIRECT 第 $k$ 次迭代保留的"可能最优"超矩形集合，$\mathcal{S}$ 初始搜索域。

**直觉总结**：梯度法在这里是"沿斜面走"，但目标像"低维空间里的针尖峰 + 悬崖"（$\arg\max$ 切换造成跳变、PnP 近退化造成病态陡坡），斜面的方向与针尖位置无关；DIRECT 是"按体积三分、对所有可能的 Lipschitz 常数同时保守推理"，只要目标真是 Lipschitz，被保留下来的盒子必定含全局最坏点，其余盒子可以**数学上安全地丢弃**——这就是 80% 剪枝的理论来源。

---

## 3 · 带数字走一遍（**玩具设定，非论文数字**）

### 玩具 A：为什么梯度会漏掉窄峰，DIRECT 不会

设 1D 参数域 $\boldsymbol\Theta=[-15^\circ,15^\circ]$，真实最坏误差（**以下是构造的玩具函数，不是论文实测**）在 $\phi=12.5^\circ$ 有一个窄峰：

| $\phi$ | $0^\circ$ | $\pm 5^\circ$ | $\pm 10^\circ$ | $\pm 15^\circ$ | $12.5^\circ$（峰） |
|---|---|---|---|---|---|
| $\mathcal{L}_{\text{E2E}}$ (m) | 90 | 140 | 320 | 610 | **1320** |
| $l=\epsilon_{\text{safe}}-\mathcal{L}$ | +910 | +860 | +680 | +390 | **−320（违例）** |

- **APGD（玩具步长 5°）**：从 $0^\circ$ 出发，$\mathcal{L}$ 单调上升 → 停在 $15^\circ$ 边界，得 610 m &lt; 1000 m，报告"robust"。**漏报**。
- **随机搜索（玩具 7 次采样）**：命中 $12.5^\circ$ 的概率约 1/7，期望大部分采样点仍报"robust"。
- **DIRECT**：从 $[-15^\circ,15^\circ]$ 三等分 → 在 $[-15,-5]$、$[-5,5]$、$[5,15]$ 各取中心，$[5,15]$ 中心恰为 $10^\circ$（320 m 最高）→ 记为 PO 并三分 → $[10,15]$ 的中心为 $12.5^\circ$ → 立刻命中 1320 m，报告 $l<0$，**两次划分即触发违例**。

### 玩具 B：RA(k) 的衰减与 $|\mathrm{PO}_k|$ 的关系

理想情况下每轮只保留 1 个 PO 并三分（1D，区间长 30°）：

| 迭代 $k$ | 1 | 2 | 3 |
|---|---|---|---|
| $\mathrm{PO}$ 中最长盒长 | 10° | 3.33° | 1.11° |
| $\mathrm{RA}(k)$ | 33.3% | 11.1% | 3.7% |

但论文实测是 **10 次迭代后才剪掉 80% 以上、$\mathrm{RA}<20\%$**（论文数字），远慢于玩具的理想单链三分——原因正是论文自己说的：**为吃满 GPU 吞吐，GeoRobust 每轮同时查询"扩张的"多个超矩形**，所以 $|\mathrm{PO}_k|$ 先升后平台，$\mathrm{RA}$ 的下降相应变慢。**并行的代价是剪枝速度，收益是墙钟时间。**

### 玩具 C：2D 的体积缩放

2D 域 $\boldsymbol\Theta=[-10^\circ,10^\circ]\times[0.7,1.4]$，初始体积（混合单位）$=20\times0.7=14$。每次同时对两维三分 → 子盒体积比 $1/9$。若某轮保留 $|\mathrm{PO}_k|=9$ 个盒，则 $\mathrm{RA}$ 大致回到 ~100%（**扩张批几乎抵消一轮划分**）；保留 3 个则 $\mathrm{RA}\approx 3\times(1/9)=33\%$。这解释了为什么维度一升到 2D，APGD 会"显著落后于随机搜索"（论文结论），而 GLO 仍需 **2.0 s** 才跨过 1000 m。

### 玩具 D：$S_{\text{rate}}$ 与临界角 $\phi_{\text{crit}}$ 的判读

取 $N=100$ 张图像、某预算 ±B 下每图最坏 $\mathcal{L}_{\text{E2E}}$。若其中 9 张 > 1000 m，则

$$S_{\text{rate}}=\tfrac{91}{100}=91\%\quad(\text{未达 } S_{\text{rate}}<10\%);\qquad \text{若仅 9 张存活}:\ S_{\text{rate}}=9\%<10\%\Rightarrow \phi_{\text{crit}}\ \text{被满足}$$

注意论文定义的 $\phi_{\text{crit}}$ 是"**使生存率跌破 10% 所需的最小扰动幅度**"（即 90% 失败），图 6 中的解读口径与此一致。

---

## 4 · 工程视角

**只列论文数字；未给出的严格写「论文未报告」。**

| 维度 | 论文给出的数字 / 表述 | 备注 |
|---|---|---|
| 时间预算协议 | 每图固定时间预算 $n\in[0.1, 0.5, 1.0, 2.0, 5.0]$ 秒 | 这是**评估协议**，不是系统延迟 |
| 2D 下跨阈值时间 | fixed ±10.0° 旋转 + contrast $[0.7,1.4]$ 时，GeoRobust 在 **within just 2.0 s** 跨过 1000 m | APGD 中位偏差 **plateaus around 500 m** |
| 搜索空间剪枝 | **10 次迭代内剪掉 over 80%**，$\mathrm{RA}$ 收到**小于初始域 20%**；收敛追踪共 **30 iterations**，固定 ±15°、100 张图 | 剪枝是"给精确验证器喂小域"的接口 |
| 迭代数 / 查询预算关系 | 论文未报告"每迭代具体函数评估次数"与"总评估预算" | 仅报告 |PO_k| 曲线趋势：先升后平台 |
| GPU 并行化 | 定性描述：通过**同时查询扩充的超矩形集合**以最大化 GPU 吞吐，导致 $|\text{PO}_k|$ 先增后平台 | 未给 batch size / 并发度数字 |
| 硬件型号（GPU/CPU） | **论文未报告** | — |
| 显存 / VRAM 占用 | **论文未报告** | — |
| FPS / 吞吐（图每秒） | **论文未报告** | 审计是离线式；论文未做在线帧率评测 |
| 检测器参数量 / 单次推理延迟 | **论文未报告** | YOLOv8-Pose 型号（n/s/m/l/x）与输入分辨率也未报告 |
| BPnP vs IterPnP 单次调用开销差 | **论文未报告** | 只给了精度等价性（§5） |
| 部署约束（航空认证） | 论文把 GLO 定位为"**prior to downstream formal verification**"的剪枝前置步骤，最终认证留给未来工作 | 认证路径是方法设计的显式动机 |

**Trade-off 读法（可面试用）**

1. **可微性 vs 保真度**：白盒需要梯度 → 必须用 BPnP 替掉部署中的迭代 PnP。BPnP 在含噪声键点下中位误差 6.8%/238.0 m vs IterPnP 5.9%/201.3 m，且在严重离群点下 MAE 高达 58.6%（§5）。也就是说**梯度攻击的结论建立在"可微代理"上**，黑盒 GLO 无此妥协——这是选黑盒的关键工程理由。
2. **并行度 vs 剪枝率**：扩批查询提高 GPU 利用率，但保留更多 PO，$\mathrm{RA}$ 下降变慢；论文选择前者（10 轮 >80%），这是一个显式的工程折中而非最优选择。
3. **预算 vs 威胁真实性**：0.1 s 到 5.0 s 的时间网格本质上是在回答"这个鲁棒性缺口是**帧内的**还是需要长时间优化"——如果只需要 2.0 s 就能破，那么威胁在实时威胁模型内；论文在 2D 场景给出的正是 2.0 s。**但 0.1 s 与 5.0 s 的具体 $S_{\text{rate}}$ 数值论文只在图 4/图 5 中呈现，正文未给数字 → 此处不填数。**
4. **维度诅咒**：论文只跑 1D/2D。DIRECT 保留的 PO 数量随维数增长，显存/批大小会成为实际瓶颈（论文未报告如何在 $d\ge3$ 时控制 $|\mathrm{PO}_k|$）。

---

## 5 · 数据与评测

**数据集（逐字来自全文）**

- **LARD**：Landing Approach Runway Detection（[16]），高质量航空图像，拍摄于**接近与着陆阶段**。
- **LARDv2**：本文基准使用的版本，论文描述其"提供 viewpoint、lighting 与 weather 上的挑战性运行变化"；YOLOv8-Pose **在 LARDv2 上训练**。
- 论文未报告 LARDv2 的图片总数、划分方式、分辨率、训练超参、YOLOv8-Pose 的具体型号或训练 mAP → 全部「论文未报告」。
- 论文也未报告 runway 3D 地理坐标 $\mathbf{K}_{3D}$ 的来源/精度，也未报告相机内参来源。

**样本规模（原文数字）**

- 扰动鲁棒性主评测：**a subset of 100 randomly sampled images** from LARDv2。
- 求解器等价性预验证：**1,000 images**。
- 距离分箱（vulnerability profiling）：按 ground-truth slant distance 分成 **quartiles**；正文只给出一个具体区间"**under 2600m**"。

**关键运行参数（原文数字）**

| 参数 | 数值 |
|---|---|
| 安全阈值 $\epsilon_{\text{safe}}$ | **1000 m** |
| 置信度阈值 $\tau_{\text{conf}}$ | **0.25** |
| 检测完全失效的默认罚分 | $\mathcal{L}_{\text{E2E}}=\mathbf{5000\,m}$（检测不到跑道或不足 4 个键点时） |
| 关键点 | 4 个跑道角点 |
| 1D 空间预算 | $[2^\circ, 5^\circ, 10^\circ, 15^\circ, 20^\circ, 30^\circ]$ |
| 时间预算 | $n\in[0.1, 0.5, 1.0, 2.0, 5.0]$ s/图 |
| 2D 空间预算（从小到大） | 自 $(\pm 2.0^\circ,\ \text{contrast }[0.9,1.1])$ 到 $(\pm 30.0^\circ,\ \text{contrast }[0.4,2.5])$ |
| 2D 时间预算实验固定域 | rotation $\pm 10.0^\circ$，contrast $[0.7,1.4]$ |
| 1D 时间预算实验固定域 | $\pm 15^\circ$ |
| 边界处理 | reflection padding（避免零填充黑边伪影） |
| 临界阈值定义 | $S_{\text{rate}}<10\%$ 所需最小扰动幅度 |

**评测指标（论文逐条定义）**：Median Deviation Error $\tilde{\mathcal{L}}_{\text{E2E}}$；Survival Rate $S_{\text{rate}}$（式 12）；Remaining Search Area $\mathrm{RA}(k)$（式 13）；Active PO Subspaces $|\mathrm{PO}_k|$；Critical Perturbation Threshold $\boldsymbol\theta_{\text{crit}} / \phi_{\text{crit}}$。

**求解器等价性结果（原文数字，逐字）**

| 情形 | Iterative PnP | BPnP |
|---|---|---|
| GT 键点，中位相对平移误差 | **2.2%**（≈**69.6 m**） | **2.2%**（**69.9 m**） |
| GT 键点，MAE | **3.2%** | **2.9%** |
| YOLOv8-Pose 键点，中位 | **5.9% / 201.3 m** | **6.8% / 238.0 m** |
| 严重离群点下 BPnP MAE | — | **58.6%** |

**鲁棒性结论（只写方向与原文出现的数字）**

- 1D/2D 空间预算下：APGD **未能优于 Random Search baseline**（原文两处均如此表述）；GeoRobust 在所有角度预算下取得**最低 survival rate**。
- 2D 极端条件（$\pm30.0^\circ$, contrast $[0.4,2.5]$）下：GeoRobust **driving the survival rate to nearly 0%**。
- 距离分箱：近距离（**under 2600m**）只需约 **15°** 滚转即可被 GeoRobust 系统性击穿；距离增大后所需角度上升并**stabilizing around 30°**；$\ge 45^\circ$ 为实验上限，表示在该区间内攻击无法在物理可行滚转下攻破（"guaranteed robustness zone"）。
- 在距离实验中 APGD 在多数区间**plateauing at the 45° 实验上限**、未能触发阈值。
- 剪枝：10 次迭代 **over 80%**，$\mathrm{RA}$ 收到 **less than 20%** of initial operational bounds。
- ⚠️ 论文未报告多随机种子方差/置信区间、未报告每格（每个预算档）的具体 $S_{\text{rate}}$ 数值（只在图 3/4/5/6 中呈现）→ 此处一律不填数。

---

## 6 · 能力与失败模式

### 能做什么

- **端到端审计**：输入图像 → 2D 关键点 → 3D 平移误差，直接对**下游非线性几何求解器**的最坏情况做判定，而不是只审检测器。
- **白盒 vs 黑盒的公平对照**：同一目标 $\mathcal{L}_{\text{E2E}}$、同一参数域，APGD（需 BPnP）与 GeoRobust（任意 PnP）可并列比较。
- **物理可解释的扰动模型**：roll 对应飞机倾斜/大气湍流，contrast 对应云层遮挡与太阳眩光；空间预算区间本身按飞行动力学（真实客机常规运营很少超过 30° 坡度）挑选。
- **带理论承诺的剪枝**：$\mathrm{RA}(k)$ 单调收敛到含 $\boldsymbol\theta^*$ 的小域，可作为精确验证器的输入，而不是最终结论。
- **检测崩坏的兜底**：关键点不足 4 个时赋 $\mathcal{L}_{\text{E2E}}=5000$ m，避免求解器抛错导致审计中断。
- **距离维度的漏洞画像**：给出"在哪个进近阶段更脆"的分阶段结论（近距离 ~15°，中远距 ~30°）。

### 不能做 / 会怎样失败

| 失败模式 | 机制（论文自陈或可直接推导） |
|---|---|
| 覆盖不了平移类、会引起候选切换的变换 | 论文明确："our framework do not cover shifted transformation such as translation"，因为 $\sigma_{\text{select}}$ 的 $\arg\max$ 是阶跃不连续 |
| 覆盖不了候选切换本身引发的错检 | 这正是失败模式，但它是**不连续**的；Property 1 条件 1 要求"invariant selection"，一旦切换，理论保证失效（实测仍会跑，但 Lipschitz 上界论证不成立） |
| PnP 近退化几何 | 共面键点、近零焦距等处 $f_{\text{PnP}}$ 局部病态；$\mathcal{C}^1$ 假设依赖隐函数定理，退化处不成立 |
| 检测器对 $\boldsymbol\theta$ 非 Lipschitz 时无保证 | 论文断言"which holds for Yolo architecture"，但**未给经验验证的 Lipschitz 估计**；若关键点回归在边界处跳变（如低对比度下角点回退到先验框），$L_k$ 可能极大 |
| 极端预算下 survival 崩塌被"检测崩坏"支配 | 极端条件（$\pm30^\circ$、contrast $[4,2.5]$）下 $S_{\text{rate}}\to$ nearly 0%，其中有多少来自 5000 m 罚分（检测直接丢目标）而非几何误差累积，论文未做分解 |
| 单一分布外推 | 只测 LARDv2、只测 100 张随机子集、只测两类扰动；无多随机种子方差报告 |
| 无时序一致性 | 单帧静态审计；作者把"temporal persistence / video-stream consistency"列为未来工作 (i) |
| 梯度法给出**过于乐观**的鲁棒估计 | APGD 陷局部极值 → 误报"robust"；论文原话称其 "yielding overly optimistic robustness estimates" |

### 隐含假设 (Hidden Assumptions)

1. **主候选索引在域内恒定**（Invariant Selection）：审计区间内 top-1 检测框不发生切换。这是 Property 1 的硬前提，也是"不覆盖平移"的直接原因。
2. **关键点映射全局 Lipschitz**：$\boldsymbol\theta\mapsto\hat{\mathbf{k}}(\boldsymbol\theta)$ 对 YOLOv8-Pose 成立——论文标注"holds for YOLO architecture"，但未给出经验 Lipschitz 常数估计。
3. **PnP 在实达键点集上严格非退化**：一切被评估的构型都不落在共面/近零焦距等病态集附近。
4. **$\mathbf{K}_{3D}$ 与 $\mathbf{y}_{3D}$ 精确已知**：跑道 3D 地理坐标、真值位姿、相机内参误差被排除在扰动域之外（$\boldsymbol\Theta$ 只含 roll 与 contrast，**不含内参误差、不含外参标定漂移**）。
5. **$\mathbf{y}_{3D}\in\mathbb{R}^3$ 的语义一致**：文中把 $\mathbf{y}_{3D}$ 描述为 "groundtruth 3D aircraft attitude"，但误差定义式是 "euclidean **translation** error"。⚠️ 术语在"attitude"与"position/translation"之间摇摆，读者需按式 (4) 把它理解为 3D 位置。
6. **$\epsilon_{\text{safe}}=1000$ m 与 5000 m 罚分是合理代理**：这两个数是人为设定的安全/崩坏阈值，未被敏感性分析支撑（论文未报告对 $\epsilon_{\text{safe}}$ 的扫描）。
7. **反射 padding 不改变几何语义**：roll 后的边界填充方法本身会引入图像内容变化，等于在扰动里混入了一个未建模项。
8. **静态单帧即代表运行风险**：忽略帧间相关性、跟踪器记忆与闭环控制反馈。
9. **100 张随机子集能代表 LARDv2**：样本量与小样本统计不确定性论文未量化。
10. **时间预算是"发现扰动的时间"，不是"攻击者能在线执行"**：0.1–5.0 s 网格是威胁模型的上界刻画，论文未验证这些扰动在有感知-控制闭环时确实可被执行。

---

## 7 · 与相关工作对比

| 方法 / 工作 | 扰动模型 | 任务与输出 | 是否需可微 | 全局性 | 相对本文的位置与差别 |
|---|---|---|---|---|---|
| $L_p$ 对抗（PGD/APGD 家族）[8],[3] | 像素级有界噪声 | 图像分类 | 需要 | 局部一阶 | 合成噪声，不反映物理运行；AutoAttack 的 FAB 面向离散分类边界，Square Attack 是局部 patch，**两者在本文设置下被排除** |
| 空间/几何攻击（Engstrom 等 [5]） | 连续空间变换 | 图像分类 | 需要 | 局部 / 网格 | 本文的直接思想源头：把"一阶空间攻击失效"的发现从分类**延伸到连续关键点回归 + 下游 PnP** |
| GeoRobust [15] | 有界连续参数 | worst-case **误分类** | 不需要 | 全局（DIRECT） | 本文的方法来源；本文首次检验其理论收敛保证在**位姿估计**上是否成立 |
| BPnP [2] | — | 可微 PnP 模块 | 提供可微性 | — | 白盒基线的必要组件；本文用它做 1000 图等价性验证，为"APGD 弱"提供反证排除 |
| OpenCV Iterative PnP（部署常用） | — | 3D 位姿 | **不可微** | — | 黑盒审计可直接兼容；白盒路线必须替换它 |
| **本文** | **roll（$\phi$）+ contrast（$\alpha$），1D/2D 有界域** | **端到端 3D 平移误差 / $S_{\text{rate}}$ / $\mathrm{RA}$** | **黑盒路线不需要** | **全局 Lipschitz（DIRECT）** | 首个把几何鲁棒性验证扩展到连续关键点回归 + 深度检测器 + 几何求解器的端到端链，并给出剪枝接口以对接认证 |

**面试 Tip（被问"你怎么评价这篇？"的答法）**

先给"它做对了什么"：**它把鲁棒性审计对象从"模型"换成了"感知链"，并且把"一阶梯度失效"做成可证伪的实验**——因为 BPnP 与 IterPnP 在 GT 键点上中位误差同为 2.2%（69.6 m vs 69.9 m），所以 APGD 弱不能归因于"可微代理不准"，这个对照是全文最扎实的一步。再给一条批判：**它的理论保证（Lipschitz）几乎全靠"Invariant Selection"这个前提，而这个前提恰好把最危险的失效（检测框切换/漏检）排除在 Lipschitz 之外，只能靠 5000 m 的罚分硬兜**——也就是说"有保证的部分"与"真正导致整机失稳的部分"并不重合。最后给落地判断：GLO 的价值不在"算出最坏点"，而在**用 10 次迭代把搜索域砍到 &lt;20%，把它的产物交给 exact verifier**；如果你在做一个线上系统，应该问的是"这 20% 的域加上 2.0 s 预算，能不能嵌进认证流程"，而不是"它比 APGD 高几个点"。

---

## 8 · GitHub-validated pitfalls（atlas 联动，2026-12-24）

**Repo 信号诚实说明**：论文正文声明开源，仓库链接在该文本中以**纯文本**形式出现（`https://github.com/gregoiretheau0/Relai_Geometric_Robustness.git`），**未在可获得的 PDF 中确认为可点击超链接**，且本次写作**未能获取其 issue 流**。按反捏造原则：**以下不引用任何 issue 编号、标题、日期或引文**，全部 pitfall 由 §6 失败模式 + 方法约束**推导**（标注 `UNVERIFIED`）。若后续拿到真实 issue 流，请以此节为待校核清单逐条对齐。

### Pitfall 1 — 一旦扰动会改变 top-1 检测框，DIRECT 的"保留下来的必含全局最优"就不成立

- **机械推导链**：§6 失败模式"覆盖不了会引起候选切换的变换" + 方法约束"Property 1 条件 1 要求 $\sigma_{\text{select}}$ 给出恒定 $m^*(\boldsymbol\theta)$，且论文自认不覆盖 translation" ⇒ 当工程师把搜索域从 $\{roll, contrast\}$ 扩到含平移/缩放（物理上非常自然的需求）时，$\arg\max c_m$ 会跳变，$l(\boldsymbol\theta)$ 出现台阶，DIRECT 的 Lipschitz 论证失效；表现是 $\mathrm{RA}(k)$ 可能**不再单调下降**或在切换边界反复分裂同一个盒。
- **工程影响**：扩域实验得出的"剪枝率"与"临界阈值"不能与论文 1D/2D 结果直接对比；应显式检测 $m^*(\boldsymbol\theta)$ 是否在域内恒定（统计切换率）后再解读 $\mathrm{RA}$。
- 状态：`UNVERIFIED`（无 issue 校验）。

### Pitfall 2 — 白盒路线与黑盒路线的 PnP 不是同一个求解器，结论不可互换

- **机械推导链**：§6 失败模式"梯度法给出过于乐观的鲁棒估计" + 方法约束"式 (8) 需要全链路梯度，因此 APGD 必须用 $f_{\text{BPnP}}$ 替换部署用迭代 PnP" ⇒ 若有人想"省事"直接对 OpenCV IterPnP 做数值差分跑 APGD，会遇到 $f_{\text{PnP}}$ 局部病态（§6：共面键点/近零焦距）导致梯度爆炸或不平滑；反过来，用 BPnP 得到的"APGD 弱"也不能拿去解释**部署系统**的数值稳定性问题，因为 BPnP 在严重离群点下 MAE 高达 58.6%（YOLOv8-Pose 键点下中位 6.8%/238.0 m vs IterPnP 5.9%/201.3 m）。
- **工程影响**：复现实验必须锁死"白盒 = BPnP / 黑盒 = 任意"，并保留 1000 图等价性校验脚本作为门禁；否则"APGD 不如随机搜索"这一头号结论会被质疑为求解器伪影。
- 状态：`UNVERIFIED`（无 issue 校验）。

### Pitfall 3 — 0.1–5.0 s 的预算网格下，2D 域的结论是预算依赖的；高维 + GPU 扩批会让 $|\mathrm{PO}_k|$ 与显存同时失控

- **机械推导链**：§6 失败模式"极端预算下 survival 崩塌被检测崩坏（5000 m 罚分）支配" + 方法约束"为吃满 GPU 吞吐同时查询扩充的 PO 集合，导致 $|\mathrm{PO}_k|$ 先升后平台" ⇒ (a) 在 2D 场景里论文需要 **within just 2.0 s** 才能跨过 1000 m，而 APGD 中位偏差 plateaus around 500 m，因此**任何以 0.1 s 为预算的报告都会得出"未破防"的相反结论**；(b) 把域继续升维时，同时评估的超矩形数量与显存需求同步上升，而论文未报告硬件型号/VRAM/每轮评估次数，复现者无法预估 batch 上限；(c) 极端 contrast $[0.4,2.5]$ 下 $S_{\text{rate}}$ 接近 0% 可能主要由"关键点不足 4 个 → 5000 m 罚分"贡献，而非几何误差累积——**不做失败归因分解就会把检测器召回问题误读成位姿鲁棒性问题**。
- **工程影响**：报告必须同时给出"时间预算—$S_{\text{rate}}$—$|\mathrm{PO}_k|$—显存"四元组，并记录 5000 m 罚分触发比例；只报"nearly 0% survival"是不完整证据。
- 状态：`UNVERIFIED`（无 issue 校验）。

---

[← Back to 视觉位姿估计 / 几何鲁棒性验证 README](./README.md)

> **Status**：v0.1 · 基于 arXiv:2608.21066 全文（投稿版全文，未含附录/补充材料）· §4 的硬件、VRAM、FPS、吞吐以及 §5 的 LARDv2 规模、训练超参、每格 $S_{\text{rate}}$ 数值论文未报告，未填数 · §3 全部为明确标注的玩具设定 · §8 无 issue 流校验，3 条 pitfall 由 §6 失败模式 + 方法约束推导，标 `UNVERIFIED`。

[//]: # "<!-- source: https://arxiv.org/abs/2608.21066 -->"
