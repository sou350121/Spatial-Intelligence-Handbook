[//]: # "<!-- ontology-5axis
problem: navigation
representation: n/a
sensor: n/a
paradigm: geometric
time: per-scene
ref: ../../cheat-sheet/ontology.md §5
-->"

# Anytime Global Tensor Motion Planning（任意时间全局张量运动规划）

> **发布时间**：arXiv:2608.25830（编号推断 2026-08）
> **论文 / 模型名**：Anytime Global Tensor Motion Planning（Anytime-GTMP / AO-GTMP）
> **核心定位**：把 GTMP 的"相邻层边"交给**任意黑盒局部规划器**，并补上 GTMP 缺失的两类保证——随机重启版**几乎必然覆盖每个 δ-clear 同伦类**，informed 增长版**几乎必然收敛到最优代价**。

GTMP 原本用批量张量运算在分层多部图上做规划，但局部连接被写死、也没有任何覆盖/最优性保证。本文把"全局分层采样"与"局部连接"彻底解耦，用一条 δ-tube（间隙通道）论证把同伦覆盖化归成"每层命中概率 × 每条边成功概率"两个独立因子，于是**任何局部规划器（直线插值 / 采样规划器 / 轨迹优化 / 生成式采样）都能继承同论覆盖与代价收敛证明**。

## X-Ray 开场

- **解决什么问题**：在有多个可行通路的场景里，下游任务（导航选路、抓取选接近方向）要的不是一条可行路径，而是**一批拓扑互异的路径**；现有同伦规划器（h-signature 路线图、CTopPRM、路径变形）都靠增量式构造，**没有任何覆盖保证**。
- **提出了什么**：广义 GTMP——层内均匀采样 + 相邻层之间由黑盒 $\mathsf{LP}(x,y;s,\ell)$ 实现边；在此之上给两个迭代策略：Anytime-GTMP（固定预算随机重启 + 类增广值迭代 + 类索引存档）与 AO-GTMP（固定 $s$、单调增长 $M,N$、从 informed set 采样，是 AO-x 元算法在分层 DAG 上的实例）。
- **对 spatial AI 研究者意味着什么**：同伦多样性不再是"启发式后处理"，而是**可证的概率性质**；并且证明给出了清晰的资源分配结论——**每层多一个样本是"指数级"减失效，局部规划器再加预算只换来"次线性"的可达长度增长**，所以"多花全局采样、少花局部暴力"是理论上正确的策略。

---

## 📍 研究全景时间线

```
1996-1998  PRM / RRT ──────────── 采样规划奠基：全局探索与局部连接耦合在一次顺序搜索里
2011       RRT* / PRM* ────────── 渐近最优，但需重连/重布线
~2014-15   informed set / BIT* ── 批量化 + 按代价界裁剪采样区域
2020-21    AO-x 框架 (AORRTC) ─── 任何可行规划器 + 迭代收紧代价界 ⇒ 渐近最优
~          h-signature / 持久同调描述子 ── 路径同伦类可标注
~          CTopPRM / 同伦专用规划器 ── 建图/搜索增量式，无覆盖保证
~          GMT / pRRTC / cuRobo ── GPU 规模化并行
[5]        GTMP ───────────────── 分层多部图 + 张量批量边实现；LP 固定、无保证
2026-08    本文 Anytime GTMP ──── 黑盒 LP 泛化 + 同伦覆盖定理 + 代价收敛定理 + 多样性/最优性两种策略
           │
           └─ 本文局限：无 lazy 边实现（每 stage 全量 LP 调用）；首解慢（"1 秒内 GTMP 变体很少返回"）；
              (Mν,Nν,sν) 调度需离线测量的 LP 成功率剖面，未做在线自适应；
              拓扑覆盖只在 2D 导航上验证，高 DoF 流形同伦类难验证（论文自陈 future work）
```

---

## 1 · 核心架构 / 方法总览

### 1.1 系统组件对比表

| 模块 | 输入 | 输出 | 训练 / 推理差异 |
|---|---|---|---|
| 层采样器 | 层数 $M$、每层样本数 $N$、采样区域 $\mathcal{C}_m$、（AO 时）代价界 $c_{\nu-1}$ | $\bm{Q}\in\mathbb{R}^{M\times N\times d}$ | 无学习；本文方法**无训练阶段** |
| 黑盒局部规划器 $\mathsf{LP}(x,y;s,\ell)$ | 端点 $x,y\in\mathcal{C}_{\mathrm{free}}$、努力预算 $s$、长度上限 $\ell$ | 失败，或 $\Gamma:[0,1]\to\mathcal{C}_{\mathrm{free}}$ 且 $\mathrm{Im}(\Gamma)\subset\mathcal{E}(x,y;\ell)$ | 无端到端训练；可为直线插值 / RRT-Connect / 轨迹优化 / 生成式采样器 |
| 边代价张量 | $\bm{Q}$ + 各 $\mathsf{LP}$ 调用结果 | $\bm{C}_s,\bm{C}_h,\bm{C}_l$（起始层、中间层、终止层代价） | 无 |
| 分层 DAG 值迭代 | $\bm{C}$、终端 $J_{M+1}(q_g)=0$ | 值张量 $\bm{V}_h$、最小代价链 | 无；一次批量张量收缩 |
| 类增广扫描（Anytime） | 边标签 $\kappa(\Gamma_{uv})$、标签集 $|\mathcal{K}|$ | 每个**已实现同伦类**内的最小代价链，复杂度 $\Theta(MN^2|\mathcal{K}|)$ | 无 |
| 类索引存档 $\mathcal{A}$ | 每 stage 的解集 $\Pi_\nu$ | 每类的最低代价路径（经 $\mathrm{simp}$ 简化），全局返回跨类最低代价 | 无 |
| AO 迭代策略 + `expand-samples` | $c_{\min}$、$M$、$N$ | 扩展后的 $\bm{Q}$、单调增长的 $(M,N)$ | 无 |

**关键：全文不含任何学习组件**（paradigm = geometric，time = per-scene）。"训练/推理差异"列一律为无；学习只以"生成式采样器可作为黑盒 LP"的形式被兼容。

### 1.2 关键机制

**⚡ Eureka Moment：把"同伦覆盖"化归为两个独立概率。** 取参考路径 $f$ 的 δ 间隙通道，在第 $m$ 层的参考点 $f(t_m)$ 周围放半径 $r$ 的 waypoint 球 $A_m$——若每层采样都命中 $A_m$，且黑盒 LP 在长度上限 $\ell_M(r)=L/(M+1)+2r+\varsigma$ 的查询椭球内成功，则拼接链**必然**落在 δ 通道内，从而必然与 $f$ 同伦（Lemma 1）。于是

$$\Pr[\text{覆盖}] \ge 1-\sum_m (1-p_m)^N -(M+1)\big(1-q_s(\ell_M(r))\big)$$

两个误差项互不纠缠：**层命中 $\Rightarrow$ 对 $N$ 是指数衰减；边成功 $\Rightarrow$ 只依赖 LP 的成功剖面 $q_s$。** 这就是"黑盒 LP 也能继承保证"的全部原因。

**推论（资源分配）**：$\Lambda_s(\tau)=\sup\{\ell>0 \mid q_s(\ell)\ge 1-\tau\}$（局部规划器能以 $\ge 1-\tau$ 概率连上的最长边）随 $s$ **只次线性增长**，所以"加大局部预算"很快饱和（图 3：约 400–600 次 RRT-Connect 迭代后代价曲线走平），而"每层多加一个样本"是**指数级**收益。

### 1.3 信息流

```
q0, qg
  │
  ├─ 层采样器：M 层 × N 样本；每样本一枚公平硬币
  │     ├─ 1/2 来自 π_m（Lebesgue 密度 ≥ a_m > 0，保证项只用这一半）
  │     └─ 1/2 来自启发采样器（可为历史依赖）
  │     Anytime: 每 stage 全新随机样本
  │     AO    : 从 𝒳_f(c_{ν−1}) 均匀 + 相邻层最近点对中点
  ▼
Q ∈ ℝ^{M×N×d}，V_0={q0}, V_{M+1}={qg}
  │
  ├─ 批量调用 𝖫𝖯(u,v; s, ℓ_M(r))：候选边数 2N_ν + (M_ν−1)N_ν²
  │     成功 ⇒ 边 (u,v) 携带 Γ_uv、代价 c(Γ_uv)、标签 κ(Γ_uv)
  ▼
分层 DAG G^LP_{M,N,s}（仅相邻层连边，缺边视为代价 +∞）
  │
  ├─ 一次批量张量收缩（值迭代）
  │     Anytime: J_m(u,χ)，χ = κ(Γ_uv)·χ′，Θ(MN²|𝒦|)
  │     AO     : J_m(u) = min_v c(u,v)+J_{m+1}(v)，Θ(MN²)
  ▼
链 v0→v1→…→v_M→v_{M+1} ⇒ 拼接 P = Γ0∗Γ1∗⋯∗Γ_M
  │
  ├─ Anytime: 按 κ(P) 入库 𝒜[κ]，返回跨类最小代价
  └─ AO     : 更新 c_min，grow (M,N)，M 变化时进入新 epoch
```

---

## 2 · 数学核心

📌 **Napkin Formula**

$$\text{样本数 } N \sim \frac{\log M}{p_m}\ \text{（指数收益）},\qquad M \gtrsim \frac{c}{\delta}\ \text{（与间隙成线性）},\qquad \Lambda_s(\tau)\ \text{随 } s\ \text{次线性}$$

一句直觉：**δ 通道的管条件决定层数，层命中概率决定样本数，局部规划器只贡献一个次线性上限 $\Lambda_s$。**

### 2.1 分层与管条件（Lemma 1）

- **目标**：保证拼接路径 $P=\Gamma_0*\cdots*\Gamma_M$ 与参考路径 $f$ **端点固定同伦**。
- **设置**：$t_m=\frac{m}{M+1}$；$w_m\in B_r(f(t_m))$；$\Gamma_m$ 在查询椭球 $\mathcal{E}(w_m,w_{m+1};\ell_M(r))$ 内连接 $w_m,w_{m+1}$，长度上限

$$\ell_M(r)=\frac{L}{M+1}+2r+\varsigma$$

- **条件**：

$$\frac{3}{2}\frac{L}{M+1}+2r+\frac{\varsigma}{2}<\delta \quad(\text{直线边特例弱化为 } \frac{L}{M+1}+r<\delta)$$

- **变量**：$L=\mathrm{TV}(f)$ 参考长度；$\delta$ 参考路径间隙（$N_\delta(\mathrm{Im}(f))\subset\mathcal{C}_{\mathrm{free}}$）；$r\in(0,\delta)$ waypoint 球半径；$\varsigma>0$ 固定余量。
- **直觉**：$\mathcal{E}$ 内任一点距某一焦点 $\le \ell_M/2$，焦点距 $f(t_m)$ 为 $r$，常速参数化下 $f(t)$ 距 $f(t_m)$ 为 $L/(M+1)$——三项相加 $<\delta$ 即整条链留在管里。同伦 $H(t,\sigma)=(1-\sigma)f(t)+\sigma P(t)$ 全程在 $B_\delta(f(t))\subset\mathcal{C}_{\mathrm{free}}$ 内且固定两端点。

### 2.2 单图覆盖概率（Thm 1）

$$p_m=\tfrac12\pi_m(A_m)\ge \tfrac12 a_m\lambda(B_r),\qquad A_m=B_r(f(t_m))\cap\mathcal{C}_m\cap\mathcal{C}_{\mathrm{free}}$$

$$\Pr\big[G^{\mathsf{LP}}_{M,N,s}\text{ 覆盖 }[f]\big]\ \ge\ 1-\sum_{m=1}^{M}(1-p_m)^N-(M+1)\big(1-q_s(\ell_M(r))\big)$$

- 因子 $1/2$ 来自采样器的公平硬币——**保证只用到 $\pi_m$ 那一半**，启发式采样器无论怎么作弊都不破坏界。
- Assumption 1（LP 成功剖面）：存在非增 $q_s:(0,\infty)\to[0,1]$，$s\to\infty$ 时 $q_s\to 1$；只要 $x,y$ 之间存在长 $\le \ell-\varsigma$ 的 $\rho$-clear 路径，调用成功率 $\ge q_s(\ell)$。RRT-Connect 限制在该椭球内即满足，失败率按 $\exp(-\beta s\eta/\ell)$ 衰减。
- 推论：固定 $M$，$N,s\to\infty$ 时右端 $\to 1$；**同一张图同时覆盖每个 $\delta$-clear、有界长度的端点固定同伦类**（这类类数目有限）。

### 2.3 类增广值迭代（Prop 1）

$$J_{m}(v,\chi)=\min_{\{v',\,\chi'\mid \kappa(\Gamma_{v,v'})\chi'=\chi\}} c(v,v')+J_{m+1}(v',\chi')$$

终端 $J_{M+1}(q_g,e)=0$（$e$ 为空标签），其余 $+\infty$。**假设**：(i) 标签可复合 $\kappa(\Gamma*\Gamma')=\kappa(\Gamma)\kappa(\Gamma')$（h-signature 满足）；(ii) 标签能区分同伦类（当且仅当同伦）。在此下分组即分同伦类，时间 $\Theta(MN^2|\mathcal{K}|)$。

### 2.4 两种 anytime 策略的收敛（Thm 2 / Thm 3）

- **Anytime-GTMP**：$p_{\mathrm{cov}}=\prod_m\big(1-(1-p_m)^N\big)\,q_s(\ell_M(r))^{M+1}>0$，各 stage 独立 $\Rightarrow$ 由 Borel–Cantelli 与 $\Pr(\bigcap_{\nu\le K}\neg A_\nu)\le(1-p_{\mathrm{cov}})^{K}$，**期望 $\le 1/p_{\mathrm{cov}}$ 个 stage 后入库**，且对所有 $\delta$-clear 类同时成立。
- **AO-GTMP**：采样 $\pi_{\nu,m}$ 取 informed set 上的均匀测度
$$\mathcal{X}_f(c)=\{x\in C\mid \|x-q_0\|+\|x-q_g\|\le c\}$$
层调度
$$M_\nu\ \ge\ \left\lceil\frac{c_\nu}{\Lambda_s(\tau)-2r-\varsigma}\right\rceil-1$$
waypoint 半径 $r(M)=\min\{\delta'/4,\ \varepsilon/(2(M+1))\}$，单层包围球命中概率 $p_M\ge \frac{\lambda(B_{r(M)})}{2\lambda(\mathcal{X}_f(c_0))}\ge c_\varepsilon M^{-d}$；在样本调度 $\Delta N_\nu/(M_\nu^{d}\log M_\nu)\to\infty$ 下 $c_\nu\to c^{*}$ a.s.

⚠ 读这一条要抓住 $M^{-d}$：**维度诅咒被显式写在调度条件里**（$d$ = 构型空间维数）。

---

## 3 · 带数字走一遍（**玩具设定**，非论文数字）

**问题**：2D 地图 $[0,2]^2$（面积 4），参考路径 $L=4$、间隙 $\delta=0.35$；采样在某中间层上按面积均匀（$a_m=1/4$）；取 $r=0.1$、$\varsigma=0.02$。

**Step 1 — 层数 $M$（管条件）**

$1.5\times\frac{4}{M+1}+0.2+0.01<0.35 \Rightarrow \frac{6}{M+1}<0.14 \Rightarrow M+1>42.9 \Rightarrow M=42$。

**Step 2 — 长度上限**

$\ell_{42}(0.1)=\frac{4}{43}+0.2+0.02=0.0930+0.22=0.313$。

**Step 3 — 单层命中概率**

$\lambda(B_{0.1})=\pi(0.1)^2=0.0314$；$\pi_m(A_m)=0.0314/4=0.00785$；$p_m=\tfrac12\times0.00785=0.00393$。

**Step 4 — 由 Thm 1 反解 $N$**

想把"42 层里某层漏掉"的总概率压到 0.01，则单层容许 $\approx 2.4\times10^{-4}$：
$(1-p_m)^N\le 2.4\times10^{-4}\Rightarrow N\ge \frac{\ln(2.4\times10^{-4})}{\ln(1-0.00393)}\approx\frac{-8.33}{-0.00394}\approx 2115$。

**Step 5 — 代价冲击**

每 stage 的 LP 调用数 $\approx (M-1)N^2 = 41\times 2115^2\approx 1.8\times10^{8}$。

**Step 6 — 换成 3 维会怎样**

$d=3$ 且 $r\propto 1/M$ 时 $\lambda(B_r)\propto M^{-3}$，$p_m$ 掉得比 2D 快得多，$N$ 需求与 $M^d$ 同阶——这正是 Thm 3 里 $\Delta N_\nu/(M_\nu^d\log M_\nu)\to\infty$ 的来源，也解释了论文在 6–8 DoF 上（尤其 Fetch）的困难。

**读数提醒**：Thm 1 是**最坏情形并集界**，非常保守（实践中远好于它）。它的价值在于**给出标度律**（$N$ 指数、$s$ 次线性、$M\propto c/\delta$），而不是当调参公式用。

---

## 4 · 工程视角

| 项目 | 论文报告值 |
|---|---|
| 实验硬件 | AMD Ryzen Threadripper PRO 5965WX 24-core CPU，32 GB RAM，NVIDIA RTX 4090 |
| 每 stage 候选边数 | $2N_\nu+(M_\nu-1)N_\nu^2$（"the $2N_\nu+(M_\nu-1)N_\nu^2$ candidate edges being dominated by inter-layer pairs"） |
| 每 stage LP 调用量 | $\mathcal{O}(M_\nu N_\nu^2)$ 次局部规划器调用（"which dominates the search except for the $|\mathcal{K}|$ factor"） |
| 类增广扫描工作量 | $\Theta(M_\nu N_\nu^2|\mathcal{K}|)$ |
| 首解时间 | 论文只给定性描述：「within one second AORRTC and FCIT succeed often, BIT* stays below 10%, and GTMP variants rarely return」（**具体秒数未报告**） |
| 局部预算饱和点 | 「path cost improves until roughly 400 to 600 RRT-Connect iterations and then flattens」 |
| 单调用塌缩实验 | 固定 $M=6$、$N=100$、AORRTC 预算 1000 迭代：「a complete start-to-goal path emerges near 250 iterations and approaches the optimal chain by 1000」 |
| 端到端延迟 / FPS | **论文未报告** |
| 内存 / VRAM 占用 | **论文未报告** |
| 吞吐（stage/s） | **论文未报告** |
| 张量运算是否 GPU 化 | **论文未报告**（机器含 RTX 4090，但正文未说明张量收缩在哪执行） |
| 嵌入式 / 机载部署 | **论文未报告**（无 Jetson 类实验） |

**trade-off 的三条硬结论（全部有出处）**

1. **每 stage 成本是 $N$ 的平方**：设 $M=6$、$N=100$（论文 Fig. 3 的设定），候选边 $=2\times100+5\times100^2=50{,}200$ 次 LP 调用。这就是"1 秒内很少返回"的机制来源——不是张量算得慢，而是**边实现量本身巨大**。论文在 future work 里明确要补 lazy 变体（"realize only a subset of adjacent-layer pairs"）。
2. **局部预算的边际收益递减**：$\Lambda_s(\tau)$ 随 $s$ 次线性 ⇒ 图 3 中 400–600 迭代后走平。固定总预算时，"中等局部努力 + 更多全局采样"优于"重局部努力"。
3. **AO 的样本调度含 $M^d$**：维度越高，informed-set 缩小时单层包围球体积衰减越快，$N$ 需求按 $M^d$ 增长 ⇒ 高 DoF 上 AO 的边际收益差（与 Fetch 表中最差 2% 的结果一致）。

---

## 5 · 数据与评测

**A. 操控基准（可行性与代价）**

- 数据集：**MotionBenchMaker（MBM）**[6]；**7 个问题 × 3 个机器人（Panda、UR5、Fetch）= 21 个问题**；问题名为 `bookshelf small / bookshelf tall / bookshelf thin / table pick / table under pick / box / cage`，机器人自由度 6–8 DoF。
- 预算与样本量：「Each rate is over **100 trials** per (planner, problem) pair」；时间预算 **60 秒**。
- 指标：成功率 + **mean simplified path length**（括号内）。
- **代价聚合条件（很关键）**：「path cost is aggregated only over trials solved by every reference planner (**FCIT, AORRTC, and GTMP**) in that column」；「A dash ($-$) in the cost position indicates that the planner did not solve that whole common set, leaving no comparable cost」。
- 对比对象：FCIT\*、AORRTC、BIT\*、RRT\*，以及本文四个变体（AO-GTMP / Anytime-GTMP × SEV / RRTC；**SEV** = 直连边 + 碰撞检查，**RRTC** = RRT-Connect）。
- 论文自述汇总：「AO-GTMP is bold on **5/7** Panda, **7/7** UR5, and **5/7** Fetch problems, and Anytime-GTMP on **4/7**, **3/7**, and **1/7**, against **6/7**, **3/7**, and **3/7** for the strongest baseline, AORRTC」；「Anytime-GTMP (SEV) matches FCIT's final success rate of approximately **85%**」。
- ⚠ **口径提示（非捏造，为论文内部差异）**：摘要写的是「attain the lowest mean path cost on **15 of 21** problems within 60 seconds」，而 §VI-A 的分机器人计数加总高于 15（表注说明"cost 会与所有并列最优者一起加粗"）。引用时请标明用的是哪一处口径。

代表性表格单元格（逐字复制，行=Panda/Fetch，列=问题）：

| 规划器 | Panda bookshelf small | Fetch bookshelf small | Fetch cage |
|---|---|---|---|
| FCIT\* | 100% (4.6) | 43% (9.3) | 88% (11.0) |
| AORRTC | 100% (4.2) | 97% (7.2) | 100% (6.2) |
| AO-GTMP (SEV) | 100% (4.4) | 53% (11.3) | 64% (18.7) |
| AO-GTMP (RRTC) | 92% (4.3) | 14% (5.9) | 27% (12.9) |
| Anytime-GTMP (SEV) | 100% (4.7) | 81% (9.0) | 88% (13.0) |
| Anytime-GTMP (RRTC) | 91% (4.3) | 15% (9.2) | 16% (9.4) |

**B. 拓扑多样性（2D 导航）**

- 数据：**Sturtevant's database [39]** 的 2D street-view heightmaps（文中点名 **Shanghai** 与 **Sydney** 地图）；理由是「whose homotopy classes are visually verifiable」。
- 协议：60 s 预算；「we record a path event whenever a planner explores a start-to-goal path, **returned or not**, label each event with a homotopy invariant, and **pre-cluster with Dynamic Time Warping**, itself not a homotopy invariant」。
- 结论：Anytime-GTMP 覆盖平均类数最高；「on the Sydney map, AO-GTMP (RRTC) and FCIT each identify a single class」。
- 样本多样性度量（Fig. 5）：新样本的 diversity = 平均余弦相似度的补；「it spikes to **0.6** just after the first feasible solution ... then falls as $c_\nu$ tightens」。

**C. 消融**：per-edge RRT-Connect 迭代预算扫描（budget 1 = 直线，100–1000 = 每边最大 RRT-Connect 迭代数）；固定 $M=6,N=100$ 的单调用塌缩实验（250 / 1000 迭代）。

---

## 6 · 能力与失败模式

**能做（有实证）**

- 一张分层图**同时**返回多个同伦类的最优链（Anytime-GTMP，2D 上类覆盖数最高）。
- 兼容任意黑盒 LP：SEV（纯碰撞检查）与 RRTC 均可用；理论上限扩展到轨迹优化器、生成式采样器。
- UR5（6 DoF）上代价全面占优：AO-GTMP 在 7/7 问题上取得最低平均代价。
- 与 SOTA 同档成功率：Anytime-GTMP (SEV) 最终成功率约 85%，与 FCIT 相当。

**不能做 / 明确弱项**

- **首解慢**：1 秒内基本不返回（分层图构造 + 边实现的固定开销）。需要"随时立刻可用的初解"的场景不适用。
- **高 DoF + RRT-Connect 组合崩**：Fetch 上 AO-GTMP (RRTC) 在 bookshelf small / tall / thin 仅 **14% / 19% / 2%**；Anytime-GTMP (RRTC) 仅 **15% / 20% / 4%**。机制：$M N^2$ 次 LP 调用 × 每次都要跑到收敛，且高维管道命中率低。
- **SEV 版本"到得了但绕得远"**：Fetch 上 AO-GTMP (SEV) 代价 11.3 / 13.0 / 16.9 / 18.7，显著劣于 AORRTC 的 7.2 / 6.8 / 5.7 / 6.2——直线边在窄通道里连不通，得靠大绕行。
- **AO 会把多样性挤掉**：代价界收紧 ⇒ $\mathcal{X}_f(c)$ 收缩 ⇒ Sydney 上 AO-GTMP (RRTC) 只识别 1 个类。**多样性与最优性不可同时兼得**（论文自己把这条写成了结论）。
- **高 DoF 同伦类极难验证**：实验只在 2D 地图上做拓扑覆盖；论文把"high-DoF manipulation 上的拓扑覆盖评估"列为 future work。

### 隐含假设 (Hidden Assumptions)

1. **必须保留 ½ 均匀混合**：所有覆盖界只依赖 $\pi_m$ 那一半。若实现里把采样器全换成 informed / 学习型采样，$p_m\ge\frac12 a_m\lambda(B_r)$ 的下界消失，Thm 1/2 的保证作废（只剩 AO 的 Thm 3 路径）。
2. **$\pi_m$ 有正下界密度 $a_m>0$**：采样区域 $\mathcal{C}_m$ 必须是有限体积、内点非空的测度集。场景越碎、障碍越密，$a_m$ 越小，$N$ 就越大。
3. **δ-clear 是硬前提**：只为"存在 δ-clear 代表"的同伦类提供保证；贴着障碍、零间隙的类（窄通道里的高曲率绕行）无保证。
4. **LP 必须尊重长度上限 $\ell$**：$\mathrm{Im}(\Gamma)\subset\mathcal{E}(x,y;\ell)$ 若不被实现强行检查（论文说靠"rejecting samples and edges outside $\mathcal{E}$"实现），Lemma 1 的管条件就断链。
5. **AO 需要 short-range exact LP**：Thm 3 的证明假设"直线无碰撞时确定性返回"——即 LP 必须先试直线。纯随机采样型 LP 不满足。
6. **同伦标签必须可复合且能区分类**（Prop 1）：h-signature 满足复合性；但实验里类标签是靠同伦不变量 + DTW 预聚类给出的，DTW 本身不是同伦不变量 ⇒ 存档的"类"是近似分组。
7. **AO 的层调度需要离线知道 $\Lambda_s(\tau)$**：$M_\nu\ge\lceil c_\nu/(\Lambda_s(\tau)-2r-\varsigma)\rceil-1$ 里的剖面参数，论文把"online 自适应调度 $(M_\nu,N_\nu,s_\nu)$"留作 future work。
8. **层的采样区域要盖住整条通道**（$B_r(f(t_m))\subset\mathcal{C}_m$）：若为了省算力把每层限制在小区域里，覆盖定理的构造直接失效。

---

## 7 · 与相关工作对比

| 方法族 | 批量/并行 | 黑盒 LP 可替换 | 同伦类覆盖保证 | 渐近最优 | 首解速度 |
|---|---|---|---|---|---|
| PRM / RRT-Connect | 否（多实例并行） | 是（作为局部连接器） | 无 | 否 | 快（AORRTC/FCIT 1 秒内常成功） |
| RRT\* / BIT\* / AIT\* | BIT\*/AIT\* 批量 | 部分 | 无 | 是 | BIT\* "below 10% within one second" |
| AO-x（AORRTC） | 否 | 是（任意可行规划器） | 无 | 是 | 快 |
| CTopPRM / 同伦专用规划器 | 增量建图 | — | 无（论文称"without coverage guarantees"） | 否 | 中 |
| GPU 规划器（GMT / pRRTC / cuRobo） | 大规模 GPU 并行 | — | 无 | 部分 | — |
| GTMP [5] | 是（分层张量） | **否，LP 写死** | 无 | 否 | 慢 |
| **本文** | 是（分层张量） | **是（任意黑盒 $\mathsf{LP}$）** | **有：单图覆盖每个 δ-clear 类 + 几乎必然覆盖** | **有（AO-GTMP）** | 慢（自陈弱项） |

**面试 Tip**：如果被问"它和 RRT\*/BIT\* 的本质区别是什么"，回答两点：(1) 搜索结构不同——它们在**树/图上顺序或批量扩张**，本文是**一次性实例化层间完全二部图 + 一次张量收缩**，所以边实现量是 $M N^2$、天然批并行但首解慢；(2) 目标是**同伦类集合**而不是单条最优路径——类增广值迭代在 $\Theta(MN^2|\mathcal{K}|)$ 内**每类各出一条最优链**，这是 RRT\* 系谱系结构性做不到的（它们只维护一棵树，重布线只服务代价）。

---

## 8 · GitHub-validated pitfalls（atlas 联动, 2026-12-29）

**repo 状态声明**：论文正文写明「We release our code as open source at https://github.com/commalab/anytime_gtmp.git」。但在本次提供的全文中该链接仅为**纯文本**，我无法确认它在 arXiv PDF 中是**可点击的活动链接**，也**未查阅该仓库的 issue 流**。因此按规则：**以下 4 条 pitfall 全部由 §6 的失败模式 + §1–§2 的方法约束机械推导，未经 issue 验证，不附任何 issue 编号 / commit hash**。

**Pitfall 1 · 首解延迟来自边实现量，不来自张量算力**
- 失败模式（§6）：「GTMP variants rarely return」within 1 second；AORRTC 与 FCIT 则 "succeed often"。
- 方法约束（§IV-C）：每 stage $\Theta(M_\nu N_\nu^2)$ 次 LP 调用，候选边数 $2N_\nu+(M_\nu-1)N_\nu^2$，且「dominated by inter-layer pairs」。
- 推导：取论文自己的 Fig. 3 设定 $M=6,N=100$ ⇒ $2\cdot100+5\cdot100^2=50{,}200$ 次 LP 调用/stage。想在 1 秒内返回，等价于要求单次 LP 调用在 ~20 μs 量级完成——**除非实现 lazy 边**（论文 future work 明确列了 "lazy variants that realize only a subset of adjacent-layer pairs"）。**工程动作**：不要照搬 $N=100$ 全量实现去做实时；先做 $N$ 小 + 多 stage，或自己补 lazy 过滤（先用下界代价剪枝，再按需 $\mathsf{LP}$）。

**Pitfall 2 · AO-GTMP 的 $(M,N)$ 调度依赖离线测得的 $\Lambda_s(\tau)$，弱 LP 时公式退化**
- 失败模式（§6）：Fetch 上 AO-GTMP (RRTC) 在 bookshelf small / tall / thin 仅 14% / 19% / 2%。
- 方法约束（§IV-E）：层调度 $M_\nu\ge\left\lceil c_\nu/(\Lambda_s(\tau)-2r-\varsigma)\right\rceil-1$，其中 $\Lambda_s(\tau)$ 由 LP 的成功剖面 $q_s$ 定义；论文把 "scheduling that adapts $(M_\nu,N_\nu,s_\nu)$ online from the measured local planner profile" 留作 future work。
- 推导：LP 越弱 ⇒ $\Lambda_s(\tau)$ 越小 ⇒ 分母 $(\Lambda_s-2r-\varsigma)$ 越小 ⇒ $M_\nu$ 爆炸；分母趋近 0 或为负时**公式无定义**，此时只能靠极大 $M$ 硬撑，而每 stage 成本又是 $M N^2$。**工程动作**：先在目标机器人上 sweep per-edge budget 测出 $q_s$ 剖面（论文用 RRT-Connect 迭代数做这条曲线），再固定 $M$；不要直接用默认超参。

**Pitfall 3 · 高维下 AO 的样本需求按 $M^d$ 增长，"多采样就能收敛"是陷阱**
- 失败模式（§6）：Fetch（8 DoF）上 AO-GTMP (SEV) 成功率 40%–66%（bookshelf 三项），代价还高（13.0 / 16.9 / 11.3）。
- 方法约束（§V-B, Thm 3）：$r(M)=\min\{\delta'/4,\ \varepsilon/(2(M+1))\}$ ⇒ 单层包围球体积 $\lambda(B_{r(M)})\propto M^{-d}$ ⇒ $p_M\ge c_\varepsilon M^{-d}$，收敛要求 $\Delta N_\nu/(M_\nu^{d}\log M_\nu)\to\infty$。
- 推导：$d=7\text{–}8$ 时 $M^d$ 随 $M$ 极陡；而 $M$ 本身又必须 $\ge c_\nu/(\Lambda_s-2r-\varsigma)$。两者相乘 ⇒ 采样预算不可控。**工程动作**：把 AO-GTMP 的"增长 $(M,N)$"当作**理论保证**而非工程默认；实际可以在拿到首个可行解后**冻结 $M$**，只在一个 epoch 内增 $N$（论文的 epoch 机制本来就是"within an epoch $M$ is fixed and $N_\nu$ increases"）。

**Pitfall 4 · 换掉 ½ 均匀混合会悄悄废掉覆盖保证**
- 失败模式（§6）：AO-GTMP 在 Sydney 上只识别 1 个同伦类——一旦采样被代价界主导，类覆盖能力消失。
- 方法约束（§III-A）：每个样本由公平硬币决定来源，「with probability $\tfrac12$ from $\pi_m$ ... otherwise from any heuristic sampler」，「Every result below uses only the $\pi_m$ half of the mixture」。
- 推导：若实现为了效率把采样器换成纯 informed 或学习型采样，$p_m\ge\frac12 a_m\lambda(B_r)$ 不再成立 ⇒ Thm 1 的 $(1-p_m)^N$ 项与 Thm 2 的 $p_{\mathrm{cov}}$ 全部失效，**"几乎必然覆盖每个 δ-clear 类"这句话就不再适用**。**工程动作**：想保留同伦多样性保证，就保留硬币那一步（哪怕启发式采样器看起来更好）；反之，若你自己去掉了硬币，就别再引用本文的覆盖定理。

---

[← Back to Motion Planning README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文（已截断）· 未在真机复现的数字标 `UNVERIFIED`；本文属于理论 + 仿真基准工作，无需真机复现项，§4 的未报告项已逐条标注「论文未报告」。

[//]: # "<!-- source: https://arxiv.org/abs/2608.25830 -->"
