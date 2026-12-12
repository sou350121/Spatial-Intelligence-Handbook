[//]: # "<!-- ontology-5axis
problem: navigation
representation: n/a
sensor: mono
paradigm: generative
time: temporal-transformer-rolling
ref: ../../cheat-sheet/ontology.md §5
-->"

# DriveVerse：面向生成、仿真与评测的智能体化驾驶世界模型 (DriveVerse: Agentic Driving World Modeling for Generation, Simulation and Evaluation)

> **发布时间**：2026-12（据 arXiv 编号 2612 推断）
> **论文 / 模型名**：DriveVerse
> **核心定位**：把"驾驶世界模型"从"给定布局渲染视频"升级为"VLM 代理自主编排事件 + 在线操控参与者 + 参考策略背书可解性"的闭环智能体系统，并产出 90 场景 / 720 rollout 的 benchmark。

导语：现有可控驾驶视频生成把交通事件与参与者行为**编码在外部给定的 layout 与 trajectory 里**，模型只是渲染器而非世界；DriveVerse 用三个 VLM subagent 接管"事件怎么发生、NPC 怎么反应、场景是否可解"，让挑战性与可解性同时可验证。结论先行：八个策略配置在 720 次闭环 rollout 中成功率仅 20–50%，而每个场景都有成功的参考 rollout——差距是**实证的能力缺口**，不是仿真器太难。

## X-Ray 开场

它解决的是"生成式驾驶仿真里，事件不是自己长出来的"这个问题：DriveVerse 把可执行交通状态 𝒯、可控多视角视频生成器 𝒲 和基于 VLM 的三个 subagent（场景生成 / 对抗在线控制 / 可解性评估）挂在一个 shared harness 上，形成内环（闭环交互）+ 外环（经验记忆驱动的场景精修）。对 spatial AI 研究者意味着：世界模型的"世界"被重新定义在**结构化状态层**而非像素层，像素只是给策略看的观测接口；而"这个场景到底解不解得开"第一次被做成可计算、可存进 memory 的显式信号。

## 📍 研究全景时间线

```
图形仿真器时代           闭环 benchmark         可控驾驶视频生成            生成式闭环仿真           智能体化世界模型
CARLA / MetaDrive  →  nuPlan / Bench2Drive  →  MagicDrive / DriveDreamer  →  DriveArena /        →  DriveVerse
(手工资产,              (顺序 rollout 打分)      X-World / CausalDrive        Bench2Drive-R /         (事件自主编排
 sim-to-real gap)                               OmniDreams / DriveForge      ChatSim / AgentGarten    + 在线 NPC 控制
                                                    ↑ 事件仍由外部 layout/轨迹给定 ────────────────┘  + 可解性背书)
                                                                                    本文位置 ▲
本文局限：单卡/单机 multi-rate 调度且推理时暂停仿真时间；benchmark 仅 90 场景、单源（Waymo）；
VLM 子代理在线调用使闭环频率被压到 1.25 Hz；视觉一致性只在"专家筛查"层面把关，无定量指标。
```
（时序按论文 Related Work 的叙述脉络排列，非论文给出的年份。）

## 1 · 核心架构 / 方法总览

### 1.1 系统/组件对比表

| 模块 | 输入 | 输出 | 训练 / 推理差异 |
|---|---|---|---|
| Scenario Generation Subagent | 高层驾驶目标 + 场景上下文 + experience memory 检索记录 | 事件组合、参与者 mission、初始条件、时序关系、behavioral interaction profile → 编译为可执行配置 | 无训练；纯推理（VLM + 结构化 schema） |
| Adversarial Simulation Subagent | actor 特权状态 $s_t$、物理控制限 $\mu_t$、历史控制 $C_t$，可选当前图像 | 短时域 control proposals → $a_t^{\text{actor}}$ | 无训练；在线逐步推理 |
| Solvability Assessment Subagent | 配对 rollout 的轨迹、事件摘要、视觉证据 | 结构化诊断 + 可迁移 lesson → 写入 memory | 无训练；离线（每轮评估后） |
| 执行层 $\mathcal{T}$ | $s_t$、$a_t^{\text{ego}}$、$a_t^{\text{actor}}$、$m$ | $s_{t+1}$ | 解析式状态转移，无学习参数 |
| 视频生成器 $\mathcal{W}$（OpenDWM） | $o_{\le t}$、$s_{t+1}$（bbox + local map + 标定 + ego motion） | 5 相机同步观测 $o_{t+1}$，448×256 / 视角 | 预训练模型，**冻结**，仅条件推理 |
| Reference policy $\pi_{\text{ref}}$ | 特权当前状态（ego 运动、actor 几何与运动学、route） | ego 动作 | 论文未报告其训练细节 |
| Experience memory | gap 样本 / 双policy均解 / 事件执行失败样本 | Top-k 相关记录供下轮生成 | 检索式，上限 40 条 |

### 1.2 关键机制

**⚡ Eureka Moment：把"世界"从像素搬到状态——事件由 VLM 代理在 $\mathcal{T}$ 上编排，像素只由 $\mathcal{W}$ 负责"长出来"；再用"参考策略成功了"给场景盖上可解性印章（$S(\pi_{\text{ref}},\xi)=1$），使"难"与"可解"第一次同时可证。**

三个机制支撑这个洞见：

1. **内环闭环**：ego 决策 → 执行层推进状态 → 生成观测 → 回到 ego。NPC 不是播放轨迹，而是由 Adversarial subagent 在**看到 ego 行为后**在线生成短时域控制。
2. **外环课程**：$\pi_{\text{ref}}$ 与 $\pi_{\text{test}}$ 在**匹配初始条件与交通控制规则**下各跑一次；只有 $S(\pi_{\text{ref}})=1 \wedge S(\pi_{\text{test}})=0$ 才算"实证能力缺口"样本。
3. **经验记忆预算**：论文实测 40 条是饱和点——10 次评估时累积发现率 30.0%，40 次达峰 47.5%，60 次回落到 40.0%（过多历史引入冗余上下文、稀释 prompt 指引），故 cap 在 40。

### 1.3 信息流 / 架构图

```
                  ┌───────────── outer refinement loop ─────────────┐
                  │                                                  │
   [Scenario Generation Subagent] ──compiled config──┐               │
            ▲                                        ▼               │
   [Experience Memory (≤40)] ◄──lessons──  ┌──────────────────┐      │
            │                              │  Executable      │      │
            │ retrieve                     │  Scenario ξ      │      │
            │                              └────────┬─────────┘      │
            │                                       │ init s_0, m    │
            │        ┌──────── inner interaction loop ─────────────┐ │
            │        │  π_test / π_ref ──a_t^ego──┐                │ │
            │        │                            ▼                │ │
            │        │  [Adversarial Sim Subagent] ──a_t^actor──► │ │
            │        │        ▲ privileged s_t          │          │ │
            │        │        │                        ▼          │ │
            │        │        │        s_{t+1}=𝒯(s_t,a^ego,a^actor,m)
            │        │        │                        │          │ │
            │        │        │                        ▼          │ │
            │        │        │        o_{t+1}=𝒲(o_≤t, s_{t+1}, m)
            │        │        └────────── 5-cam 448×256 ◄─┘       │ │
            │        └───────────────────────┬────────────────────┘ │
            │                                ▼                      │
            └──────── structured diagnosis ── [Solvability Assessment]
                                             (paired rollouts, matched init)
```

## 2 · 数学核心

📌 **Napkin Formula**：
$$s_{t+1}=\mathcal{T}(s_t,a_t^{\text{ego}},a_t^{\text{actor}},m),\quad o_{t+1}=\mathcal{W}(o_{\le t},s_{t+1},m),\quad \text{Gap}(\xi)=\mathbb{1}\big[S(\pi_{\text{ref}},\xi)=1\big]\cdot\mathbb{1}\big[S(\pi_{\text{test}},\xi)=0\big]$$

**目标**：定义"一个有挑战且已被证明可解的场景"应该如何被自动生产与打分。

**公式与变量**：
- $\mathcal{T}$：状态转移算子，输入结构化状态、ego 动作、actor 动作、地图/相机标定 $m$，输出下一时刻参与者位姿与运动状态。
- $\mathcal{W}$：可控多视角视频生成器，条件为视觉历史 $o_{\le t}$、新状态 $s_{t+1}$ 与 $m$。
- $S(\pi,\xi)\in\{0,1\}$：策略 $\pi$ 在场景 $\xi$ 上"无碰撞完成且推进充足"则 1（成功判据见 §4.2 的 SR 定义）。
- 能力缺口判定式（论文 Eq. 2）：$S(\pi_{\text{ref}},\xi)=1$ 且 $S(\pi_{\text{test}},\xi)=0$。
- 总评：$\text{OS}=\frac{100}{N}\sum_{i=1}^{N}S_i\,(0.5C_i+0.5E_i)$，其中 $C_i=m_i^{\text{comfort}}/m_i$（舒适段占比），$E_i=\text{clip}(\Delta s_i/\Delta s_i^{\text{ref}},0,1)$（相对成功参考的进度）。

**直觉**：结构是"两个耦合的马尔可夫链"——一条在状态空间（可解析、便宜、决定物理合法性），一条在像素空间（昂贵、只负责让策略"看得见"）。关键设计是把可解性写成一个**带参考解的布尔判据**：没有 $\pi_{\text{ref}}$ 的成功，场景再难也只是"不可解"，进不了 benchmark。OS 的分母是全部 $N$，失败场景贡献 0，故 OS 天然远低于 SR——它惩罚"只会躲、不推进"。

## 3 · 带数字走一遍（玩具设定）

**玩具设定（以下数值为示范构造，非论文实验）**：$N=2$ 个场景，评分体系同 Table 1。

- 场景 A：$S_1=1$，$C_1=0.80$，$E_1=0.60$。
- 场景 B：$S_2=0$（碰撞），$C_2=0.90$，$E_2=0.20$（未成功，故不进入乘积）。
- 参考进度 $\Delta s_1^{\text{ref}}=50$ m，实际 $\Delta s_1=42$ m → $E_1=\text{clip}(42/50,0,1)=0.84$。

若按论文公式严格代入（用 $E_1=0.84$、$C_1=0.80$）：
$$\text{OS}=\frac{100}{2}\Big[1\cdot(0.5\times0.80+0.5\times0.84)+0\cdot(\cdots)\Big]=\frac{100}{2}\times0.82=41.0$$

**读法**：SR = 50%，但 OS = 41.0——OS 同时被"失败场景零贡献"和"成功场景的舒适/效率"双重打折。这解释了论文 Table 2 里为什么存在 **SR 50.00 却 OS 只有 19.52（AnchorReasoning (Cosmos)）**、以及 **SR 42.22 却 OS 33.26（Qwen-Drive-R (SFT)）** 的反转：后者虽然更容易撞（CR 41.11），但成功时的舒适度 $C=84.45$ 与效率 $E=75.18$ 极高，把 OS 拉了起来。反之 AnchorReasoning (Cosmos) 成功率高但 $C=16.89$，一旦成功也在"抖着开完"。

再看"能力缺口"计数：论文报告 720 次 rollout 中 465 次失败，$465/720=64.58\%$（与原文一致），即平均 SR $\approx 35.4\%$，与"八个配置 20–50%"的区间吻合。

## 4 · 工程视角

**论文明确给出的调度数字**（逐字引用）：

| 项 | 数值 | 出处 |
|---|---|---|
| 车辆/actor 运动积分频率 | 60 Hz | §3.4 |
| 视觉观测生成频率 | 20 Hz | §3.4 |
| ego 策略重规划频率 | 1.25 Hz | §3.4 |
| 单个决策区间长度 | 0.8 s = 48 积分步 + 16 相机帧 | §3.4 |
| 每次生成 chunk 的分辨率 | 448×256 / 视角，共 5 相机 | §3.4 |
| 滚动视觉上下文 | 保留 3 个先前生成的 latent frame | §3.4 |
| 对抗实验单次 rollout | 8 s，NPC 决策 4 Hz | §5.2 |
| VLM 底座 | GPT-6 Astra（三角色共享，靠 task instructions 区分技能） | §3.4 |

**论文未报告**：GPU 型号与数量、显存占用、单次 $\mathcal{W}$ 前向延迟、端到端 wall-clock FPS、VLM 调用延迟与 token 成本、720 次 rollout 的总机时。这些格子一律不填。

**可由方法约束推出的 trade-off**（非论文数字）：

1. **"推理时暂停仿真"是这套系统的隐性运行时契约**。原文写明"Simulation time pauses during model inference to synchronize state evolution, visual observations, and policy decisions"。这意味着 1.25 Hz 是**仿真时间**的决策率，不是 wall-clock 实时率；实时因子 = 仿真推进时间 / 实际耗时，论文未给，无法估计。
2. **三速率对齐是刚性的**：0.8 s 内必须恰好完成 48 步积分与 16 帧生成，生成 chunk 与决策区间绑死（"aligned with the generation chunks"）。任何一端变慢（VLM 调用抖动或 $\mathcal{W}$ 显存不足）都会破坏 chunk 边界，导致策略拿到的时间戳与状态不同步。
3. **VLM 在环 = 控制频率上限**。Adversarial subagent 要为"designated actors"在线出控制，而 NPC 决策只到 4 Hz；actor 数量增加时，单次 0.8 s 窗口内的 VLM 调用数线性增长，这是最可能先撞墙的扩展瓶颈。
4. **多相机 448×256 × 5 的输入面**：这是为"生成式渲染吞吐"选的档位，不是为感知精度选的；具体像素量级论文未换算，此处不做推算。

## 5 · 数据与评测

**数据来源**：benchmark 的 90 个场景由 **Waymo** 真实场景经 DriveVerse pipeline 构造（"grounded in real-world Waymo scenes"）。构造流程：先用 **SimWAM** 作为 development policy 找出它会碰撞的场景 → 用 agentic reference rollout 验证可解性、只保留成功解出的 → 专家筛查（交互强度、事件合理性、观测与仿真状态一致性、参与者身份稳定性、渲染伪影）。基准构成：**80% 场景含多个事件**，事件类别含 cut-in / lead-vehicle braking / crossing / turn-across / junction merge / opposite-side cut-in 等，可连续或时间重叠。

**评测设置（条件，不只是结论）**：
- 闭环视觉 rollout：ego 只看 OpenDWM 由当前状态生成的 5 相机观测；ego 动作 + 参与者按 mission 的响应共同更新状态。
- 六个指标（Table 1）：SR（无碰撞完成 + 推进充足）、CR、IV（首次接触时刻双方 2D 速度差的模，m/s）、C（加速度/角运动/jerk 边界内的段占比）、E（相对成功参考的进度，clip 到 [0,1]）、OS（$100/N\sum S_i(0.5C_i+0.5E_i)$）。

**主结果（Table 2，90 场景 / 8 配置 / 720 rollout，逐字）**：

| Policy | SR↑ | CR↓ | IV↓ | C↑ | E↑ | OS↑ |
|---|---|---|---|---|---|---|
| DriveMA-2B | 35.56 | 36.67 | 7.77 | 60.03 | 75.88 | 25.19 |
| dVLM-AD | 27.78 | 33.33 | 9.82 | 45.42 | 58.29 | 14.42 |
| Fast-dDrive | 31.11 | 24.44 | 10.80 | 53.82 | 55.63 | 18.26 |
| AnchorReasoning (Qwen3) | 37.78 | 8.89 | 3.07 | 42.15 | 43.90 | 17.10 |
| AnchorReasoning (Cosmos) | 50.00 | 21.11 | 4.68 | 16.89 | 65.40 | 19.52 |
| Qwen-Drive | 38.89 | 42.22 | 7.55 | 83.94 | 75.20 | 30.95 |
| Qwen-Drive-R (SFT) | 42.22 | 41.11 | 7.81 | 84.45 | 75.18 | 33.26 |
| Qwen-Drive-R (RL) | 20.00 | 55.56 | 8.18 | 79.80 | 75.24 | 14.70 |

失败总数 465（64.58%）。论文点名的两组张力：AnchorReasoning (Qwen3) CR 仅 8.89% 但 SR 只有 37.78%，多数失败源于**推进不足**；Qwen-Drive-R (SFT) C 达 84.45、OS 最高 33.26，但 CR 仍 41.11%。

**对抗代理有效性（Table 3，CARLA 中 6 交互类型 × 3 策略 = 18 条件，% ）**：

| Method | Target contact↑ | TTC&lt;0.5 s↑ | Boundary violation↓ | Non-target contact↓ |
|---|---|---|---|---|
| Rule | 22.22 | 27.78 | 5.56 | 0.00 |
| Random | 11.11 | 16.67 | 0.00 | 0.00 |
| SAFE-SIM | 5.56 | 5.56 | 5.56 | 0.00 |
| CCFM | 33.33 | 50.00 | 16.67 | 22.22 |
| **DriveVerse (ours)** | **38.89** | **55.56** | **0.00** | **0.00** |

**参考策略验证（Table 4，Bench2Drive 官方 220 route，全部 oracle 设定）**：DriveVerse 参考策略 DS **91.24**、SR **76.36%**，比最强学习型基线 CaRL（79.30 / 52.70）高 **11.94 DS** 与 **23.66 SR**；规则型基线 PDM-Lite 86.82 / 74.40、LEAD expert 84.10 / 70.90。

**经验记忆（§5.4，60 次有效评估，SimWAM 为 development policy）**：无 memory 基线从中段起稳定在 23.3%–25.0%、终值 23.3%；capped（40 条）分支后在 45% 的有效评估中产出 gap 样本，而 growing memory 为 25%；capped 的累积率在分支后检查点维持 46.7%–48.0%，终值比 growing 高 6.7 个百分点。

## 6 · 能力与失败模式

**能做**：
- 组合**连续或时间重叠**的多事件（示例：前车 cut-in + 汇入 → 交叉车流 + 两侧超车；前车 merge → 另一车穿越 ego 路径）。
- NPC **响应 ego 而变化**（不是播放预录轨迹），且在 CARLA 对照中同时拿到最高 target contact（38.89%）与最高 critical-encounter（55.56%），同时 boundary violation 与 non-target contact 均为 0。
- 用 $\pi_{\text{ref}}$ 的成功 rollout 为每个场景提供**可解性实证**（benchmark 全 90 场景均有）。
- 用 40 条经验的 memory 把 gap 发现率从 23.3%（无 memory）抬到 45%（分支后）。

**不能做 / 明确弱点**：
- **不评测"视觉真实度"的定量指标**：只靠专家筛查（交互强度、状态-观测一致性、身份稳定性、渲染伪影），无可复现指标。
- **依赖单一真实数据源**：90 场景全部 Waymo-grounded，无 nuScenes / 其他城市形态的跨源验证。
- **视觉一致性无长时保证**：滚动只保留 3 个 latent frame 作 context，长 rollout 的漂移无量化分析。
- **VLM 主体实现绑定单一商用模型**（GPT-6 Astra），subagent 能力上限与成本均外部给定。
- **成功判据是二值**，$S\in\{0,1\}$ 把"擦边通过"和"从容通过"混为一谈（后者才由 C/E 部分区分）。

### 隐含假设 (Hidden Assumptions)

1. **可解性可由单个参考策略定义**：$S(\pi_{\text{ref}},\xi)=1$ 就断言场景可解。若 $\pi_{\text{ref}}$ 恰好掌握某种"仅它可得"的特权信息捷径，则场景对普通策略事实上不可解，benchmark 会系统性偏难。
2. **特权信息不泄漏给被测策略**：$\pi_{\text{ref}}$ 与 Adversarial subagent 都用特权状态 $s_t$，而 $\pi_{\text{test}}$ 只有 5 相机观测。二者信息集不同，"能力缺口"里混进了**信息差**而不只是**能力差**。
3. **结构化状态到像素的映射足够忠实**：整套闭环把 $s_{t+1}$ 当真值用；一旦 $\mathcal{W}$ 渲染出与 $s_{t+1}$ 不符的观测（遮挡错、身份漂移），策略看到的世界与物理世界脱钩，而系统只在专家筛查阶段抽查。
4. **"推理时暂停时间"不改变策略语义**：多速率调度假定暂停对策略行为无影响，即策略不对"决策间隔的物理时长"做隐式推理。
5. **事件组合的可加性**：把风险因子与事件"组合"起来即产生复合冲突，假定各事件之间不存在相互抵消效应（一个事件把 ego 逼出另一事件的危险区）。

## 7 · 与相关工作对比

| 工作 | 有可执行交通状态？ | 视觉来自真实数据？ | 事件/参与者行为自主生成？ | 有可解性证据？ |
|---|---|---|---|---|
| CARLA / MetaDrive | ✅（图形渲染） | ❌ 手工资产，sim-to-real gap | ❌ 需人工指定 | ❌ |
| DriveArena / Bench2Drive-R | ✅ | ✅（学习式合成） | ❌ 依赖给定 layout/轨迹 | 部分（顺序 rollout 打分） |
| MagicDrive / DriveDreamer(-2) / X-World / CausalDrive | 部分（条件化） | ✅ | ❌ 事件编码在外部 layout/轨迹 | ❌ |
| OmniDreams / DriveForge | 部分 | ✅（实时自回归） | ❌ | ❌ |
| ChatSim / AgentGarten | 部分 / ✅ | ✅ / 神经渲染 | 语言引导的**编辑**，非在线对抗 | ❌ |
| AdvSim / STRIVE / CompoSIA | 部分 | 部分 | ✅ 对抗生成 | STRIVE 会搜成功解；其余无 |
| VILTA | ✅ | — | ✅（VLM 编辑未来轨迹） | 部分 |
| **DriveVerse** | ✅ | ✅（OpenDWM） | ✅（VLM 在线 actor 控制 + 事件编排） | ✅ 每场景参考 rollout 实证 |

**面试 Tip**：被问"这和 DriveArena / Bench2Drive-R 差在哪"，一句话答——**"他们给的是能渲染的仿真器，我们给的是会自己设计考题的仿真器：VLM 代理负责出题（复合事件）、当 NPC（在线对抗）、当阅卷人（配对 rollout 判定 gap），并且每道题都有参考解作可解性背书，所以'难'不等于'坏题'。"** 追问成本就补一句：代价是 VLM 在环把决策率压到 1.25 Hz，且推理时仿真时间要暂停。

## 8 · GitHub-validated pitfalls (atlas 联动, 2026-12-12)

**repo 状态核查**：全文正文与图注中**未出现任何 `github.com` 超链接**；仅有 "Project Page Code Benchmark" 的**链接文字**（论文声明 "Our pipeline and benchmark will be publicly released"）。按铁律，**不引用任何 repo URL / issue 编号 / commit**。以下 3 条 pitfall 由 §6 失败模式 + §3.4 方法约束推导，**未经 issue 验证**。

1. **多速率调度在真实硬件上必然失同步** ← 失败模式：§6 隐含假设 4（"推理时暂停时间不改变策略语义"）+ 方法约束：§3.4 "每个 0.8 s 决策区间含 48 积分步与 16 相机帧"且"Simulation time pauses during model inference"。
   *机制*：cfg 里 60/20/1.25 Hz 是**仿真时间**的比例，不是 wall-clock。若你把这块接到自己的仿真器（例如用真实 `time.time()` 驱动），一旦 $\mathcal{W}$ 前向超过 0.8 s，chunk 边界就会错位——策略拿到第 $t$ 帧而状态已推进到 $t+k$，闭环变成开环。复现前提：必须实现"暂停/恢复仿真时钟"的钩子，否则所有 SR 数字不可比。

2. **长 rollout 的视觉-状态漂移只在专家抽查处兜底** ← 失败模式：§6 "视觉一致性无长时保证"（滚动仅保留 3 个 latent frame）+ 方法约束：§3.4 "retain three previously generated latent frames as context and generate the next chunk"。
   *机制*：3 帧 latent context 是短窗口自回归，误差随 chunk 数累积；一旦渲染出的车辆外观/位置偏离 $s_{t+1}$，策略的输入分布就开始偏离评测分布，而系统**没有任何自动一致性指标**（§4.1 的一致性检查是人工专家阶段）。工程上必须自己加一层 state↔bbox 重投影校验，否则 SR 会同时受"策略差"和"渲染漂"两种原因污染，无法归因。

3. **VLM 在环使 actor 数量成为硬扩展边界** ← 失败模式：§6 "VLM 主体绑定单一商用模型" + "NPC 决策 4 Hz" + 方法约束：§1.1 Adversarial subagent 需为 "designated actors" 逐个产出短时域控制提案。
   *机制*：单次 0.8 s 决策窗口内要为所有受控 actor 完成推理；actor 数 $N_a$ 增大时调用数线性增长，而窗口长度固定。落到部署上表现为"想加第 6、第 7 个对抗车辆就崩时间预算"，而不是"模型不够聪明"。想扩展，只能减少受控 actor（其余走规则）或把 VLM 换成蒸馏出的小控制器——后者会改变论文所述的"agentic"语义。

---

[← Back to Navigation & Driving-Simulation README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文（截断版）· 未在真机复现的数字标 `UNVERIFIED`
> 说明：§4 中 GPU / 显存 / 延迟 / FPS / 成本等项论文**未报告**，正文未填任何估计值；§3 的 OS=41.0 与进度换算为**玩具示范**，非论文实验；文中所有 SR/CR/IV/C/E/OS、DS、百分比与频率均逐字取自原文表格与 §3.4。

[//]: # "<!-- source: https://arxiv.org/abs/2612.17071 -->"
