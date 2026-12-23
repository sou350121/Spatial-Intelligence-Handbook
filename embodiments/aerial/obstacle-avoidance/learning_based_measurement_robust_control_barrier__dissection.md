[//]: # "<!-- ontology-5axis
problem: navigation
representation: n/a
sensor: multi-modal
paradigm: hybrid
time: filter-streaming
ref: ../../cheat-sheet/ontology.md §5
-->"

# Learning-Based Measurement-Robust Control Barrier Functions for Obstacle Avoidance under State Estimation Error
（面向状态估计误差下避障的学习型测量鲁棒控制屏障函数）

> **发布时间**：2026-08-20（arXiv 提交；脚注注明 Submitted 01/12/2026）
> **论文 / 模型名**：Learning-Based Measurement-Robust Control Barrier Functions · **DMR-CBF** / **NMR-CBF**
> **核心定位**：安全滤波器（CBF-QP）几乎都假设状态已知，而实际只有带误差的状态估计 x̂；本文提出 **DMR-CBF**（drift 项在不确定性集上取 worst-case、control 项只在估计点评估，附 a posteriori 证书）与其学习替代 **NMR-CBF**（预训练模仿 DMR-CBF + 可微轨迹 rollout 微调），在保持"经验安全"的同时去掉集合式方法的保守性与内层优化开销。

现有两大类"估计误差鲁棒"滤波器各有一个结构性失败模式：**point-based** 随误差增大就放行碰撞，**set-based** 在"该往哪边绕"时犹豫且随状态维数崩溃。本文正是卡在这个夹缝里：只用"最坏 drift"来保证不碰撞，用"点式 control"来保证不犹豫。

---

## X-Ray 开场

真实机器人拿不到真状态 x，只有估计 x̂，且已知逐维误差界 |x̂ − x| ≤ e_x̂。本文证明：**不需要在整个不确定集上要求同一个控制都安全**（那会让滤波器在绕障方向上"左右为难"），只要把不确定性吸收进 CBF 条件中**与 u 无关的 drift 项**，控制项按 x̂ 正常评估即可——这样唯一的失配点被隔离为一个可事后检验的标量（Δ_g），并由此得到一张便宜的 a posteriori 安全证书（DMR-CBF）；再用一个 MLP 学一个非负残差 ρ_ξ(x̂, e_x̂) 去替代那个内层 min 优化，就把 45.28 ms/step 的集合式代价压到 0.57 ms/step 级别（NMR-CBF）。对 spatial AI 研究者：这是"**几何/集合那半边交给解析最坏情况、控制那半边交给学习残差**"这一 hybrid 范式的干净样本，也是 CBF 从"理想状态"走向"真实感知流"的一个可面试、可落地的接口。

---

## 📍 研究全景时间线

```
  标准 CBF-QP [2]           point-based 鲁棒            set-based 鲁棒            本文 (2026)
  ─────────────────   →    ─────────────────    →    ─────────────────    →   ─────────────────────
  sup_u L_f h + L_g h u     MR-CBF [6]               Duality CBF [14]          DMR-CBF
        + α(h) ≥ 0          R-CBF [11]                (dual over X̄)               drift = min over X̄
  假设 x 精确可得            R-CBF-QP [5]              GUARDIAN [12]               control = 点式 x̂
  用 x̂ 代替 x               约束 + 收紧项 ρ(·)         (HJ reachability over X̄)   ⇒ a posteriori 证书
  → 误差大即碰撞            不随误差自适应             绕障"犹豫"、维数不可扩          │ 监督预训练
                                                      GUARDIAN 需标量 u            ▼
                                                                             NMR-CBF
                                                                             学 ρ_ξ(x̂, e_x̂) 替 min
                                                                             + 可微 rollout 微调
                                                                             → 去保守、去内层优化
                                                                             → Unitree Go2 实机
────────────────────────────────────────────────────────────────────────────────────────────────
本文局限：NMR-CBF 在训练分布外无任何形式化保证；DMR-CBF 证书仍是"发后检验"而非"发前保证"；
          误差必须被已知逐维 box 界包住；硬件只做 planar DI 模型 + 反馈线性化。
```

---

## 1 · 核心架构 / 方法总览

### 1.1 一张"系统/组件对比"表格

> 行 = 安全滤波器家族；列 = 约束形式 / 输入输出 / 训练-推理差异 / 安全保证 / 失败模式。**这是本文全篇的骨架对比，面试可直接复述。**

| 方法 | 约束形式（滤波 QP 的 CBF 约束） | 输入 | 输出 | 训练期 / 推理期差异 | 安全保证 | 特征失败模式 |
|---|---|---|---|---|---|---|
| **Nominal**（无滤波） | 无 | x̂, u_nom | u = u_nom | 无 | 无 | ε=0.30 时 81.9% Unsafe（Table I） |
| **CBF [2]** | L_f h(x̂)+L_g h(x̂)u+α(h) ≥ 0 | x̂ | QP 解 | 无 | 仅 x 精确时成立 | 完全忽略估计误差 → 碰撞率随 ε 上升 |
| **R-CBF [11]** | 上式 − ρ(γ₁, γ₂) ≥ 0 | x̂ | QP 解 | 需手调 γ₁, γ₂ | 由 CBF 可构造，但保证不随误差自适应 | γ 小→碰撞；γ 大→保守、慢；12D 上甚至 R-CBF(1.0) 也 3.8% Unsafe |
| **R-CBF-QP [5]** | 自适应调 γ₁, γ₂ | x̂ | QP 解 | 无学习 | 误差超阈值后只对**膨胀集**有保证 | ε≥0.3 后开始失败（12D 上 15.7% Unsafe） |
| **MR-CBF [6]** | 测量鲁棒型 ρ(·) | x̂ | QP 解 | 无 | 对原集合 𝒞 强保证 | 需存在性：标准 CBF 存在≠MR-CBF 存在，误差大时可能找不到 |
| **Duality CBF [14]** | ∀s ∈ X̄ 要求同一 u 安全（对偶化） | x̂, e_x̂ | QP 解（内层对偶） | 无 | 对偶优化良定时安全 | **保守**：对偶优化慢（12D 45.28 ms/step）；绕障犹豫、Timeout 多 |
| **GUARDIAN [12]** | HJ reachability：∀s ∈ X̄、u 均匀安全 | x̂, e_x̂ | 标量 u | 无 | 需单标量输入 | 避障不满足其假设 → 有碰撞且有高 Timeout；12D 直接被略去 |
| **DMR-CBF（本文）** | **min_&#123;s∈X̄&#125;[L_f h(s)+α(h(s))] + L_g h(x̂)u ≥ 0** | x̂, e_x̂ | QP 解（+ 内层标量 min） | 无学习 | **a posteriori 证书**（Prop. 1：M(u) ≥ [ā+b(x̂)u] − G(u)） | 内层优化、较保守；Δ_g&lt;0 时证 null 失配 |
| **NMR-CBF（本文）** | L_f h(x̂)+L_g h(x̂)u+α(h(x̂)) − **ρ_ξ(x̂, e_x̂)** ≥ 0 | x̂, e_x̂ | QP 解（单次 MLP） | **训练**：DMR 教师监督预训练 + 可微 rollout 微调；**推理**：无内层优化 | **无形式化保证**（ρ_ξ 对 φ* 无先验下界） | 分布外欠收紧 → 可能碰撞；需 e_x̂ 覆盖真实误差 |

### 1.2 关键机制

两类鲁棒范式的分界只在**"在哪一点评估 CBF 条件"**：

- **Point-based**：全部在 x̂ 上评估 + 一个收紧项 ρ → 结构简单、可扩展，但 ρ 无法随误差自适应，误差大即漏放。
- **Set-based**：要求 ∀s ∈ X̄ 都有 L_f h + L_g h u + α(h) ≥ 0 → 鲁棒但**控制项也必须对全集合一致**，于是"同一 u 要同时满足集合里不同点指向的互相冲突的绕行方向"，表现为犹豫/超时，且内层优化随维数爆炸。

> **⚡ Eureka Moment**：**只对"不依赖控制"的 drift 项做 worst-case，对"依赖控制"的项只在估计点评估**——即 min_&#123;s∈X̄&#125;[L_f h(s)+α(h(s))] + L_g h(x̂)u ≥ 0。这样把整篇的安全论证压缩成一个标量失配 Δ_g(x,u) = [L_g h(x) − L_g h(x̂)]u，既不动摇集合鲁棒的骨架，又完全保留标称控制权。

由此派生的第二个机制（NMR）：既然 DMR 的内层 min 只是一个**关于 (x̂, e_x̂) 的逐约束解析函数** φ*，就用一个 MLP 去回归它（软输出通过 softplus 保 ρ_ξ ≥ 0）；再因为监督预设了"最坏情况"，所以接一段**可微闭环 rollout 微调**，让 ρ_ξ 在轨迹有余量处变小（去保守）。Conditioning on e_x̂（输入拼成 [x̂; e_x̂] ∈ ℝ^&#123;2n&#125;）使**一个网络泛化到 [0, ē] 的所有逐维不确定半径**，而非每个噪声级训一个模型。

### 1.3 信息流 / 架构图

```
             ┌────────────────────────────--- 训练期 (offline) ---────────────────────────────┐
             │                                                                              │
  x̂~离散状态空间 ┐                                     ┌── 闭环 rollout (可微) ──┐            │
  e~U([0, ē])   ├─▶ 计算教师标签 φ*_i(x̂,e)  ──▶ L_sup ──▶ ρ_ξ ──▶ L(ξ) = w_s·安全违反²         │
                 │   (投影梯度上升 + 多次重启, 裁剪到 [0, φ_max])      │      + w_p·‖u−k(x̂)‖²  │
                 └─────────────────────────────────────────────────────┘      + w_r·‖ρ_ξ‖²    │
                                                                                     │        │
  └──────────────────────────────────────────────────────────────────────────────────┼────────┘
                                                                                     ▼
  推理期（每秒每步，filter-streaming）
  ┌──────────────┐   x̂, e_x̂   ┌───────────────┐   u_nom  ┌───────────────────────┐  u  ┌──────┐
  │ 估计器/odom  │──────────▶│ 标称控制器 k   │─────────▶│  CBF-QP（约束：Eq.7/15）│───▶│ 机体  │
  └──────────────┘            └───────────────┘          │ DMR: 内层 min_{s∈X̄}    │    └──────┘
         ▲                                                 │ NMR: 单次 MLP ρ_ξ      │
         └─────────────────── 真状态 x ∈ X̄ = {x̂}⊕ℰ_x̂ ────┴───────────────────────┘
                     (a posteriori 证书: 若 ā+b(x̂)u* ≥ G(u*) ⇒ M(u*) ≥ 0 ⇒ 𝒞 前向不变)
```

---

## 2 · 数学核心

📌 **Napkin Formula**

> **DMR-CBF：** min_&#123;s∈X̄&#125;[L_f h(s) + α(h(s))] **+** L_g h(x̂)·u ≥ 0　（drift 项集合鲁棒，control 项点式）
> **NMR-CBF：** 把上面那项 min 换成一个学出来的非负标量 ρ_ξ(x̂, e_x̂) ≥ 0。
> 直觉一句话：**不可控的部分按最坏情况兜底，可控的部分按估计点用力。**

### 2.1 设定与目标

系统 control-affine：ẋ = f(x) + g(x)u（Eq. 1），真状态未知，仅有已知界 |x̂ − x| ≤ e_x̂，构造 box 误差集 ℰ_x̂ ≜ &#123;s | |s| ≤ e_x̂&#125;、状态不确定集 X̄ ≜ &#123;x̂&#125; ⊕ ℰ_x̂（box ⇒ 凸、连通、且 x ∈ X̄）。

安全集 𝒞 = &#123;x | h(x) ≥ 0&#125;，目标：即使只用 x̂ 解滤波 QP（Eq. 3/4），**真实的** CBF 条件 sup_u L_f h(x) + L_g h(x)u + α(h(x)) ≥ 0（Eq. 2）仍成立，从而 𝒞 前向不变。

### 2.2 三类约束的公式对照

| 家族 | 约束 | 关键点 |
|---|---|---|
| Point-based（Eq. 5） | L_f h(x̂)+L_g h(x̂)u+α(h(x̂)) − ρ(·) ≥ 0 | ρ(·) 需手调/自适应，且不知如何匹配 ε |
| Set-based（Eq. 6） | L_f h(s)+L_g h(s)u+α(h(s)) ≥ 0, ∀s ∈ X̄ | 同一 u 要满足全集合 ⇒ 犹豫 + 维数爆炸 |
| **DMR-CBF（Eq. 7）** | **min_&#123;s∈X̄&#125;[L_f h(s)+α(h(s))] + L_g h(x̂)u ≥ 0** | 只有 drift 项 robustify |

定义（Eq. 8–9）：a(s) ≜ L_f h(s) + α(h(s))，b(s) ≜ L_g h(s) ∈ ℝ^&#123;1×m&#125;，ā ≜ min_&#123;s∈X̄&#125; a(s)。则 Eq. 7 读作 **ā + b(x̂)u ≥ 0**。

### 2.3 通过分解得到证书

**引理 1（Decomposition, Eq. 10）**：对任意 u、任意 x，
a(x)+b(x)u = [ā + b(x̂)u]（DMR slack）+ [a(x) − ā]（drift gap）+ [b(x) − b(x̂)]u（Δ_g(x,u)）。

- DMR slack ≥ 0 由 Eq. 7；
- drift gap ≥ 0 由 x ∈ X̄ 与 ā 的定义；
- **只剩 Δ_g(x,u) 可能为负**。

**引理 2（Pointwise lower bound, Eq. 11）**：若 u 满足 Eq. 7 且 x ∈ X̄，则 a(x)+b(x)u ≥ Δ_g(x,u) = [L_g h(x) − L_g h(x̂)]u。

**命题 1（DMR-CBF Certificate, Eq. 14）**：定义真实鲁棒余量 M(u) ≜ min_&#123;s∈X̄&#125;[a(s)+b(s)u]（Eq. 12）、控制权差距 G(u) ≜ b(x̂)u − min_&#123;s∈X̄&#125; b(s)u ≥ 0（Eq. 13，因为 x̂ ∈ X̄）。由 min(a+b) ≥ min a + min b：

> M(u) ≥ [ā + b(x̂)u] − G(u)

**因此**：若 DMR-CBF 的解 u* 满足 ā + b(x̂)u* ≥ G(u*)，则 M(u*) ≥ 0 ⇒ 真实 CBF 条件在真状态成立 ⇒ 𝒞 前向不变。ā 与 G(u*) 都是"在 X̄ 上对固定函数取标量 min"，可在解出 u* 之后**便宜地事后计算** —— 这就是 a posteriori 证书。

### 2.4 NMR-CBF 的公式链

- 约束（Eq. 15）：L_f h(x̂) + L_g h(x̂)u + α(h(x̂)) − ρ_ξ(x̂, e_x̂) ≥ 0；输入 [x̂; e_x̂] ∈ ℝ^&#123;2n&#125;，输出过 **softplus** 头强制 ρ_ξ ≥ 0。
- 监督标签（Eq. 16）：φ*_i(x̂,e) ≜ (L_f h_i(x̂)+α(h_i(x̂))) − min_&#123;s∈X̄&#125;(L_f h_i(s)+α(h_i(s))) = a_i(x̂) − ā_i，裁到 [0, φ_max] 防奇点处病态离群；min 用**投影梯度上升 + 多次随机重启**求。
- 监督损失（Eq. 17）：ℒ_sup(ξ) = (1/N) Σ_j ‖ρ_ξ(x̂^j, e^j) − φ*_i(x̂^j, e^j)‖₂²，x̂^j 均匀采样（剔除障碍内），e^j ~ Uniform([0, ē])。
- 可微微调（Eq. 18）：x̂_t = x_t + b，x_t+1 = x_t + Δt(f(x_t)+g(x_t)u_t)，u_t = Π_NMR(x̂_t, e, ξ)（把标称控制投影到 NMR 收紧后的半空间，再 clip 到 [u̲, ū]）。
- 轨迹损失（Eq. 19）：ℒ(ξ) = w_s Σ_t [h(x_t) − δ_buf]₋² + w_p Σ_t ‖u_t − k(x̂_t)‖₂² + w_r Σ_t ‖ρ_ξ(x̂_t, e)‖₂²，其中 [z]₋ = max(0, −z)、δ_buf > 0。三项分别是：**真状态越界惩罚（带 buffer）**、**贴近标称策略（对应 CBF-QP 的 minimize ‖u−u_nom‖² 目标）**、**把 ρ_ξ 往零拉（低误差时恢复激进性）**。

---

## 3 · 带数字走一遍（玩具设定，非论文实验）

> ⚠️ 以下是我自造的低维玩具，用来说明 DMR 证书每一格在算什么；不是论文报告的数值。

平面单积分器：x = [p_x, p_y]，ẋ = u（f ≡ 0），h(x) = ‖p‖² − R²，R = 0.25 m，α(h) = h（取单位增益）。整定：x̂ = [0.4, 0.4]，逐维误差界 e = [0.1, 0.1]。

1. **估计点**：h(x̂) = 0.16 + 0.16 − 0.0625 = **0.2575**，b(x̂) = 2x̂ᵀ = [0.8, 0.8]。
2. **最坏点**（box 上离障碍最近的角）：s_min = x̂ − e = [0.3, 0.3] → h(s_min) = 0.09 + 0.09 − 0.0625 = **0.1175**。因 f ≡ 0，L_f h ≡ 0，故 **ā = 0.1175**。
3. **drift correction** = a(x̂) − ā = 0.2575 − 0.1175 = **0.14**（标准 CBF 与 DMR-CBF 的约束差）。
4. **DMR 约束**：0.1175 + [0.8, 0.8]·u ≥ 0。若只沿对角线 u = [u, u] 朝障碍推进，则 1.6u ≥ −0.1175 ⇒ **u ≥ −0.0734**；标准 CBF 只要求 1.6u ≥ −0.2575 ⇒ u ≥ −0.1609。**同样的朝内速度，DMR 让你慢一半，但防住了"真状态可能已在 s_min"**。
5. **证书检查**（Eq. 13/14）：取 u* = [−0.0734, −0.0734]。
   - b(x̂)u* = 0.8·(−0.1468) = **−0.1175**
   - 最坏 b 在 x̂ + e = [0.5,0.5]（b = [1,1]）：min_&#123;s∈X̄&#125; b(s)u* = 1·(−0.1468) = **−0.1468**
   - **G(u*) = −0.1175 − (−0.1468) = +0.0294**
   - 证书条件 ā + b(x̂)u* = 0 ≥ G(u*) = 0.0294 **不满足** ⇒ 这张 a posteriori 证书诚实地告诉你"此 u* 不能证明 M(u*) ≥ 0"（DMR slack 为 0 时把余量全押在 Δ_g ≥ 0 上是不保险的）。
   - 若需要证书通过，就要留额外 slack：要求 ā + b(x̂)u ≥ 0.0294 ⇒ 1.6u ≥ 0.0294 − 0.1175 ⇒ **u ≥ −0.0551**。这就是证书的"价格"：又收紧 0.018 的对角线速度。
6. **NMR 视角**：ρ_ξ 要学的就是第 3 步的 0.14（本玩具中 drift 项为纯 α(h) 差）；学到 0.14 时 Eq. 15 等价于 DMR Eq. 7；微调后在"轨迹还有余量"的点让 ρ_ξ &lt; 0.14（去保守），但这是以失去 Step 5 的证书为代价。

---

## 4 · 工程视角

**论文报告的每步计算时间（Table II，ms/step，桌面机：Ubuntu 20.04、24 核 i9-10920X、两块 RTX 3090、64 GB RAM）**

| Method | Planar DI | Quadrotor (12D) |
|---|---|---|
| Nominal | 0.01 | 0.01 |
| CBF | 0.26 | 0.47 |
| R-CBF (0.2) | 0.26 | 0.51 |
| R-CBF (1.0) | 0.31 | 0.59 |
| R-CBF-QP | 0.30 | 0.54 |
| Duality CBF | 2.73 | **45.28** |
| GUARDIAN | 0.25 | —（HJ 不扩展到 12D，被略去） |
| **DMR-CBF** | 0.61 | **2.27** |
| **NMR-CBF** | 0.31 | **0.57** |

要点（均来自全文）：

- **NMR-CBF 相对标准 CBF 的额外开销极小**：0.31 ms vs 0.26 ms（planar DI）、0.57 ms vs 0.47 ms（quadrotor）；按论文原文措辞是"adds little computational overhead"，这是它能在机载跑的原因。
- **DMR-CBF 的代价来自在线内层优化**，但仍"substantially faster than the Duality CBF"，尤其在 12D：2.27 ms vs 45.28 ms（约 20× 差距，本文只给这两个绝对值，未给加速比）。
- **多约束放大效率压力**：quadrotor 除避障外还有 attitude 约束 + floor/ceiling 高度约束，"a separate CBF condition is imposed for each constraint, amplifying the importance of the computational efficiency"。
- **e_x̂ 作为网络输入**避免"每个噪声级训一个模型"，是部署侧的乘法节省（训练/存储而非推理）。
- **硬件平台**：Unitree Go2 **EDU** + **NVIDIA Jetson Orin Nano 8GB**，用 motor encoders + IMU 做纯本体里程计（"is not corrected by any external positioning system"），Vicon 仅在每次实验开始时用于校准障碍相对位置。
- **论文未报告**：Jetson Orin Nano 上的推理延迟 / 实际控制频率 / 功耗 / 显存占用；NMR-CBF 的 MLP 层数、宽度、参数量、训练样本量 N、训练时长、φ_max / δ_buf / w_s, w_p, w_r 的具体取值。均不可从文中读出，标 `UNVERIFIED` 或「论文未报告」。
- **部署结构约束**：Go2 被建模为 planar DI（Eq. 20），DI 输入经反馈线性化转到 Go2 的 sportmode API（引用 [7]）——即安全滤波器跑在**降维后的模型**上，而非四足的真实动力学。

---

## 5 · 数据与评测

**没有数据集**——评测是仿真轨迹 rollout + 真机试验。

| 场景 | 系统 | 设置（逐字来自全文） |
|---|---|---|
| 仿真 A | Planar double integrator，x = [p_x, p_y, v_x, v_y]ᵀ，ṗ = v，v̇ = u，u ∈ [−1,1]² | 障碍半径 `0.25 m`、位于 p_obs = [0.0, 0.0]ᵀ；目标 p_g = [2.0, 0.0]ᵀ；初始状态采样自 [−2.0, 0.0]ᵀ ⊕ [0.5, 0.25]ᵀ；**N_s = 1,000** 条初始状态；最大仿真时间 **20 s** |
| 仿真 B | 12D quadrotor，x = (p_x,p_y,p_z,v_x,v_y,v_z,φ,θ,ψ,p,q,r)，u = (u_T, u_τx, u_τy, u_τz) ∈ [−1,1]⁴ | 同上障碍（半径 `0.25 m` 于原点）+ attitude 约束 + floor/ceiling 高度约束；**N_s = 1,000**；**GUARDIAN 被略去**（HJ 不扩展到 12D） |
| 真机 | Unitree Go2 EDU + Jetson Orin Nano 8GB | 两障碍场地（Fig. 1/5/6）；**10 trials**/方法，初始条件沿一段 p_y 范围线性等距排布；注入 **−15 cm 的 p_y 偏差**；里程计漂移使 Go2 距离估计**最多低报 18%** |

**误差设定**：e_x̂ ≜ [ε, ε, ½ε, ½ε]ᵀ，ε ∈ &#123;0.0, 0.1, 0.2, 0.3, 0.4, 0.5&#125;；每步估计为 x̂^i = x^i + b_x̂^i，b_x̂^i ~ 𝒰(−e_x̂, e_x̂)。

**指标定义（论文逐字口径）**：`Reached`（20 s 内到达目标且避障成功）、`Timeout`（未碰撞但未在时限内到目标）、`Unsafe`（碰撞）；另报 **time to goal**，作为 Eq. 3 最小干预目标的"more interpretable proxy"。

**Table I（12D quadrotor，Time-to-goal (s) / Timeout % / Unsafe %）**

| Category | Approach | ε=0.10 Time | Timeout | Unsafe | ε=0.30 Time | Timeout | Unsafe |
|---|---|---|---|---|---|---|---|
| Non-robust | Nominal | — | 0.0 | 100.0 | 4.33 | 0.0 | 81.9 |
| | CBF | 4.50 | 0.0 | 0.1 | 4.50 | 0.0 | 17.7 |
| Set-based | Duality CBF | 4.59 | 3.0 | 0.0 | 4.68 | 2.0 | 0.0 |
| Point-based | R-CBF (0.2) | 4.50 | 0.0 | 0.0 | 4.51 | 0.0 | 15.5 |
| | R-CBF (1.0) | 4.54 | 0.0 | 0.0 | 4.54 | 0.0 | 3.8 |
| | R-CBF-QP | 4.50 | 0.0 | 0.0 | 4.51 | 0.0 | 15.7 |
| | **DMR-CBF** | 4.53 | 0.0 | 0.0 | 4.58 | 0.0 | 0.0 |
| | **NMR-CBF** | 4.50 | 0.0 | 0.0 | 4.56 | 0.0 | 0.0 |

**Table III（实测，10 trials/方法，判碰口径：真值机器人中心越过 keep-out 边界）**

| Method | Obstacle 1 碰撞 | Obstacle 2 碰撞 | Safety rate |
|---|---|---|---|
| CBF | 1 | 2 | **7/10** |
| **NMR-CBF** | 0 | 0 | **10/10** |

**Fig. 2（planar DI，ε 扫描）的方向性结论（仅文字描述，图上的逐 ε 数值未在正文给出）**：Duality CBF / GUARDIAN 慢且 Timeout 多；CBF 随 ε 增大碰撞增多；R-CBF(0.2) 对高 ε 不鲁棒、R-CBF(1.0) 过保守（低 ε 下 time to goal 慢，且 time to goal 随 ε 增大反而下降，因为估计被偏置得更远离障碍时它介入更少）；R-CBF-QP 在 ε = 0.0、0.1、0.2 无碰撞且为基线中最快，但 ε = 0.3、0.4、0.5 起失败更频繁；**DMR-CBF 与 NMR-CBF 是唯一在全部 ε 上既无碰撞又不过度保守的方法**。

---

## 6 · 能力与失败模式

**能做**
- 在**已知逐维误差界**下做避障滤波，且不要求"全集合同一个控制"，因此不会出现 set-based 的绕障犹豫/Timeout。
- 给出**可事后检验的证书**（Prop. 1）：解出 u* 后只需两次标量 min 即可判断 M(u*) ≥ 0 是否可证。
- 12D 维数下仍可用（DMR-CBF 2.27 ms/step；NMR-CBF 0.57 ms/step），而 GUARDIAN 直接不适用。
- **一个网络覆盖 [0, ē] 全噪声区间**（e_x̂ 作输入）。
- 真机上把安全率从 7/10 提到 10/10，且误差是"里程计漂移 + 人为 15 cm 偏差"这种**非白噪声**的真实误差。

**不能做 / 明确弱点（作者自陈）**
- **NMR-CBF 无形式化安全保证**：ρ_ξ 对 φ* **没有先验下界**，Eq. 15 可能相对 DMR-CBF **under-tighten**，且"no formal guarantee away from the training distribution"。
- **DMR-CBF 的证书是 a posteriori 且非充分必要条件**：只在解出的 u* 满足 ā+b(x̂)u* ≥ G(u*) 时才 certificate 通过；§3 Step 5 就看到 DMR slack 恰好为 0 时证书不通过。
- **DMR-CBF 需要在线内层优化**，且"worst-case bound 可能过保守"。
- 依赖 e_x̂ 的有效性（由上界获得者/验证工具给出，如 [12]）。
- GUARDIAN 类方法在避障上不满足假设（需标量 u + 均匀安全方向），所以对比中被略去。
- 硬件实验只在 **降维 planar DI + feedback linearization** 上做，不是四足完整动力学。

### 隐含假设 (Hidden Assumptions)

1. **误差界是"硬"且已校准的**：|x̂ − x| ≤ e_x̂ 必须真的成立、且在整段控制周期内成立；一旦实际误差越出 box，DMR 的 drift gap ≥ 0 与 Lemma 2 的推导前提同时失效。
2. **误差集 = 轴对齐 box（逐维半径）**：因此 (a) 角点最坏情况可能比真实椭球/相关分布更保守；(b) 在**姿态/角度**这类非线性坐标上，逐维 box 的语义会变模糊（angle wrap 未在文中讨论）。
3. **f、g 局部 Lipschitz，h 连续可微且在 ∂𝒞 上 ∇h ≠ 0**：Eq. 2 与标准 CBF 前向不变性论证（[2]）依赖此条件；NMR 监督标签在"CBF 奇点附近"被显式裁剪到 [0, φ_max]，说明作者承认该处标签病态。
4. **控制项按 x̂ 评估不会在真状态严重失配**：即在需要绕障的临界区里 L_g h 对状态的敏感性不能过大——这正是 Lemma 2 把唯一可能的失败点隔离成 Δ_g 的含义，也是 DMR-CBF **唯一**的理论弱点。
5. **NMR 的泛化域 = 训练包络 ē**：网络在 ē 之外的 e_x̂ 无任何行为约束。
6. **微调时的误差模型 = 固定 bias b ~ 𝒰([−e, e])**（episode 内不变），而硬件上真实误差是"漂移随时间增长"；Go2 上靠**动态配置 e_x̂ 随试验增长**来把这个时序结构硬塞进静态界（"configured to dynamically cover both the injected bias and the drift error as it grows"）。
7. **期望式目标替代逐点安全**：Eq. 19 用的是滑窗内违反量的平方和，而不是"逐状态点保证"；微调后的安全性是**经验性**的。

---

## 7 · 与相关工作对比

| 维度 | MR-CBF [6] | R-CBF [11] | R-CBF-QP [5] | Duality CBF [14] | GUARDIAN [12] | **DMR-CBF** | **NMR-CBF** |
|---|---|---|---|---|---|---|---|
| 类别 | point | point | point | set | set(HJ) | **混合（drift set / control point）** | **混合 + 学习残差** |
| 对误差界的利用 | 需存在 MR-CBF | γ 不自适应 | γ 自适应，但保证只对膨胀 𝒞 | ∀s∈X̄ | ∀s∈X̄ | ā = min_&#123;s∈X̄&#125; a(s) | ρ_ξ(x̂, e_x̂) 学出来 |
| 形式化保证 | 对原 𝒞 强 | 条件性 | 仅膨胀集 | 对偶良定时 | 需标量 u | **a posteriori 证书** | **无** |
| 保守性 | — | 手调依赖 | 膨胀 | 高（绕障犹豫） | 高/且有碰撞 | 中（worst-case drift） | **最低（实测最快）** |
| 维数可扩展 | 是 | 是 | 是 | 差（12D 45.28 ms） | 否（12D 不适用） | 良好（12D 2.27 ms） | **最好（12D 0.57 ms）** |
| 论文报告的实测安全性 | — | 12D ε=0.30: 15.5% / 3.8% Unsafe | 15.7% Unsafe | 0.0% 但 Timeout 2.0% | 避障不满足假设 | **0.0%** | **0.0%**（且真机 10/10） |

**面试 Tip（被问到怎么答）**：若被问"为什么 drift 用 worst-case 而 control 用点式？"，标准答法是：**控制项在 X̄ 上一致化会迫使同一个 u 同时满足集合内互相矛盾的绕行方向（这正是 Duality CBF/GUARDIAN 的犹豫与 Timeout 来源，且对偶/内层优化随维数爆掉）**；把 worst-case 只放在与 u 无关的 drift 项，既保住安全性的主干，又保留标称控制权，代价只是留下一个标量失配 Δ_g，而这个失配恰好可以事后用一个标量 min 量化成证书（Prop. 1）——**鲁棒性的"贵"部分放在不需要在线求 u 的地方**。若再被追问 NMR 凭什么说安全，诚实答：**它没有保证，它是在复制 DMR 的标签之后用可微 rollout 把过保守的余量削减掉，安全性是经验性的（12D 全 ε 无碰撞、真机 10/10），且其老师 DMR-CBF 保留了证书，可用于在线校验/兜底。**

---

## 8 · GitHub-validated pitfalls (atlas 联动, 2026-12-23)

**诚实声明**：通读全文（含脚注、致谢、Fig. 1–6、Table I–III），**未出现任何 github.com 链接或代码仓库标识**——正文里没有 repo 信号，因此**无法进行 issue 级别的验证**，也**不存在可引用的 issue 编号 / commit / 引文**。以下 3 条均由 §6 的失败模式 + §3 的构造约束**机械推导**得出（未经 issue 验证，标 `UNVERIFIED`）。

1. **e_x̂ 若不随时长增长，NMR 会欠收紧并碰撞。**
   推导链：§6 隐含假设 6 指出硬件真实误差是"漂移随时间增长"（Go2 低报 18%），而网络只接受静态 e_x̂ 输入且训练包络为 ē；论文自己必须"dynamically cover both the injected bias and the drift error as it grows"。⇒ 复现时若给常量 e_x̂（例如只按初始偏差设 −15 cm），ρ_ξ 会系统性地 under-tighten（§6 明确写"ρ_ξ has no a priori lower bound on φ*"），碰撞复现。**落地对策**：按里程计积分路程/时间单调放大 e_x̂。

2. **DMR 的教师标签非凸求 min ⇒ 标签噪声被固化进 ρ_ξ。**
   推导链：Eq. 16 的 φ*_i 依赖 min_&#123;s∈X̄&#125; a_i(s)，论文说明它是"computed via projected-gradient ascent with several random restarts"，并裁到 [0, φ_max] 以"guard against ill-conditioned outliers near CBF singularities"。⇒ min 非全局最优 ⇒ φ* 是**上界式高估值**，MSE 回归会把高估传给学生，NMR 比 DMR 更保守；在 CBF 奇点附近则被裁剪吞掉真实结构。**落地对策**：记录重启后的 min 方差，只保留收敛一致的样本；或在盒角点上做穷举/网格以稳定标签。

3. **投影 Π_NMR 让梯度在控制饱和处退化为零/分段 ⇒ 微调可能学到"不动"。**
   推导链：Eq. 18 的 u_t = Π_NMR(x̂_t, e, ξ) 是"投影到 NMR 半空间 + clip 到 [u̲, ū]"。当半空间约束不激活时 Π 恒等、∂x_&#123;t+1&#125;/∂ξ = 0，ρ_ξ 收不到安全项梯度（只剩 w_r‖ρ_ξ‖² 把它往 0 拉）；当 clip 激活时又因分段而削弱 w_s 项对真状态的纠偏。⇒ §6 的"微调后恢复 nominal-CBF 激进性"在实践中可能过头，尤其在低 e 区域（Eq. 19 的 w_r 项与"尽量小 ρ"同向叠加）。**落地对策**：检查每个 episode 中"约束激活步数占比"，把 w_r 设为随 e 增大而减小的日程，避免 ρ_ξ 在危险区塌到 0。

---

[← Back to Navigation / Safe Control README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文（2608.20467，正文截断版）· 未在真机复现的数字标 `UNVERIFIED`；Table I/II/III 与正文数值逐字复制，未做舍入。

[//]: # "<!-- source: https://arxiv.org/abs/2608.20467 -->"
