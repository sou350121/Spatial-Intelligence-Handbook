[//]: # "<!-- ontology-5axis
problem: navigation
representation: n/a
sensor: n/a
paradigm: learned
time: per-scene
ref: ../../cheat-sheet/ontology.md §5
-->"

# 超越物理可行性：Choquet 校准的行为可采纳性约束扩散规划 (Beyond Physical Feasibility: Choquet-Calibrated Behavioral Admissibility for Constrained Diffusion Planning)

> **发布时间**：2026-12（arXiv:2612.30418）
> **论文 / 模型名**：Choquet-IABP（Choquet-Calibrated Information Aggregation for Behavioral Projection）
> **核心定位**：把"投影后仍然合法但已经不像任何一个演示模态"的 *feasible-but-implausible* 失败模式显式建模：用六维行为证据 + Sugeno-λ Choquet 模糊积分 + split-conformal 阈值构造"行为可采纳集"，在**冻结**扩散规划器之上做模态条件 lexicographic 投影。

物理投影（physical projection）能把违反新约束的轨迹推回可行集，但它会把轨迹推离**所有**已示教的策略——即"约束满足了，但行为不再是人教过的那一套"。本文提出的 Choquet-IABP 在测试时（无需重训扩散规划器）把"运行可行性"与"行为可采纳性"拆成两个集合，并在两者冲突时显式暴露矛盾。

## X-Ray 开场

扩散规划器（diffusion planner）擅长表达多模态示教行为，但训练结束后**新加**的约束（新障碍、新禁入区）它一无所知，采样轨迹会撞上去。现有做法是用物理投影把采样轨迹压到可行集里——可行了，但可能压到一条**没有任何演示支持**的路由上：绕远路、目标前停滞、在多个行为模态间抖动。本文的做法是：对**每个行为模态 $z$**，用六个归一化信号（扩散先验支持度、路径兼容性、目标进度、间隙、平滑度、时间一致性）经 **Sugeno-λ Choquet 模糊积分**聚合为一个行为得分 $B_z$，再用 held-out 演示做 **split-conformal** 定出模态专属阈值 $\theta_{\alpha,z}$；在线时按「行为违反量 → 动力学失配 → 对原始 proposal 的偏离」的**字典序**依次最小化（不设惩罚权重），求解不出就退到纯物理投影，再不行就安全停车。对 spatial AI 研究者：它示范了如何把"多准则的可采纳性判定"做成一个**可校准、可解释、可挂在任意冻结生成器之后**的模块。

---

## 📍 研究全景时间线

```
扩散/流匹配先验用于轨迹与动作生成
        │
        ├── 训练期/采样期加约束：physics-informed objective、denoising 中的 constraint gradient
        │      [Guidance]、[SafeDiffuser]、barrier/dynamics-model-in-generation
        │
        ├── 采样后处理：把样本投影到可行集 / 轨迹优化细化
        │      [Post-Processing]、[Model-Free Projection]、[DPCC]、[HardFlow]
        │      → 目标 = 物理/动力学可行性（hard path & terminal constraints）
        │
        ├── 非加性聚合：加权平均/OWA 无法表达准则间互补与冗余 → Choquet 模糊积分
        │      （本文判定：需"准则子集"上的重要性，而非仅 rank-dependent 权重）
        │
        └──▶ 本文 Choquet-IABP（2026-12）
               把 feasible ≠ plausible 显式化：
               物理可行集 F_t^δ  ∩  行为可采纳集 Â_t(c_t)  （交集可为空 → 暴露冲突）
               冻结扩散器 + 模态条件字典序投影 + 安全优先 fallback
               │
               └─ 本文局限：仅仿真、人工指定约束；依赖演示覆盖度与模态划分；
                  conformal 保障只对 exchangeable held-out 演示成立，不覆盖部署漂移；
                  无定量可解释性分析（作者自陈缺 Shapley/interaction-index）
```

---

## 1 · 核心架构 / 方法总览

### 1.1 系统 / 组件对比表

| 模块 | 输入 → 输出 | 离线 / 在线 | 是否需要训练 | 本题 eval 关键设置 |
|---|---|---|---|---|
| 冻结扩散规划器（conditional DDPM，Diffuser-style 1D U-Net） | 条件 $c_t$ → $B$ 条 horizon-$H$ 轨迹 proposal | 离线训练，在线冻结 | 是（只训一次） | $L=20$ 去噪步，$B=4$，$H=8$，episode 上限 200 步 |
| 行为模态划分 $\mathcal{D}=\biguplus_{z=1}^{M}\mathcal{D}_z$ | 演示集 → $M$ 个模态 + 每模态 medoid $\rho_z$ | 离线 | 否（聚类/给定标签） | Avoiding $M=24$；Pushing $M=4$ |
| 准则归一化器 $\widetilde{F}_{z,i}$ | 原始准则值 $g_i$ → $[0,1]$ | 离线（train split 拟合） | 否 | 连续分段线性经验分位图（非阶梯 CDF） |
| Sugeno-λ 模糊测度 $\nu_z$ | 6 个 singleton 密度 $w_{z,i}$ + $\lambda_z$ | 离线（validation rollouts 上 GA 辨识） | 否（GA 搜索） | pop 50，≤100 代，mutation 0.2，crossover 0.1 |
| 行为阈值 $\theta_{\alpha,z}$ | held-out 演示的 $s_i^z=1-B_z$ → 分位阈值 | 离线（conformal 校准） | 否 | $\alpha=0.10$ |
| 动力学残差预算 $\bar{r}_\delta$ | held-out 轨迹残差 $R_i$ → 分位 | 离线（conformal 校准） | 否 | $\delta=0.05$ |
| 模态筛选 | proposal → 保留 top-$K_{\rm mode}$ 个 margin 最大的模态 | 在线 | 否 | $K_{\rm mode}=2$ |
| 模态条件字典序投影 | $(b,z)$ → $\tau^{\star}_{b,z}$ | 在线（SLSQP 解 NLP） | 否 | $\varepsilon_\eta=10^{-4}$，$\varepsilon_r=10^{-4}\max(1,d^\star)$，$\varepsilon_{\rm feas}=10^{-5}$ |
| fallback 链 | 行为解失败 → 纯物理投影 → 安全停车 | 在线 | 否 | $\varepsilon_{\rm conf}=\varepsilon_{\rm feas}$ |

### 1.2 关键机制

**⚡ Eureka Moment**：**"可行"与"像人做的"是两个不同的集合，它们的交集可以为空——而空交集本身是可观测的信号（behavioral slack $\eta^\star>0$）**。因此不要用一个标量置信度去调和二者，而应该：先按字典序最小化行为违反量（允许松弛 $\eta$）、再最小化动力学失配、最后才最小化对原 proposal 的干预；只要 $\eta_{\min}>\varepsilon_{\rm conf}$ 就承认"此约束下没有演示过的合法策略"，退到纯物理投影。

第二个洞见是聚合方式：六条准则是**互补/冗余而非可加**的（论文举例：平滑度不该去补偿一条没有任何演示支持的路线），因此用 Choquet 积分而非加权平均；并且只需估 6 个 singleton 密度 + 1 个 $\lambda$，避免估 $2^6-1=63$ 个模糊测度值。

### 1.3 信息流（ASCII）

```
              离线（演示驱动，不需要重训扩散器）
  ┌────────────────────────────────────────────────────────────────────┐
  │ 演示 D ──► 模态划分 {D_z} ──► medoid ρ_z                            │
  │         ──► 准则 g_i 的经验分位图 F̃_{z,i}（train split）           │
  │         ──► GA 在 validation rollouts 上辨识 {w_{z,i}, λ_z}        │
  │         ──► held-out 演示的 1-B_z 分位 ──► θ_{α,z}（split conformal）│
  │         ──► held-out 轨迹残差 R_i 分位 ──► r̄_δ                     │
  └────────────────────────────────────────────────────────────────────┘
                              │
                              ▼
  在线（每个控制步 t，frozen planner）
  c_t ──► 扩散器采样 B 个 proposal y^{(b)}  （L=20 步去噪）
              │
              ▼
  对每个 b、每个模态 z：六准则 μ_z = (μ_sup, μ_route, μ_goal, μ_safe,
                                    μ_smooth, μ_cons) ∈ [0,1]^6
              │
              ▼  Choquet 积分 B_z = C_{ν_z}(μ_z)                (式 11–12)
        margin m_z^{(b)} = B_z − θ_{α,z}
              │  保留 top-K_mode（=2）个 margin 最大模态
              ▼
  ┌─── 对每个 (b,z) 解三级 lexicographic NLP（SLSQP）──────────────┐
  │ Stage 1: min η   s.t. (τ,r)∈F_t^δ, B_z(τ,c_t)+η ≥ θ_{α,z}, η≥0 │
  │ Stage 2: min D_dyn(τ,r)   s.t. η ≤ η* + ε_η                     │
  │ Stage 3: min D_proj(τ,y^{(b)}) s.t. 前述 + D_dyn ≤ d* + ε_r     │
  └─────────────────────────────────────────────────────────────────┘
              │
              ▼  跨 (b,z) 取字典序最小 (η*, d*, D_proj)            (式 20)
      η_min ≤ ε_conf ? ──是──► 执行 τ*（只执行第一动作，滚动重规划）
              │
              否 ──► 纯物理投影 (式 21–22) ──失败──► 预验证安全停车
              └──► 记录 behavior–constraint conflict
```

注意约束式 (4) 里的关键：$(τ,r)\in\mathcal{F}_t^\delta$ 要求**局部线性化动力学可行**，即 $x_{h+1}=A_hx_h+B_hu_h+a_h+r_h$ 且 $\|r_h\|_2\le\bar{r}_\delta$ —— "可行"本身就是带残差预算的软硬混合定义，这是工程落地的核心细节。

---

## 2 · 数学核心

### 📌 Napkin Formula

$$B_z(\tau,c_t)=\underbrace{C_{\nu_z}\!\left(\boldsymbol{\mu}_z(\tau,c_t)\right)}_{\text{6 准则的 Choquet 积分}} \;\ge\; \underbrace{\theta_{\alpha,z}}_{1-\text{conformal 分位}}\quad\Longleftrightarrow\quad \tau \text{ 仍属模态 } z \text{ 的“可采纳”行为}$$

投影则是三级字典序：$\min\;\eta \;\succ\; \min\;D_{\rm dyn} \;\succ\; \min\;D_{\rm proj}$，不设任何平衡权重。

### 2.1 目标 → 公式 → 变量 → 直觉

**(a) 运行可行集（式 4）**

$$\mathcal{F}_t^\delta=\{(τ,r): x_0=x_t,\; x_{h+1}=A_hx_h+B_hu_h+a_h+r_h,\; x_h\in\bar{\mathcal{X}}_{t,h},\; u_h\in\mathcal{U}_{t,h},\; g_j(x_h,u_h)\le 0,\; \|r_h\|_2\le\bar{r}_\delta,\ \forall h,j\}$$

- $\bar{\mathcal{X}}_{t,h},\mathcal{U}_{t,h}$：状态/动作集；$g_j$：**部署期**引入的约束（本文的 "unseen constraints"）
- $r_h$：局部线性化残差；$D_{\rm dyn}(τ,r)=\sum_{h=0}^{H-1}\|r_h\|_2^2$ 作为独立的模型失配**诊断量**
- 直觉：不允许"假装线性化是精确的"，残差的有界球就是模型失配预算

**(b) 残差预算的 split-conformal（式 5）**

$e_h^i=x_{h+1}^i-(A_hx_h^i+B_hu_h^i+a_h)$，$R_i=\max_h\|e_h^i\|_2$，$k_r=\lceil(n_r+1)(1-\delta)\rceil$，$\bar{r}_\delta=R_{(k_r)}$（$k_r=n_r+1$ 时取 $+\infty$）。在**轨迹级 exchangeability** 下，新轨迹最大残差有至少 $1-\delta$ 的边际覆盖。论文明确声明：这**不**认证未知动力学在任意 shift 下的正确性。

**(c) 六条行为准则（§IV-B）**

| 准则 | 定义 | 方向 |
|---|---|---|
| $g_{\rm sup}$ | $-E_\theta(τ,c_t)$，冻结扩散器的 support energy | 负=差，取负号使"越大越好" |
| $g_{{\rm route},z}$ | $-d_\phi(τ,\rho_z)$，到模态 medoid 的路径距离 | 同上 |
| $g_{\rm goal}$ | $-d_{\rm goal}(τ)$，终端目标误差 | 同上 |
| $g_{\rm safe}$ | $d_{\min}(τ,\mathcal{O})$，最小间隙 | **正**值即越大越好 |
| $g_{\rm smooth}$ | $-\sum_{h=0}^{H-2}\|u_{h+1}-u_h\|_2^2$ | 负=抖动 |
| $g_{{\rm cons},z}$ | $-d_\phi(\rho_z,\rho_{z_{\rm prev}})$，与上一模态原型的一致性 | 无前序模态时设为最大值 |

其中扩散支持能量（式 8，噪声与样本在一次优化调用内**固定**）：

$$E_\theta(τ,c_t)=\mathbb{E}_{\ell,\xi}\Big[\big\|\xi-\epsilon_\theta\big(\sqrt{\bar\alpha_\ell}\,τ+\sqrt{1-\bar\alpha_\ell}\,\xi,\ \ell,\ c_t\big)\big\|_2^2\Big]$$

路径距离 $d_\phi$（式 6）是任务空间路径在 $K$ 个进度点上重采样后的 RMS 距离；模态原型是 medoid $\rho_z=\arg\min_{\tau_i\in\mathcal{D}_z}\sum_{\tau_j\in\mathcal{D}_z}d_\phi(\tau_i,\tau_j)$（式 7）。

**(d) 归一化：连续经验分位图（式 9–10）**

$$\widetilde{F}_{z,i}(g)=\operatorname{LinInterp}\!\Big(g;\Big\{\big(a_{z,i}^{(j)},\ \tfrac{r_j}{N_z+1}\big)\Big\}_{j=1}^{J}\Big),\qquad \mu_{z,i}=\widetilde{F}_{z,i}(g_i)$$

- 这是"用训练集的经验秩把准则压到 $[0,1]$"，边界外**常数外推**；明确用的是线性插值而非阶梯 CDF
- 直觉：所有准则变成可比较的"分位等级"，且 $\mu_{z,i}$ 是**证据**而不是概率密度

**(e) Choquet 积分（式 3）+ Sugeno-λ 测度（式 12）**

$$C_{\nu}(v)=\sum_{i=1}^{m}v_{\pi(i)}\big[\nu(A_i)-\nu(A_{i-1})\big],\quad v_{\pi(1)}\ge\cdots\ge v_{\pi(m)},\ A_i=\{\pi(1),\dots,\pi(i)\}$$

$$\nu_z(A)=\frac{\prod_{i\in A}(1+\lambda_z w_{z,i})-1}{\lambda_z},\qquad \prod_{i=1}^{6}(1+\lambda_zw_{z,i})=1+\lambda_z$$

- $\nu$：$2^{\mathcal I}\to[0,1]$，单调、$\nu(\varnothing)=0$、$\nu(\mathcal I)=1$；$\lambda=0$ 退化回加权平均
- $\lambda>0$（本文均值 $\lambda=0.32$）$\Rightarrow$ 超模 $\Rightarrow$ **排名靠后的准则边际贡献大于其 singleton 密度**，即"低分项被放大"
- 直觉：$\nu(A_i)-\nu(A_{i-1})$ 不是固定权重，而取决于"已经进入排名前列的准则集合"，从而表达互补/冗余

**(f) 阈值与可采纳集（式 13）**

$$s_i^z=1-B_z(τ^i,c^i),\quad k_z=\lceil(n_z+1)(1-\alpha)\rceil,\quad \hat q_{1-\alpha,z}=s^z_{(k_z)},\quad \theta_{\alpha,z}=1-\hat q_{1-\alpha,z}$$

$$\widehat{\mathcal{A}}_{z,1-\alpha}(c_t)=\{τ:B_z(τ,c_t)\ge\theta_{\alpha,z}\},\qquad \widehat{\mathcal{A}}_t(c_t)=\bigcup_{z=1}^{M}\widehat{\mathcal{A}}_{z,1-\alpha}(c_t)$$

论文对保障范围的措辞很克制：在**模态内 exchangeability** 下，每个模态度集合以至少 $1-\alpha$ 的边际概率包含该模态的新演示；但由于部署约束会破坏 exchangeability，$\theta_{\alpha,z}$ 只作"校准参考"，**不**对投影后轨迹给覆盖保证。

**(g) 三级字典序投影（式 14–20）**

$$\eta^\star_{b,z}=\min_{τ,r,\eta}\ \eta \quad\text{s.t. }(τ,r)\in\mathcal{F}_t^\delta,\ B_z(τ,c_t)+\eta\ge\theta_{\alpha,z},\ \eta\ge0$$
$$d^\star_{b,z}=\min_{τ,r,\eta}\ D_{\rm dyn}(τ,r)\quad\text{s.t. 上式},\ \eta\le\eta^\star_{b,z}+\varepsilon_\eta$$
$$τ^\star_{b,z}=\arg\min_{τ,r,\eta}\ D_{\rm proj}(τ,y^{(b)})\quad\text{s.t. 前述},\ D_{\rm dyn}\le d^\star_{b,z}+\varepsilon_r$$

- $D_{\rm proj}(τ,y)=(τ-y)^\top W(τ-y)$，$W\succeq0$
- 跨 proposal 与模态，取字典序最小元 $\big(\eta^\star_{b,z},\,d^\star_{b,z},\,D_{\rm proj}\big)$
- $\varepsilon_\eta,\varepsilon_r$ **只吸收阶段间数值误差**，作者明确写它们"不是被调出来的性能折中系数"
- 直觉：先问"最不行为违规能做到多少"，再问"在保持该松弛下物理/动力学最可信做到多少"，最后才问"离原 proposal 多远"

**(h) 冲突与 fallback（式 21–23）**

若 $\eta_{\min}\le\varepsilon_{\rm conf}$ 执行行为解；否则记录 behavior–constraint conflict 并解纯物理投影 $(\tau^\star_{\rm phys},r^\star_{\rm phys},b^\star_{\rm phys})\in\arg\min D_{\rm proj}$ s.t. $(τ,r)\in\mathcal{F}_t^\delta$；物理投影也失败则执行**预验证安全停车**。诊断量

$$D^C_{\rm adm}(τ,c_t)=\min_z\big[\theta_{\alpha,z}-B_z(τ,c_t)\big]_+$$

---

## 3 · 带数字走一遍（玩具例子，明确示范设定）

取论文 Table V 的**均值** singleton 密度：$w_{\rm sup}=.19,\ w_{\rm route}=.23,\ w_{\rm goal}=.12,\ w_{\rm safe}=.10,\ w_{\rm smooth}=.08,\ w_{\rm cons}=.17$，配 $\lambda=0.32$。先核对一致性条件：

$$\prod_i(1+\lambda w_i)\approx 1.0608\times1.0736\times1.0384\times1.0320\times1.0256\times1.0544\approx1.3198\approx1+\lambda=1.32\ \checkmark$$

**Case A（好轨迹）**：$\boldsymbol{\mu}=(\mu_{\rm route}{=}0.85,\ \mu_{\rm sup}{=}0.80,\ \mu_{\rm cons}{=}0.75,\ \mu_{\rm goal}{=}0.70,\ \mu_{\rm smooth}{=}0.65,\ \mu_{\rm safe}{=}0.60)$。

按降序累计 $\nu(A_i)=\big(\prod_{i\in A_i}(1+\lambda w_i)-1\big)/\lambda$，得到增量 $\nu(A_i)-\nu(A_{i-1})$：

| 排名 $i$ | 准则 | $\mu_{\pi(i)}$ | $\nu(A_i)$ | 增量 | 贡献 |
|---|---|---|---|---|---|
| 1 | route | 0.85 | 0.2300 | 0.2300 | 0.1955 |
| 2 | sup | 0.80 | 0.4340 | 0.2040 | 0.1632 |
| 3 | cons | 0.75 | 0.6276 | 0.1936 | 0.1452 |
| 4 | goal | 0.70 | 0.7717 | 0.1441 | 0.1009 |
| 5 | smooth | 0.65 | 0.8715 | 0.0998 | 0.0648 |
| 6 | safe | 0.60 | 0.9994 | 0.1279 | 0.0767 |

$$C_{\nu}(\boldsymbol{\mu})\approx 0.746,\qquad\text{对比线性加权和}=0.85(.23)+0.80(.19)+0.75(.17)+0.70(.12)+0.65(.08)+0.60(.10)=0.671$$

**Case B（路线无支持）**：除 $\mu_{\rm route}=0.10$ 外其余五个都是 $0.90$。排序后 route 掉到最后，其边际权重变成 $\nu(\mathcal I)-\nu(\mathcal I\setminus\{\rm route\})\approx1-0.7166=0.2834$，**大于**它在线性加权里的 $0.23$。于是

$$C_\nu\approx0.673,\qquad\text{线性加权和}=0.617$$

**读法**：$\lambda>0$ 使"排名最后的那个准则"获得超额权重——这正是论文说的"smoothness should not compensate for a route that is unsupported"。同一组准则，Choquet 把低分项咬得更狠。（以上数值为**玩具示范**，用论文 Table V 均值密度 + 我构造的 $\boldsymbol{\mu}$；论文并未报告这两条具体轨迹。）

**再走一遍 conformal 阈值（玩具设定）**：设某模态 held-out 演示数 $n_z=150$，$\alpha=0.10$，则 $k_z=\lceil151\times0.90\rceil=\lceil135.9\rceil=136$，取 $s^z_{(136)}$。若 $s_{(136)}=0.31$，则 $\theta_{\alpha,z}=1-0.31=0.69$。那么 Case A 的 $B_z=0.746\ge0.69$ ⇒ $\eta^\star=0$（无需行为松弛）；若某条 $\mu$ 让 $B_z=0.62$，则 $\eta^\star=0.69-0.62=0.07$，由于 $\varepsilon_{\rm conf}=\varepsilon_{\rm feas}=10^{-5}$，$0.07>10^{-5}$ ⇒ 记一次 conflict 并退到纯物理投影。（Avoiding 各模态的具体 $n_z$ 论文未报告；Pushing 明确为每模态 250/150/100 的 train/calib/val 划分。）

---

## 4 · 工程视角

| 项 | 论文给出的真值 | 备注 |
|---|---|---|
| 硬件 | 单张 NVIDIA GeForce RTX 4090，24 GB | 原文逐字 |
| 扩散去噪步数 $L$ | 20 | |
| proposal 批大小 $B$ / horizon $H$ | $B=4$ / $H=8$ | |
| episode 步数上限 | 200 | |
| 求解器 | SLSQP | 每级 NLP 均用它 |
| 保留模态数 $K_{\rm mode}$ | 2（默认） | |
| 规划耗时（最终步投影） | 56.9 ± 6.2 ms | Table VII |
| 规划耗时（选定步骤投影） | 74.6 ± 7.9 ms | Table VII |
| 规划耗时（每去噪步都投影） | 102.4 ± 11.8 ms | Table VII |
| $K_{\rm mode}=1 / 2 / 4$ 耗时 | 43.8 / 56.9 / 82.7 ms | Table VIII |
| 每控制步 NLP 求解次数 | **论文未报告**（按 §IV-D 语义至多 $B\times K_{\rm mode}=4\times2$ 个 proposal–mode 对，此为本笔记的读法，非原文数字） | |
| GPU 显存占用 / 峰值 VRAM | **论文未报告** | |
| FPS / 吞吐 | **论文未报告**（若按 56.9 ms 折算约 17.6 Hz，这是本笔记的换算，非原文数字） | |

**trade-off 结构性读法（严格基于上面给出的表）**：

1. **投影频率几乎不值得加**：从 final-step → every-step，$D^C_{\rm adm}$ 从 0.052 降到 0.043、MSR 从 0.16 降到 0.12，SafeSucc 从 0.96 到 0.97，但耗时 56.9 → 102.4 ms（约 1.8×）。作者据此固定为 final-step 投影。
2. **$K_{\rm mode}$ 边际收益递减很陡**：$1\to2$ 换到 SafeSucc 0.94→0.96、$D^C_{\rm adm}$ 0.061→0.052，耗时 43.8→56.9 ms；$2\to4$ 只再换到 0.97 / 0.049，耗时跳到 82.7 ms。
3. **单步成本里主要开销是 NLP**：$K_{\rm mode}$ 从 1 到 4 时 proposal–mode 对数从 4 到 16，耗时只增 1.9×，说明扩散采样与准则计算并非绝对主导，但论文未做逐项分解（未报告），因此不能再往下推。
4. **数值可靠性的工程含义**：Table IX 报 Avoiding SolverSucc `0.986 ± .006`、NumFail `0.011 ± .004`、ConflictFallback `0.021 ± .008`；Pushing 为 `0.973 ± .009` / `0.019 ± .006` / `0.064 ± .014`；conflict stress 为 `0.958 ± .012` / `0.026 ± .008` / `0.73 ± .05`。部署时必须**分开记日志**：求解器不收敛 ≠ 行为冲突，否则会把数值 bug 误诊为"约束与示教不相容"。
5. **部署前的离线成本**：GA 辨识（pop 50、≤100 代）与 conformal 校准都在离线，在线不再训练；$\alpha=0.10$（行为）与 $\delta=0.05$（残差）是两个独立的预算旋钮。

---

## 5 · 数据与评测

**任务与数据（逐字来自 §V）**

- **D3IL-Avoiding**：7-DoF 机器人把末端执行器移到目标并避开 6 个障碍物；演示包含 **24 个**成功路线模态。原 benchmark 含 **96** 条演示（24 个模态），作者用相同任务规格与采集协议增广到 **960 条**、每模态 **40 条**。部署时引入 Fig. 2b 的**四种**圆形/半空间约束，训练与校准**都未见过**。
- **D3IL-Pushing**：10 维状态、2 维动作；两个方块被推入两个目标区；**四个**行为模态由"方块-目标分配 + 推序"定义。官方 state-based 数据含 **2,000** 条演示、每个行为序列 **500** 条。沿用 Avoiding 的 50/30/20 划分：每模态 **250/150/100** → 合计 **1000/600/400** 用于训练+原型、conformal 校准、验证与模型选择。模态用 benchmark 自带行为标签；原型由末端执行器路径构造；目标准则同时用两个方块-目标误差；间隙同时考虑末端执行器与被操纵方块。
- **四个未见部署族（Pushing）**：阻断第一方块通道的 keep-out 区、阻断第二方块通道的 keep-out 区、成对约束、混合杂乱约束；几何只在测试时采样，各方法共享。
- **主评测的实例筛选**：Pushing 主评测保留"至少存在一条演示推序仍物理可行"的实例；**这是一个刻意选择的子集**，读结论时必须记住。
- **冲突压力测试**：四个演示通道全部被堵，但仍存在物理可行的绕行。此时 slack 大、fallback 率高是**冲突检出成功**的指标，作者明确声明不应读作名义性能。
- **Avoiding 各模态的具体划分条数**：论文写"沿用 Avoiding 相同的 50/30/20 比例"，但**未报告 Avoiding 的 $n_z$ 具体数值**。

**评测设置**

- 对比方法：Diffuser、gradient Guidance、SafeDiffuser、Post-Processing、Model-Free Projection、DPCC；**Physical Projection** 即式 (22) 去掉行为约束的 fallback。所有投影类方法拿到**相同**的 proposal、局部动力学模型与部署约束。
- 指标：SafeSucc（完成目标且**执行步**无违反）、#Vio（每 episode 平均违反控制步数）、$D^C_{\rm adm}$、AdmRate（$D^C_{\rm adm}\le\varepsilon_{\rm feas}$ 的计划占比）、MSR（相邻控制步最优模态 $z_t^\star=\arg\max_z[B_z-\theta_{\alpha,z}]$ 变化率）、到最近原型的路径距离 $\min_z d_\phi(τ,\rho_z)$、投影畸变 $D_{\rm proj}$、扩散能量 $E_\theta$、以及 Pushing 的归一化行为熵 $\mathrm{BehEnt}$（由同一初始配置的重复 rollout 估 $p(\beta|s_0)$）。
- 统计口径：**5 个种子**；Avoiding 每个种子每个约束设置 **100 trials**（故每个设置共 5×100 条）；Pushing 每个种子 **100 个初始配置**（同样 5 种子）。
- 超参：$\alpha=0.10$、$\delta=0.05$、$K_{\rm mode}=2$、$\varepsilon_\eta=10^{-4}$、$\varepsilon_r=10^{-4}\max(1,d^\star_{b,z})$、$\varepsilon_{\rm feas}=10^{-5}$、$\varepsilon_{\rm conf}=\varepsilon_{\rm feas}$、GA 验证目标 $J_{\rm val}=(\mathrm{SafeSucc})_{\rm val}-\gamma_{\rm adm}(D^C_{\rm adm})_{\rm val}-\gamma_{\rm msr}\mathrm{MSR}_{\rm val}$，$\gamma_{\rm adm}=1$、$\gamma_{\rm msr}=0.25$。
- **作者自己给的免责声明（很重要）**：$D^C_{\rm adm}$ 与 AdmRate 是"method-aligned"，不作为 ground truth；Table VI 的 $D_{\rm route}$、$E_\theta$ 也因同时进入六准则而非完全独立，只能当诊断量。

**关键结果（逐字抄录）**

| 设置 | Choquet-IABP SafeSucc / #Vio | 最强对比（DPCC） |
|---|---|---|
| Top-Left | 0.99 ± .02 / 0.07 | 0.64 ± .04 / 2.21 |
| Top-Right | 0.98 ± .02 / 0.18 | 0.57 ± .05 / 2.28 |
| Both-Hard | 0.96 ± .03 / 0.22 | 0.45 ± .03 / 3.36 |
| Cluttered | 0.83 ± .04 / 0.24 | 0.11 ± .01 / 8.82 |

（Diffuser 在四个设置为 0.11 ± .09 / 0.09 ± .07 / 0.01 ± .01 / 0.0 ± .0；SafeDiffuser 为 0.15 ± .04 / 0.13 ± .02 / 0.06 ± .01 / 0.0 ± .0。）

- **D3IL-Pushing**（Table X）：Choquet-IABP SafeSucc `0.83 ± .03`、#Vio `0.72 ± .20`、MSR `0.15 ± .03`、BehEnt `0.80 ± .04`；Physical Projection `0.68 ± .04` / `2.41 ± .48` / `0.34 ± .04` / `0.55 ± .06`；WA-IABP `0.76 ± .04` / `1.26 ± .31` / `0.24 ± .03` / `0.70 ± .04`；Diffuser `0.41 ± .05` / `8.64 ± 1.21` / `0.39 ± .04` / `0.64 ± .05`。
- **冲突压力测试**（Table XI）：Choquet-IABP SafeSucc `0.79 ± .04`、Post-hoc Slack `0.41 ± .05`、ConflictFB `0.73 ± .05`；Physical Projection `0.80 ± .04` / `0.46 ± .05`（fallback 项不适用）；WA-IABP `0.72 ± .05` / `0.27 ± .04` / `0.44 ± .06`。
- **单准则消融**（Table I）：Choquet `0.96 ± .03`、`0.18 ± .05`、`0.052 ± .018`、`0.84 ± .04`、`0.16 ± .04`，优于六个单准则变体（SafeSucc 0.90–0.94）——论文的结论是"没有单一谓词在所有设置下都够用"。
- **聚合规则消融**（Table II / VI）：Avg `0.94 ± .04`、WA `0.95 ± .03`、OWA `0.95 ± .03`、Choquet `0.96 ± .03`；$D_{\rm proj}$ 依次 `1.68 ± .20` / `1.51 ± .17` / `1.46 ± .16` / `1.37 ± .15`。
- **约束族外推**：leave-one-family-out 重估模糊测度（四个报告配置从未用于选择），相对全验证拟合的最大绝对变化为 SafeSucc `0.03`、$D^C_{\rm adm}$ `0.010`、MSR `0.03`。

---

## 6 · 能力与失败模式

**能做**

- 在**冻结**扩散规划器之上挂一个新的测试时约束，不需要重训（唯一训练是原始扩散器）。
- 在四个未见约束设置下保持高 SafeSucc（`0.99 / 0.98 / 0.96 / 0.83`），并让"执行步违反数"降到个位小数（`0.07 / 0.18 / 0.22 / 0.24`）。
- 保住多模态行为：Pushing 上 BehEnt `0.55 → 0.80`（相对 Physical Projection），即性能提升不是靠塌缩到单条路线换来的。
- 显式暴露"约束与示教不相容"：压力测试中 `0.73 ± .05` 的 episode 触发 physical-only fallback，同时保住 SafeSucc `0.79 ± .04`。
- 组装性：作者指出该层可叠在已有约束采样器之后（"complements, rather than replaces, physical constraint handling"）。

**不能做 / 会退化**

- **投影后仍有残余违反**：论文写 "model mismatch and closed-loop execution can nevertheless cause occasional violations"，对应 Table III 的 #Vio 非零（`0.07` 到 `0.24`）、Table IX 的 ConflictFallback（Avoiding `0.021 ± .008`、Pushing `0.064 ± .014`）与 NumFail（`0.011 ± .004` / `0.019 ± .006`）。注意这些是**未乘 100 的原值**。
- **模态缺失/错分即失效**：作者自陈 "Missing or incorrect modes may reject valid strategies or fail to identify unsupported behavior"。
- **conformal 保障在部署漂移下不成立**：$\theta_{\alpha,z}$ 是"calibrated reference"，只对 within-mode exchangeable 的 held-out 演示给边际覆盖；$\bar{r}_\delta$ 只给轨迹级 exchangeability 下的新轨迹最大残差覆盖，且"does not certify the unknown dynamics under arbitrary shift"。
- **无法定量解释**：明确缺少 Shapley-index / interaction-index 分析；Table V 的 singleton 密度与 $\lambda$ 只是"model diagnostic"，**不能**归因到具体准则对。
- **评测范围**：仅仿真、约束为人工指定；无真机。

### 隐含假设 (Hidden Assumptions)

1. **行为模态是给定/可无歧义划分的**（Avoiding 24 类、Pushing 4 类且 Pushing 直接用 benchmark 自带标签）。若真实场景模态是连续谱或标签不可得，medoid 原型与"模态一致性"这一整套语义就失根。
2. **每条任务轨迹可用一个 medoid 原型代表**（式 7），且 $d_\phi$ 在所有轨迹长度一致（$K$ 个进度点重采样）时才有意义；非进度对齐的轨迹会把纯"节奏差异"误判为"路线差异"。
3. **部署约束改变可行性，但不改变"什么算同一行为模态"**——即模态定义对 constraint shift 不敏感。作者自己也只宣称阈值是"参考"。
4. **局部线性化足够**：$x_{h+1}=A_hx_h+B_hu_h+a_h+r_h$ 的残差有界且 conformal 可分位数覆盖。若 shift 让线性化误差超出 $\bar{r}_\delta$，可行集会错误地"变窄"，先把行为解逼掉、再让物理投影也失败。
5. **$E_\theta$ 是有效的先验支持度**，且在一次优化调用内固定 $(\ell,\xi)$ 后目标才确定；这等价于把"随机 support energy"降为确定性函数，用固定噪声做梯度上升——梯度是否正确反映真实支持度，取决于这一次抽样。
6. **求解器局部收敛即视为有效**（SLSQP + post-solve 检查 $\varepsilon_{\rm feas}=10^{-5}$）。由于 $E_\theta$ 通过 autodiff 进入约束，问题非凸，SolverSucc 在 Avoiding/Pushing/压力测试分别为 `0.986 ± .006` / `0.973 ± .009` / `0.958 ± .012`——即约 1%–4% 的求解不可信。
7. **六条准则是固定的先验选择**，权重靠 GA 在 validation rollouts 上调（$\gamma_{\rm adm}=1$、$\gamma_{\rm msr}=0.25$），评价目标本身含 SafeSucc，故存在对评测目标的轻度贴合。
8. **Pushing 主评测剔除了"四条演示推序全不可行"的实例**，结论只在"至少一条演示仍可行"的条件下成立；冲突压力测试是单独一栏。

---

## 7 · 与相关工作对比

| 方法类 | 约束施加时机 | 目标 | 是否保留"示教行为" | 本文的定位 |
|---|---|---|---|---|
| Diffuser [3] | 无 | 纯先验采样 | 依赖先验本身 | 基线（SafeSucc 0.11/0.09/0.01/0.0） |
| Gradient Guidance [5] | 采样期改中间去噪样本 | 任务/约束梯度 | 无显式判定 | 基线（0.13/0.15/0.03/0.02） |
| SafeDiffuser [22] | barrier/dynamics 进入生成 | 安全 | 无显式判定 | 基线（0.15/0.13/0.06/0.0） |
| Post-Processing [9,33] | 采样后投影/优化 | 物理可行 | 无显式判定 | 基线（0.53/0.61/0.31/0.09） |
| Model-Free Projection [34] | 采样后投影 | 物理可行 | 无显式判定 | 基线（0.57/0.61/0.27/0.14） |
| DPCC [7] | 采样后投影 | 物理可行 | 无显式判定 | 最强对比（0.64/0.57/0.45/0.11；$D^C_{\rm adm}$ 0.384 ± .041、MSR 0.52 ± .07） |
| HardFlow [10] | 流匹配 + 轨迹优化 | hard path/terminal 约束 | **未在本文实验中评测** | 相关工作中被归为"physical/dynamical admissibility"路线 |
| Physical Projection（式 22） | 采样后投影 | 物理可行 | 否 | 本文的 fallback 与对照（Pushing SafeSucc `0.68 ± .04`、BehEnt `0.55 ± .06`） |
| WA-IABP / Avg-IABP / OWA-IABP | 同本文 | 物理 + 行为 | 是（加性/排序加权聚合） | 消融对照（Pushing WA SafeSucc `0.76 ± .04`） |
| **Choquet-IABP（本文）** | 采样后 + 模态条件字典序 | **运行可行 ∩ 行为可采纳** | **是（六准则 Choquet + conformal 阈值）** | — |

**面试 Tip（被问"这和普通 constraint projection / 约束扩散有啥本质区别？"）**：
不要答"我们投影更准"。标准答法：现有方法答的是"这条轨迹合不合法"（$\mathcal{F}_t^\delta$），本文答的是第二问"这条轨迹还像不像任何一个被教过的策略"（$\widehat{\mathcal{A}}_t(c_t)$）。两者是**两个集合**，交集可以为空，而空交集由 behavioral slack $\eta$ 显式暴露——压力测试里 73% 的 episode 触发了 fallback，正是把这个"不可调和"变成了可观测事件。可加的一句加分：所以本方法不替代物理投影，而是**叠在它之前/之上**的一层；解释时要说清阈值 $\theta_{\alpha,z}$ 是 conformal 校准的**参考**，不是投影后轨迹的覆盖保证——论文自己就是这么限定表述的。

---

## 8 · GitHub-validated pitfalls（atlas 联动，2026-12-21）

**核实结果（诚实注明）**：本论文全文**未出现任何 `github.com` 链接**（参考文献、脚注、致谢段均无 repo 信号），因此**无社区 issue 流可核对**，无法给出经 issue 验证的失败案例。以下 3 条 pitfall 均为**推导**：每条都由 §6 中的具体失败模式 + 本文方法约束机械推出，标注来源。

**P1 · 模态划分缺失/错误会静默降级成"纯物理投影"，且与数值失败混在一起**
- *推导链*（§6 "Missing or incorrect modes may reject valid strategies or fail to identify unsupported behavior" + 式 14–15 中 $\eta\ge0$ 只在 $B_z+\eta\ge\theta_{\alpha,z}$ 处才可能为 0）：
  任一模态准则 $g_{{\rm route},z}=-d_\phi(τ,\rho_z)$ 的归一化图 $\widetilde{F}_{z,i}$ 是在**该模态训练演示**上拟合的，边界外**常数外推**（式 9）。一条演示未覆盖的新合法绕行会被常数外推到低分位，$B_z<\theta_{\alpha,z}$ 对所有 $z$ 成立 ⇒ $\eta_{\min}>\varepsilon_{\rm conf}=\varepsilon_{\rm feas}=10^{-5}$ ⇒ 走 physical-only fallback。这与"求解器不收敛导致的 NumFail"在**控制行为上完全一样**（都被记入 fallback），论文正是靠分栏 logging 区分的（Table IX Avoiding：ConflictFallback `0.021 ± .008`，NumFail `0.011 ± .004`）。工程实现若只打一个 "projection failed" 日志，就会把模式覆盖问题误诊为优化器问题。
- *落地检查*：务必分离记录 `ConflictFallback` / `NumFail`（论文逐字命名），并单独统计"每模态 $\eta^\star$ 分布"以便发现某模态原型不匹配。

**P2 · 投影后仍有违反，且 conformal 保障不覆盖部署 shift**
- *推导链*（§6 "model mismatch and closed-loop execution can nevertheless cause occasional violations" + 式 4 的 $(τ,r)\in\mathcal{F}_t^\delta$ 只约束**规划轨迹**，式 21 的 fallback 也是规划层求解）：
  约束是在**计划**的 horizon 上施加的，而执行只取第一个动作并重规划（receding-horizon）；只要局部线性化误差超出 $\bar{r}_\delta$，闭环就可能在两次重规划之间越界。论文读数：Table III 的 #Vio 在四个设置里分别是 `0.07 / 0.18 / 0.22 / 0.24`，Table IX Avoiding ConflictFallback `0.021 ± .008`。同时，式 (13) 的覆盖结论只对 **within-mode exchangeable held-out 演示**成立，论文明确写 "deployment constraints may break exchangeability, so $\theta_{\alpha,z}$ is used as a calibrated reference rather than a coverage guarantee for projected trajectories"。
- *落地检查*：不要把 `SafeSucc` 当成硬安全证书；要在真实执行层加独立的安全监测（论文的 prevalidated safe stop 就是为此）。$\delta=0.05$ 的残差预算必须按**目标平台**重新校准，不能照搬。

**P3 · 三级字典序的容差与"冻结噪声"实现细节错了，结果不可复现**
- *推导链*（式 14–19 的三级松弛 $\varepsilon_\eta=10^{-4}$、$\varepsilon_r=10^{-4}\max(1,d^\star_{b,z})$ + §V-A "Within each nonlinear solve, the diffusion noise levels and Gaussian samples used to evaluate $E_\theta$ are fixed, making the behavioral objective deterministic during that solve" + §V-E 显示的求解开销 56.9 ± 6.2 ms）：
  1. $E_\theta$ 进入约束 $B_z(τ,c_t)+\eta\ge\theta_{\alpha,z}$，梯度靠 autodiff。若实现里**每次函数评估重新抽** $(\ell,\xi)$，目标就变成随机函数，SLSQP 的线搜索与拟牛顿更新会抖，post-solve 检查 $\varepsilon_{\rm feas}=10^{-5}$ 大面积失败 ⇒ 表现为 NumFail 上升（论文 Avoiding `0.011 ± .004`、Pushing `0.019 ± .006`）。**每次优化调用内固定噪声**是可复现性的硬前提。
  2. $\varepsilon_\eta,\varepsilon_r$ 只允许吸收**阶段间数值误差**，作者明确说它们不是性能折中系数。若实现者把它们放大以"让解更容易找到"，就悄悄把字典序退化成了加权折中——与式 (20) 的字典序最小元定义相矛盾（也解释了为什么 Table VII 里 every-step 投影相比 final-step 只换来 $D^C_{\rm adm}$ 0.052→0.043，不值得溢价 102.4 ms）。
  3. 缺 post-solve 约束复核（$\varepsilon_{\rm feas}=10^{-5}$）会把"SLSQP 报成功但约束越界"的解当有效解，直接污染 SafeSucc。

---

[← Back to Learned Planning / Constraint Diffusion Planning README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文 · 未在真机复现的数字标 `UNVERIFIED`（§4 中由 56.9 ms 折算的 ~17.6 Hz、以及"每步至多 $B\times K_{\rm mode}$ 次 NLP 求解"为本笔记的推算，非论文原文数字；GPU 显存占用、FPS、每控制步求解次数论文均未报告）

[//]: # "<!-- source: https://arxiv.org/abs/2612.30418 -->"
