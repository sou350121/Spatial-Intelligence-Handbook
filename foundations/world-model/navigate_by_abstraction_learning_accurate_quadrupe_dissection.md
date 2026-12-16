[//]: # "<!-- ontology-5axis
problem: navigation
representation: n/a
sensor: multi-modal
paradigm: hybrid
time: filter-streaming
ref: ../../cheat-sheet/ontology.md §5
-->"

# Navigate By Abstraction：在崎岖地形上学习精确的四足导航 (Navigate By Abstraction: Learning Accurate Quadruped Navigation on Rough Terrain)

> **发布时间**：2026 年 12 月（arXiv:2612.19473）
> **论文 / 模型名**：Navigate By Abstraction（NBA）
> **核心定位**：给出一个**地形条件化、整身（base + 关节）的“可学习抽象”**，替代“假设按指令运动 + 固定几何体”的规划器内部模型，让**标准 planner 无需改动**就能在崎岖且高度受限的空间里精确导航；并提出一个**以预训练基础模型为条件的 hypernetwork**，可在几次采样甚至零样本下为新 locomotion policy 生成该抽象。

现有四足导航把“机器人如何运动”与“机器人占据多大空间”都用粗糙假设代替（指令即运动、固定 bounding box），在开阔地没问题，但在窄空间里，地形引起的路径偏差和腿部构型会让系统**要么过于保守，要么直接发生碰撞**。NBA 把“机器人如何运动”和“机器人占据多大空间”都建模为**地形条件化的整身预测**，并用**学习到的余量**取代手调安全裕度——初步仿真中位置预测误差降低 32%、碰撞率降低 55%、导航分数提高 16%（相对最强基线 FDM）。

---

## X-Ray 开场

四足机器人在崎岖地形上导航时，真实运动并不等于发给 locomotion policy 的速度指令（不同接触条件导致强非线性偏差），而机器人的实际形状随躯干姿态和腿部构型不断变化；这两点在开阔地可以忽略，在窄空间就是碰撞来源。NBA 的做法是：用一个**带地形输入的循环图神经网络**自回归预测未来的 3D 基座位姿 + 关节角，再通过正向运动学（FK）把这些预测摆成 N 个几何基元（基座盒子、头球体、腿 capsule），并用一个 **selector head** 只对“离障碍最近的几个基元”做高精度碰撞检查，用 **clearance head**（分位数回归 + conformal 校准）给出自适应安全余量，用 **contact head** 作为执行前的安全过滤，用 **recovery head** 在机器人卡住时生成脱困指令。对 spatial AI 研究者而言，它的价值在于**把“embodiment abstraction”本身变成一个可学习、可跨 policy 迁移的模块**，而不是再造一个 planner。

---

## 📍 研究全景时间线

```
四足导航中的"抽象"演进（本文引用关系）
──────────────────────────────────────────────────────────────

 运动抽象                                      形状抽象
   │                                            │
   │  [3] 运动学模型：假设指令被理想跟踪            │  [8,9] 基座锚定的固定包围盒
   │  [4] 学习 traversability 代价(评分地形,       │        (忽略躯干姿态/腿构型)
   │      不预测运动)                              │
   │  [5,6] 学习动力学模型：仅平地、无地形输入      │  [10] locomotion policy 能过窄地形,
   │  [7] FDM: perceptive forward dynamics         │        但不给 planner 显式形状模型
   │        model → 只预测 SE(2) 基座位姿,          │  [11] whole-body planner: 精度高但
   │        学 failure risk 而非显式碰撞检查,        │        计算贵, 只能短 horizon
   │        固定 horizon/粗时间步                   │  [12] Kulkarni: 仅用本体感受预测
   │                                              │        关节角 → 仅限平地
   ▼                                              ▼
 ┌──────────────────────────────────────────────────────────┐
 │  ★ NBA (2026.12) —— 把两者合并成一个地形条件化整身抽象      │
 │    · 自回归预测 3D base pose + joint angles @ 细时间步     │
 │    · 变 horizon 不需重训(FDM 需要)；SE(3) 而非 SE(2)       │
 │    · clearance head: 学出来的余量(非手调 margin)           │
 │    · selector head: 只精查最高风险基元                     │
 │    · contact / recovery heads: 指令安全过滤 + 脱困            │
 │    · hypernetwork + Qwen3.5-4B: 跨 locomotion policy 生成    │
 └──────────────────────────────────────────────────────────┘
   ▲
   │  [13-16] 已有泛化工作：地形/负载适应、跨形态迁移、meta-learning
   │           硬件损伤、hypernetwork 适应环境属性——但**都不跨 policy 本身**
   │
   └───────────── 本文局限（作者自述为 "Preliminary Experiments"）：仅 2 个
                  locomotion policy、3 个 planner、2 个真实场景；四项假设的
                  完整验证(V-C 计划)尚未给出数字（无关节角误差、无 onboard 计时、
                  无 zero-shot/few-shot 对比全量数据 FDM 的结果）
```

---

## 1 · 核心架构 / 方法总览

NBA 不改动 planner 的接口（**状态 + 碰撞**），而是把接口内部的“state transition”和“collision check”两件事都换成学出来的抽象。整个训练管线中，四个 head 的梯度**不回传**到已冻结的 dynamics abstraction hidden states（论文 Figure 2 用 snowflake 标注“梯度不回流”标注）。

### 1.1 模块 / 输入输出 / 训练-推理差异

| 模块 | 角色 | 输入 | 输出 | 训练 | 推理时 |
|---|---|---|---|---|---|
| History encoder (GRU) | 压缩历史 | 过去的抽象状态与指令 | 初始隐状态 $h_0$ | 与 GNN 联合训练 | **每轮 plan 调用一次**，作为 K 步 rollout 的初值 |
| Dynamics abstraction $F_\pi$（循环 GNN） | 运动抽象 | $\tilde s_k$、$a_k$、$e$（基座周围 + 足底高程图）；图节点=基座+$M$ 个关节，边沿连杆，另有整身 global state（自带 GRU），消息用 FiLM 由 global state 调制 | 基座/关节**速度增量** $\Delta_k$ → 积分得 $\tilde s_{k+1}$（基座位姿+速度、关节角+角速度） | Huber loss 对 K 步整段反传；**只针对生成训练数据的那个 policy** | 自回归 K 步 rollout，**变 horizon 不需重训** |
| Clearance head（MLP） | 自适应余量 | $h_k$、预测起始到 $t_k$ 的耗时 | 原始半径 $\hat\delta_{n,k}$ → 乘校准因子 $c$ 得 $\delta_{n,k}$ | pinball loss（拟合“实际外扩”的上分位）+ held-out 轨迹上的 **conformal 校准** 得标量 $c$ | **沿 planner 当前 plan 算一次**（不是每个候选都算），既作 $\mathcal B_{n,k}$ 也把硬约束软化成代价、并把局部目标 $g_\tau$ 推离障碍 |
| Recovery head（MLP-based conditional flow-matching） | 脱困动作 | $h_0$ + 激光扫描障碍点 + 全局路径 + 目标 $\mathcal G$ | 逃逸速度指令（由学到的速度场生成） | 对手设计 recovery 行为选出的指令做监督 | 机器人 stuck 时接管 |
| Geometry abstraction（FK） | 形状抽象 | 预测轨迹 $\{\tilde s_k\}$ + 激光障碍点 | N 个 3D 基元位姿（基座 box、头 sphere、腿连杆 capsule）及到障碍点的 3D 距离 | 无可学参数（纯 FK + 距离计算） | 增大 $N$ 可更细（可继续分解身体部件）；$N=1$ 退化为单包围盒 |
| Selector head（MLP） | 精细检查的门控 | $h_k$、几何输入（$\tilde s_0$ 的全基元障碍距离、障碍点、预测基座位姿） | 每一步哪些基元属于“最近障碍”集合 | BCE，标签 = 障碍距离接近最小值（near the minimum）的基元 | 把精细碰撞检查**限制在这些基元** |
| Contact head（MLP） | 执行前安全过滤 | $h_k$、待下发指令、短 rollout 中的基元距离 | 接触概率 | **加权** BCE，标签 = 该步是否真的发生障碍接触 | 概率高则把指令替换为其 slowed / sidestepped / turned 变体中代价最低者 |
| Policy-summary encoder（Qwen3.5-4B + LoRA）→ Hypernetwork $H$ | 泛化抽象 | 新 policy 在随机指令下的本体感受+指令录音 | 策略摘要 $z_\pi$ → $\theta_\pi=\theta_0+H(z_\pi)$，即新 $F_\pi$ 的参数 | 跨 policy meta-train：用录音**前段**（可为空）生成的 $F_\pi$ 去预测**后段**，rollout loss 同时更新 $H$ 与共享 $\theta_0$ | 空录音 → zero-shot；短录音 → few-shot。**一套 heads 服务所有 policy** |

> 注：论文明确说四个 head（clearance/selector/contact/recovery）都是在**冻结的** dynamics abstraction 隐状态上训练的（“snowflakes mark features whose gradients do not flow back from the heads to the GNN”），这等价于把 heads 当作 $F_\pi$ 隐表示的探针，而不是端到端多任务训练。

### 1.2 关键机制

**⚡ Eureka Moment**：所谓“抽象”，不是把机器人简化成一个盒子，而是**把两件本来由人类工程师手工设定的东西交给网络去学**——(1) 在给定 locomotion policy 下，机器人**真实会怎么动**（地形条件化的 base+joint 自回归预测，含腿摆与 3D 位姿）；(2) 这个预测**会错多少**（用分位数回归 + conformal 校准学出来的余量 $\delta_{n,k}$），从而“硬碰撞约束”变成“带自适应缓冲的软代价”。在此基础上再加一个 **selector**，把昂贵的精细检查只花在**最高风险的几个身体部件**上——精度接近整身检查，成本却能支撑实时规划。

三个可检验假设（论文原文 Sec. I）：
1. 在受限空间中，用 base pose 联立预测**地形条件化关节角**能同时改善运动预测与碰撞检查；
2. **只检查最高风险部件**能在实时可接受的成本下达到整身检查的精度；
3. 用 few-shot 生成的抽象**优于**用目标 policy 全量数据训练的基线抽象。

### 1.3 信息流（与 sampling-based planner 的集成）

```
                 ┌──────────── 激光/LiDAR 点云 ────────┐
                 │                                    │
 本体感受 ─► HistoryGRU ─► h0 ─┐                      │
  高程图 e ─────────────────────┴─► F_π (循环 GNN)      │
                                   │  K 步 rollout        │
                                   ├─► {s̃_k} 3D 位姿/关节角 ──► FK ─► N 个基元
                                   │                                    │
                                   ├─► h_k ──► Selector head ──► 只精查高风险基元
                                   │                                    │
                                   ├─► h_k,t_k ─► Clearance head ─► δ_{n,k} (余量)
                                   │                                    │
    Planner: 采样候选指令序列 ───────────► 代价 J_τ = 进度 + 控制 + 障碍(软约束, δ 阈值) + 目标偏移
                                   │
   最优序列首指令 ──► Contact head (短 rollout) ──► 通过/替换为 slowed|sidestepped|turned
                                   │
   卡住 ────────────► Recovery head (flow matching: h0+障碍+全局路径+goal) ──► 逃逸指令
```

Trajectory-optimization planner 的接法（论文 Sec. IV-D）：优化器**保持不变**，$F_\pi$ 用来 rollout 跟踪每条优化出的轨迹；同一套 obstacle/clearance 项在多个轨迹间选择，或在预测碰撞时**带更大 clearance 触发重新优化**；contact head 过滤最终轨迹的首指令。

---

## 2 · 数学核心

📌 **Napkin Formula**

$$\tilde s_{k+1}=F_\pi(\tilde s_k, a_k, e),\qquad \mathcal S_{\rm obs}\ \leadsto\ \bigcup_n\{\tilde s:(\tilde{\mathcal R}_n(\tilde s)\oplus \mathcal B_{n,k})\cap\mathcal W_{\rm obs}\neq\varnothing\},\qquad \mathcal B_{n,k}= c\cdot\hat\delta_{n,k}$$

> 一句话：**“预测出的整身构型（FK 成基元）+ 学出来的、随预测时间增长的余量”** 取代 **“指令即位姿 + 手调固定安全裕度”**。

**(1) 问题形式化（Sec. III-A）**

$$\mathcal S_{\rm obs}=\{s\in\mathcal S\mid \mathcal R(s)\cap\mathcal W_{\rm obs}\neq\varnothing\},\qquad s_{t+1}=f(s_t,u_t)$$

- $s$：完整状态（基座、关节、接触、地形…）；$u$：关节控制；$f$：真实物理动力学；$\mathcal R(s)$：状态对应的**整身占据体积**。
- 目标：在 $\mathcal G$ 的吸引下找 $\{u_t\}$ 使 $\{s_t\}\subset\mathcal S_{\rm free}$。
- 直观：$f$ 未知、精确预测太贵，所以导航系统必然用**抽象**。

**(2) 运动抽象（Sec. III-B, Eq. 1）**

$$\tilde s_{\tau+1}=F_\pi(\tilde s_\tau, a_\tau, e_\tau)$$

- $\tilde s=\phi(s)$：抽象状态（基座位姿+速度、关节角+角速度）；$a$：规划器输出的**抽象速度指令**（前向/侧向/偏航）；$e_\tau$：外部因素，本文取高程图。
- $\tau$：planning step（比 control step 粗）；rollout 共 $K$ 个 planning step，每个预测状态反馈为下一步输入（自回归）。
- **关键性质**：$F_\pi$ 与 policy $\pi$ 绑定——同一抽象动作在不同 policy 下执行结果不同，policy 一旦 fine-tune 或替换，学到的 $F_\pi$ 就过期了（这正是 Sec. IV-E 要解决的问题）。

**(3) 形状抽象（Sec. III-C）**

$$\tilde{\mathcal S}_{\rm obs}=\bigcup_{n=1}^{N}\left\{\tilde s\in\tilde{\mathcal S}\ \middle|\ \big(\tilde{\mathcal R}_n(\tilde s)\oplus \mathcal B_n\big)\cap\mathcal W_{\rm obs}\neq\varnothing\right\}$$

- $\tilde{\mathcal R}_n$：第 $n$ 个基元（基座 box、头 sphere、腿 capsule）；$\oplus$：Minkowski 和；$\mathcal B_n$：余量（可沿 rollout 变化，即 $\mathcal B_{n,k}$）。
- 权衡：$N$ 越大，窄空间逼近越紧，但碰撞检查成本线性增长；$N=1$ 就是传统单包围盒。
- 因为每个基元**完整包住**自己的身体部件，余量只需吸收 **$F_\pi$ 的位姿预测误差**（不必再吸收“腿没算进去”的构型误差）。

**(4) Clearance head 的分位数 + conformal 校准（Sec. IV-B2）**

- 目标：用 pinball loss 让 $\hat\delta_{n,k}$ 估计“实际外扩量”的**上分位**：

$$\mathcal L_{\rm pinball}=\max\Big(\alpha\,(y-\hat\delta),\ (\alpha-1)\,(y-\hat\delta)\Big)$$

（$\alpha$ 为目标分位数——论文未给出具体 $\alpha$ 取值，标 `UNVERIFIED`；机制描述为 “estimates an upper quantile”。）

- 再用 conformal calibration 在 held-out 轨迹上乘标量 $c$：$\delta_{n,k}=c\,\hat\delta_{n,k}$，目标是对实际外扩达到**指定的覆盖率**。
- 直观：$\hat\delta$ 给“错多少”的形状，$c$ 给“保守多少”的旋钮，且旋钮有覆盖率语义。

**(5) Recovery head（Sec. IV-B3）**

MLP-based conditional flow-matching 模型：由学到的速度场生成逃逸指令，条件 = $h_0$ + recovery 数据（激光扫描的周围障碍、全局路径、目标 $\mathcal G$）。

**(6) 泛化抽象（Sec. IV-E）**

$$z_\pi=\mathrm{Enc}_{\text{Qwen3.5-4B+LoRA}}(\text{recording of }\pi),\qquad \theta_\pi=\theta_0+H(z_\pi)$$

- $H$ 与共享基座 $\theta_0$ 跨 policy meta-train：用录音**早期段**（可为空）生成的 $F_\pi$ 预测**后期段**，rollout loss 更新二者。
- 空录音 → zero-shot 抽象；短录音 → few-shot；**一套 heads 复用所有 policy**。

---

## 3 · 带数字走一遍（玩具示例，非论文数据）

设定（**纯玩具**）：1 自由度单腿机器人，基座宽 0.35 m，planning step 0.2 s，$K=2$，指令 $a=(0.5\ \mathrm{m/s},0,0)$，地面有一 0.06 m 高台阶。

**① 抽象 rollout（预测）**
- $k=1$：预测前向位移 0.09 m（指令本应 0.10 m，因台阶拖动少 0.01 m），腿关节偏 $-5^\circ$；
- $k=2$：累计 0.19 m（指令 0.20 m）。

**② 真实执行（训练/校准数据中的记录）**
- $k=1$：实际位移 0.085 m，关节额外偏 $+3^\circ$ → 足端相对“预测放置”多伸出 0.02 m；加上基座误差，**该基元实际外扩量** $y_{n,k=1}=0.04$ m；$k=2$ 时 $y_{n,k=2}=0.07$ m（误差随 $k$ 增长）。

**③ Clearance head**
- 分位数回归给出 $\hat\delta_{n,1}=0.030$、$\hat\delta_{n,2}=0.055$；
- conformal 校准（held-out 上达到目标覆盖率）得 $c=1.3$ → $\delta_{n,1}=0.039$、$\delta_{n,2}=0.072$。
- 注意 $\delta$ 随预测时间增大而增大：预测越远，留给误差的余量越多。

**④ 碰撞判定与代价值**
- 障碍点距预测足端 0.05 m（$k=1$）：$0.05>0.039$ → 不加罚 ⇒ 允许“贴边过”；
- 若距 0.03 m：$0.03<0.039$ → 罚，并把局部目标推离障碍。

**⑤ 为什么“固定 margin”在同一条走廊会更糟**
- 传统做法 `0.35 + 2×0.15 = 0.65 m`（手调 0.15 m 安全裕度）> 走廊净宽 0.45 m ⇒ **判永远碰撞，找不到可行路径**；
- NBA：`0.35 + 2×0.039 = 0.428 m < 0.45 m` ⇒ **可通过**；
- 同时若腿摆伸出 0.02 m 却只用一个基座包围盒（$N=1$），该腿就会撞——这正是“必须预测关节角 + 必须用多基元”的直觉：**part-level shape 让余量只吸收位姿误差，而不必吸收“腿没建模”这个结构误差**。

---

## 4 · 工程视角

**论文明确给出的部署信息（逐字）**：
- 真机：**Unitree Go2**，板载 **Jetson Orin NX**，传感器为 **Hesai XT16 LiDAR** 或 **Odin1** 模块；
- 机器人**最大速度 1.5 m/s**；
- 仿真在 **MuJoCo**；
- 真机导航耗时（Table II，**导航时间，不是计算延迟**）：NBA 在 MoE-CTS 下 $90\pm6$ s、DreamWaQ 下 $78\pm8$ s，其余基线为 150 s（超时上限 150 s）；
- 闭环真机试验：NBA 8 次里成功 7 次，两个基线各 0/4。

| 项目 | 数值 |
|---|---|
| 硬件型号 | Unitree Go2 + 板载 Jetson Orin NX（+ Hesai XT16 LiDAR / Odin1） |
| 控制/规划频率 | **论文未报告** |
| 单次规划计算延迟（ms） | **论文未报告**（V-C 计划中列有“onboard computation time”对比，但 Preliminary Experiments 未给出） |
| 峰值内存 / VRAM | **论文未报告** |
| 吞吐 / FPS | **论文未报告** |
| 最大运动速度 | 1.5 m/s |
| 闭环导航时间 | 90±6 s / 78±8 s（成功 run，150 s 上限） |
| 端侧零样本/少样本生成抽象的开销 | **论文未报告**（见下） |

**可推导的算力 trade-off（基于方法结构，非实测）**：
1. **自回归长度 $K$ vs 计算量**：GNN 每步要沿连杆传消息 + 更新 $M$ 个关节节点与 1 个 global GRU，rollout $K$ 步 ⇒ 计算随候选数与 $K$ 线性增长。论文强调“可变 horizon 不需重训”（FDM 需要重训），但**更长 horizon 的预测误差属于外推**（见 §6）。
2. **基元数 $N$ vs 碰撞检查成本**：论文自己陈述“$N$ 越大检查越细、成本越高；$N=1$ 退化为单包围盒”。selector head 的作用就是把精细检查限制在少数高风险基元上，从而让“候选数 × 步数”仍然可承受——这是本方法能在实时预算内保留整身精度的成本分摊逻辑。
3. **clearance 的计算频率设计**：$\delta_{n,k}$ **沿 planner 当前 plan 算一次**，而不是对每个候选都算，且不要求硬约束，而是软化成代价 + 推开局部目标——成本与工程稳健性（可行解存在性）双赢。
4. **contact head 只做一次短 rollout**：约束在“即将下发的第一条指令”上，避免对整棵候选树做安全检查。
5. **跨 policy 部署路径的落地约束**：$z_\pi$ 由 **Qwen3.5-4B + LoRA** 编码得到，再由 hypernetwork 输出 $\theta_\pi$。论文**未报告**该编码器/hypernetwork 的推理延迟，也**未说明**它们是在板载在线运行还是离线生成后再部署；考虑到 4B 规模模型与 Orin NX 的组合，**“是否需要离线/上位机生成”是复现时必须先问清的问题**（此处为工程推断，`UNVERIFIED`）。

---

## 5 · 数据与评测

**训练数据（Sec. IV-A，逐字要点）**：数据是给定 locomotion policy $\pi$ 的轨迹，从**随机起始位置、多样环境**中采集，**大部分在仿真、部分在真机**；$\pi$ 由**随机指令**或**朝随机目标的 motion planner** 驱动。每条轨迹记录 **本体感受、外感受、指令**，并以**真实状态与接触**作为标签。

**仿真评测设置（Sec. V-A）**：
- 环境：**100 BARN test environments**，每个环境扩展出**四个难度档**（easy / med. / hard / ext.）的崎岖地形；另加 **stairs** 与 **narrow corridors** 两类受限场景；
- 平台：**MuJoCo**；
- 两个 locomotion policy：**MoE-CTS**（表中缩写 CTS）、**DreamWaQ**（表中缩写 Dream）；
- 三个 planner：**Decremental Dynamics Planning (DDP)**、**MPPI**、**EGO-Planner**；
- 基线：**Kulkarni [12]** 与 **FDM [7]**，二者**使用与 NBA 相同的训练数据和相同的碰撞检查器**（FDM 额外保留它自己的 learned failure risk）；
- 指标：**BARN score**（缩放到最大 1）、**SR（成功率）、CR（碰撞率）、TR（超时率）**，百分比。

**Table I（仿真，Rate (%)；BARN score 上界 1）**

| 组 | Model | BARN Score | SR | CR | TR | easy | med. | hard | ext. |
|---|---|---|---|---|---|---|---|---|---|
| (a) DDP, MoE-CTS | Kulkarni | 0.860 | 87.5 | 12.1 | 00.4 | 0.952 | 0.916 | 0.867 | 0.701 |
| | FDM | 0.885 | 91.3 | 08.3 | 00.3 | 0.951 | 0.926 | 0.914 | 0.748 |
| | **NBA** | **0.960** | **96.8** | **02.7** | 00.5 | 0.978 | 0.990 | 0.959 | 0.912 |
| (a) DDP, DreamWaQ | Kulkarni | 0.771 | 78.1 | 21.8 | 00.2 | 0.871 | 0.852 | 0.793 | 0.568 |
| | FDM | 0.864 | 88.7 | 10.7 | 00.7 | 0.953 | 0.912 | 0.879 | 0.710 |
| | **NBA** | **0.941** | **95.0** | **04.8** | 00.2 | 0.975 | 0.961 | 0.949 | 0.880 |
| (b) MPPI | FDM | 0.880 | 90.4 | 05.4 | 04.2 | 0.951 | 0.938 | 0.911 | 0.722 |
| | **NBA** | **0.931** | **96.4** | **01.2** | 02.5 | 0.963 | 0.955 | 0.971 | 0.837 |
| (b) EGO | FDM | 0.723 | 74.3 | 24.0 | 01.7 | 0.840 | 0.797 | 0.760 | 0.495 |
| | **NBA** | **0.815** | **87.9** | **10.9** | 01.3 | 0.886 | 0.895 | 0.837 | 0.640 |
| (c) Stairs (DDP) | FDM | 0.609 | 65.7 | 14.8 | 19.5 | 0.925 | 0.607 | 0.519 | 0.386 |
| | **NBA** | **0.745** | **79.3** | **08.5** | 12.2 | 0.965 | 0.762 | 0.709 | 0.543 |
| (c) Corridor (DDP) | FDM | 0.493 | 64.5 | 28.5 | 07.0 | 0.725 | 0.598 | 0.356 | 0.292 |
| | **NBA** | **0.681** | **76.5** | **19.5** | 04.0 | 0.821 | 0.735 | 0.624 | 0.545 |

（(b) 与 (c) 为 MoE-CTS 与 DreamWaQ 的平均；表中机器人最大速度 1.5 m/s。）

**论文摘要性结论（逐字数值）**：跨 Table I 六个 setting，相对最强基线 FDM，NBA **BARN score 提高 16%**、**碰撞率降低 55%**，**窄走廊组增益最大达 38%**；相对 FDM，NBA 把 **2-s 开环位置预测误差**在仿真中（MoE-CTS 与 DreamWaQ）**降低 32%**，在真机 Go2 上**降低 21%**。

**真机评测（Sec. V-A / Table II / Fig. 5）**：真机路线为 START → END（室内受限场景 + 室外崎岖地形），**每 setting 4 runs，150 s 时限**。

| Policy | Model | Success | Prog. (%) | Time (s) |
|---|---|---|---|---|
| MoE-CTS | Kulkarni | 0/4 | 44 ± 8 | 150 |
| | FDM | 0/4 | 50 ± 10 | 150 |
| | **NBA** | **3/4** | **89 ± 20** | **90 ± 6** |
| DreamWaQ | Kulkarni | 0/4 | 23 ± 5 | 150 |
| | FDM | 0/4 | 60 ± 13 | 150 |
| | **NBA** | **4/4** | **100 ± 0** | **78 ± 8** |

（Prog. 为所有 run 的路线完成度；Time 为成功 run；无成功时记 150；Mean ± std。）

**尚未给出的评测（V-C 计划中列出，但本版无数字）**：开环 **base pose 与 joint angle** 误差分解（论文只给了“位置预测误差”的合并百分比）、**同碰撞检查器下**的动力学消融、FDM learned failure risk vs 基座包围盒 vs 全基元检查 vs selector head 的**导航性能与板载计算时间**对比、**4 个 held-out policy** 上从 zero-shot 到数分钟录音的泛化对比（对手是**用全量数据训练的 FDM**）。这些数字本轮均为**「论文未报告」**。

---

## 6 · 能力与失败模式

**能做（论文有证据的）**
- 在**崎岖且高度受限**的空间里用**标准 planner**（sampling: DDP/MPPI；trajectory optimization: EGO-Planner）做精确导航，planner 优化器本身不改；
- **3D 基座位姿 + 关节角**的细时间步自回归预测，**变 horizon 不重训**；
- 用**学出来的余量**替代手调安全裕度，且余量有“覆盖率”语义（conformal）；
- 只对**最高风险基元**做高精度检查；
- 执行前**过滤危险指令**（contact head）与**卡死脱困**（recovery head）；
- 真机 Unitree Go2 上室内受限场景 + 室外地形均跑通（8 次成功 7 次，基线 0 次）。

**不能做 / 未验证**
- **未报告**关节角单独的开环误差（假设 (i) 的分解验证缺失）；
- **未报告**板载计算时间（假设 (ii) 的成本侧验证缺失）——因此“实时”目前只有方法结构上的论证；
- **未报告** zero-shot / few-shot 生成抽象的定量结果（假设 (iii) 完全未给数字，只有机制描述）；
- 只有 **2 个 locomotion policy、3 个 planner**；“四 policy / 五 planner / 四场景（horizontal stairs、vertical stairs、narrow corridors、ruins）”是**未来计划**；
- 评测为 **静态障碍**（$\mathcal W_{\rm obs}$ 是固定集合），**未报告**动态障碍行人等情形；
- 真机每 setting 仅 **4 runs**，统计功效弱（NBA 的 MoE-CTS 组是 3/4，方差明确：Prog. 89±20）。

### 隐含假设 (Hidden Assumptions)

1. **地形可由高程图充分表示**：$e$ 是“基座周围 + 足底附近的高程图”。这假设障碍/地形是**高度场**。悬空结构（桌面下的净空、横梁）、需要负空间的穿行，**无法被单一高度图表达**；脚底查询与基座查询是两套采样，缺一即输入分布偏移。
2. **障碍点云是真值**：几何检查用激光扫描点（Hesai XT16 / Odin1）。点云稀疏、标定误差、透明/镜面材质，都会直接变成假自由或假障碍。
3. **policy 在执行抽象动作时行为是“平滑的”**：$F_\pi$ 学的是给定 policy 的输入-输出统计；policy 内部若含随机性、模式切换（MoE-CTS 这类）、或负载/摩擦突变，自回归预测会漂移。
4. **校准集与部署同分布**：$c$ 是在 held-out 轨迹上拟合的**单一标量**。换场景、换 policy（未重新校准）、换地形难度档时，覆盖率保证不再成立；且 $c$ 只能整体缩放（放大），无法逐基元/逐地形自适应。
5. **“最高风险部件 = 离障碍最近的部件”**：selector 的标签是“障碍距离**接近最小值**（near the minimum）”的基元。若高风险来自**预测不确定性**而非**几何接近**（比如手臂/腿在预测里很远但误差极大），selector 结构上不会选它——它只做几何筛选，不做不确定性筛选（不确定性是通过 $\delta_{n,k}$ 加到距离上体现的，但 selector 的门控本身无误差项）。
6. **世界静态 + 局部目标已给定**：全局 planner 给粗路径与局部目标 $g_\tau$；本文不解决全局拓扑搜索，也不处理移动障碍。
7. **训练数据的混合比例不影响结论**：数据“大部分仿真、部分真机”，但论文未给出真机比例，也**未报告**只用仿真训练时的真机性能（`UNVERIFIED`）。
8. **指令变体集合足够**：contact head 触发时的替换集合固定为 slowed / sidestepped / turned 的变体（论文未给出变体参数化），存在“集合内没有安全选项”的失效情形。

---

## 7 · 与相关工作对比

| 方法 | 运动抽象 | 形状抽象 | 地形条件化 | 时空粒度 | 碰撞处理 | 跨 policy 泛化 |
|---|---|---|---|---|---|---|
| 运动学模型 + 安全裕度 [3] | 假设指令被理想跟踪 | 基座锚定固定基元 [8,9] | ✗ | — | 手调 margin | — |
| traversability 代价 [4] | ✗（评地形不预测运动） | — | ✓（地形） | — | 代价式 | — |
| 学习动力学模型 [5,6] | 学习 | — | ✗（仅平地） | — | — | ✗ |
| **FDM [7]**（最强基线） | 学习 forward dynamics | ✗（用 learned failure risk） | ✓ | 只 **SE(2)** 基座位姿、**粗时间步**、**固定 horizon**（换 horizon 要重训） | 学出的失败风险，**非显式碰撞检查** | ✗ |
| whole-body planner [11] | — | 显式整身 | — | — | 精确但**仅短 horizon**（计算贵） | — |
| **Kulkarni [12]** | ✗ | **整身关节角**（仅本体感受） | ✗（仅平地） | — | 有 | ✗ |
| [13–16] 泛化工作 | — | — | — | — | — | 适应地形/负载、跨形态、硬件损伤、环境属性——**均不跨 policy 本身** |
| **NBA（本文）** | 学习 $F_\pi$：地形条件化、**base pose + joint angles** 自回归 | FK 基元 + **selector** 只精查高风险部件 | ✓ 高程图，逐步查询 | **3D (SE(3)) 细时间步、可变 horizon 不重训** | clearance（学出来的余量）+ contact 过滤 + recovery | ✓ hypernetwork + Qwen3.5-4B，few-shot / zero-shot |

**面试 Tip**：被问“这不就是个更好的动力学模型 + 更细的碰撞体？”——回答的落点要在**三层**：① 抽象层：不只是画得更细，而是把**手调安全裕度换成分位数回归 + conformal 校准学出来的余量**，于是“精度/保守度”变成一个可指定覆盖率的旋钮；② 结构层：**base+joint 联立**预测让余量只需吸收**位姿误差**（不再吸收“没建模腿”的结构误差），**selector** 让整身精度落在实时预算内；③ 系统层：**抽象绑定 policy** 这个被忽视的约束被显式提出并用 hypernetwork 解决，使得“换策略不重训”成为可检验的假设。同时诚实补一句：**本文是 preliminary**，假设 (i)(ii)(iii) 的分解验证、板载计时、zero/few-shot 对比在全量数据 FDM 上的数字还没给出。

---

## 8 · GitHub-validated pitfalls

**仓库信号核查**：论文全文出现的唯一链接是项目主页 `https://navigate-by-abstraction.github.io/nba-official-website/`，**文中未出现任何 `github.com` 链接**（亦无官方代码 repo、commit 或 issue 编号）。因此本节**无法**做社区 issue 校验——以下 3 条 pitfall 由 §6 的失败模式 + 本文方法约束**推导**，**未经 issue 验证**。

1. **高程图双查询漏采样（来自 §6 假设 1 + §IV-B1 输入定义）**
   约束：$e$ 定义为“基座周围的高程图 + 足底附近的高程图”。失败模式：$F_\pi$ 的关节角预测直接依赖足底高程查询能否感知台阶边缘。若复现时只采“基座周围”一张地图（或足底查询用错坐标系/分辨率/高度阈值），网络就在训练分布外运行——表现是**关节角预测系统性偏差 → 足端基元距离算错 → 窄场景碰撞率回升**。检查方法：在台阶边缘处打印预测关节角随查询高度的变化，验证模型确实“看见”了脚下地形。

2. **图拓扑与关节数硬绑定（来自 §IV-B1 + §IV-E）**
   约束：GNN 有“每个基座一个节点 + $M$ 个关节各一节点，边沿连杆”，hypernetwork 输出的是**这一形态下** $F_\pi$ 的参数；heads 也在同一隐状态上训练。失败模式：换机型（不同 $M$、不同连杆拓扑）时，**不能复用同一 checkpoint / 同一组 heads**——报错是张量形状不匹配，更糟的是“形状碰巧对上但语义错位”（关节顺序置换），此时 rollout 看似能跑但预测退化。务必核对关节索引顺序与 URDF 一致。

3. **conformal 因子 $c$ 的覆盖保证在分布外失效、且只能整体放大（来自 §IV-B2 + §6 假设 4）**
   约束：$c$ 是在 held-out 轨迹上拟合的单一标量，$\delta=c\hat\delta$。失败模式：部署场景/地形难度超出校准集（例：更陡、更滑，或换 policy 后未重新校准），会出现“$\delta$ 偏小 → 本应判碰撞的构型放行”的**漏检**；反过来，若为保险把 $c$ 调大，则窄走廊里可行解集合收缩——**这就是本文想避开的“保守围栏”**，工程上表现为走廊任务提前 timeout。建议：把 $c$ 当作需**按场景重标**的部署参数并对覆盖率的实际值做在线统计。

4. **变 horizon 的“不重训”≠“长 horizon 仍准”（来自 §IV-B1 声明 + §3 误差随 $k$ 增长）**
   约束：论文强调“可变 horizon 无需重训”，但训练是在固定 $K$ 步上整段反传。失败模式：把 $K$ 拉长到明显超过训练长度，自回归误差外推，而 $\delta_{n,k}$ 依赖输入的时间量 $t_k$ 来放大余量——若 $t_k$ 输入的处理与训练不一致，余量放大不上来，**远步碰撞漏检**。工程上建议先用 2-s open-loop 误差曲线确认 $K$ 的安全上界（论文报告 2-s 开的降幅 32%/21%，但**未报告** $K$ 的设置与更长时间的误差，此处为 `UNVERIFIED`）。

---

[← Back to navigation README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文 · 未在真机复现的数字标 `UNVERIFIED`；§4 的延迟/内存/吞吐论文未报告，§5 的关节角误差、板载计时、zero/few-shot 对比在本版（Preliminary Experiments）中论文未报告。

[//]: # "<!-- source: https://arxiv.org/abs/2612.19473 -->"
