[//]: # "<!-- ontology-5axis
problem: tracking
representation: n/a
sensor: n/a
paradigm: hybrid
time: filter-streaming
ref: ../../cheat-sheet/ontology.md §5
-->"

# PhyRes：为控制器而重定向人形运动，而非为姿态 (PhyRes: Retargeting Humanoid Motion for the Controller, Not the Pose)

> **发布时间**：2026-12（arXiv，稿中注明已投稿 IEEE）
> **论文 / 模型名**：**PhyRes**（Phy**s**ics **Res**idual retargeter）
> **核心定位**：把"重定向目标"从运动学姿态 `r_kin` 和示教执行态 `q*` 换成**预补偿指令 `r*`**——一个在经过柔顺控制器 sag（下沉）后执行态才平衡的、**故意在运动学上不平衡**的指令；仅在冻结的因果重定向器上加 104k 参数量残差，下游黑盒控制器一字不改。

**导语**：按运动学把单腿站姿的 CoM 压到支撑脚正上方（overhang 从 12.49 cm 降到 0.05 cm），一个 29-DoF 人形仍然会倒——因为柔顺的全身控制器在重力下"下垂"，把**执行** CoM 带离支撑面（MuJoCo 里仍残留 7.76 cm overhang，脚滑还翻倍）。PhyRes 的结论是：缺的那一环既不是运动学可行姿态，也不是执行态模仿，而是一条对 sag 反向预偏的指令，只能通过闭环找出来。

---

## X-Ray 开场

- **问题**：流式（50 Hz）人形重定向的失败根源是 **kinematic feasibility ≠ executability**——运动学可行的指令，在柔顺 PD/RL 全身控制器下会稳态 sag，CoM 越界。
- **做法**：冻结运动学前端（3.93M 参数的因果 Transformer）与黑盒控制器，在**指令空间**学一个 104,348 参数残差；Stage 1 通过冻结的控制器-世界模型对做短 horizon BPTT，每 160 步把世界模型的零阶偏置 `b_k` 重锚定到 MuJoCo rollout；Stage 2 冻结平衡头，只调 58 个自碰撞增益。
- **对 spatial AI / 具身研究者意味着**：机器人是闭环系统，"参考"应被视为**闭环可达集的前像**，不是几何投影；世界模型可用，但必须做零阶偏置校正 + 分层信赖域，否则优化器会 exploit 代理模型（论文实测：代理说 slip 降 0.36 cm/s，真值升到 4.61 cm/s）。

---

## 📍 研究全景时间线

> 注：除本文（2026）外，其余工作的年份本文正文未给出，时间轴仅按论文引用的**先验 → 后继**关系排列位置。

```
经典几何/CoM/ZMP 约束重定向 [12–16]
        │  调约束、调几何，不看控制器
        ▼
GMR [4]（逐帧 IK，因果但 compliance-blind）· PyRoki [5] · OmniRetarget [6]
        │  离线整段 SQP：ROTO [7]（25.3 s/clip, 69.9 ms/frame）
        ▼
全身 RL 跟踪器 [1–3,8,17–27]（吸收部分 embodiment gap）
        │  ├─ 执行态监督：NMR [9], SMR [10], Exec-Distill [1,8]
        │  ├─ 与控制器协同训练：ReActor [11]（重训控制器，黑盒场景不可用）
        │  └─  differentiable world model：SuperMimic [33]（训练控制器本身）
        ▼
★ PhyRes（2026）─────────────────────────────► 下一步
   冻结 retargeter + 冻结 controller，只改「指令」           局限：
   + 世界模型零阶偏置重锚定 + 解耦自碰撞阶段            单一人形 / 单腿任务为主
                                                    最硬 clip 需 tether
                                                    需要某一个控制器的可微 WM
                                                    高动量失衡需 reactivity(跨步)
```

**本文局限（论文 §VI 自陈）**：硬件验证仅覆盖一个人形、以单腿任务为主；最难 clip（Bal. 2）两种方法单独都无法平衡，PhyRes 只能靠 tether；GMR 的硬件对比试验次数少（倒地后只跑一次以免损坏硬件）；多形态迁移与 live human-in-the-loop 遥操作仍为 future work；清除手臂穿胸可把 CoM 挪 1–3 mm，在 +20 ms 延迟下会把少数临界 clip 推过 0.5 cm 阈值；高动量 stumble / 空中扭转需要 reactive stepping，姿态残差给不了；长编排仍有跨 seed 方差。

---

## 1 · 核心架构 / 方法总览

### 1.1 系统组件对比表

| 模块 | 参数 / 规模 | 输入 | 输出 | 训练 / 推理差异 |
|---|---|---|---|---|
| **Kinematic Base** `π₀`（冻结） | 3.93M，因果时空 Transformer，146k motion clips 预训练 | 14 关键点人体动作 `h_t=(p_t^h,q_t^h)`（SMPL-X / BVH / VR）+ 近期人/机器人历史 | `r_{0,t}=(φ_t^root, q_t^ref) ∈ ℝ³⁵`（6-D 根朝向 + 29 关节角，根平移由支撑脚接触重建） | 推理：因果逐帧，20 ms 预算内；训练：不更新（论文中始终 frozen） |
| **Balance head**（Stage 1，可学） | **104,348** 参数 | 一次 FK 得到 20-D yaw-invariant 特征 `φ_base,t`（连杆 CoM × 质量分数、整体 CoM、7-capsule 支撑脚 hull、XCoM）+ 归一化 31-D 支撑 margin 梯度 `Ĵ_base,t` + 8 帧历史 + 上一帧输出几何/移位/残差 | 残差 `r_ψ`（腿/腰、gated 手臂、骨盆 tilt 通道） | 推理：feedforward + 零初始化 feedback；训练：经世界模型 BPTT（960 步，batch 128，EMA 0.98，K=6 轮） |
| **Collision branch**（Stage 2，可学） | **58** 参数（`w^ff, w^fb ∈ [0.15,1.80]²⁹`，各 29） | 28 个碰撞 capsule、**332** 对非相邻对，逐对穿透深度 `d_p>0`、接触点、法向 | 阻尼 Gauss–Newton 步 `Δq_sc^GN(base)` / `(out)`，按增益缩放 | 推理：`O(P)` 闭式；训练：Stage 1 全冻结，只调增益 220 步（1.7 min）；无穿透帧精确输出 0 |
| **Safety filter**（不可学） | 常量 | 合并残差 | 通道 clip（腿/腰 ±14°，gated 臂 ±8°，骨盆 tilt ±7.5°）→ 29-DoF RMS 球 5° → 2 阶临界阻尼 ODE（f_c=4.5 Hz，100°/s）→ 关节限位 | 故障或帧超时（>20 ms）→ 残差目标归零，0.24 s 内衰减回 `π₀`；所有常量在训练池上一次设定，跨实验不变 |
| **Frozen controller** `π_track` | 50 Hz SuperMimic | 指令 `r̂` | 关节指令 | **推理与训练均不更新**（黑盒 RL 策略） |
| **Frozen world model** `F_W` | SuperMimic 的冻结动力学世界模型 | `r̂` | 6 个可观测 `y=[m_late,m_early,z_swing,z_st,v_slip,z_min]⊤`（扣掉 `b_k`） | 仅训练时用；MuJoCo `F_M` 提供真值做重锚定 |

### 1.2 关键机制

**⚡ Eureka Moment：正确的重定向目标是 `r*` —— 一个被 sag 反向预偏的"不合法"指令（`c_xy(r*) ≠ c_foot`），它既不能从运动学求解器读出，也不能从执行日志里模仿，只能在闭环里通过一个持续重锚定的世界模型反传找出来。**

三条支撑性观察（§III，论文自己测出来的因果链）：

1. **Compliance sag**：`e_ss(r) ≜ q*(r) − q_cmd(r) ≠ 0`，于是运动学居中的指令执行出 `≈ J_c e_ss` 的 CoM 偏置。实测：把 FK CoM 居中使 overhang 12.49 → 0.05 cm，MuJoCo 里仍剩 **7.76 cm**，脚滑翻倍以上。
2. **执行态监督模仿的是 `q*` 不是 `r*`**：Exec-Distill 把支撑脚趾抬起，Hard-33 上 stance-sole tilt 2.99° → **12.48°**，sole height span 0.68 → **3.29 cm**。
3. **未经校正的代理会"幻觉"低滑移**：`y_W(r) − y_M(r) = b_k + ε_k(r)`，`ε_k(r^(k))=0`。在 2,400 clip 训练池上去掉 `b_k` 后 CoM-margin MAE **0.83 → 0.09 cm**，之后漂移约线性（`L̂_ε ≈ 0.67` cm/deg）。不刷新 `b_k` 时优化器 exploit 代理：世界模型预测滑移比 Kinematic Base 低 **0.36 cm/s**，真 MuJoCo 滑移升到 **4.61 cm/s**（`|b_slip| = 5.59` cm/s）。XCoM 目标在 4 步 horizon 上把静态 CoM 敏感度放大 **7.9×**，故需要紧的局部信赖域。

### 1.3 信息流 ASCII 图

```
人体动作 h_t (14 关键点, 50 Hz)
        │
        ▼
[Kinematic Base π₀ : 3.93M 因果 Transformer, 冻结] ──► r_{0,t} ∈ ℝ³⁵
        │                                                    │
        │  一次解析 FK（连杆 CoM / 7-capsule 支撑 hull / XCoM / 31-D margin 梯度）
        │                                                    ▼
        │                                   20-D φ_base,t  +  Ĵ_base,t  + 8 帧历史
        │                                                    │
        │                              ┌─────────────────────┴────────────────────┐
        │                              ▼                                          ▼
        │                       Feedforward MLP                       Feedback MLP (零初始化)
        │                              └──────────► r_ψ (balance 残差) ◄────────────┘
        │                                                     │
        │                        ┌────────────────────────────┴─────────────┐
        │                        ▼                                          ▼
        │              Δq_sc^GN(base) ⊙ w^ff  +  Δq_sc^GN(out) ⊙ w^fb   (58 参数)
        │                        └──────────────┬─────────────────────────────┘
        ▼                                       ▼
   r̂ = r₀ ⊕ r_ψ  ──────────────► [Safety filter: clip → RMS 球 5° → ODE(4.5 Hz) → 限位]
                                                │  (故障/>20ms → 0.24s 衰减回 π₀)
                                                ▼
                                      [Frozen π_track, 50 Hz] ─► 机器人

训练闭环 (Stage 1)：r̂ ─► F_W(冻结世界模型) ─► ŷ_k = y_W − b_k ─► BPTT(160 步/轮, K=6 轮)
                              ▲                        │
                              └── 每轮先 GPU MuJoCo 重放 2400 clip：b_k = y_W(r^(k)) − y_M(r^(k))，并划分 B / S∖B / unsolved 三档信赖域
Stage 2：平衡头全冻结 ─► 只用 220 步调 58 个碰撞增益 (L_sc^332 + 1.5 L_CoM + 2.0 L_flat' + L_reg)
```

---

## 2 · 数学核心

📌 **Napkin Formula**：
> **平衡指令 = 运动学平衡指令 − （执行态相对指令的 sag）在 CoM 空间里的反向投影**：`r* ≈ r_kin − J̃† J_c e_ss(r_kin)`。学到的残差不是"更自然的姿态"，而是"sag 的逆"。

### 2.1 目标（论文 §II-B 的问题陈述）

给定残差增广指令 `r̂ ≜ r₀ ⊕ r_ψ`，优化 `ψ` 使闭环的 balance error、foot slip、stance-sole tilt、self-collision 最小，同时约束

```
D_human(r̂) ≤ B_h   （人体末端 EE 漂移上限）
D_smooth(r̂) ≤ B_s  （指令粗糙度上限）
```

即：**不能为了平衡把人形动作改得不像人**——这就是 PhyRes 与 Classical CoM-IK 的分水岭。

### 2.2 公式一：预补偿指令的存在性（Eq. 1）

```
稳态 sag：        e_ss(r) ≜ q*(r) − q_cmd(r) ≠ 0
运动学居中：      c_xy(r_kin) = c_foot
执行态 CoM：      c_xy(q*(r_kin)) ≈ c_xy(r_kin) + J_c e_ss(r_kin)
                              ≈ c_foot + J_c e_ss(r_kin)          （偏出去了）

要居中执行态：    r* ≈ r_kin − J̃† J_c e_ss(r_kin),   J̃ ≜ J_c · ∂q*/∂r
```

| 变量 | 含义 |
|---|---|
| `r` | 指令（ℝ³⁵：6-D 根朝向 + 29 关节角） |
| `q*(r)` | 闭环执行态（黑盒 RL 策略的输出，无闭式） |
| `e_ss(r)` | 稳态 sag（指令 → 执行态的偏差） |
| `J_c = ∂c_xy/∂q` | CoM 雅可比（x-y 平面） |
| `J̃` | **闭环**灵敏度：`J_c` 再乘执行态对指令的雅可比 `∂q*/∂r` |
| `J̃†` | 伪逆 |

**直觉与两个后果**：(a) `∂q*/∂r ≠ I`，所以预偏量比"直接用 sag 补偿"更大，且依赖接触状态；(b) 因为 `e_ss ≠ 0`，**`c_xy(r*) ≠ c_foot`——正确的指令在运动学上必然是不平衡的**，这直接否掉了"读运动学求解器"这条路，也只能靠闭环找出。论文明确指出：`π_track` 是黑盒 RL 策略不是 PD 环，`q*(r)` 没有闭式，教科书式重力前馈不可用。

### 2.3 公式二：解析支撑 margin 梯度（Eq. 2，给 MLP 当特征）

```
∂c/∂q_j   = a_j × Σ_n D_{j,n} (m_n/M) (c_n − p_j)
∂p_v/∂q_j = α_j · a_j × (p_v − p_j)
∂n_in/∂q_j = α_j ( a_j × [n_inᵀ, 0]ᵀ )_xy
```

`p_j` 关节原点、`a_j` 世界轴、`D_{j,n}` 后代掩码、`m_n/M` 连杆质量分数、`p_v` 最近 hull 顶点、`n_in` 内法向、`α_j` 支撑祖先指示。汇总成 `g_31 = ∂m_st/∂(q, θ_pelvis^roll/pitch)`（29 关节 + 骨盆 roll/pitch）。**它在 CoM 安全位于脚内（`m_st,t ≥ 2 cm`）时归一化方向 `Ĵ_base,t` 淡出到 0** —— 即"没事就不改"，这是保住日常动作的关键设计。

### 2.4 公式三：解耦自碰撞（Eq. 3）

```
J_{p,j} = (D_{j,A} − D_{j,B}) n̂_pᵀ ( a_j × (x_p − p_j) )
Δq_sc^GN = Σ_{d_p>0} d_p ( ‖J_p‖₂² + λ )⁻¹ J_p
```

对每一对穿透 pair 独立累加（`O(P)`），再乘学到的 58 个增益：
`ũ_t = ũ_bal,t + w^ff ⊙ Δq_sc^GN(base) + w^fb ⊙ Δq_sc^GN(out)`。**无穿透帧输出精确为 0**（不污染平衡）。

### 2.5 公式四：世界模型零阶偏置重锚定（Eq. 4）

```
b_k      = y_W(r^(k)) − y_M(r^(k))
ŷ_k(r_ψ) = y_W(r_ψ) − b_k
```

滑移与穿透取单侧：`[ŷ_{k,slip}]₊`、`[−ŷ_{k,z_min}]₊`。**含义**：每轮把代理模型在锚点处的**系统性偏置整段减掉**，只保留局部梯度；同一个 MuJoCo rollout 顺便把 clip 分成 budget-solved `ℬ` / balance-only `S∖ℬ` / unsolved 三档，定义分层信赖域：

```
L_prox^(k) = λ_prox^(k) · E_i[ w_i ‖(r_ψ − r^(k)) / σ_r‖² ],  w_i = 3.5 / 2.0 / 0.8,  σ_r = 0.035 rad
```

**直觉**：已经解决的 clip 锚住不动（w=3.5），没解决的留自由度（w=0.8），临界 clip 多采样。

---

## 3 · 带数字走一遍（**玩具设定**，非论文数据）

> 除标注"论文实测"之外，下面的数值是为了把 Eq. (1) 的机器算给读者看而自造的玩具值。

**设定**：单腿站立，CoM 高 `c_z = 0.90 m` → 时间常数 `τ = √(c_z/g) = √(0.90/9.81) ≈ 0.303 s`；支撑脚 hull 在 x 方向半宽 6 cm。

**Step 1 — 运动学居中**
`r_kin` 满足 `c_xy(r_kin) = 0`（脚心）。论文实测：FK CoM overhang 由 12.49 → 0.05 cm。

**Step 2 — 控制器 sag**
假设 3 个关节稳态 sag 合计产生 `J_c e_ss = [0.0776, 0] m`（量级取论文实测的 7.76 cm）。则执行态

```
c_xy(q*(r_kin)) ≈ 0 + 0.0776 m = 7.76 cm   > 0.5 cm（strict pass 阈值）
```

**Step 3 — 补偿量**
若天真地按 `J_c` 反推，需 `c_xy(r_kin)` 偏到 `−7.76 cm`。但 `J̃ = J_c ∂q*/∂r`：假设 ∂q*/∂r 只实现命令的 90%（柔顺 + 延迟），则

```
偏置 = − (1 / 0.9) × 7.76 cm ≈ −8.6 cm
```

——即指令的 CoM 要被故意推到支撑脚外 8.6 cm，"几何上站不稳"。这正是 `r*` 不可由运动学求解器给出的原因。

**Step 4 — 为什么需要紧信赖域与 XCoM 谨慎**
若某次残差更新让执行态获得 `v_com = 0.20 m/s`，则 XCoM

```
ξ = c_xy + τ · v_com = 7.76 cm + 0.303 s × 20 cm/s ≈ 13.8 cm
```

4 步 horizon = 0.08 s 内静态 CoM 的影响被 XCoM 放大——论文实测该放大系数为 **7.9×**，所以 `σ_r = 0.035 rad` 这种小信赖域是必需的，而非保守。

**Step 5 — 代理模型会计**
第 k 轮锚点 `r^(k)` 处，世界模型说 `y_W,slip = 4.25 cm/s`，MuJoCo 说 `y_M,slip = 9.84 cm/s` → `b_k = −5.59 cm/s`（论文实测 `|b_slip| = 5.59`）。若不减 `b_k`，优化器会朝"代理显示滑移下降"的方向走，实际上把真滑移推到 4.61 cm/s。减去 `b_k` 后梯度方向才有意义。

---

## 4 · 工程视角

**论文明确报告的（可直接引用）**：

| 项 | 数值 |
|---|---|
| 控制/重定向频率 | `f_s = 50 Hz`（`Δt = 0.02 s`）；摘要称流式 **>100 Hz on a CPU** |
| 推理延迟（8 线程桌面 CPU，eager PyTorch） | **9.3 ms P50**（Kinematic Base 5.0 ms + 残差 4.3 ms） |
| 推理延迟（单线程） | **16.5 ms**（仍在 20 ms 预算内） |
| 安全超时阈值 | 帧超时 **>20 ms** → 残差目标归零，**0.24 s** 内衰减回 `π₀` |
| 安全回退触发次数 | 评估 **>85k** 帧内 **0 次** |
| 残差参数量 | Balance head **104,348**；Collision gains **58**；共 **+104.4k**（无 SC 版 +104.3k） |
| 前端参数量 | Kinematic Base **3.93M**（预训练于 **146k** motion clips） |
| 训练开销 | Stage 1 **33.0 min**（1× RTX 4090），其中每次 MuJoCo refresh **3.6 min**；K=1 变体 **16.6 min**，K=6 变体 **34.8 min**；Stage 2 **1.7 min**（220 步） |
| 训练配置 | K=6 轮 × 160 BPTT 步 = **960 步**，batch **128**，EMA **0.98**，训练池 **2,400** clip（来自 **333** actors） |
| 离线对比 | ROTO 离线 SQP **25.3 s/clip**（**69.9 ms/frame**）；PhyRes 流式每帧快 **7.5×** |
| 自碰撞计算量 | **28** capsule / **332** 对非相邻对，`O(P)` 闭式 |

**论文未报告**：显存占用（VRAM）、GPU 推理吞吐/FPS、Jetson 等嵌入式板卡的延迟与功耗、模型导出（ONNX/TensorRT）后的延迟、单线程 CPU 型号细节（只写"8-thread desktop CPU"）。→ 这些格子写「论文未报告」，不要填估算。

**部署 trade-off（由论文数字导出的工程判断）**：

- **4.3 ms 残差成本换来的裕度已经很薄**：单线程 16.5 ms 距 20 ms 超时只剩 3.5 ms。任何"再加特征 / 更多碰撞对 / 更重 MLP"的改动，都会把系统推向触发 fallback 的边缘；而 fallback 等价于退化成 Kinematic Base——论文中它在 Hard-33 上 **0/33** 通过。
- **训练时间预算主要花在 MuJoCo 重锚定而不是梯度**：33.0 min 中有 6 × 3.6 = 21.6 min 是重放。K 是"精度换时间"的显式旋钮（K=1 16.6 min / K=6 34.8 min），但论文显示 K=3 的 Dual budget pass 最高（11/33），K=6 反而 8/33——即**不是越刷新越好**，Stage 2 的手臂间隙会在 0.5 cm 阈值附近搬动 2–3 个临界 clip（1–3 mm）。
- **闭环依赖可微世界模型**：训练要求存在 `F_W`（论文用冻结的 SuperMimic 世界模型）。换控制器/换机器人且没有现成 `F_W` 时，训练路径断掉，只剩论文中明显更差的 No-WM 形态。
- **参数分布有强物理可解释性**：学到的增益中腰部 feedforward 被压低（均值 **0.35**）以稳住 CoM，较轻的手臂/腿增益被放大（**1.35–1.68**）做快速清除——可直接当"这就是在学 sag 逆"的定性证据来看。

---

## 5 · 数据与评测

### 5.1 数据组成（逐字来自正文）

| 项 | 内容 |
|---|---|
| 预训练前端 | Kinematic Base 在 **146k motion clips** 上预训练 |
| 残差训练池 | **2,400** stratified single-leg clips，来自 **333** training actors，与所有 **87** held-out actors 不相交 |
| 评测协议 | 全方法共享**锁定的、actor-disjoint 的 MuJoCo 协议，摩擦系数 `μ = 0.8`** |
| 套件 1 | **Unseen Hard-33 (+2 Ret.)**：33 个高难度单腿 clip + 2 个 retention clip，来自 5 个 held-out actors；冻结 Kinematic Base 一条都过不了 |
| 套件 2 | **Ordinary-40**：40 个"walk, turn, idle, and reach" clip，11 actors |
| 套件 3 | **Perturbations（33×3）**：`μ = 0.45`、CoM shift、encoder bias |
| 套件 4 | **Controller B**：未见控制器，**900 ms lookahead** |
| 套件 5 | **External BVH**：未见过的 **115.8 s** 编排 |
| 套件 6 | **External-182**：182 条 SMPL rollout（91 recordings + 其镜像，**80** unseen actors，**60,476** frames） |
| 跨数据集 | **AMASS-100**（10 subsets，exclude SOMA，**36.4k** frames）、**LAFAN1-60**（60 upright 8 s clips） |
| 跨控制器 | **RGMT**（cross-attention）、**SONIC**（GR00T encoder）、**HoloMotion**（KV-cache MoE Transformer） |
| 硬件 | 物理 **29-DoF** 人形，未见的 **RGMT** 与 **SONIC**，相同 PD 增益，**18** trials（17 条有遥测 + 1 条无 tether 的 Bal.2 = 18），50 Hz telemetry |
| 统计 | 预注册 seed **2026** + 3-seed（2026–2028）`μ±σ`；paired Wilcoxon；10,000-resample bootstrap CI，按 recording 与 actor 聚类；Hard-33 二元计数用 McNemar |

### 5.2 指标定义（讲条件）

- **Strict pass**：完成（completion）+ **&lt; 0.5 cm** overhang + **≥ 50 %** inside-support time。
- **Budget pass**：在 strict 之外，滑移、穿透、human EE 相对 Kinematic Base 都设上限。
- **Dual**：标称**和** +20 ms 延迟下都要过。
- 基线口径：所有 retargeter（除离线 ROTO）**因果流式、零未来人体帧**；多帧控制器（SuperMimic / SONIC / HoloMotion **200 ms** lookahead，RGMT ±200 ms，Controller B 900 ms）对所有方法读取**相同的缓冲窗口**。

### 5.3 核心数字（Table I，五套件）

| Method | Hard-33 Nom / Dual | Over (cm)↓ | In / Slip (%/cm/s) | HumEE (cm)↓ | WalkSl (cm/s)↓ | Ordinary-40 S/B·Ov | Ctrl B Over | Ext-BVH In / Slip |
|---|---|---|---|---|---|---|---|---|
| GMR (Vanilla IK) | 1/1·1/1 | 9.56 | 3.6 / 4.59 | 3.75 | 24.99 | 1/—·13.15 | 5.20 | 29.5 / 2.72 |
| ROTO (Offline SQP) | 8/4·7/4 | 4.37 | 19.1 / 1.25 | 6.16 | 12.69 | 1/—·5.73 | — | — |
| Kinematic Base | 0/0·0/0 | 7.64 | 1.5 / 2.98 | 5.53 | 16.02 | 0/0·8.45 | 10.64 | 6.5 / 4.30 |
| Exec-Distill | 13/6·12/6 | 3.11 | 43.0 / 3.79 | 6.05 | 19.64 | 8/3·4.38 | 6.42 | 9.8 / 2.17 |
| Classical CoM-IK | 15/0·14/0 | 1.15 | 48.0 / 11.14 | 14.52 (2f) | 20.28 | 7/0·3.01 | — | — |
| No-WM | 17/9·16/5 | 1.11 | 46.8 / 4.96 | 5.52 | 12.48 | 8/6·3.39 | 3.41 | 31.7 / 6.17 |
| PhyRes w/o SC | 16/9·16/9 | 1.66* | 47.3 / 2.26 | 5.30 | 10.92 | 7/6·3.91 | 4.78 | 25.9 / 2.56 |
| **PhyRes (Ours)** | **16/10·14/8** | **1.70\*** | **47.4 / 2.52** | **5.30** | **10.11** | **7/6·3.98** | **4.78** | **25.9 / 2.56** |
| PhyRes (3-seed) | 15.3/10.0·14.7/9.3 | 2.16±.41 | 45.4 / 2.88 | 5.28±.14 | 11.5±2.2 | 6.3/5.3·4.48 | 6.54±1.5 | 18.7±6.9 |

其它确证性数字（正文）：PhyRes 把 GMR 的 walking slip 降低 **59.5%**，严重自碰撞（>1 cm 帧）降低 **52×**（Hard-33：9 vs 469）到 **680×**（Ordinary-40：2 vs 1,361）；相对 Exec-Distill：Hard-33 二元计数不显著（`N=33`，McNemar `p = 0.388 / 0.453`），但连续 actor-clustered 指标改善——overhang 低 **45.3%**、joint edits 小 **55.4%**、日常手臂 edits `0.36°` vs `4.10°`、walking slip 低 **48.5%**。No-WM 静态 overhang 最低但靠过度编辑关节（**+57.5%**）；世界模型的收益在鲁棒性：Dual budget pass 5 → 8，Hard-33 slip 2.52 vs 4.96 cm/s，External BVH slip 2.4×（2.56 vs 6.17）。

**重锚定实验（H2，Fig. 3a，固定 960 BPTT 步，只变 K）**：K=1（16.6 min）→ `|b_slip| 5.59`、真训练滑移 4.61 cm/s；单调下降到 K=6（3.92 / 2.95 cm/s，34.8 min）；Hard-33 inside-support **37.9% → 47.4%**，Hard-33 slip −35%（3.46 → 2.24），日常 walking slip −29.3%（14.29 → 10.11），Controller B slip −39.2%。Dual budget pass K=3 峰值 **11/33**，K=6 为 **8/33**。逐轮分析：overhang 第一轮就下降；slip 先**冲高 54%**（因为 r₁ 轮在任何 refresh 之前），之后随重锚定下降。

**架构消融（Table II）**：Unfrozen Base（微调骨干）**6/33**——开环运动学正则会吸收 **75%–81%** 的梯度投影，接触雅可比方差（[34]）污染物理信号；+ODE & Tilt → 14/11；+CL Geo & Jac → 15/10；+FF–FB & Contact Reg. → **16/9**（sole tilt/span 3.40°/0.70 cm，对比 Exec-Distill 的 12.48°/3.29 cm）；Joint-SC（共享 MLP）→ 15/9 且 walking slip 恶化到 14.47 cm/s，因为碰撞梯度比平衡梯度小 **10×**（`‖∇sc‖=0.29` vs `‖∇mlp‖=2.95`）；解耦后严重自碰撞 **−99.3%**。

**External-182（Table III）**：PhyRes 完成 182/182（三 seed 一致），1-leg over 7.98 cm、In 15.3%、Slip 6.38、HumEE 5.38、SC 0.30% / 18 frames；GMR 181（1 fall）/14.25/1.9/8.39/3.76/2.89%/1,011；ROTO 181/9.36/9.8/6.91/6.45/0.40%/15；Kinematic Base 182/13.36/3.6/7.88/5.81/2.38%/1,095。配对检验（91 recordings / 80 actors）：对 GMR overhang `−6.24`，CI `[−7.36,−5.15]`，`p<0.001`；对 Exec-Distill overhang `−3.48`，`p<0.001`；对 ROTO overhang `−1.24`，`p=0.003`。相对 GMR 的**原始运动学 EE 有适度代价**（`+1.62` cm，`p<0.001`）——论文未掩饰这一点。

**零样本迁移（Table IV）**：三控制器 1,095 rollouts 上把 Hard-33 strict pass 放大 **3.5×–8×**（RGMT 4/33、SONIC 7/33、HoloMotion 8/33），单腿 overhang 降 **32%–57%**；AMASS-100 + LAFAN1-60（2,960 rollouts）上在全部 **8/8** dataset–controller 单元里因果方法中单腿 overhang 排名第一，相对 GMR 减少严重自碰撞约 **190×**；Exec-Distill 在 LAFAN1-60 上每个控制器都掉到 Kinematic Base 之下。**为什么能迁移**：从 SuperMimic（观测完整根位置）换到 root-position-free 控制器（SONIC、RGMT），所有方法绝对 overhang 都上升（含 model-free GMR），但 PhyRes 相对 Kinematic Base 的增益几乎控制器不变（AMASS-100 `−3.4` 到 `−4.3` cm；Hard-33 `−6.2` 到 `−7.9` cm）——与 Obs. 1 一致：四个控制器共享同一机器人模型与相同关节级 PD 增益，sag 主要由质量分布和关节柔性决定。

**硬件（Table V，18 trials）**：RGMT Kick（Free）overhang `4.68±.19` vs GMR `8.51±.37`、hold `2.10` vs `1.32` s、`τ_RMS 7.34±.10` vs `8.39±.34`、`ω_max 1.77` vs `3.93`；综合为 overhang **−45%**、单腿保持时间 **+59%**、力矩 RMS **−12.5%**、峰值躯干角速度减半。SONIC Balance 1：GMR（Teth.）**0/1 fall**，PhyRes **7/7**（3/3 tether + **4/4 untethered**），tether 与 untethered 的 overhang 轨迹一致（0–2 cm），故判断为自持平衡而非绑带辅助。SONIC Balance 2（更硬）：GMR 立即崩，PhyRes 仅 **2/2 有 tether**（11.07 vs 15.70 cm），**untethered 在 238/307 帧失衡**——作者明确不把 Bal. 2 计入自持平衡证据。

---

## 6 · 能力与失败模式

### 能做

- **在指令空间做"闭环逆补偿"**：不重训 retargeter、不重训控制器（论文明确 ReActor 路线在黑盒控制器场景不可用）。
- **平衡 / 接触 / 自碰撞三目标同时不 trade-off**（H1）：vs Exec-Distill overhang 更低且 stance sole tilt/height span 更低（3.40°/0.70 cm 级 vs 12.48°/3.29 cm）；vs No-WM 鲁棒性更好（Dual budget 8 vs 5）。
- **因果流式、CPU 实时**：零未来人体帧，9.3 ms P50 / >100 Hz；离线 ROTO 25.3 s/clip 不可流式，PhyRes 每帧快 7.5×且 Hard-33 pass 翻倍（16/10 vs 8/4）。
- **跨控制器 / 跨数据集 / 真机零样本**：4 个控制器（SuperMimic + RGMT/SONIC/HoloMotion），2 个公开数据集，1 台物理人形，18 trials。
- **保风格**：手臂反平衡只在严重失衡时通过 `C¹` Hermite gate 启用（`s = clip((d_over − 7.5 cm)/5.5 cm, 0, 1)`，`g_arm = s²(3−2s)`），日常手势不动；`L_zero` 让普通动作上残差趋零。
- **增益可解释、可审计**：安全 filter 有硬通道限幅 + RMS 球 + ODE 光滑 + 超时退化路径。

### 不能做

1. **反应性跨步 / 空中姿态恢复**：论文自陈"High-momentum stumbles and airborne twists require reactive stepping, which a pose residual cannot provide"。姿态残差改的是姿态，不能改接触序列。
2. **单独完成最硬的平衡 clip**：Bal. 2 untethered PhyRes 在 238/307 帧失衡；GMR 抬起腿后很快倒。
3. **不依赖世界模型的训练**：No-WM 只靠静态几何，over-edit 关节 **+57.5%**，Hard-33 slip 4.96 vs 2.52 cm/s，Dual budget 5 vs 8，External BVH slip 6.17 vs 2.56 cm/s。
4. **跨形态**：论文自陈 multi-morphology transfer 是 future work，本机只有一台 29-DoF。
5. **不牺牲任何运动学 EE**：相对 GMR 的 raw kinematic EE 有 `+1.62` cm 的显著代价（External-182），作者把 `L_EE` 当预算约束而非零目标。
6. **跨 seed 完全稳定**：表 I 3-seed `Over = 2.16±.41`、Ordinary-40 `6.3/5.3·4.48`、Ctrl B `6.54±1.5`；长编排仍有方差（§VI）。

### 隐含假设 (Hidden Assumptions)

1. **sag 可近似为"准静态 + 指令空间残差可修"**：Eq. (1) 建立在 `r ↦ q*(r)` 局部可微、稳态 sag `e_ss ≠ 0` 的准静态单腿站立上。一旦动力学主导（高动量 stumble、空中扭转），这个隐式平衡假设失效——正好对上"需要 reactive stepping"的限制。
2. **控制器共享同一机器人模型与相同关节级 PD 增益**：这是论文自己给出的迁移性论证（"sag is set largely by this shared mass distribution and joint compliance rather than by the high-level policy"）。若换到 PD 增益不同的机器人或不同液压/串联弹性执行器，迁移论证的前提就不成立。
3. **世界模型误差 = 零阶偏置 + 在工作点处为零的局部漂移**：`y_W − y_M = b_k + ε_k(r)`，`ε_k(r^(k)) = 0`。这意味着每轮只能信任锚点附近很小范围（`L̂_ε ≈ 0.67` cm/deg），也意味着 `b_k` 在轮内**不准变**——rotation/接触状态剧烈切换的 clip 会破坏该假设。
4. **训练分布以单腿 clip 为核**（2,400 条 stratified single-leg）：日常动作的"不做坏事"靠 `L_zero` 与 `Ĵ` 的淡出机制维持，而不是靠正样本覆盖。若你的目标动作分布远离单腿，这个先验偏斜需要重新审视。
5. **支撑多边形可用 7-capsule 解析 hull 近似**：自碰撞用 28 capsule / 332 对复现 MuJoCo 穿透深度"exactly"，但脚支撑面是 7-capsule 解析几何，与实际 mesh 支撑面存在偏差，边缘接触（脚尖、脚跟）尤甚。
6. **评测阈值是二值化的、毫米级敏感**：strict pass 用 0.5 cm overhang + ≥50% inside-support；论文自己记录 Stage 2 清手臂穿胸会挪 CoM 1–3 mm 从而翻 2–3 个临界 clip。任何 mm 级扰动（+20 ms 延迟、扰动套件）都会改变 pass 计数——这类计数不能外推到"系统的平均安全裕度"。
7. **指令通道限幅对"故意偏置"是硬约束**：所有预补偿必须落在 ±14°/±8°/±7.5° 通道与 5° RMS 球内；这暗示论文认定的 `r*` 幅度在此范围内（否则会被 filter 截掉，学到的残差就"失效"）。

---

## 7 · 与相关工作对比

| 工作 | 回归目标 | 控制器 | 因果 / 流式 | 黑盒控制器可用？ | 主要短板（论文口径） |
|---|---|---|---|---|---|
| 经典几何/CoM/ZMP 重定向 [12–16] | 运动学姿态 + 硬约束 | 无 | 是 | — | 忽视控制器柔顺 |
| **GMR [4]** | `r_kin`（逐帧 IK） | 无 | **是**（零未来帧） | — | compliance-blind；Hard-33 **1/33**，walking slip **24.99 cm/s**，>1 cm 自碰撞 **469** 帧 |
| **PyRoki [5] / OmniRetarget [6]** | 几何/接触可行性 | 无 | 离线整段（PyRoki） | — | 同样忽视柔顺；优化离线 |
| **ROTO [7]**（offline SQP） | 几何可行 + 整段优化 | 无 | **否**（25.3 s/clip，69.9 ms/frame） | — | 忽视柔顺；流式场景不可用；仅 SMPL-X（LAFAN1-60 BVH 上 N/A） |
| **NMR [9] / SMR [10]** | 执行态（RL rollout 存活态） | 需训练 | 是 | 部分 | 模仿执行态 `q*`，把 lag 喂回指令流 |
| **Exec-Distill [1,8]** | `q*`（执行态蒸馏） | 需训练 | 是 | 是 | 抬脚趾、倾脚掌：sole tilt **2.99° → 12.48°**，height span **0.68 → 3.29 cm**；Hard-33 overhang **3.11 cm**、In **43.0%**、slip **3.79**；L AFAN1-60 上掉到 Kinematic Base 之下 |
| **ReActor [11]** | 指令与控制器协同 | **重训控制器** | — | **否** | 黑盒策略场景根本不可用 |
| **SuperMimic [33]** | 训练控制器本身（经 world model） | 训练 | — | — | 与 PhyRes 正交：PhyRes 冻结 controller + world model，只优化上游残差 |
| **Classical CoM-IK**（零学习，Eq.2 雅可比直用） | 解析 CoM 修正 | 无学习 | 是 | 是 | 静态 overhang 低（**1.15**）但 budget pass **0/33**，slip **11.14 cm/s**，Ordinary-40 与 External-182 上各有 **falls** |
| **No-WM**（同残差、无动力学） | 静态几何 | 需训练 | 是 | 是 | 最低静态 overhang（1.11）但 over-edit **+57.5%**，Dual budget 5 vs 8 |
| **PhyRes（本文）** | **`r*`（预补偿指令）** | **冻结、黑盒** | **是**（>100 Hz CPU） | **是** | 需一个控制器的可微世界模型来训练；无 reactive stepping；单一人形验证 |

**面试 Tip（被问到怎么答）**：
> 问："它跟 execution-supervised retargeting（Exec-Distill/NMR/SMR）到底差在哪，不是都在用 RL 的执行结果吗？"
> 答："差在**监督信号落在哪个空间**。Execution supervision 的标签是**执行态 `q*`**，把'机器人最后停在哪'当成要回归的目标——但 `q*` 已经 sagged + delayed，模仿它等于把 lag 编进指令流，论文实测它把支撑脚掌从 2.99° 倾到 12.48°。PhyRes 的标签是**指令 `r*`**，即'经过 sag 才平衡的那条命令'；`r*` 在运动学上必然不平衡（`c_xy(r*) ≠ c_foot`），所以只能通过**闭环 + 世界模型反传**求，不能从任何日志里读出来。而且它把 retargeter 和 controller 都冻结，只加 104k 参数——ReActor 那条路要重训控制器，黑盒部署时用不了。"

---

## 8 · GitHub-validated pitfalls（atlas 联动，2026-12-21）

**repo 信号如实注明**：本文（arXiv 全文）**未出现任何 `github.com` 链接**；论文只给了一个 project page 纯文本地址 `jkyovo.github.io/PhyRes`（非可点击 repo 超链接，且论文注明"This work has been submitted to the IEEE for possible publication"）。因此**没有官方 repo 可交叉验证，也不存在可引用的 issue 编号 / commit / 日期**。以下 4 条 pitfall **全部由 §6 失败模式 + 论文自陈的方法约束推导**，未经 issue 流验证。

1. **没有目标控制器的可微世界模型，训练链路直接断掉。**
   推导依据：方法约束 `F_W` 是 Stage 1 的必要组件（"a frozen 50 Hz SuperMimic controller π_track and its frozen dynamics world model F_W close the loop"）；失败模式见 §6「不依赖世界模型的训练」——只能退回 No-WM，而 No-WM 在论文里 Dual budget pass 5 vs 8、Hard-33 slip 4.96 vs 2.52 cm/s、External BVH slip 6.17 vs 2.56 cm/s、关节过度编辑 +57.5%。→ 换到没有现成世界模型的自研控制器时，先解决"代理模型从哪来"，再谈残差。

2. **按常规端到端方式训世界模型（不做周期性 MuJoCo 重锚定）会复现"代理变好、真机变差"。**
   推导依据：Obs. 3 的偏置分解 `y_W − y_M = b_k + ε_k`（论文实测 `|b_slip| = 5.59` cm/s、真滑移升到 4.61 cm/s、K=1 时 16.6 min 就"训完"）＋固定预算下 K 的单调效应（K=6：`|b_slip|` 3.92、真滑移 2.95 cm/s）＋逐轮分析"slip 先冲高 54% 因为 r₁ 轮在任何 refresh 之前"。→ 工程上必须实现 `b_k = y_W(r^(k)) − y_M(r^(k))` 的每 clip 零阶扣除**和**每 160 步一次 GPU MuJoCo 重放（每次 +3.6 min），并且不要把"训练曲线变好"当作验收信号。

3. **把自碰撞塞进平衡 MLP 一起训，会同时毁掉平衡和自碰撞。**
   推导依据：梯度量级不平衡（`‖∇sc‖ = 0.29` vs `‖∇mlp‖ = 2.95`，10×）→ Joint-SC 消融 Hard-33 15/9、walking slip 14.47 cm/s（对比解耦版 16/10、10.11 cm/s）。→ 必须解耦成第二阶段的 58 个 gain，且第二阶段冻结全部 Stage-1 权重（论文 220 步、1.7 min）。代价：清手臂穿胸可挪 CoM 1–3 mm，在 +20 ms 延迟下会翻 2–3 个临界 clip（K=3 → K=6 时 Dual budget 由 11 降到 8）——这属于**已知的、必须接受的预算权衡**，不是可以靠调参消掉的 bug。

4. **微调 retargeter 骨干是死路；残差必须挂在冻结先验上。**
   推导依据：Unfrozen Base 只到 6/33，因为开环运动学正则吸收 **75%–81%** 的梯度投影，接触雅可比方差污染物理信号；而冻结先验 + 残差的序列消融（+ODE & Tilt 14/11 → +CL Geo & Jac 15/10 → +FF–FB & Contact Reg. 16/9）证实增益来自残差结构与帧内反馈，不是来自更大容量。→ 若你认为"3.93M 骨干微调一下就好"，会卡在 6/33。

5. **（延迟预算类）安全 filter 的 20 ms 超时是硬悬崖，fallback 等价于退化成 0/33 的基线。**
   推导依据：方法约束"On any fault or frame overrun (>20 ms) the residual target is set to zero and decays to π₀ within 0.24 s"＋§4 的实测延迟（8 线程 9.3 ms P50、**单线程 16.5 ms**）＋Kinematic Base 在 Hard-33 上 **0/33**。→ 单线程 CPU 只剩 3.5 ms 余量；任何加特征、加碰撞对、换 eager→脚本化以外的重实现，都要重新验证 P99 而不是 P50（P50 是论文报告的唯一分位口径）。

---

[← Back to Humanoid Motion Retargeting README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文（截断版）· 未在真机复现的数字标 `UNVERIFIED`（本笔记所有数值均逐字取自正文 §I–§VI 与 Table I–V；§4 中论文未报告的 VRAM / GPU FPS / 嵌入式延迟一律写「论文未报告」，§3 玩具例子的 8.6 cm / 13.8 cm 等为自造示范值，已就地标注）。

[//]: # "<!-- source: https://arxiv.org/abs/2612.30626 -->"
