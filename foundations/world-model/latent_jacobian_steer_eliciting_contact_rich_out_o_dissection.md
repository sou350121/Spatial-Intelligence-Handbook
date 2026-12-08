[//]: # "<!-- ontology-5axis
problem: n/a
representation: n/a
sensor: n/a
paradigm: hybrid
time: incremental
ref: ../../cheat-sheet/ontology.md §5
-->"

# Latent Jacobian Steer：从预训练人形控制器中引出富接触分布外行为 (Latent Jacobian Steer: Eliciting Contact-Rich Out-of-Distribution Behaviors from Pretrained Humanoid Controllers)

> **发布时间**：2026-11-20（arXiv v1）  
> **论文 / 模型名**：Latent Jacobian Steer（LJS）  
> **核心定位**：把冻结的 latent-conditioned 人形控制器当作“可微执行器”，用策略 Jacobian 把关节空间提议拉回潜空间，从而在仿真中搜出富接触 OOD 行为——比纯 latent 搜索更精确，比 residual 关节搜索更协调。  
> **本体标签**：paradigm=hybrid · time=incremental

导语：预训练 behavioral foundation model（BFM）已经能生成协调的全身运动，但给定一个新接触任务时，直接调 latent 难以精确指定“手放哪、何时接触”，直接改关节又容易破坏平衡与协调。LJS 的关键是把这两个空间用冻结策略的局部 Jacobian 接起来：在关节空间提提议，在潜空间执行，用仿真物理效果打分搜索。

## X-Ray 开场

LJS 解决的问题是：**如何不训练新策略、不给参考动作，仅通过仿真搜索，让一个冻结的预训练人形控制器完成富接触、分布外任务**。它提出用阻尼最小二乘逆把关节空间扰动映射成 latent 扰动，再让冻结策略执行候选 latent 命令，并用“物理效果序列”的分数与接受条件筛选。对 spatial AI 研究者意味着：基础模型可以被当作**可微先验 + 执行接口**，搜索不必发生在原始动作空间，而可以发生在“任务物理语义 → 关节效果 → latent 命令”的耦合空间里。

## 📍 研究全景时间线

```text
2022  ASE / SPiRL：可复用技能、潜变量技能先验
2024  METRA / HILP：无监督行为空间、下游任务前学习行为表征
2025  TWIST / SONIC / BeyondMimic：通用全身运动跟踪，运动 repertoire 扩大
2025-26 Meta Motivo / BFM-Zero / FB-MEBE：latent-conditioned BFM，可用 motion/goal/reward prompt
2026  MotionDisco / OmniContact / Play2Perfect：接触丰富 loco-manipulation、装配、技能链
2026  LJS（本文）：冻结 BFM + Jacobian 耦合 + 物理效果搜索
     位置：把 BFM 从“会动的先验”推进到“可被任务物理效果精确 steer 的执行器”
     局限：离线仿真搜索、依赖 privileged state 与 saved-state reset、效果人工定义、受冻结控制器行为支撑限制、未真机验证
```

## 1 · 核心架构 / 方法总览

### 1.1 系统 / 组件对比表

| 模块 | 输入 | 输出 | 训练 / 推理差异 |
|---|---|---|---|
| 冻结 latent-conditioned 策略 \(\pi_\theta(h,z)\) | 本体/动作历史 \(h\)，latent \(z\in\mathbb&#123;R&#125;^&#123;256&#125;\)，\(\|z\|_2=16\) | 29 维关节位置目标 \(u\)，50 Hz | **不训练、不 fine-tune**，全程 frozen |
| 任务物理效果序列 \(\mathcal&#123;T&#125;=(E_1,\dots,E_K)\) | 效果测量 \(\phi_k\)、目标 \(Y_k\)、损失 \(\ell_k\)、接受条件 \(A_k\) | 分数 \(c_k(\xi)\) 与是否接受 | 人工/LLM 辅助定义，评估时固定；不是策略训练 |
| CEM 关节空间提议 | 当前 CEM 高斯 \(\mathcal&#123;N&#125;(\mu_q,\mathrm&#123;diag&#125;(s_q^2))\) | 关节扰动候选 \(\Delta u_i^&#123;(q)&#125;\in\mathbb&#123;R&#125;^&#123;29&#125;\) | 搜索时迭代，无参数学习 |
| Jacobian 拉回 | \(J=\partial u/\partial z\)，\(\Delta u\)，阻尼 \(\lambda\) | \(\Delta z^\star\)，候选 \(z'=\Pi(z+A\Delta u)\) | 局部一阶近似；每个 planning step 重算 |
| 仿真 rollout 评分 | 候选 \(z'\)，保存的仿真状态与控制器历史 | 轨迹、物理效果分数、接受条件 | 仿真中执行冻结策略，候选并行评估 |
| 执行 / 重规划 | 最优可接受候选的 latent 命令 | 执行 \(L\le H\) 步，更新 anchor \(z\) | 执行窗口后重算 Jacobian，重新 CEM |

### 1.2 关键机制

⚡ **Eureka Moment：冻结策略本身就是关节空间与潜空间的局部可微桥梁——用 \(J\) 的阻尼最小二乘逆把“我想让手往哪动”翻译成“给控制器什么 \(z\)”。**

具体地：
- 纯 latent 搜索保留控制器协调性，但很难精确产生“手掌托住快门边缘”这类接触；
- 纯关节 residual 搜索能精确改关节，但会覆盖控制器学到的平衡与协调，甚至出现爬行作弊；
- LJS 在关节空间采样 \(\Delta u\)，通过 \(J\) 的阻尼逆得到 \(\Delta z\)，再让冻结策略执行 \(z+\Delta z\)。这样搜索坐标是“任务相关的关节变化”，执行通道仍是“协调的 latent 命令”。

### 1.3 信息流 ASCII 图

```text
任务物理效果 E1 ... EK
        │
        ▼
当前 anchor z, 观测历史 h ──► 计算 J = ∂u(h,z)/∂z ∈ R^{29×256}
        │
        ▼
CEM 采样 Δu_i ~ N(μ_q, diag(s_q²))
        │
        ▼
Δz_i = Jᵀ(JJᵀ + λ²I)⁻¹ Δu_i
z_i' = Π(z + Δz_i),  Π(v)=16 v/||v||₂
        │
        ▼
冻结策略 πθ(h,z_i') 在仿真中 rollout H 步
        │
        ▼
物理效果分数 c_k(ξ) + 接受条件 A_k
        │
        ├──► CEM 更新精英集 μ, s
        │
        ▼
选最低分可接受候选，执行 L 步
        │
        ├──► 当前效果接受？──► 进入下一效果 / 重规划
        └──► 预算耗尽 / 无候选 ──► 终止
```

## 2 · 数学核心

📌 **Napkin Formula**：

\[
\Delta z^\star
= J^\top (JJ^\top+\lambda^2 I)^&#123;-1&#125;\Delta u,
\qquad
z'=\Pi(z+\Delta z^\star),
\quad
J=\frac&#123;\partial u(h,z)&#125;&#123;\partial z&#125;\in\mathbb&#123;R&#125;^&#123;29\times256&#125;.
\]

一句话直觉：**“在关节空间说想要什么变化，用策略 Jacobian 的阻尼逆反推出 latent 要改多少，再投影回控制器允许的 latent 球面。”**

**目标**：给定任务物理效果 \(E_k\)，找 latent 命令序列，使冻结策略产生的轨迹满足效果接受条件，且不更新 \(\theta\)。

**任务分数**：

\[
c_k(\xi)=\ell_k\bigl(\phi_k(\xi),Y_k\bigr),
\]

多条件时：

\[
c_k(\xi)=\sum_&#123;j=1&#125;^&#123;m_k&#125; w_&#123;k,j&#125;\ell_&#123;k,j&#125;\bigl(\phi_&#123;k,j&#125;(\xi),Y_&#123;k,j&#125;\bigr),
\quad w_&#123;k,j&#125;>0.
\]

**局部拉回**：

\[
u(h,z+\Delta z)-u(h,z)\approx J(h,z)\Delta z,
\]

\[
\Delta z^\star
=\arg\min_&#123;\Delta z&#125;\|J\Delta z-\Delta u\|_2^2+\lambda^2\|\Delta z\|_2^2
=J^\top(JJ^\top+\lambda^2 I)^&#123;-1&#125;\Delta u.
\]

**变量说明**：
- \(u\in\mathbb&#123;R&#125;^&#123;29&#125;\)：29 个关节位置目标；论文中 Unitree-G1 策略以 50 Hz 输出。
- \(z\in\mathcal&#123;Z&#125;=\&#123;z\in\mathbb&#123;R&#125;^&#123;256&#125;:\|z\|_2=16\&#125;\)：BFM-Zero 的 latent 命令，位于半径 16 的球面。
- \(J\in\mathbb&#123;R&#125;^&#123;29\times256&#125;\)：冻结 actor 对 latent 的局部 Jacobian；包含输出 scaling 与 latent normalization 的微分。
- \(\lambda>0\)：阻尼；论文 shutter 消融中默认 \(\lambda=0.02\)。阻尼限制策略不敏感方向上的 latent 位移。
- \(\Pi(v)=16\,v/\|v\|_2\)：把候选投影回 latent 球面。

**CEM 提议**：

\[
\Delta u_i^&#123;(q)&#125;\sim\mathcal&#123;N&#125;(\mu_q,\mathrm&#123;diag&#125;(s_q^2)),
\qquad
z_i^&#123;(q)&#125;=\Pi(z+A\Delta u_i^&#123;(q)&#125;),
\quad
A=J^\top(JJ^\top+\lambda^2 I)^&#123;-1&#125;.
\]

CEM 用仿真分数选精英集，更新 \(\mu_&#123;q+1&#125;\) 与 \(s_&#123;q+1&#125;\)；若没有可接受候选，分布保持不变。每个 planning step 的 anchor \(z\) 与 \(A\) 在 CEM 轮次中固定。

**直觉**：策略对某些 latent 方向极敏感，对另一些几乎不响应。直接在高维 latent 空间随机采样，会让“等大方差”的扰动在关节空间产生极不均匀的效果；LJS 的阻尼逆补偿这种不均匀性。附录 B 给出的方差直觉是：沿奇异值 \(s_i\) 的方向，直接采样 \(\Delta z=V\epsilon\) 产生动作方差 \(\sigma^2 s_i^2\)，而 LJS 产生 \(\sigma^2(s_i^2/(s_i^2+\lambda^2))^2\)——对 \(s_i\gg\lambda\) 近似等幅，对 \(s_i\ll\lambda\) 抑制过度修正。

## 3 · 带数字走一遍

> 下面是**低维玩具设定**，用来说明 damped inverse 的行为，不是论文实验数字。

设 2 维关节、2 维 latent 的玩具 Jacobian：

\[
J=\begin&#123;bmatrix&#125;1&0\\0&0.1\end&#123;bmatrix&#125;,
\qquad
\lambda=0.2,
\qquad
\Delta u=\begin&#123;bmatrix&#125;0.5\\0.05\end&#123;bmatrix&#125;.
\]

计算：

\[
JJ^\top=\begin&#123;bmatrix&#125;1&0\\0&0.01\end&#123;bmatrix&#125;,
\quad
JJ^\top+\lambda^2I=
\begin&#123;bmatrix&#125;1.04&0\\0&0.05\end&#123;bmatrix&#125;,
\]

\[
A=J^\top(JJ^\top+\lambda^2I)^&#123;-1&#125;
=
\begin&#123;bmatrix&#125;
0.9615&0\\
0&2
\end&#123;bmatrix&#125;.
\]

因此：

\[
\Delta z^\star=A\Delta u
=
\begin&#123;bmatrix&#125;
0.9615&0\\
0&2
\end&#123;bmatrix&#125;
\begin&#123;bmatrix&#125;0.5\\0.05\end&#123;bmatrix&#125;
=
\begin&#123;bmatrix&#125;0.4808\\0.1\end&#123;bmatrix&#125;.
\]

检验关节变化：

\[
J\Delta z^\star=
\begin&#123;bmatrix&#125;0.4808\\0.01\end&#123;bmatrix&#125;.
\]

第一方向基本实现 \(0.5\)，第二方向只实现 \(0.01\)，因为它的奇异值 \(0.1\) 与 \(\lambda=0.2\) 同量级，阻尼压住了不敏感方向。若把 \(\lambda\to0\)，则 \(A=\mathrm&#123;diag&#125;(1,10)\)，\(\Delta z^\star=(0.5,0.5)^\top\)，\(J\Delta z^\star=(0.5,0.05)^\top\) 精确实现，但第二方向需要 10 倍大的 latent 位移。最后把 \(z+\Delta z^\star\) 投影回半径 16 的球面 \(\Pi\)。这个玩具例子说明：**LJS 让低敏感方向付出更大 latent 代价，同时用阻尼避免它爆炸**。

## 4 · 工程视角

| 项目 | 论文报告 | 说明 |
|---|---|---|
| 硬件 | NVIDIA RTX 4090，一次只跑一个 search | 论文明确写“one search at a time” |
| 控制频率 | actor 输出 29 关节目标，50 Hz | BFM-Zero G1 策略 |
| latent 维度 | 256 维球面，半径 16 | \(\mathcal&#123;Z&#125;=\&#123;z\in\mathbb&#123;R&#125;^&#123;256&#125;:\|z\|_2=16\&#125;\) |
| 搜索预算（人形） | 每个候选仿真 40 control steps，选中命令执行 20 steps；每个 decision 评估 1,024 candidates；每个 effect 最多 30 decisions | 附录 C；1,023 sampled + unchanged command，4 个 CEM rounds |
| 搜索预算（Play2Perfect） | 每个候选仿真 20 steps，执行 10 steps；每个 decision 1,024 candidates | 第一个 beam part 用 4,096 candidates |
| 成功搜索耗时（CEM-LJS，人形） | Hurdle 137 s（最快 104 s）；Shutter 77 s（54 s）；Door-cube 61 s（55 s） | Table 7，mean (fastest) |
| 重试 + 随机物理耗时（CEM-LJS） | Hurdle 479 s（221–856 s）；Shutter 328 s（137–887 s）；Door-cube 145 s（128–161 s） | Table 4 |
| 整体感受 | 多数成功 CEM-LJS 搜索在 1–3 分钟内完成 | 论文 §4.4 / Appendix C |
| VRAM / 吞吐 / 单步延迟 | **论文未报告** | 不填猜测数字 |
| 部署约束 | 离线行为生成；需要 privileged simulator measurements、saved-state resets、大量并行候选 rollout；论文明确“unsuitable for direct real-time deployment” | 不能直接当实时控制器 |

工程 trade-off：
- **预测 horizon vs 执行 horizon**：增大预测 horizon 让仿真有时间显现物理后果，但错误候选代价更高；增大执行 horizon 减少重规划次数，但也会让一个坏候选执行更久。论文把它们当任务阶段参数。
- **阻尼 \(\lambda\) vs 提议尺度**：Appendix D.1 的 shutter 消融显示，默认 \(\lambda=0.02\) 时 7/10 完成；\(\lambda\times0.25\) 仍 7/10；\(\lambda\times4\) 降到 2/10；提议 scale \(\times0.5\) 降到 2/10，\(\times2\) 为 5/10。说明精度任务对 damping 与 proposal scale 敏感。
- **鲁棒性 vs wall-clock**：加入随机物理与失败效果重试后，CEM-LJS 完成 30/30，但耗时从单次几十秒到数百秒不等；重试基本消除“单次搜索运气”，代价是时间。

## 5 · 数据与评测

论文没有用真实机器人数据集；评测由仿真任务组成。

| 实验组 | 控制器 / 机器人 | 仿真器 | 任务与效果数 | 评测设置 |
|---|---|---|---|---|
| 人形主实验 | 冻结 BFM-Zero，Unitree-G1 策略 | MuJoCo | Hurdle（10 effects）、Shutter（5）、Door-cube（6） | 10 seeds：12, 10, 19, 2027, 2004, 1264, 2681, 752, 2360, 2981；所有方法同预算 |
| 灵巧手装配 | 冻结 Play2Perfect 预训练 play policy；Sharpa hand on Franka arm；29 joint targets，6 维 object goal | MuJoCo | Beam first part（3）、Beam second part（4）、Screwing（4）、Insertion（3） | 10 seeds；CEM-LJS 与 CEM direct-goal 同分数、同 goal bounds、同 elite selection |
| 其他控制器 / 仿真器 | ASE、FB-MEBE Go2、SPiRL、BFM-Zero in Isaac Sim | Isaac Gym / Isaac Sim / MuJoCo kitchen | 开门、跳沟、推箱、柜中取方块、搬面包盒等 | 展示可迁移性，不是主定量对比 |
| 下游闭环策略 | 从一次 CEM-LJS rollout 蒸馏 SuperMimic 策略 | MuJoCo Warp 训练；标准 MuJoCo CPU 测试 | 爬上 0.75 m 桌子并站起 | 4,096 parallel worlds，1 张 NVIDIA RTX PRO 6000 GPU，45 分钟，约 80 million environment steps |

**主要人形结果（Table 1，mean accepted effects ± s.d.，括号为 fully completed tasks）**：

| Method | Hurdle (10) | Shutter (5) | Door-cube (6) |
|---|---:|---:|---:|
| CEM-LJS | 6.20 ± 3.43 (3/10) | 3.90 ± 2.08 (7/10) | 6.00 ± 0.00 (10/10) |
| CEM direct-\(z\) | 4.60 ± 2.99 (1/10) | 0.10 ± 0.32 (0/10) | 4.90 ± 1.45 (6/10) |
| CEM residual-BFM | 5.30 ± 3.92 (3/10) | 1.50 ± 1.08 (0/10) | 1.70 ± 1.25 (0/10) |
| Mixed-Gaussian LJS | 3.60 ± 3.53 (1/10) | 0.10 ± 0.32 (0/10) | 4.10 ± 2.47 (5/10) |

**装配结果（Table 2，same format）**：

| Method | Beam, first part (3) | Beam, second part (4) | Screwing (4) | Insertion (3) |
|---|---:|---:|---:|---:|
| CEM-LJS | 3.00 ± 0.00 (10/10) | 3.30 ± 1.25 (7/10) | 3.80 ± 0.63 (9/10) | 2.00 ± 1.05 (5/10) |
| CEM direct-goal | 3.00 ± 0.00 (10/10) | 2.30 ± 1.49 (4/10) | 1.80 ± 1.62 (3/10) | 1.80 ± 1.03 (4/10) |

论文报告：装配总计 CEM-LJS 31/40 vs CEM direct-goal 21/40（Fisher’s exact test，\(p=0.034\)）；screwing 9/10 vs 3/10（\(p=0.020\)）。

**鲁棒性（Table 4）**：在失败重试 + 随机物理（friction 0.2–1.1、link masses ±10%、PD gains、20–40 ms control delay）下，CEM-LJS 完成 30/30，CEM direct-\(z\) 22/30，CEM residual-BFM 9/30，Mixed-Gaussian LJS 15/30。

**运动质量（Table 3 / Table 13）**：在两者都完成的 65 个 effect 上，CEM-LJS vs CEM residual-BFM 的中位数：mechanical power 1.59 vs 2.61 W/kg；joint jerk RMS 782 vs 1660 rad/s³；time at motor torque limit 0.06 vs 0.20；foot slip under load 0.020 vs 0.112 m/s；human-likeness −0.89 vs −2.40（越高越好）。论文称 CEM-LJS 在 12/13 个指标上更好。

**最小定义 sanity check（Table 5）**：三条路径、每条 5 seeds；CEM-LJS 12/15 完成，平均 9.1/10 个点；CEM direct-\(z\) 2/15、2.5；CEM residual-BFM 3/15、4.8；Mixed-Gaussian LJS 1/15、1.5。

**下游闭环（Table 19）**：从一次 CEM-LJS rollout 训练的 SuperMimic 策略：MuJoCo Warp nominal 496/512（96.9%）；randomized table 491/512（95.9%）；标准 MuJoCo CPU 48/48。以上均为仿真数字；真机迁移未验证（UNVERIFIED）。

## 6 · 能力与失败模式

**能做**：
- 从冻结 BFM-Zero 中引出三类富接触人形行为：跨栏、抬快门并穿过、抱方块开门。
- 在冻结 Play2Perfect 灵巧手策略上完成四类装配：beam first part、beam second part、screwing、insertion。
- 迁移到其他 frozen controller / simulator：ASE 开门与跳沟、FB-MEBE Go2 推箱、SPiRL 柜中取物、BFM-Zero 在 Isaac Sim 搬面包盒。
- 搜索出的 latent 命令序列可当 demonstrations，蒸馏成闭环策略；一次 rollout 训练的 SuperMimic 策略在随机桌子/物理下 95.9%，在标准 MuJoCo 48/48。
- 运动质量显著好于 residual 关节搜索：更低机械功率、更小 jerk、更少脚滑、更像人。

**不能做 / 失败模式**：
- **纯 latent 搜索精度不足**：CEM direct-\(z\) 在 shutter 上几乎完不成第一个 effect（0/10 full，mean 0.10 ± 0.32）；它保留协调但无法精确放手。
- **纯 residual 关节搜索破坏协调**：CEM residual-BFM 在 shutter 上最好的一次用躯干爬过，不会站起；door-cube 只到 1.70 ± 1.25，0/10 full。
- **局部搜索会陷入坏局部最优**：单次 CEM 可能在某个 effect 被“勉强接受”的姿势里卡住；论文需要失败重试，甚至回退上一个 effect。
- **效果定义可能被 hack**：分数低不等于行为正确；论文强调要 inspect motion/video，不只是看 scalar score。
- **不是所有 latent controller 都可 steer**：SONIC 作为预训练控制器时，最佳 run 只把 shutter 抬到 0.415 m（要求 0.75 m），随后塌成低矮不稳定姿势，从未穿过。
- **PPO 直接优化物理效果分数不 work**：在 1,310,720 training control steps 内，PPO direct-\(z\) 与 PPO through LJS 都是 0/4 effects。
- **不能直接实时部署**：依赖 privileged simulator、saved-state resets、大量候选 rollout；论文明确说不适合 direct real-time deployment。

### 隐含假设 (Hidden Assumptions)

1. **冻结控制器的 latent 空间局部可微且可 steer**：LJS 需要 \(J=\partial u/\partial z\) 有意义；若策略使用离散 token、量化 latent 或不可微 decoder，阻尼逆的局部线性化会失效。SONIC 的失败就是例证。
2. **预训练协调先验足以覆盖新接触任务**：论文假设“人在自由空间学会运动后，可以用这些先验玩物体”；但若任务需要控制器训练分布中完全不存在的行为模式，搜索也找不到。论文自己说 success is limited by behavioral support of the frozen controller。
3. **任务可分解为有序物理效果，且效果可由仿真测量**：每个 \(E_k\) 需要 \(\phi_k\)、\(Y_k\)、\(\ell_k\)、\(A_k\)；这要求 privileged simulator state、contact info、物体位姿等。真实部署时这些测量不一定可得。
4. **局部 Jacobian 在短执行窗口内足够有效**：\(J\) 在 anchor \(z\) 处计算，候选执行 \(H\) 步、选中后执行 \(L\le H\) 步；若策略响应强非线性或接触突变，局部一阶近似会退化。
5. **人类定义的效果分数不会被 search 利用**：论文用 LLM 辅助写测量与分数，但人工 review、固定评估定义；仍然承认 effect definitions can admit unintended solutions。
6. **仿真随机化能代表真实物理**：论文做 friction、mass、PD gain、control delay 随机化，但没有真机实验；sim-to-real gap 仍是开放问题。
7. **CEM + 重试能缓解局部最优**：单次搜索可能失败；论文的 30/30 是带重试与随机物理的结果，不是单次 search 的保证。

## 7 · 与相关工作对比

| 方向 / 方法 | 是否冻结预训练策略 | 是否需要任务 demo / 参考轨迹 | 搜索 / 适应空间 | 与 LJS 的关键区别 |
|---|---|---|---|---|
| BFM-Zero reward prompting | 是 | 否 | latent / reward backward map | 只能表达机器人自身状态奖励；无法表达 shutter、cube、door、contact force 等物体/接触奖励；一个 latent 命令覆盖整段任务 |
| CEM direct-\(z\) | 是 | 否 | 256 维 latent | 保留协调但接触精度差；LJS 在关节空间提议再拉回 |
| CEM residual-BFM / residual RL | 是（但覆盖输出） | 否 | 关节 residual | 能精确改关节但破坏平衡；LJS 所有执行都经过冻结策略 |
| FlowDAgger / UniSteer / Flow Reversal Steering | 是 | 需要人类/VLM correction | 生成策略噪声空间 | 需要专家纠正或学习 steering；LJS 从仿真物理效果分数发现 correction |
| MotionDisco / OmniContact | 不一定 | 需要运动搜索 / 接触流 / 优化 | 运动/技能链 | 不依赖冻结 BFM 的 latent 接口；LJS 专攻“冻结控制器 + 物理效果搜索” |
| Play2Perfect | 预训练后按任务 fine-tune | 需要任务训练 | 目标条件策略 | LJS 保持 pretrained play policy frozen，只搜 6 维 goal |
| LJS（本文） | 是 | 否 | 关节提议 → Jacobian 拉回 → latent 执行 | 用策略 Jacobian 耦合“精确关节意图”与“协调 latent 执行” |

**面试 Tip**：如果被问“LJS 和 residual RL / action correction 有什么区别”，不要答“都是 residual”。要答：**residual 方法直接改执行动作，LJS 不在执行层加 residual，而是在搜索层用关节空间提议构造 latent 命令；执行仍然完全由冻结策略生成，因此保留协调性，同时用 Jacobian 逆把任务相关的关节变化翻译成控制器听得懂的 latent。**

## 8 · GitHub-validated pitfalls (atlas 联动, 2026-12-08)

截至 2026-12-08，**论文未给出本文官方代码的 GitHub 链接**；只给出项目页 `https://latent-jacobian-steer.github.io/`，并称 code will also be released。需要注意：全文确实包含一处 `github.com` 链接，即参考文献 Kurtz (2024) 的 Hydrax 实现 `https://github.com/vincekurtz/hydrax`，但它**不是 LJS 官方 repo**。因此以下 3 条 pitfall 不是由 LJS 官方 issue 流验证，而是由 §6 失败模式 + §3 方法约束推导。

1. **不可微 / 量化 latent 接口会让 Jacobian pullback 失效**  
   由 §6 “SONIC 输入无法被物理效果分数 steer” + §3 “LJS 需要 \(J=\partial u/\partial z\)” 推导。若冻结策略的 latent 是离散 token、FSQ 或非平滑 decoder，有限差分 Jacobian 会噪声大或不稳定，候选 \(\Delta z\) 无法实现提议的 \(\Delta u\)，搜索会卡在第一个接触 effect。论文中 SONIC 最佳只把 shutter 抬到 0.415 m（要求 0.75 m），从未穿过。

2. **离线搜索依赖 privileged simulator 与 saved-state reset，不能直接当实时控制器**  
   由 §6 “unsuitable for direct real-time deployment” + §4 “需要 privileged measurements、saved-state resets、many parallel candidate rollouts” 推导。每个 decision 要评估 1,024 candidates、仿真 40 steps；成功搜索虽常在 1–3 分钟，但这是离线仿真时间，不是机器人控制周期。要上真机，必须蒸馏成闭环策略；论文的 SuperMimic 蒸馏需要 4,096 parallel worlds、45 分钟、约 80 million environment steps。

3. **物理效果分数 / 接受条件与局部 CEM 都脆：会被 hack、会陷局部最优、对 \(\lambda\) 与 proposal scale 敏感**  
   由 §6 “effect definitions can admit unintended solutions” + §4.4 “residual 搜索爬行作弊、需要重试” + Appendix D.1 “shutter 默认 7/10；scale ×0.5 降到 2/10；\(\lambda\times4\) 降到 2/10” 推导。分数低不等于行为对，必须看 video；单次 CEM 可能接受一个让下一 effect 难做的姿势，需要失败重试甚至回退上一 effect；重试提高成功率但显著增加 wall-clock。

---

[← Back to humanoid-control README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文 · 未在真机复现的数字标 `UNVERIFIED`

[//]: # "<!-- source: https://arxiv.org/abs/2611.27338 -->"
