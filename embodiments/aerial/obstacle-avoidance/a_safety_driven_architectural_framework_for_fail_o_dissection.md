[//]: # "<!-- ontology-5axis
problem: navigation
representation: n/a
sensor: multi-modal
paradigm: hybrid
time: filter-streaming
ref: ../../cheat-sheet/ontology.md §5
-->"

# 安全驱动的关键任务无人机集群失效可运行 (Fail-Operational) 架构框架
(A Safety-Driven Architectural Framework for Fail-Operational Drone Swarms in Critical Missions)

> **发布时间**：2026 · arXiv:2608.20906
> **论文 / 模型名**：Safety-Driven Fail-Operational Swarm Framework（无缩略模型名；核心构件为 **FMU / Safety Monitor**、**Health Vector**、**Safety Contracts**）
> **核心定位**：用 SAE ARP4754B / JARUS SORA 的适航设计保证方法，给“非确定性的集群协同算法”套上一个硬件隔离的 Run-Time Assurance 网关，使集群在单机故障后仍能**安全降级并继续执行任务**，且可靠性可用 Markov 模型反推出可认证的覆盖率门槛。
> **5-axis ontology**：problem = navigation｜representation = n/a（无学习型表征）｜sensor = multi-modal（RPM / 电池电压 / GNSS HDOP / 心跳 / SNR）｜paradigm = hybrid（确定性 monitor + 非确定性 planner）｜time = filter-streaming（固定频率健康向量更新 + 毫秒级契约强制执行）

---

**导语**：UAV 集群要在监管空域里获得运行许可，就必须对“确定性可靠性”给出证明；可现有的集群协同算法偏偏是非确定性的、涌现式的。本文的结论是：不必让规划算法本身变得可认证，而是把它的输出**框进由形式化安全契约定义的边界内**，再把被硬件验证过的健康状态回灌给群体规划器——论文声称，在此架构下 SAIL IV 场景的 Hazardous 失效目标 `< 10⁻⁷ /hr` 在理论上可达，前提是安全监视器达到 `C_monitor > 0.9991`。

---

## X-Ray 开场

- **问题是什么**：单机航空电子追求确定性、fail-safe；集群机器人追求集体韧性、性能最优。这两条技术路线之间有一道“混合关键性集成”的鸿沟——非确定性的重规划算法一旦与飞行关键控制律同处一个软件栈，就存在它发出不安全指令的路径，因而无法按适航标准认证。
- **提出了什么**：一套分层架构。DAL B 的硬件隔离 **Fault Management Unit (FMU)** 作为 Run-Time Assurance 网关，用 `𝒞_nav / 𝒞_prop / 𝒞_comm` 三个形式化契约执行“Lock and Filter”；它把原子故障经三层抽象压成三元素 **Health Vector** `H_i(t)`，广播给 DAL D 的集群协调模块，后者把离散健康状态转成连续代价函数中的惩罚项，触发 fail-operational 的任务再分配。
- **对 spatial AI 研究者意味着什么**：它给出了一个可迁移的**接口设计范式**——如何让一个不可信（unverified）的感知/规划/学习模块出现在安全关键系统里，同时保留可追溯的安全性论证链条。你的 3DGS/VIO/端到端规划器都可以被当作“Untrusted Complex Function”，被替换进同一个 RTA 壳子里；而“健康向量”这种**把物理故障离散化后再注入规划器代价函数**的做法，也是多智能体任务分配中一个干净、可直接借用的接口抽象。

---

## 📍 研究全景时间线

```
1980s─2000s  单机容错航空电子：硬件复制 (TMR)、解析冗余
             控制器在作动器失效后维持稳定 / 能量管理 [11][12][13]
                    │  边界 = 单机；超限即"孤独紧急降落"
                    ▼
~2000s      Simplex Architecture [18]：用可验证的 monitor 包住复杂控制器
                    │  逻辑隔离，仍与复杂函数共处同一 OS
                    ▼
2017        ASTM F3269-17 [9]：RTA 标准 —— 安全地"限制复杂函数行为"
                    │  结果是"终止/悬停"（fail-safe）
                    ▼
~2010s─2020s Bak et al. System-Level Simplex [19]
             把 monitor 移到隔离硬件（FPGA），抗 OS 故障
                    │  仍只有单机语义，无群体感知
                    ▼
~2020s      "健康感知"集群 [7][8]：依执行器故障/电量重算参数或保持连通
                    │  performance-driven；依赖软件自报健康，软件异常即失效
                    ▼
2023        SAE ARP4754B [21] / ARP4761A [20]：设计保证与安全评估方法论
                    │
                    ▼
2026  ★本文  把 System-Level Simplex 的"硬件隔离 monitor"扩展为群体级
             RTA 网关 + ARP4754B 可追溯链 + Markov 反推覆盖率门槛
             （SSR：DAL B monitor / DAL C 飞控核 / DAL D 集群逻辑）
                    │
                    ▼
        【本文局限】概念框架 + 理论安全论证：
          · 无硬件实现、无形式化软件验证、无飞行试验
          · 定量结果全部来自模型（CTMC），非实测
          · C_monitor>0.9991 是"设计假设"，须靠故障注入实验验证
          · CCF、复合故障、规划器收敛性 V&V 均为 open
```

*（除标准名中自带年份的 ASTM F3269-17 之外，各工作年份为领域常识性标注；论文正文仅给出引用编号 [7][8][9][11]–[19][20][21]）*

---

## 1 · 核心架构 / 方法总览

### 1.1 系统组件对比表

⚠️ 本文**不含任何学习型训练环节**，因此“训练-推理差异”列被替换为等价切分：**设计时（design-time，适航保证活动） vs 运行时（run-time，机载执行）**。

| 模块 | DAL | 输入 → 输出 | 设计时（保证活动） | 运行时（执行动作） |
|---|---|---|---|---|
| **FMU / Safety Monitor**（RTA 网关） | **DAL B** | 原子级遥测（RPM、`V_batt`、HDOP、心跳、SNR）→ `H_i(t)` + 覆盖指令 | FHA→契约推导（CBD）；硬件隔离单元；CMD/MON 架构，`λ_monitor_hw ≈ 10⁻⁸/hr`；SSR-FTR-01 | 以固定频率 `f_update` 评估；Lock & Filter；发 `ENFORCE_SAFE_ENVELOPE`；心跳监视 SCM |
| **FCS（飞行控制）** | DAL C | 监督指令 + 任务指令 → 作动器命令 | `[SSR-FLT-01]` 姿态估计与控制保持 DAL C；双通道冗余；分区 RTOS（ARINC 653 概念） | 接受 FMU 覆盖；切换到 Hex-to-Quad 降级控制分配矩阵 |
| **NAV（导航系统）** | DAL B（见 F2 脚注） | 冗余 IMU + GNSS → 状态估计 | 双通道：`λ_ch ≈ 10⁻⁴/hr` → 同时失效 `λ_ch² ≈ 10⁻⁸/hr`；内嵌 Kalman 滤波做故障检测与排除 | 单通道丢失时由 `𝒞_nav` 强制受控降落 |
| **PM / BMS（电源管理）** | DAL C | 电池遥测 `V_batt` → **直连 FMU** | 双冗余供电；F5（SoC 错报）定为 Major | 为契约评估提供电压量测 |
| **SCM（集群协调）** | **DAL D**（fail-silent，单通道任务机） | `H_i` + 任务状态 → 任务分配（`J_ij`）、广播 | 满足 `[SSR-FTR-02]`：单点失效不得导致 Hazardous/Catastrophic | 被 FMU 心跳监视；崩溃→FMU 判定失败→飞控进入安全态；执行去中心化共识重分配 |
| **OD & CAS（目标检测与碰撞规避）** | DAL D | 感知 → 反应式避障 | 输出“不可信”，由 FMU 界定 | 独立于全局规划器，维持最小间隔 |
| **COM（通信）** | —（受 `𝒞_comm` 约束） | 遥测/健康向量 ↔ 集群 mesh | 冗余 D2D/D2GCS 电台；全部链路加认证加密（`[SSR-SEC-01]`→H-07） | 心跳超时或 SNR 低于阈值 → 强制 RTB |
| **Swarm Mesh Hub** | 不可信基础设施 | 地面中继（可选） | 视作不可信组件 | 失效由 `𝒞_comm` 处理（强制 RTB） |
| **SMI（Safety Monitor Interface）** | — | 模块 ↔ FMU 双向 | **专用物理通道**，与 dual CAN bus 分离 | 上报 `H_i`；下发高优先级覆盖命令 |

**为什么物理隔离**：论文的核心论点之一是——如果健康状态由软件自报（self-reporting），那么“物理故障 + 软件异常（如线程死锁）”的复合情形会让健康传播本身失效。SMI 之所以与主数据网络物理分离，是为了让消息洪泛（message flood）无法阻塞安全命令。

### 1.2 关键机制

**⚡ Eureka Moment：把 RTA 安全监视器从“本地 fail-safe 开关”重新定义为“经硬件验证的健康状态信源”——由 ARP4754B/FHA 把「原子故障 → Health Vector」的映射形式化为契约，再把这份可信状态注入集群规划器的代价函数，从而在完全不修改、也不认证非确定性规划器的前提下，搭出一条从部件故障到群体重配置的可追溯 fail-operational 链条。**

三条支撑支线：
1. **分层抽象**：原子级（RPM 偏差 / `V_batt` / HDOP / 心跳 / SNR）→ 功能级（`σ ∈ {NOMINAL, DEGRADED, FAILED}`）→ 聚合级 `H_i(t)`。集群算法**永远看不到硬件细节**。
2. **Lock and Filter**：FMU 既锁定（override FCS）又过滤（校验 SCM/OD&CAS 轨迹），因此 F4（广播被污染轨迹）可被降级为 DAL D——“B with monitor”。
3. **覆盖率反推**：不问“假设 coverage 是多少”，而是解不等式求 `C_monitor` 的最小值，再映射回 DAL 等级 —— 把安全需求变成一个可采购的硬件指标。

### 1.3 信息流 / 架构 ASCII 图

```
                         ┌───────────────────────────────────────────┐
                         │  FMU  =  Safety Monitor  (DAL B, HW-隔离) │
                         │  RTA gateway · CMD/MON · λ ≈ 10⁻⁸/hr      │
                         │  ┌─────── Lock & Filter ───────┐          │
                         │  │ 𝒞_prop   𝒞_nav   𝒞_comm     │          │
                         │  └─────────────────────────────┘          │
                         └───▲────────▲───────────┬──────────────────┘
        原子遥测(直连)       │        │           │  H_i(t)  + override
   ┌──────────────────────────┘        │           │
   │ RPM/V_batt(BMS)│GNSS HDOP│心跳/SNR│           │
   │                │         │        │           ▼
┌──┴────────────────┴─────────┴────────┴──┐   ┌─────────────────────────┐
│   Flight-Critical Core  (DAL C)          │   │ Mission & Perception     │
│   双通道冗余飞控 + 分区 RTOS (ARINC 653) │   │ System (DAL D, fail-silent)│
│   · NAV  (Kalman FDE)                    │   │  · SCM  集群协调/任务分配 │
│   · FCS  (Hex→Quad 降级分配)             │   │  · OD&CAS 反应式避障      │
│   · MC   推力→PWM                         │   │  · COM  (认证加密)        │
└──▲──────────────┬────────────────────────┘   └───────────┬─────────────┘
   │ 监督/覆盖指令 │ 作动器                                   │ H_i 广播
   │              ▼                                           ▼
   │        [ 六旋翼机体 ]  ◀── 反应式避障 ──▶        [ 集群 Mesh / D2D ]
   │   （propulsion / power / nav / comm）                  │
   └────────── 双冗余电源 PM + BMS ──────────────────────────┘

SMI (专用物理通道) ══════ 独立于 DUAL CAN BUS，抗消息洪泛
```

---

## 2 · 数学核心

📌 **Napkin Formula**

```
λ_haz ≈ λ_FC · (1 − C_monitor) + λ_monitor_hw  <  10⁻⁷ /hr
        └──── 未覆盖的飞控故障 ────┘   └ 监视器硬件自身 ┘
⇒ 1 − C_monitor < (10⁻⁷ − 10⁻⁸)/10⁻⁴ = 9×10⁻⁴  ⇒  C_monitor > 0.9991
```

一句话：**系统的危险失效率几乎完全由“监视器没抓住的概率”决定，而它可以用一个覆盖率数字买到。**

---

### (A) 健康向量：把连续物理量离散化为群体可读符号

目标：让非确定规划器只吃离散符号，且每个符号都可追溯到 DAL B 的硬件量测。

```
H_i(t) = ⟨ σ_nav , σ_prop , σ_comm ⟩ ,   σ ∈ { NOMINAL, DEGRADED, FAILED }   (1)
```

| 变量 | 含义 | 映射规则（Table III 原文条件） |
|---|---|---|
| `σ_prop` | 动力/能源健康 | `|RPM_cmd − RPM_meas| > ε_RPM` 或 `V_batt ≤ V_crit` → DEGRADED |
| `σ_nav` | 导航健康 | `HDOP > HDOP_max` → FAILED |
| `σ_comm` | 链路健康 | `t − t_last_hb > τ_timeout` 或 `SNR < SNR_min` → FAILED |

**直觉**：三元素向量是**最小充分统计量**——它恰好覆盖 H-02（失控坠毁）在部件层的三条故障路径，又小到能在 200 ms 内广播完。

---

### (B) 时间预算：先算出“还能撑多久”，再决定监视器要多快

目标：给 RTA 网关一条可验证的硬时延上界。

```
τ_detect + τ_enforce ≤ τ_max                                    (2)
τ_max = sqrt( 2 · Δφ_max / φ̈_fault ) ,   φ̈_fault = ΔF·l_arm / I_xx   (3)
```

| 变量 | 含义 | 论文取值 |
|---|---|---|
| `Δφ_max` | 失去可控性前的最大可恢复姿态偏差 | `30°`（六旋翼名义值 [12]） |
| `ΔF` | 单电机绕组故障产生的推力不对称 | `60 N`（代表平台参数） |
| `l_arm` | 电机臂长 | `0.5 m` |
| `I_xx` | 滚转轴转动惯量 | `≈ 0.25 kg·m²` |
| 质量 | 代表平台 | `10 kg` |
| `τ_max` | 发散时间上界 | 论文称落于 **80–150 ms** |
| 设计目标 | 贯穿全文的时延预算 | **100 ms** |

**直觉**：`τ_max` 与惯量成正比、与推力不对称成反比。机体越大越笨重，容许的反应时间越长；小机体的时间预算会塌缩，这是该架构 SWaP 门槛的物理根源。

---

### (C) 安全契约（Contract-Based Design, `(A, G)` 对）

目标：把“原子故障 → 离散状态 + 控制权限收缩”写成蕴含式，使 monitor 逻辑可直接由 FHA 推导、可审计。

```
𝒞_prop :  A: FMU Powered ∧ Sensors Active
           ( |RPM_cmd − RPM_meas| > ε_RPM  ∨  V_batt ≤ V_crit )
             ⟹ (σ_prop ← DEGRADED) ∧ (‖v_cmd‖ ≤ v_safe)            (4)

𝒞_nav  :  A: FMU Powered ∧ Sensors Active
           ( GNSS_HDOP > HDOP_max ) ⟹ (σ_nav ← FAILED) ∧ (Mode ← LAND)   (5)

𝒞_comm :  A: FMU Powered ∧ COM Hardware Active
           ( t − t_last_hb > τ_timeout  ∨  SNR < SNR_min )
             ⟹ (σ_comm ← FAILED) ∧ (Mode ← RTB)                    (6)
```

| 契约 | 覆盖的 FHA 失效 | 强制动作 | 语义（fail- 什么） |
|---|---|---|---|
| `𝒞_prop` | 作动器异常 + F5（电源） | 速度包线收缩 + 降级控制分配 | **fail-operational**（还能飞，改角色） |
| `𝒞_nav` | F2（导航状态退化） | 受控降落 | fail-safe |
| `𝒞_comm` | H-06（C2 链路丢失） | 返航 RTB | fail-safe |

**关键限定（作者自陈）**：三契约对 H-02 部件故障路径是**必要但不充分**；实现级充分性还需 FMU 逻辑的形式化验证——列为 future work。

---

### (D) 集群接口：把离散健康状态“定价”进连续规划域

目标：证明架构对具体规划算法无关（agnostic），只定义一个标准接口。

```
J_ij = w_d · ‖p_i − p_task_j‖ + 𝒫(H_i , TaskType_j)              (7)

        ⎧ 0        ,  H_i = NOMINAL
𝒫   =   ⎨ ∞        ,  H_i = DEGRADED ∧ Task_j ∈ Agility          (8)
        ⎩ λ_deg    ,  H_i = DEGRADED ∧ Task_j ∈ Relay
```

**直觉**：`∞` 把退化机体从高敏捷任务里**逐出**（价格无穷，任何 bid 都输）；`λ_deg ≪ ∞` 让它在静态中继任务里**仍有竞争力**。于是“优雅降级”不需要任何 if-else 规则，而是市场拍卖的自然结果。`λ_deg` 的具体标定被明确划出本文范围（planner-level design decision）。

---

### (E) Markov 可靠性模型：从目标反推覆盖率

目标：证明 Hazardous 目标可达，并求出 FMU 的覆盖率下限。

```
λ_haz ≈ λ_FC · (1 − C_monitor) + λ_monitor_hw                   (9)
10⁻⁴·(1 − C_monitor) + 10⁻⁸ < 10⁻⁷  ⇒  C_monitor > 0.9991       (10)
```

| 状态 / 参数 | 含义 | 论文取值 / 来源 |
|---|---|---|
| `S₀` Nominal | 全部正常，DAL D 协调 | — |
| `S₁` Degraded/Safe | 硬件故障被 monitor 捕获并强制应急（Hex→Quad / RTB）→ **fail-operational** | `λ_FC·C_monitor` |
| `S_Haz` Hazardous | 失控坠毁 | `λ_FC·(1 − C_monitor)` |
| `λ_FC` | 单通道飞控的（未捕获）危险故障率 | `≈ 10⁻⁴/hr`（保守参数估计，与宇航级嵌入式处理器量级一致 [23]） |
| `λ_monitor_hw` | FMU 自身未检出硬件失效 | `≈ 10⁻⁸/hr`（CMD/MON 可达的完整性目标 [24]，**设计需求而非实测**） |
| `λ_safe` | 从 `S₁` 的二次失效 | 被**省略**并给出界：`P_secondary ≤ λ_FC · t_RTB ≤ 1.7×10⁻⁵`（`t_RTB ≤ 10 min = 1/6 hr`） |

**为什么 `S₁ → S_Haz` 可以忽略**：进入 `S₁` 后 FMU 已把机体限制在降速包线内并启动 RTB，暴露时间由 RTB 时长界定；在 `λ_FC = 10⁻⁴/hr`、`t_RTB ≤ 10 min` 下二次失效概率 `≤ 1.7×10⁻⁵`，低于 Hazardous 阈值。**为什么 `λ_comm` 可忽略**：`𝒞_comm` 已在架构上把链路丢失导向确定性 RTB，只要满足设计规格 `λ_comm ≪ λ_FC = 10⁻⁴/hr`。

---

## 3 · 带数字走一遍（玩具推演，非实测）

### 玩具 A — 复算 `τ_max`：监视器到底需要多快？

用论文自己给的六旋翼参数（`ΔF = 60 N`、`l_arm = 0.5 m`、`I_xx = 0.25 kg·m²`、`Δφ_max = 30°`）：

```
φ̈_fault = 60 × 0.5 / 0.25 = 120 rad/s²
Δφ_max  = 30° = 0.5236 rad
τ_max   = sqrt( 2 × 0.5236 / 120 ) = sqrt( 0.008727 ) ≈ 0.0934 s ≈ 93 ms
```

落在论文所称的 **80–150 ms** 区间内（此 93 ms 为本笔记的算术复核，论文只给区间）。于是设计目标 100 ms 在**这块平台**上勉强可行 —— 但注意 `τ_max` 的下端只有 80 ms，只要机体更轻、`I_xx` 更小或 `ΔF` 更大，100 ms 就会违约（见 §6 失败模式 3）。

ConOps 的时延账本（论文 Fig. 7 序列）：`τ_detect = 50 ms`（偏航角速率发散 + BMS 电流尖峰交叉验证）、`τ_enforce = 50 ms` → `50 + 50 = 100 ms ≤ τ_max`，恰好贴边。

### 玩具 B — 复算 Table V：覆盖率需求对飞控可靠性有多敏感？

把 `λ_monitor_hw = 10⁻⁸` 固定，解 `λ_FC·(1−C) < 10⁻⁷ − 10⁻⁸ = 9×10⁻⁸`：

| `λ_FC` (/hr) | `1−C` 上界 = `9×10⁻⁸/λ_FC` | 所需 `C_monitor` | 论文给出的可达成实现 |
|---|---|---|---|
| `10⁻³` | `9×10⁻⁵` | `> 0.99991` | DAL A CMD/MON |
| `10⁻⁴` | `9×10⁻⁴` | `> 0.9991` | DAL B CMD/MON（基线） |
| `10⁻⁵` | `9×10⁻³` | `> 0.991` | DAL C（如 lockstep 检随机故障） |
| `10⁻⁶` | `9×10⁻²` | `> 0.91` | 软件监视器即可 |

**读法**：`λ_FC` 每降一个数量级，覆盖率需求就松一个数量级。反过来说 —— 若监视器实际只能做到 `C = 0.99`，则基线 `λ_FC = 10⁻⁴` 下 `λ_haz ≈ 10⁻⁴×10⁻² + 10⁻⁸ ≈ 10⁻⁶/hr`，**超标 10 倍**。这是全文最脆的一根承力柱。

### 玩具 C — 代价函数：退化机体如何被“定价”出局

玩具设定（非论文数据）：`w_d = 0.01`，`λ_deg = 20`；机体 D 报 `H_D = ⟨NOMINAL, DEGRADED, NOMINAL⟩`。

| 任务 | 机体 D 距离 / 代价 | 健康机体 A 代价 | 结果 |
|---|---|---|---|
| Agility（高敏捷搜索扇区） | `0.01×100 + ∞ = ∞` | `0.01×120 + 0 = 1.2` | A 胜，D 被逐出 |
| Relay（静态中继） | `0.01×50 + 20 = 20.5` | `0.01×400 + 0 = 4.0` | A 仍更便宜 ⇒ 只有当健康机体**没有** relay 报价或距离极远时 D 才胜出 |

**结论**：`λ_deg` 必须与任务规模校准；`λ_deg` 太大等于强制 RTB（fail-operational 退化为 fail-safe），太小则退化机体仍会抢到关键任务。论文把这一标定明确交给 planner 设计者。

---

## 4 · 工程视角

⚠️ 以下**逐格标注来源**：`论文给出` = 原文出现的设计目标/推导值；`未报告` = 全文无此数字（**不做任何估算填充**）。

| 项目 | 论文给出的值 | 性质 |
|---|---|---|
| 端到端时延预算 | `≤ 100 ms`（设计目标）；`τ_detect + τ_enforce = 50 + 50 = 100 ms` | **设计目标 / ConOps 走查值**（非实测） |
| 平台发散时间上界 `τ_max` | `80–150 ms` | 由 Eq. 3 解析推导（假设代表性参数） |
| 健康向量更新频率 `f_update` | **论文未报告**（仅称“固定更新频率”） | — |
| 健康向量传播时延 | `t ≤ 200 ms` | ConOps 设计序列 |
| 集群重分配时延 | `t ≤ 500 ms` | ConOps 设计序列 |
| 重规划窗口内的安全间隔维持 | `200 ≤ t < 500 ms`，要求 `τ_OD ≪ d_min / v_rel_max` | **平台级规格，须在集成/试飞中验证** |
| 二次失效暴露窗口 | `t_RTB ≤ 10 min` → `P_secondary ≤ 1.7×10⁻⁵` | 模型推导 |
| 平台门槛（SWaP） | 目标 `> 10 kg MTOW`；明确排除 micro-UAV；称冗余引入 “measurable payload penalty” | 定性陈述，**具体重量/体积/功耗数字：论文未报告** |
| 硬件型号 | 未指定；仅称未来工作用 “representative FPGA hardware” 做 HIL | — |
| 实测延迟 / FPS / 吞吐 / VRAM / 功耗 | **论文未报告** | 无硬件实现，无飞行试验 |
| 飞控单通道失效率 `λ_FC` | `≈ 10⁻⁴/hr`（采用值，非测量值） | 保守参数假设 |
| 监视器硬件失效率 `λ_monitor_hw` | `≈ 10⁻⁸/hr` | **设计需求**，非实测 |
| 通信子系统失效率 `λ_comm` | 仅给要求 `λ_comm ≪ 10⁻⁴/hr` | 系统级规格，待硬件选型验证 |
| 双通道导航单通道失效率 | `λ_ch ≈ 10⁻⁴/hr`，同时失效 `λ_ch² ≈ 10⁻⁸/hr` | 解析推导 |

### 工程 trade-off 账本

1. **时间预算 vs 平台尺寸（强耦合）**。`τ_max ∝ sqrt(I_xx / (ΔF·l_arm))`。这意味着整套架构的时序可行性**不是常数**：轴距小、推重比高的机体会让 `τ_max` 掉到 80 ms 以下，此时 `50+50=100 ms` 直接违约。工程上只有两条出路：提高 `f_update`（缩短检测窗口），或换更大的机体（正好与 `> 10 kg MTOW` 的 SWaP 门槛同向）。
2. **SWaP 换完整性**。需要双通道飞控、双冗余电源、独立 FMU、专用 SMI 物理通道、冗余 D2D/D2GCS 电台 —— 论文承认这是“用硬件换 DAL B”，并明确代价是 `>10 kg MTOW` 的门槛，把 micro-UAV 集群排除在外。
3. **两个时间尺度的解耦**。硬件故障处理在**毫秒级**（50/50/100/200 ms），任务重分配在**秒级**（≤500 ms）。这个分层正是 `τ_OD ≪ d_min/v_rel_max` 这条要求存在的原因：重规划期间的安全性由 OD&CAS 局部兜底，不依赖全局规划器。
4. **隔离的物理代价**。SMI 独立于 dual CAN bus，能抗消息洪泛；但代价是额外的线束/连接器/重量，以及“FMU 与任务机共享电源/时钟”这一未建模的 CCF 风险（论文在 §VI-A 自陈）。
5. **可验证性收益**。把安全需求转成单一采购指标（`C_monitor > 0.9991`，对应 DAL B CMD/MON 架构），使硬件选型阶段就能判断合规性 —— 这是该架构在工程采购层面最实用的一点。

---

## 5 · 数据与评测

**数据集 / benchmark**：**论文未报告**任何数据集或公开 benchmark。本文是概念框架 + 理论安全论证，**没有硬件实现、没有形式化软件验证、没有飞行试验**（作者在 §I 结尾明确声明这些均在本文范围之外）。

**评测设置**（作者自称“适合该设计阶段的系统工程方法”）：三种互补评估手段 + 一个标准场景。

| 评估手段 | 载体 | 具体设置 / 结果 |
|---|---|---|
| ① 架构可追溯性分析 | Table IV + Fig. 5 | 每条 FHA 危害映射到具体的硬件/软件控制；对 H-01 给出**定性** Fault Tree（顶层 OR 分入集群内碰撞 / 外部碰撞；集群内碰撞要求“同时处于碰撞航向” **AND** “规避失效”，且高层协同规划 **AND** 低层反应式避障须同时失效） |
| ② Markov 可靠性建模 | Eq. 9–10、Fig. 6、Table V | CTMC 三状态；导出 `C_monitor > 0.9991`（`λ_FC = 10⁻⁴/hr` 基线），并给出 `λ_FC ∈ {10⁻³,10⁻⁴,10⁻⁵,10⁻⁶}` 的敏感性表 |
| ③ ConOps 场景走查 | Fig. 7 | 见下 |

**参考场景**：Beyond Visual Line of Sight (BVLOS) 稀疏人口区搜索救援（SAR），对应 JARUS SORA **SAIL IV**。

**系统级危害与目标概率（Table I 原文）**：

| ID | 危害描述 | 严重度 | 目标概率 |
|---|---|---|---|
| H-01 | 多机空中或地形碰撞 | Catastrophic | `< 10⁻⁹ /hr` |
| H-02 | 单机失控坠毁 | Hazardous | `< 10⁻⁷ /hr` |
| H-03 | 未能探测到搜索目标（任务失败） | Minor | `< 10⁻³ /hr` |
| H-06 | C2 链路丢失 | Major | `< 10⁻⁵ /hr` |
| H-07 | 集群被未授权控制 | Catastrophic | `< 10⁻⁹ /hr` |

**FHA 与 DAL 划分（Table II 原文要点）**：F1 安全监控（FMU）Hazardous→**DAL B**；F2 飞行与导航 Hazardous→**DAL B**（脚注：因双通道，单通道可 `λ_ch ≈ 10⁻⁴/hr`，双通道同时失效 `λ_ch² ≈ 10⁻⁸/hr`，比 Hazardous 低一个数量级；部分退化由 `𝒞_nav` 兜住）；F3 目标检测 Minor→DAL D；F4 集群协调广播 Hazardous→**DAL D（B with monitor）**，残余概率 `P(H-01|F4) ≤ λ_F4·(1−C_monitor)`；F5 电源管理 Major→DAL C。论文另注：ARP4754B 规定 DAL E 无需结构化开发过程，故任何子系统都不采用 DAL E。

**ConOps 走查的故障剧本（Fig. 7）**：`t=0` 时 Agent D 的 **Motor 5 发生绕组短路、推力下降 40%** → `t ≤ 50 ms` FMU 交叉关联偏航角速率发散（FCS）与电流尖峰（BMS）完成检测 → `t ≤ 100 ms` 强制 `𝒞_prop`：切换到 “Hex-to-Quad” 降级控制分配矩阵、限制 `v ≤ v_safe`、更新 `H_D(t) = ⟨NOMINAL, DEGRADED, NOMINAL⟩` → `t ≤ 200 ms` SCM 经 SMI 读取并广播 → `200 ≤ t < 500 ms` 后机由 OD&CAS 维持间隔 → `t ≤ 500 ms` 邻居 A/B/C 执行去中心化共识，判定 D 无法在强风下维持精确搜索轨迹 → `t > 500 ms` 邻居覆盖缺口，D 转为静态中继节点；同时 RTB 由按 ID 预分配的高度通道做静态消解冲突。

**对比实验 / SOTA 数值**：**论文未报告**任何定量 baseline 对比；Table VI 是**定性**准则对比（Scope / Safety Mechanism / Response to Fault / Mixed-Criticality / SWaP & Scope）。

---

## 6 · 能力与失败模式

### 能做（论文明确支撑的）

1. **单机 fail-safe → 群体 fail-operational**：故障机体不被“当作完全损失”，而是降级为中继/低敏捷资产，缺口由邻居覆盖（`[SSR-MSN-02]`）。
2. **抗 OS/中间件级故障**：FMU 是独立硬件单元（System-Level Simplex [19] 的延伸），SMI 与 dual CAN bus 物理分离，消息洪泛无法阻塞安全命令。
3. **抗“软件自报健康”的失效**：SCM 崩溃/心跳丢失 → FMU 判定失败 → 飞控进入安全态（`[SSR-FTR-02]`）。
4. **把认证问题变成硬件采购指标**：`C_monitor > 0.9991` ↔ DAL B CMD/MON，Table V 还给出 `λ_FC` 与覆盖率需求的换算表。
5. **规划算法无关**：只定义代价函数接口（Eq. 7–8），假设市场拍卖式规划器；论文明确称架构“agnostic to specific planning algorithms”。
6. **多层防碰撞冗余**：高层 DAL D 协同规划 + 低层反应式 OD&CAS + 飞控地理围栏（Table IV）；FTA 要求前两者**同时**失效才可能发生集群内碰撞。

### 不能做 / 未验证

1. **FMU 逻辑未形式化验证**。作者自陈三契约对 H-02 是“necessary but not sufficient”，实现级充分性需形式验证（future work）。
2. **复合故障仅定性**。多子系统同时故障只由 FTA（Fig. 5，**定性**，无概率定量）与硬件冗余覆盖。另注 H-01 是 Catastrophic（`<10⁻⁹/hr`）却**没有**对应的 Markov 定量推导。
3. **CCF 未建模**。`λ_FC` 与 `λ_monitor_hw` 的独立性是假设；物理实现中共享电源总线/时钟线会破坏可加性（§VI-A 自陈）。
4. **未覆盖渐进/无传感器可观测的退化**。契约的触发量只有 RPM 偏差、`V_batt`、HDOP、心跳、SNR 五类；结构疲劳、结冰、传感器自身撒谎（虚假 HDOP）无二源校验 —— 契约的 Assumption 仅要求 “Sensors Active”。
5. **micro-UAV 不适用**：`>10 kg MTOW` 门槛。
6. **非确定性重规划的 V&V 仍是开放问题**（[25]）；重配置效果取决于分布式规划器的收敛速度。
7. **全部定量结果均为模型输出**，无人为故障注入，无 HIL，无飞行试验。

### 隐含假设 (Hidden Assumptions)

| # | 隐含假设 | 一旦不成立的后果 |
|---|---|---|
| A1 | 物理平台具备**作动器冗余**（论文明确假设 hexacopter） | 单电机故障即不可控，`𝒞_prop` 的“降级分配矩阵”不存在，fail-operational 无从谈起 |
| A2 | 故障可被**有限的原子观测量**表征且传感器可信 | 传感器撒谎/漂移时 monitor 会基于错误输入“正确地”放行；契约的 `A: Sensors Active` 太弱 |
| A3 | `C_monitor > 0.9991` 是 DAL B CMD/MON 硬件的既有能力 | 该值是“设计需求而非实测”（论文原话），未经 fault injection 验证；若实际 0.99 则 `λ_haz ≈ 10⁻⁶/hr`，超标 10 倍 |
| A4 | FMU 与任务计算机**独立**（无共享电源/时钟的 CCF） | Eq. 9 的加法分解失效，`λ_monitor_hw` 不再是独立项 |
| A5 | 进入 `S₁` 后暴露时间由 RTB 有界（`t_RTB ≤ 10 min`） | 若故障导致 RTB 显著延长，`P_secondary` 的 `≤1.7×10⁻⁵` 上界失效 |
| A6 | `λ_comm ≪ 10⁻⁴/hr` 可由冗余 mesh 电台达成 | 若退化为 `λ_comm ~ λ_FC`，通信故障将主导 `λ_haz`，`𝒞_comm` 的单点覆盖不足 |
| A7 | 邻居仍有**剩余能力**覆盖缺口，且任务集中存在 Relay 类低敏捷任务 | 无 relay 任务时 `∞` 惩罚使退化机体无处可去，fail-operational 退化为强制 RTB |
| A8 | `Δφ_max = 30°` 是该构型失去可控性的正确阈值 | 换构型需重标定，否则 `τ_max` 与 100 ms 预算一起失真 |
| A9 | 集群任务是**去中心化共识**且能收敛到新分配 | 收敛慢于 500 ms 时，缺口覆盖失效，须靠 OD&CAS 兜底 |

---

## 7 · 与相关工作对比

| 准则 | 单机容错控制 [11][12][13] | 标准 RTA（ASTM F3269-17 [9]） | 健康感知集群 [7][8] | System-Level Simplex [19] | **本文** |
|---|---|---|---|---|---|
| 作用范围 | 仅单机 | 仅单机 | 集群（多机） | 仅单机 | **单机 + 集群** |
| 安全机制 | 算法冗余（Kalman 滤波等） | Simplex monitor（切安全控制器） | 依健康指标重算参数/保持连通 | 硬件隔离 monitor（FPGA）+ CMD/MON | **硬件隔离 monitor + 契约 + 群体重配置** |
| 故障响应 | 调整控制律（本地） | 终止 / 悬停（本地） | 局部重规划（**依赖软件自报健康**） | 本地安全态 | **广播 `H_i(t)` → 全局重规划（fail-operational）** |
| 混合关键性 | 无（全部为关键软件） | 有（monitor vs 复杂函数） | 无正式划分 | 有（monitor vs 复杂函数） | **有（DAL B monitor / DAL C 飞控核 / DAL D 集群）** |
| 健康传播到集体 | 无 | 无 | 有，但源不可信 | 无 | **有，且源为硬件验证状态** |
| 可追溯的适航论证 | 未按 ARP4754B 组织 | 按 ASTM F3269 组织 | performance-driven，难以认证 | 未涉及群体级论证 | **ARP4754B/FHA→契约→SSR→CTMC 全链可追溯** |
| SWaP | 低（任意平台） | 低–中（任意平台） | 低 | 中 | **高 —— 目标 `> 10 kg` MTOW；排除 micro-UAV** |

**论文自陈的填空点**（§II 结尾）：System-Level Simplex 提供了严格硬件隔离但缺乏集群感知；健康感知集群策略提供了灵活性但缺乏确定性。本文的定位就是两者之间的“硬件强制、合规驱动”架构框架 —— 把 Swarm Coordination Module 显式当作 **Untrusted Complex Function**。

**面试 Tip（被问“你和 [7]/[8] 的健康感知集群有什么区别？”）**
抓住两个正交差异回答，不要展开算法细节：
① **健康状态的信任来源**：他们假设退化机体还能可靠执行复杂协商算法、健康由软件自报；本文把健康生成搬到独立硬件（FMU），并用 SMI 物理通道与主 CAN 隔离，所以“物理故障 + 软件异常（线程死锁）”的复合情形下健康传播仍然成立。
② **monitor 的角色**：标准 RTA（F3269 / Simplex）的 monitor 只是一个本地开关 —— 触发后悬停或终止（fail-safe）；本文把 monitor 变成**群体的信息源** —— `H_i(t)` 走 cost function 的惩罚项，触发 fail-operational 的重分配。
如果追问“你凭什么叫可认证”，答：不是宣称算法可认证，而是给出 **ARP4754B 的可追溯链（Hazard→FHA/DAL→Contract→SSR→CTMC 反推 `C_monitor`）**，并把不可认证的部分（DAL D）关进契约边界；最后诚实地说明这套 CHAIN 目前止于模型层，`C_monitor` 仍需 fault injection 与 HIL 验证。

---

## 8 · GitHub-validated pitfalls (atlas 联动, 2026-12-23)

**⚠️ 诚实标注**：全文**未出现任何 github.com 链接**（也无 gitlab / 项目主页 / 数据集发布地址），因此本论文在本次检查中**无 repo 信号**，无可引用的 repo URL、commit hash 或 issue 流。以下 3 条 pitfall **不是 issue 验证结果**，而是由 §6 失败模式（A3 / A4 / A7）与 §2 方法约束（Eq. 3、Eq. 8、Eq. 9）机械推导而来，属**待验证推导**。

### P1 · 「照抄 `0.9991` 会在最关键的地方失效：覆盖率不是可以测出来的，只能靠注入故障才看得见」
- **推导链**：§6 假设 A3 + §2 Eq. 10 约束（`λ_haz ≈ λ_FC(1−C_monitor) + λ_monitor_hw`）+ §5 评测设置（无 fault injection、无 HIL）。
- **机制**：你的 HIL 或真机在**正常飞行**下永远不会暴露 `C_monitor` 的真实值 —— 只有注入故障才知道 monitor 抓不抓得住。若某次复现把 `C_monitor` 直接当常量填进模型（因为 Table V 给了 `>0.9991`），模型会“自动合规”，但对实际硬件一无所知。
- **落地表现**：`λ_FC` 基线 `10⁻⁴/hr` 下，`C = 0.99` 会使 `λ_haz ≈ 10⁻⁶/hr`，**比 10⁻⁷ 目标差一个数量级**。论文自己把它列为 future work（“targeted fault injection campaigns outside the scope”）。
- **做法**：任何复现都必须自带 fault-injection matrix（至少覆盖 Table III 五个原子信号），并把测得覆盖率反代回 Eq. 10 报告，而不是把 0.9991 当输入。

### P2 · 「100 ms 是平台标定值：换小轴距机体，`50+50 ms` 直接违约」
- **推导链**：§6 假设 A8 + §2 Eq. 3 约束（`τ_max = sqrt(2Δφ_max/(ΔF·l_arm/I_xx))`）+ §4 时间预算（设计目标 100 ms，`τ_max` 区间 80–150 ms）。
- **机制**：`τ_max` 与 `sqrt(I_xx/(ΔF·l_arm))` 成正比。用论文参数复算得 ≈93 ms（§3 玩具 A），本就贴边；若平台更轻、`I_xx` 更小或 `ΔF`/`l_arm` 更大，`τ_max` 落到 80 ms，则 ConOps 的 `50 + 50 = 100 ms` 违反 Eq. 2。
- **落地表现**：实现时若把 `f_update` 或 `τ_detect` 当“软件可调参数”直接搬用到另一架机上，会得到“契约明明执行了但机体已经翻掉”的现象 —— 因为不可控发散发生在 enforcement 抵达之前。
- **做法**：把 Eq. 3 实现为**平台标定脚本**（输入质量、臂长、惯量、最大推力不对称、`Δφ_max`），输出 `τ_max`，并在 `τ_detect + τ_enforce ≤ τ_max` 不满足时拒绝部署；同时由 `τ_max` 反推所需 `f_update`（该值论文未报告）。

### P3 · 「`∞` 惩罚需要 planner 侧的“无解处理”，否则 graceful degradation 退化为强制 RTB」
- **推导链**：§6 假设 A7 + §2 Eq. 8 约束（`𝒫 = ∞` when DEGRADED ∧ Agility）+ 论文范围声明（`λ_deg` 标定与 planner 行为 “outside the scope of this architectural framework”）。
- **机制**：Eq. 8 只定义了“不能做什么”，没定义“所有任务都被定价为 ∞ 时怎么办”。若任务集中不存在 Relay 类低敏捷任务，或 relay 槽位已被健康机体以更低代价占满（§3 玩具 C：`20.5 vs 4.0`），则退化机体的全部出价为 ∞ —— 市场拍卖无解。
- **落地表现**：规划器要么抛异常/死循环，要么擅自把 ∞ 换成大有限数 —— 后者会悄悄破坏 `[SSR-FTR-02]` 的“单点失效不产生 Hazardous”论证；前者会退化为强制 RTB，而 `t_RTB` 变长又会抬高 §2 Eq. 9 里被省略的 `S₁→S_Haz` 二次失效概率（`P_secondary ≤ λ_FC·t_RTB`）。
- **做法**：在 SCM 里显式增加“无可行 bid”的兜底分支（回落到 `𝒞_prop` 的 `v_safe` 包线 + RTB，并重新审视 `t_RTB` 上界），且把 `λ_deg` 的标定写进验收测试而非留作“调参”。

*补充（非 pitfall，但是部署必查）*：若 FMU 与任务计算机在物理实现中共享电源总线或时钟（§VI-A 自陈），Eq. 9 的两项独立性破裂 —— 这是硬件集成阶段最容易在 BOM 上“省掉”的一笔，也是整套 `10⁻⁷/hr` 论证最容易被无意破坏的地方。

---

[← Back to Safety-Critical UAV Systems README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文（arXiv:2608.20906）· 未在真机复现；文中所有时延、失效率、覆盖率均为**论文给出的设计目标或模型推导值**，已逐格标注；任何实测性能（延迟 / 功耗 / FPS / VRAM / 硬件型号）原文均未报告，标为 `论文未报告`；§3 玩具算例为笔记自造推演，标 `UNVERIFIED`。

[//]: # "<!-- source: https://arxiv.org/abs/2608.20906 -->"
