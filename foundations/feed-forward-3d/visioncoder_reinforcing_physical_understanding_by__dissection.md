[//]: # "<!-- ontology-5axis
problem: reconstruction
representation: n/a
sensor: mono
paradigm: generative
time: feed-forward
ref: ../../cheat-sheet/ontology.md §5
-->"

# VisionCoder：把世界重建为可执行代码，以强化物理理解 (VisionCoder: Reinforcing Physical Understanding by Reconstructing the World as Executable Code)

> **发布时间**：2026 年 12 月（arXiv:2612.48731）
> **论文 / 模型名**：VisionCoder（训练环境 VisionCoder-Sim，范式名 Code as Generator）
> **核心定位**：让 MLLM 从视频中把交互式 3D 物体**重建为可执行的 MuJoCo 仿真程序**，用物理引擎的确定性反馈做 RL —— 只靠"可仿真 3D 资产"就能扩规模，不需要人标注、参考代码、机器人轨迹，且零样本迁移到视觉编程 / 空间 VQA / 机器人操作。

现有的物理理解后训练只有两条路：空间 QA 训练能扩规模但**不产生物理交互**（答错不受重力惩罚）；机器人 agent 训练有交互但**与具体本体/场景/任务强耦合**（不可独立扩展）。本文的结论是：物体的力学（尺度、接触稳定、运动学关节、力响应）**是物体内蕴的，与夹爪无关** —— 所以把监督信号建在"物体级可执行仿真代码"上，就能同时获得物理交互反馈与无本体扩展性。

---

## X-Ray 开场

论文要解决的问题是：**MLLM 的"物理理解"缺一个既能闭环校验、又不绑定机器人的监督信号**。它提出的做法是把物理感知写成"逆综合"问题——给定物体交互视频（环绕 + 推动-保持-释放），模型写一段 MJCF 可执行仿真程序，在 MuJoCo 里跑，只有**同时通过六项物理可行性硬检查**的提交才能拿分，分数由尺度 / 形状 / 关节 / 力响应加权得出。对 spatial AI 研究者意味着什么：**"渲染相似度"是可以被 hack 的（悬浮的盖子、互穿的罩子照样剪影像），而"物理引擎跑一遍"不能**；这套确定性、非可微的 verifier 就是后训练物理理解的一个可扩展 reward 源，并且它给出的先验会零样本溢出到几何、空间推理和操作 —— 即使视觉编码器全程冻结。

---

## 📍 研究全景时间线

```
inverse graphics [37,70,22,66]
      │
      ├──▶ 视觉编程 / visual coding：SVG / HTML / Blender / 3D 场景
      │        [63,60,44]，经执行反馈 [77,31] 或渲染相似度 RL [61,45,78]
      │        ├── 瓶颈：只查外观 → "看起来对"的程序可违反重力
      │        └── CodingDINO [78]：多格式视觉编程 RL（0.021 CD / 0.922 VS / 0.510 Edge F1）
      │
      ├──▶ real-to-sim 重建 + 交互仿真 benchmark
      │        [33,43,48,80,46,16,19,51,38]；PhysCodeGym [62]、RIFT [71]、RoboSimReady [39]
      │        └── 瓶颈：做资产恢复 / 做评测，不用于后训练通用 MLLM
      │
      ├──▶ 空间 QA 监督：SpatialVLM [13]、SpatialRGPT [17]、PhysEvolve [32]
      │        benchmark：VSI-Bench [74]、MMSI-Bench [75]、PhysBench [18]、EmbodiedLab [24]
      │        └── 瓶颈：评分落在"孤立答案"层面，不做 3D 物理综合
      │
      ├──▶ 世界模型：未来像素 [54] / 潜变量视频 [5,26]
      │        └── 瓶颈：物理是隐式的、被动前向预测
      │
      ├──▶ 机器人本体 RL 后训练：RUAs
      │        AgenticRoboRL [47]、PEAR/RURL [65]、Fast-RUA [30]、Native-RUA [69]、
      │        Datum [79]、RUA-R1 [73]、PyRUA [64]；VLA [9,34,8,49]
      │        └── 瓶颈：优化 robot-in-the-loop 控制，绑定 embodiment / action harness
      │
      ▼
★ 2026.12  VisionCoder（本文）· Code as Generator
      物体级可执行仿真代码 + 物理门控确定性 reward + agentic RL
      只用单物体重建训练 → 零样本跨 3 域（视觉编程 / 免工具空间 VQA / 机器人操作）
      └── 本文局限：
          · 仅单物体、台面级、刚体+关节；细拓扑（孔洞）反而略退化
          · 依赖 metadata m（类别 / 总质量 / 地面网格间距）
          · 与 GPT-6 Astra / Opus 5.5 仍有大差距；RoboCasa365 多物体长程收益最小
          · 冻结视觉编码器 → 不改变视觉表征，只改"推理侧"
          · 全程 sim-to-sim（参考资产本身也是可仿真资产），未涉真机
```

---

## 1 · 核心架构 / 方法总览

论文的三个设计原则（§3 开头原文的三条）：

1. **逆综合**：把物理感知写成"可执行仿真程序的逆合成"，让物理信念承担动力学后果，而**不需要机器人**（§3.1、§3.2）。
2. **门控 + 动力学加权**：乘性物理可行性门 + 动力学加权规则，使策略梯度**无法利用纯视觉捷径**（§3.3）。
3. **冻结视觉骨干 + 物体内 on-policy RL**：所有提升都必须来自"在不变视觉 token 上更强的物理推理"（§3.4）。

### 1.1 系统 / 组件对比表

| 模块 | 输入 | 输出 | 训练与推理差异 |
|---|---|---|---|
| 任务构造（Code as Generator） | 两阶段视频 $V$（① 物体静置于标定棋盘格地面、相机环绕 → 3D 几何与度量尺度；② 逐个推动可动部件、保持、释放 → 运动学连通性、关节限位、力响应）+ 复合关键帧板 $K$ + 标量 metadata $m$（类别、总质量、地面网格间距） | 任务 $q=(V,K,m)$ | 不适用（数据构造阶段，无训练/推理之分） |
| 策略（MLLM） | $q$ 与多轮交互历史 $h_t$ | 每轮动作 $a_t$（shell 执行 / 文件编辑 / 图像查看 / 规划）；最终提交一段 MJCF 仿真程序 $c$ | **训练**：采样 $G=8$ 条轨迹 per object 做 on-policy RL；**推理**：同 harness，但奖励关闭，单次提交 |
| 视觉编码器 + 多模态 projector | 视频帧 / 图像 | 视觉 token | **全程冻结**（SFT 与 RL 都不更新）—— 这是本文的对照实验设计，而非效率选择 |
| VisionCoder Agent（训练 harness $\mathcal{H}$） | 动作 $a_t$、沙箱状态 $z_t$ | 新状态 $z_{t+1}$、观测 $o_t$ | **仅训练期启用**；推理期免工具空间 VQA 完全不用，机器人操作用 HexaShell [23] |
| 沙箱 | 提交程序 $c$ | 多视图渲染 + 本地 MuJoCo 可执行结果 | 与参考资产 $c_q^{\mathrm{ref}}$ 和评估器**严格隔离**；奖励只赋给最终提交 |
| 物理可行性门（6 项硬检查） | $c$ | 通过 / 不通过（二值） | 确定性、无学习参数、非可微；训练与评测同规则 |
| 保真度打分器 | 候选 rollout $Y_c$、参考 rollout $Y_q^{\mathrm{ref}}$ | $s_{\mathrm{scale}}, s_{\mathrm{shape}}, s_{\mathrm{joint}}, s_{\mathrm{beh}}$ → $F$ | 参考 rollout 由隐藏源资产 $c_q^{\mathrm{ref}}$ 在**同一探针套件 $\mathcal{U}$** 下生成；从不比较代码 token |
| 优化器（MoE RL） | 轨迹组 + 重放专家路由 | 梯度更新 | 训练引擎与 rollout 引擎分离 → 用 R3 [50] + TIS [76] 对齐 |

### 1.2 关键机制：Code as Generator

**⚡ Eureka Moment**：**不要拿"渲染图有多像"当奖励，拿"在物理引擎里被推一下之后的反应有多像"当奖励，而且不通过六项硬检查直接给 0 分。** 原文的杀手论据：一个悬浮的盖子在静态剪影上分数很高，一受到重力就掉下去；一个互穿的罩子会卡死；一个方向搞反的合页会抵抗施加的力 —— 视觉捷径在仿真里**立刻崩塌**。

配套的第二个洞见是**判分对象的选择**：因为只比较"行为 rollout"而不比较代码语法，结构完全不同的程序（例如用 primitive 装配出的、尺度/轮廓/运动学都对的方案）可以拿同样的分 —— 于是**不需要任何人工参考程序**，任何可仿真 3D 资产都变成一个可验证 RL 任务。

第三个洞见（消融支撑）：**外观-only RL 在 2D 视觉编程上能追平完整方法（CC-HARD VisualScore 0.960 vs 0.956），但在机器人操作上比 SFT 还要更差（RoboDojo 25.4% → 24.6%，RoboTwin 2.0 52.8% → 50.4%）** —— 证明"多练 RL / 多练编程"不是收益的来源，**奖励的内容**才是。

### 1.3 信息流 ASCII 图

```
                ┌──── 两阶段交互视频 V + 关键帧板 K + metadata m ────┐
                │                                                    │
                ▼                                                    │
        ┌───────────────┐   a_t ~ π_θ(·|h_t)                         │
        │  MLLM 策略     │◀──────────────────────┐                  │
        │ (Qwen4-35B-A3B│                       │                  │
        │  视觉编码器+   │   (z_{t+1},o_t)=H(z_t,a_t;q)              │
        │  projector 冻结)│                      │                  │
        └───────┬───────┘                       │                  │
                │ 提交 MJCF 程序 c               │                  │
                ▼                               │                  │
   ┌────────────────────────────────┐           │                  │
   │ 隔离容器：MuJoCo 标准化物理     │           │                  │
   │  6 项硬检查（乘性门）           │           │                  │
   │   clean MJCF 加载 / 显式碰撞几何│           │                  │
   │   重力下静置平衡 / 无互穿       │           │                  │
   │   可动件持久运动学附着 / 数值稳定│           │                  │
   └───────┬────────────────┬───────┘           │                  │
   不通过 │                │ 通过              │                  │
      R=0 ▼                ▼                  │                  │
                 ┌───────────────────────┐      │                  │
                 │ F = (3·s_scale + 4·s_shape + 7·s_joint + 4·s_beh)/18 │
                 │  ← 与 S(c_q^ref; U) 的 rollout 比较（同一探针 U）│
                 └──────────┬────────────┘      │                  │
                            │ R(τ,q)             │ 多轮 write→sim→   │
                            ▼                    │ revise（上限 90 轮）│
                 ┌──────────────────────┐        │                  │
                 │ 物体内 RLOO 优势      │────────┘                  │
                 │ A_qi = R_qi − mean(others)  (G=8)                 │
                 │ 丢弃 max−min < 0.08 的组                          │
                 └──────────┬───────────┘                          │
                            ▼                                      │
                 R3 路由重放 + TIS(ratio≤2) 更新 π_θ ────────────────┘

           零样本迁移（权重完全相同，无任务特化）
   ┌──────────────────┬────────────────────┬────────────────────────┐
   │ 视觉编程          │ 免工具空间 VQA      │ 机器人操作（HexaShell）│
   │ 3DHarness/CC-HARD │ VSI-Bench/MMSI     │ RoboDojo/RoboTwin2.0/  │
   │ DrawAI-Bench Lite │ （无工具、无代码执行）│ RoboCasa365（skills off）│
   └──────────────────┴────────────────────┴────────────────────────┘
```

---

## 2 · 数学核心

📌 **Napkin Formula**

$$R(\tau,q)=\mathbf{1}\!\left[c_\tau\in\mathcal{C}_{\mathrm{phys}}(q)\right]\cdot\frac{1}{18}\left(3s_{\mathrm{scale}}+4s_{\mathrm{shape}}+7s_{\mathrm{joint}}+4s_{\mathrm{beh}}\right)$$

一句话直觉：**物理可行性是"乘性的、不给即零"的前提；分数里 11/18 = 61.1% 的权重压在关节与力响应这两个"只有动起来才知道"的项上。**

### 2.1 目标：逆问题 → 前向问题

**目标**：从观测反推一段能同时解释"静置几何"与"受力响应"的程序。

**公式**：

$$Y_{c}=\mathcal{S}(c;\mathcal{U}),\qquad Y_{q}^{\mathrm{ref}}=\mathcal{S}(c_{q}^{\mathrm{ref}};\mathcal{U})$$

$$c^{\star}(q)\in\underset{c\in\mathcal{C}_{\mathrm{phys}}(q)}{\arg\max}\;F\!\left(Y_{c},\,Y_{q}^{\mathrm{ref}}\right)$$

**变量说明**：$\mathcal{S}$ 为物理引擎（MuJoCo）执行器；$\mathcal{U}$ 为**同一套**物理探针（静置稳定性检查 + 受控力施加）；$c_{q}^{\mathrm{ref}}$ 是隐藏的源 3D 资产，既用于渲染输入 $V$，也用于生成参考行为，**从不作为目标程序暴露、从不按语法比较**；$\mathcal{C}_{\mathrm{phys}}(q)$ 为门后的可行集。

**直觉**：这像"黑盒系统辨识"里的行为等价判据 —— 从 $V$ 推 $c$ 是逆问题（欠定：关着的门和抽屉外观可完全一致），执行 $c$ 解前向问题（可验证）。判据是**行为等价**而非**结构等价**，因此不做任何 reference program。

### 2.2 门控奖励

**目标**：堵死视觉捷径的 reward hacking。

**公式**（与上式同）：

$$R(\tau,q)=\begin{cases}w_{\mathrm{scale}}s_{\mathrm{scale}}+w_{\mathrm{shape}}s_{\mathrm{shape}}+w_{\mathrm{joint}}s_{\mathrm{joint}}+w_{\mathrm{beh}}s_{\mathrm{beh}}, & c_\tau\in\mathcal{C}_{\mathrm{phys}}(q)\\ 0, & \text{otherwise}\end{cases},\qquad (w_{\mathrm{scale}},w_{\mathrm{shape}},w_{\mathrm{joint}},w_{\mathrm{beh}})=\tfrac{1}{18}(3,4,7,4)$$

**四轴定义**（§3.3 原文）：度量尺度（3D 包围盒尺寸的 log-ratio 一致）、多视形状（闭/开姿态剪影 IoU）、关节（Hungarian 匹配关节类型 / 轴 / 枢轴 / 范围 / 扫掠体积 IoU）、力响应行为（开启阈值、驱动响应、释放后静置姿态、稳定性）。权重和为 1，关节 + 行为 = 11/18 = **61.1%**。

**六项硬检查**：clean MJCF 加载、显式碰撞几何、重力下静置平衡（不倾倒/不滑移/不下沉）、无互穿、可动件持久运动学附着、数值仿真稳定。任何缺失 / 无法解析 / 物理不可行的提交 **R=0**。

**为什么必须乘法门**：软惩罚项下，"漂浮盖 + 优秀静态剪影"仍可拿到可观静态分（原文明确点名）。

### 2.3 物体内 RLOO 优势

**目标**：类别难度方差极大 → 原始 reward 把"策略质量"和"任务难度"混淆。做法：**只在对同一物体采样的轨迹之间算相对优势**。

$$A_{qi}=R_{qi}-\frac{1}{G-1}\sum_{j\neq i}R_{qj},\qquad G=8$$

**过滤**：组内极差 $\max_i R_{qi}-\min_i R_{qi}<0.08$ 的整组丢弃（低信号更新）。**直觉**：这是一个零基线、零 critic 的组内对比；即使组里所有 rollout 都物理可行，尺度/关节/行为的**细粒度**提升仍能被奖励（对应原文 Fig. 8 的说法）。

### 2.4 稳定化 MoE 策略优化

**目标**：长程 rollout 在独立推理引擎上采样、在训练引擎上更新梯度 → MoE 的**专家路由漂移**与 log-prob 不匹配会摧毁 on-policy RL。

**公式**：

$$J_{\mathcal{B}}(\theta)=\frac{1}{N}\sum_{q\in\mathcal{B}}\sum_{i=1}^{G}\sum_{k\in\mathcal{M}_{qi}}A_{qi}\,\operatorname{sg}\!\left[\min\!\left(2,\frac{p_{qik}(\theta)}{p_{qik}^{\mathrm{roll}}}\right)\right]\log p_{qik}(\theta)$$

**变量**：$p^{\mathrm{roll}}$ / $p(\theta)$ 为同一前缀、重放专家路由下生成 token $k$ 的 rollout / 训练器概率；$\operatorname{sg}[\cdot]$ 停梯度；$N=\sum_q\sum_i|\mathcal{M}_{qi}|$ 对全部可训练 token 归一化；上限 $\min(2,\cdot)$ 即 TIS 截断。

**直觉**：**优势只做系数，重要性比被截断且不上梯度** —— 方向（$A$）保留，幅度（ratio）限幅，从而同时压掉 MoE 路由不一致与长程 off-policy 抖动的两重风险。R3（rollout routing replay）[50] 把专家路由对齐到 rollout 时的选择，TIS [76] 兜住残余 log-prob 失配。

---

## 3 · 带数字走一遍（玩具设定，非论文数字）

**玩具场景**：一个带铰链盖的杯子。$G=8$ 条 rollout，只看前两条。

**(a) 门的作用**

- 候选 A（悬浮盖）：$s_{\mathrm{scale}}=0.95,\; s_{\mathrm{shape}}=0.90$（静态剪影极好），但重力下盖向下掉 → **静置平衡检查失败** → $R=0$。
- 候选 B（互穿罩）：$s_{\mathrm{scale}}=0.90,\;s_{\mathrm{shape}}=0.85$，罩体与杯壁互穿 → **互穿检查失败** → $R=0$。
- 候选 C（正确铰链）：$s_{\mathrm{scale}}=0.90,\;s_{\mathrm{shape}}=0.80,\;s_{\mathrm{joint}}=0.70,\;s_{\mathrm{beh}}=0.60$

$$R_C=\frac{3(0.90)+4(0.80)+7(0.70)+4(0.60)}{18}=\frac{2.70+3.20+4.90+2.40}{18}=\frac{13.20}{18}\approx 0.733$$

若把门去掉、改用"加权软惩罚"，候选 A 仍可凭静态项拿到 $\frac{3(0.95)+4(0.90)}{7}\approx 0.921$ —— 这正是本文拒绝软惩罚的定量理由。反过来看权重：在 $R_C$ 中，静态两项（尺度+形状）贡献 $5.90/13.20\approx 44.7\%$，**关节+行为贡献 8.00/13.20 ≈ 55.3%**（玩具例子，与论文报告的 61.1% 权重口径略有差异，因为损失来自实际得分而非满分）。

**(b) RLOO 的一句算例**

设某物体的 8 条轨迹奖励为 $\{0.733,\,0.60,\,0.55,\,0.50,\,0.45,\,0.40,\,0.35,\,0.30\}$。组内极差 $0.733-0.30=0.433>0.08$ → 保留该组。对第 1 条：

$$A_{q1}=0.733-\frac{1}{7}(0.60+0.55+0.50+0.45+0.40+0.35+0.30)=0.733-\frac{3.15}{7}=0.733-0.45=+0.283$$

对最差那条（$0.30$）：$A_{q8}=0.30-\frac{1}{7}(0.733+0.60+0.55+0.50+0.45+0.40+0.35)=\;0.30-0.512\approx-0.212$。**正负对称地围绕"同物体同侪均值"漂移** —— 换个更容易的物体，全部 8 条都在 0.85 以上时，优势仍只反映**组内相对好坏**，不被"物体难度"污染。

**(c) TIS 截断的手算**

若某 token 在训练器上的概率是 rollout 的 3 倍，ratio $=3>2$ → 被截到 2，梯度系数为 $A_{qi}\cdot 2$（且该项被 stop-gradient 保护，不产生"把概率往上推"的二次梯度）。

---

## 4 · 工程视角

**论文未报告** 任何推理延迟 / VRAM / FPS / 吞吐 / 硬件型号。以下只列论文确实给出的算力侧数字：

| 维度 | 论文给出的量 | 说明 |
|---|---|---|
| 基座模型 | Qwen4-35B-A3B [59]（MoE） | SFT 与 RL 全程冻结 vision encoder + multimodal projector |
| SFT 冷启动数据 | 从零样本策略采样中保留 **587** 条高轨迹（$R\ge 0.75$），且要求通过完整性检查并做"主动视觉自检" | 无外部 teacher |
| RL 步数 | **60** 步 on-policy RL，覆盖 **960** 个不同物体 | Fig. 3 / Fig. 4 的 scaling 曲线 |
| 每物体采样数 | $G=8$；组内极差 $<0.08$ 丢弃 | 见 §2.3 |
| 课程 | 三阶段难度课程，batch 中 hard zero-score 物体 4 → 6 | §B.3（附录，正文仅给结论） |
| 交互轮次上限 | **90 轮**（harness 上限） | 主动 wrap-up 比例：SFT 55.3% → RL 93.3% |
| 输出预算（编码类基准） | 3DHarnessBench 60-min cap、100 tasks；CC-HARD 100 calls / 128 tasks；DrawAI-Bench Lite 100 calls / 80 tasks | 官方预算，模型间一致 |
| 推理侧思考 token | RoboTwin 2.0：84.1k → 48.0k（**−43%**）；3DHarnessBench：123.0k → 74.1k（**−40%**）；CC-HARD 仅 **+6%**；8 个迁移基准中 **7 个**下降 | Fig. 9，在匹配 reasoning-effort 设置下 |
| 训练稳定性开销 | R3 路由重放 + TIS（ratio 截断上限 2） | 推理引擎与训练引擎分离是必需项，非可选优化 |
| 引擎 / 硬件 | **论文未报告** | MuJoCo 为标准物理设置，但具体版本与并行度正文未给 |

**trade-off 读数（可由上文推导，非新数字）**：

- **算力花在"多轮"而不是"多参数"上**：视觉塔冻结 → 视觉 token 不变，全部收益来自 LM 侧推理；代价是每个物体要跑长程 agent 轨迹（最多 90 轮 shell/编辑/看图）。
- **奖励计算成本 vs 数值风险**：reward 确定性、非可微、无 learned verifier（=> 省掉 verifier 训练与 drift 风险），但每一步 RL 都要真的跑 MuJoCo + 渲染多视图，且必须在**隔离容器**里做（沙箱隔离是安全/正确性约束）。
- **效率的红利体现在 token 数而非墙钟**：wrap-up 比例从 55.3% 跳到 93.3% 与下游 token 下降方向一致 —— 说明模型"更早收手"，但**整体 wall-clock 延迟论文未报告**。

---

## 5 · 数据与评测

### 5.1 训练数据：VisionCoder-Sim

- **构成**：**6,311** 个交互式 3D 物体，覆盖 **1,309** 个类别；划分为 **6,161** 训练任务 + **150** 验证任务。
- **资产来源**：从 **六个公开仓库**聚合后做筛选与物理验证（正文引 [21, 68, 12, 41]；筛选管线与来源统计在附录 §A.1，正文未展开）。
- **物理引擎**：MuJoCo [67]，程序格式 MJCF。
- **任务形态**：$q=(V,K,m)$；$V$ 为两阶段视频（① 棋盘格地面上静置环绕 → 几何+度量尺度；② 逐件推动-保持-释放 → 运动学+限位+力响应）；$K$ 为复合关键帧板；$m$ 为标量 metadata（**物体类别、总质量、地面网格间距**）。
- **监督来源**：无人工标签、无参考程序、无机器人轨迹 —— 参考行为由隐藏源资产 $c_q^{\mathrm{ref}}$ 在同一探针套件 $\mathcal{U}$ 下生成。
- **SFT 数据**：自举采样得到的 587 条轨迹（$R\ge 0.75$）。

### 5.2 评测设置（讲条件，不只给结论）

| 域 | 基准 | 规模 / 设置 | 指标 |
|---|---|---|---|
| 物理重建 | VisionCoder-Sim 验证集 | 150 任务 | mean rule-based reward |
| 视觉编程（3D） | 3DHarnessBench [44] | 100 tasks，**60-min cap**，单图合成 Blender Python，在 VisionCoder Agent 内运行，官方 scorer，**2-run mean**；无效提交得 0 相似度并施加官方 Chamfer 惩罚 | SigLIP2 ↑ / Chamfer distance (CD) ↓ |
| 视觉编程（2D） | CC-HARD [29] | 128 tasks，**100 calls** | CLIP ↑ / VisualScore ↑ |
| 视觉编程（2D，可编辑 SVG） | DrawAI-Bench Lite [11] | 80 tasks，**100 calls** | SSIM ↑ / Edge F1 ↑ |
| 空间 VQA（**免工具、单次通过、纯文本作答**） | VSI-Bench [74] | **5,130** video questions，**32 uniform frames**，8-task unweighted mean | Avg. ↑ |
| 空间 VQA（免工具） | MMSI-Bench [75] | **1,000** multi-image questions | Acc. ↑ |
| 机器人操作（**零样本**） | RoboDojo [15] | **1,020** episodes = 34 tasks × 10 layouts × 3 seeds | SR ↑ / Score ↑（含 per-task score） |
| 机器人操作（零样本） | RoboTwin 2.0 [14] | **750** episodes = 50 tasks × 15 seeds | SR ↑ / Score ↑ |
| 机器人操作（零样本） | RoboCasa365 [53] | **1,500** episodes = 50 tasks × 30 seeds | SR ↑ |

**关键条件（防误读）**：
- 所有模型用**统一 harness**：机器人操作用 HexaShell [23]，**prebuilt skills 已禁用**；三套操作基准的 layouts 与 seeds 在模型间完全一致。
- 视觉编程与 VQA 的**已发表分数**（含 frontier 模型）仅作 context，因为外部 harness / 推理预算不同；**受控比较严格限定在 Qwen4-35B-A3B、VisionCoder-SFT、VisionCoder 三者之间**。
- 免工具空间 VQA 是**单次通过文本作答，无工具、无代码执行**；且视觉塔冻结 → 进入 LM 的视觉 token 严格逐位相同（这是本文"表征是否改变"的判据）。
- 机器人操作在 **RoboCasa365** 上仅正文/Table 2 报告 SR（无 Score 列）。

### 5.3 主要数字（逐字引用论文）

| 模型 | 3DHarness SigLIP2 / CD | CC-HARD CLIP / VS | DrawAI SSIM / Edge F1 | VSI-Bench Avg. | MMSI-Bench Acc. | RoboDojo SR / Score | RoboTwin 2.0 SR | RoboCasa365 SR |
|---|---|---|---|---|---|---|---|---|
| GPT-6 Astra [56] | 0.941 / 0.010 | 0.934 / 0.951 | 0.889 / 0.841 | 48.8% | 69.1% | 72.2% / 77.9 | 92.1% | 63.4% |
| Opus 5.5 [4] | 0.962 / 0.009 | 0.916 / 0.938 | 0.907 / 0.861 | 50.3% | 74.5% | 61.2% / 68.1 | 87.6% | 42.1% |
| Gemini 3.1 Pro [28] | 0.904 / 0.016 | – | 0.832 / 0.763 | – | – | – | – | – |
| Qwen 3.8 Max [58] | 0.913 / 0.017 | 0.843 / 0.868 | – | 40.2% | – | – | – | – |
| DeepSeek-V4.1-Flash [20] | 0.872 / 0.021 | 0.870 / 0.894 | 0.632 / 0.329 | 38.5% | 60.2% | 33.0% / 40.2 | – | – |
| Qwen3.8-27B [58] | 0.436 / 0.073 | 0.822 / 0.768 | 0.604 / 0.165 | 18.3% | 34.1% | 16.5% / 22.4 | – | – |
| **Qwen4-35B-A3B [59]** | 0.901 / 0.019 | 0.848 / 0.879 | 0.677 / 0.571 | 30.3% | 51.0% | 26.3% / 31.4 | 54.9% | 9.5% |
| VisionCoder-SFT | 0.905 / 0.018 | 0.869 / 0.919 | 0.706 / 0.578 | 30.7% | 50.0% | 25.4% / 30.8 | 52.8% | 8.9% |
| **VisionCoder** | **0.922 / 0.012** | **0.926 / 0.956** | **0.726 / 0.603** | **33.7%** | **53.5%** | **29.8% / 35.0** | **60.1%** | **11.1%** |

其他明确数字：
- 3DHarnessBench CD 降幅 **37%**（0.019 → 0.012）；Uni3D similarity 0.333 → 0.344；**median Betti error 略升 0.770 → 0.824**。
- VSI-Bench 分项（相对 Qwen4-35B-A3B）：Route planning **+10.8**、Room size **+6.5**、Relative direction **+6.1**、Object size **+5.8** pp；负向/近零：Object count **+0.3**、Appearance order **−2.1**、Absolute distance **−1.0** pp。
- 对照第三方：CodingDINO [78]（多格式视觉编程直接训练）报 0.021 Chamfer、0.922 VisualScore、0.510 Edge F1，对比 VisionCoder 的 0.012 / 0.956 / 0.603（**原文注明 base model 与训练数据不同**）。
- RL 训练动态：online rollout reward 0.415（step 1）→ 最后五步均值 **0.686**；净增益 $\Delta$ 从 +0.112 到 +0.368；验证 reward 0.476（Qwen4-35B-A3B）/ 0.555（SFT）→ **0.665**；batch 零样本基线 $R_{\mathrm{base}}$ 稳定在 **0.30** 附近。
- 加权增益分解：运动相关项贡献 **66.9%** vs 静态几何 **33.1%**（2.0×）；force-response +0.166（0.598 → 0.765）、articulation +0.094（0.513 → 0.608）、scale +0.105、shape +0.085。
- 仅条件于通过六项检查的提交：articulation + force-response 占条件质量增益 **77.9%**（3.5× 静态几何；2.5× 未加权）；scale 0.675 → 0.712、shape 0.664 → 0.681、articulation 0.602 → 0.635、force-response 0.701 → 0.799。
- 六项检查通过率 **85.3% → 95.7%**；90 轮上限前主动 wrap-up **55.3% → 93.3%**。
- 分域 scaling：3DHarness CD 在 step 30 已拿到大部分降幅（0.018 → 0.012），SigLIP2 到 step 45 仍在升（0.905 → 0.922）；MMSI 单调 50.0% → 50.7% → 52.5% → 53.5%；RoboTwin 2.0 / RoboDojo / RoboCasa365 均越过 Qwen4-35B-A3B 并在 step 60 前持续单调、未饱和。
- 消融（Table 3，无 RL / 外观-only RL / 完整）：VisionCoder-Sim reward 0.555 / 0.599 / 0.665；3DHarness 0.905/0.018 → 0.914/0.016 → 0.922/0.012；CC-HARD VS 0.919 / 0.960 / 0.956；VSI 30.7% / 32.1% / 33.7%；MMSI 50.0% / 52.4% / 53.5%；RoboDojo 25.4%/30.8 → 24.6%/29.8 → 29.8%/35.0；RoboTwin 52.8% → 50.4% → 60.1%（相对外观-only：RoboDojo **+5.2**、RoboTwin **+9.7**）。
- 外观-only RL 在 3DHarness CD 上只拿到 **1/3** 的降幅、VisionCoder-Sim 上只拿到 **40%** 的增益、VSI-Bench 上约 **一半** 的提升。

---

## 6 · 能力与失败模式

### 能做

- **跨格式 3D 几何迁移**：只用 MJCF 训练，却改善了 Blender Python（CD 0.019 → 0.012；定性例：Chamfer 0.026–0.045 → 0.002–0.007，SigLIP2 升到 0.92–0.97）与可编辑 SVG（SSIM 0.84 → 0.95、Edge F1 0.68 → 0.94 的定性例）。
- **解决物理约束失败**：定性四个关节物体（carafe / trash can / bucket / cake stand），基线产出漂浮盖、脱开把手、互穿罩 → $R=0.00$；VisionCoder 改为铰链锚定、双枢轴跨接、分离阶式穹顶 → $R=0.80\text{–}0.89$。
- **空间推理内化（无工具）**：在视觉 token 完全不变的前提下，VSI-Bench +3.4 / MMSI-Bench +2.5 pp，且增益**选择性**集中在 3D 布局、视点朝向、度量尺度。
- **操作迁移**：RoboDojo +3.5 pp（per-task +4.4）、RoboTwin 2.0 +5.2 pp、RoboCasa365 +1.6 pp，全部零样本、零机器人数据。
- **推理效率**：8 个迁移基准里 7 个 token 下降，最大 −43% / −40%。

### 不能做 / 弱项

- **细拓扑不行**：median Betti error **变差**（0.770 → 0.824）—— VisionCoder-Sim 依赖 primitive 装配而非精细表面网格，孔洞与腔体的信号不足。
- **非几何任务接近无增益甚至负**：Object count +0.3、Appearance order −2.1、未标定的房间尺度 Absolute distance −1.0 pp；作者明确把这些当"天然负对照"。
- **多物体长程场景收益小**：RoboCasa365（厨房、多物体）从单物体预训练获益最少（9.5% → 11.1%）。
- **与 frontier 差距仍大**：RoboDojo 29.8% vs GPT-6 Astra 72.2%；RoboTwin 60.1% vs 92.1%；MMSI 53.5% vs 74.5%。
- **SFT 单独有害**：VisionCoder-SFT 在三套操作基准**全部**低于 Qwen4-35B-A3B（26.3→25.4、54.9→52.8、9.5→8.9），MMSI 也掉 51.0 → 50.0。
- **外观-only RL 更糟**：在 SFT 之上进一步下滑（RoboDojo → 24.6%、RoboTwin → 50.4%）。
- **不改变视觉表征**：vision encoder + projector 冻结，所以本文能声称的只是"LM 侧推理变了"；感知侧的失败不会被修。

### 隐含假设 (Hidden Assumptions)

1. **度量信息在输入里可读出**：$V$ 第一阶段是"标定棋盘格地板上的静置环绕"。若视频无标定平面（手持、无参照、尺度歧义），$s_{\mathrm{scale}}$（3D 包围盒 log-ratio）就变成病态目标。
2. **质量是"给定"而非"推断"**：metadata $m$ 明确包含**总质量**与**地面网格间距**。因此 $s_{\mathrm{beh}}$（力响应）部分是在"已知质量"条件下评估；从野外视频端到端推断质量这一能力**未被测试**。
3. **可动性可通过"推-保持-释放"穷尽观测**：若关节不可见 / 非外置驱动（弹簧、内部联动、需要拆卸），第一阶段视频里观测不到，逆问题欠定。
4. **物体可表达为刚性体 + 关节的 MJCF primitive 装配**：可变形（软体）、流体、布料、颗粒物**落在假设之外**。
5. **"正确"是相对同一套 MuJoCo 标准物理设置而言**：参考 rollout $Y_q^{\mathrm{ref}}$ 也由仿真生成 —— 这是 **sim-to-sim** 自洽性，不建模接触参数 / 摩擦 / 阻尼的 sim-to-real 差距。
6. **行为等价即可接受**：不比较程序结构 ⇒ 若存在与参考资产"探针 $\mathcal{U}$ 下行为一致但因果结构不同"的解（例如用滑动伪装铰链），奖励无法分辨。$\mathcal{U}$ 的覆盖度即判分上限。
7. **四轴 + 六检查已足够稠密**：奖励是确定性非可微的，没有任何学习式 verifier 补足门与权重未覆盖的物理属性（如质量分布、惯量张量）。
8. **瓶颈在 LM 侧**：冻结视觉塔是一个方法论对照，同时也是一个假设——一旦感知 token 本身丢掉了尺度/接触线索，本训练路径无法补救。

---

## 7 · 与相关工作对比

| 路线 | 代表工作 | 监督信号 | 是否闭环物理校验 | 是否绑定本体 | 零样本溢出 | 主要瓶颈 |
|---|---|---|---|---|---|---|
| 视觉编程 / 渲染 RL | [63,60,44]、CodingDINO [78]、[61,45] | 渲染相似度 / 执行反馈 / 多格式视觉编程数据 | 否（只查外观） | 否 | 有限（只在本域） | 视觉上合理但违反重力 / 无有效关节 |
| 空间 QA 训练 | SpatialVLM [13]、SpatialRGPT [17]、PhysEvolve [32] | 合成度量监督 / 反事实 QA 对（可由仿真器验证） | 至多"题目级" | 否 | 有，但答案是孤立标量 | 只打分孤立答案，不做 3D 物理综合 |
| 视频 / 潜变量世界模型 | [54]、[5,26] | 无标签预测未来像元 / 潜状态 | 否（被动前向） | 否 | 表征隐式 | 物理是隐式的，无法显式验证 |
| real-to-sim 重建 & 交互仿真 benchmark | [16,51,38]、PhysCodeGym [62]、RIFT [71]、RoboSimReady [39] | 资产恢复或评测 | 是 / 用于评测 | 否 | 不作为通用 MLLM 后训练 | 目标在资产或 benchmark，不在后训练通用 MLLM |
| VLA 策略 | [9,34,8,49] | 示范 / robot-in-the-loop RL | 是（随环境） | **强绑定** | 弱 | 本体 / 场景 / 任务耦合 |
| Robot-Use Agent RL 后训练 | AgenticRoboRL [47]、PEAR/RURL [65]、Fast-RUA [30]、Native-RUA [69]、Datum [79]、RUA-R1 [73]、PyRUA [64] | 大规模仿真 RL + 合成冷启动 | 是（控制奖励） | **强绑定**（embodiment / action harness / suite） | 强于操作，但域内 | 优化 robot-in-the-loop 控制 |
| **VisionCoder（本文）** | — | **物体行为 rollout 的确定性物理门控 reward** | **是**（6 项硬检查 + 关节/力响应 61.1% 权重） | **否**（训练期零机器人仿真器、零控制奖励） | **视觉编程 + 免工具空间 VQA + 三套操作**（全零样本） | 单物体、台面级、刚体+关节；依赖 metadata；细拓扑弱 |

**面试 Tip（被问到怎么答）**：如果被问"这和机器人 RL / RUA 后训练的区别是什么？"，一句话答：**它把监督对象从"控制器"换成了"物体"** —— 训练期完全不碰机器人仿真器与控制奖励，只让模型写一段能同时解释"静置几何"和"受力响应"的 MJCF；因为力学是物体内蕴、与夹爪无关（"An object's mechanics … are intrinsic to the object itself and independent of any manipulator"），所以信号**可以只随 3D 资产扩规模**，且在评测期才由 HexaShell 把它当 RUA 用。如果被追问"那你怎么知道提升不是来自多练 RL 或 harness？"，答两点消融：**外观-only RL 在 CC-HARD 追平（0.960 vs 0.956）但在操作上比 SFT 更差（RoboDojo 24.6/29.8、RoboTwin 50.4 vs 52.8）**，说明是奖励内容而非 RL 本身；**换 harness（Codex CLI vs VisionCoder Agent）只有小幅无方向波动**，说明收益在权重里而不在工具里。

---

## 8 · GitHub-validated pitfalls (atlas 联动, 2027-01-01)

**Repo 状态（诚实注明）**：论文正文中**未出现任何 `github.com` 链接**（作者单位为 hexafuture.ai），因此没有可引用的官方 repo、commit hash 或 issue 编号。以下 3 条 pitfall **由 §6 的失败模式 + §3 的方法约束推导**，未经任何 issue 流验证；写法遵循"可由机制推出"的要求。

1. **缺少 metadata $m$ 会让整条管线塌掉，而不是"略微变差"**
   机制链条：§3.1 定义 $q=(V,K,m)$，$m$ 含**物体类别、总质量、地面网格间距** → §3.3 的 $s_{\mathrm{scale}}$ 定义为 3D 包围盒的 log-ratio、$s_{\mathrm{beh}}$ 含开启阈值与驱动力响应 → 缺标定网格则尺度不可观测、缺质量则力阈值不可归一化 → 若门内"静置平衡"与力探针都依赖这些量，失败会**呈乘法效应**（$R$ 直接 0），而非线性降分。**工程含义**：把该 reward 移植到野外视频（手持、无棋盘格、质量未知）前，必须先把尺度/质量改成**可推断项**并有对应的不确定度处理，否则整个 6 项门会把合法解全部判 0。

2. **单次开环写 MJCF 必然脆；在 90 轮上限下会被截断成零奖励**
   机制链条：论文明确指出"单次开环综合非常脆，坐标与枢轴的小误差会在仿真中累积"（因此才需要多轮 harness $\mathcal{H}$）→ 交互上限是 **90 轮**，而 SFT 模型在触顶前主动收束的比例只有 **55.3%** → 剩下 44.7% 的轨迹要么被截断、要么提交未收敛的程序 → §3.3 规定"缺失 / 无法解析 / 物理不可行提交得 0"。**工程含义**：任何自建复现都要先修好 (a) 轮次预算与 (b) 强制 wrap-up / 增量提交策略，这两项对奖励分布的影响可能大于 reward 权重本身的调节。

3. **自建 reward 时若去掉"乘性门"，你会先观察到指标变好、再观察到操作变差**
   机制链条：§3.3 说软惩罚下"漂浮盖 / 互穿件"仍能收走可观静态剪影分 → Table 3 的外观-only RL（$R_{\mathrm{app}}=(w_{\mathrm{scale}}s_{\mathrm{scale}}+w_{\mathrm{shape}}s_{\mathrm{closed}})/(w_{\mathrm{scale}}+w_{\mathrm{shape}})$）在 2D 视觉编程上确实追平（CC-HARD 0.960 vs 0.956），但在 3DHarness CD 上只拿到 1/3 降幅、VSI 只拿到约一半提升，且操作上**比 SFT 更差**（RoboDojo 24.6%、RoboTwin 50.4%）。**工程含义**：如果你只盯 2D 视觉编程或静态重建指标来验证自己的复现，会得到"复现成功"的假阳性；必须把**操作类下游指标 + 门通过率**当作必测项，并且门必须是**乘法**而非罚项。

4.（附带，同样由方法约束推出）**MoE 在"推理引擎采样 + 训练引擎更新"的分离架构下会路由漂移**
   机制链条：§3.4 明确把 expert-routing 不一致列为 on-policy RL 的失稳源，并给出两个必需件：**R3（rollout routing replay）[50] + TIS [76]，ratio 截断上限 2**。缺少其中任一，长程 rollout 的 $A_{qi}$ 会作用在"路由器已经换了专家"的 token 上 —— 梯度方向与采样时的策略不再对应。**工程含义**：MoE 复现时这不是可选优化项；同时 TIS 的截断阈值（此处 2）与 $G=8$、组内极差阈值（0.08）是三个必须一起报告的 RL 超参，论文正文给全了这些值，复现时应逐字对齐。

---

[← Back to 物理理解 / World Model 后训练 README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文 · 未在真机复现的数字标 `UNVERIFIED`（§4 的延迟 / VRAM / FPS / 硬件型号论文**未报告**；§8 的 4 条 pitfall 均为**机制推导**，论文未给出 repo 链接，无 issue 流可验证）

[//]: # "<!-- source: https://arxiv.org/abs/2612.48731 -->"
