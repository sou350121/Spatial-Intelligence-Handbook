[//]: # "<!-- ontology-5axis
problem: reconstruction
representation: n/a
sensor: multi-modal
paradigm: learned
time: incremental
ref: ../../cheat-sheet/ontology.md §5
-->"

# ActiveBench：在一个不会等你的世界里评测室内主动重建 (ActiveBench: Benchmarking Indoor Active Reconstruction in a World That Does Not Wait)

> **发布时间**：2026-12-02（arXiv:2612.04350v1 [cs.CV]）
> **论文 / 模型名**：**ActiveBench**（benchmark） / **RAUM**（RGB-IMU Active UAV Mapping，参考系统）
> **核心定位**：把主动 3D 重建评测里三个"温室假设"（静态+已知边界、给定 pose/depth、旋转与思考不计时）一次性拆掉，用**一条 live clock** 让世界、传感器、无人机在算法计算时继续运转；顺带给出一个只吃 RGB-IMU 的参考系统证明这套设定可解。

主动重建这几年在"选哪个视角"上卷得很凶，但几乎所有方法都在**静态、已知边界、位姿深度白送、思考不要钱**的条件下比分数。ActiveBench 的结论很直接：在固定**经过时间**预算下，一个方法怎么花时间，和它怎么选视角一样重要——RAUM 的 thinking overhead 比先前方法低 7–98×，因此即使只拿 RGB-IMU，它的平均 PSNR 与覆盖率仍最高。

## X-Ray 开场

这篇论文问的是：如果评测不再给你场景边界、不再给你位姿和深度、并且**你思考的每一秒无人机都在原地等你**，主动重建方法还剩下多少本事？它给出的答案是 ActiveBench——一个基于 Habitat-Sim / Habitat-GS 的仿真基准，六场景 × 四动态等级 × 一条单调墙钟，计算耗时按当前机器的**真实时间**计费（hardware-in-the-loop）。对 spatial AI 研究者意味着：主动重建的评价轴从"view selection 做得多聪明"转向"**acquisition 能不能在会走时的世界里抢到时间**"，planning latency 本身成了被测量的量。

## 📍 研究全景时间线

```
2016  Isler et al.  信息增益式主动体素重建（已知物体包围盒）
2024  FisherRF / NARUTO       Fisher 信息 / 不确定性驱动选视角
2025  ActiveGS / ActiveGAMER  在线 Gaussian 地图 + 体素探索 / 渲染增益
2025  WildGS-SLAM / DROID-W   学习式 reliability 权重，动态场景 SLAM
2026  R3CON / MAGICIAN / TRACE / GAVIS / DynActiveGS
      └─ 仍普遍：静态场景、GT pose+RGB-D、GT scene box、step 或 path 预算
2026-12  ★ ActiveBench + RAUM（本文）
      └─ 去掉 box、去掉 pose/depth、turn & think 全部计费、一条 live clock
      └─ 局限：纯仿真；distractor 走 authored routes；结果绑定硬件；
              RAUM 不抬头（pitch ≤ +23°）、不预测行人运动
```

本文的位置很清楚：它不是又一个 planner，而是**换掉评测协议**，并用一个"够用就好"的系统证明新协议下不是死局。

## 1 · 核心架构 / 方法总览

### 1.1 系统 / 组件对比表

| 模块 | 属于 | 输入 | 输出 | 训练 / 推理差异 |
|---|---|---|---|---|
| **Live clock + ROS 2 进程分离** | ActiveBench | 墙钟 | 单调推进的场景/传感器/无人机 | 无训练；模拟器与方法分进程，方法**不能**暂停世界 |
| **Input contract 𝒞** | ActiveBench | adapter 声明 | 允许的观测历史 ℋ_𝒞(t) | 无训练；未声明的输入被扣留，服务调用被记录 |
| **Safety check** | ActiveBench | 指令轨迹 | 接受 / 整体拒绝 | 无训练；球体沿轨迹扫掠 vs 5 cm 体素模型 + distractor 未来包围盒 |
| **Dynamic distractors D_ℓ(t)** | ActiveBench | 4 个等级 | 行人 + 刚体沿脚本路线 | 无训练；D0 静止 → D3 三到六人、三到五个物体 |
| **Evaluator（common backend + coverage 参考）** | ActiveBench | 录制的帧 | PSNR / SSIM / LPIPS / Coverage | 3DGS 后端固定配方，3000 iter，**仅评测时**用 GT pose+depth |
| **Think loop（视图规划）** | RAUM | RGB + IMU 的关键帧 | 位姿、reliability w、3DGS 地图 𝒢、视图目标 | 复用 VIGS-SLAM BA + DROID-W reliability + MoGe-2 深度；本文**不训练新网络** |
| **Act loop（运动规划）** | RAUM | 最新帧 + 最新位姿 | 6 s 定时轨迹、障碍证据栅格 | 复用同一单目深度模型（第二个实例）+ 占据栅格；无训练 |

> 注意：论文的核心贡献不是新的可学习模块，而是**协议** + **系统集成**。RAUM 里的 learned 组件（dense BA、reliability、单目 metric depth）全部来自既有工作，本文贡献的是 explore set、gain-per-time 排序、以及"能忘掉已离开障碍"的 Act loop。

### 1.2 关键机制

**⚡ Eureka Moment：当世界和时钟不会被暂停时，"思考"和"飞行"花的是同一种货币——所以把计算藏进运动里（异步 planning），比把视角打分做得更精巧收益更大。**

支撑这个洞见的三条设计：

1. **Thinking overhead W =(T_method + T_refused)/T_move** 把一个"秒/决策"不可比的量，换成"每飞一秒要等几秒"的可比量。一个想 10 s 再飞 30 s 轨迹的 planner，比每个 0.5 s 小步都要想 1 s 的 planner 更"不等待"。
2. **拒绝也算在方法头上**：safety check 整体拒绝一条指令，无人机原地悬停而时钟照走。于是"提了个会撞人的方案"是有代价的。
3. **两个时间尺度**：Think loop 约 5 s 出一次视图目标（实测 goal list 中位 4.3 s），Act loop 2 Hz 应答（实测中位 0.04 s），6 s 轨迹在剩 2.5 s 时交接——无人机在交接处不停。

### 1.3 信息流 ASCII 图

```
                 ┌─────────────── live clock (monotonic) ───────────────┐
                 │  world / sensors / drone 全部随真实时间推进           │
                 └──────────────────────────────────────────────────────┘
 RGB 10Hz ─┐                                    ┌─→ safety check (5cm voxel + distractor 未来盒)
 IMU 100Hz ─┤                                    │        │ refuse（整体拒绝）
           ├─→ [contract 𝒞 过滤] → ℋ_𝒞(t) → method │        ↓
 GT pose/depth（可选）─┘                          │   无人机 hover（时钟照走）
                                                  │
   ┌──────────── RAUM: slow loop (Think, ~5s) ────┴─────────────┐
   │ dense VIO BA + reliability w → 位姿 / D̂_k                   │
   │ → 3DGS 地图 𝒢（native map）→ 体素模型 → explore set ℰ      │
   │ → 12 候选 → U(v) → s(v)=gain/time → v*                     │
   └───────────────────────────┬────────────────────────────────┘
                               ↓ 目标列表（有效数秒）
   ┌──────────── RAUM: fast loop (Act, 2Hz) ────────────────────┐
   │ 单目深度 D̂_t=κ·D_mono → 证据栅格（hit/free 时间戳）        │
   │ → 在 free 体素上搜路（偏好 clearance）→ 准入 → 6s 轨迹     │
   │ → 监测（2.5s 窗口）→ Leaving / Release / Set aside         │
   └────────────────────────────────────────────────────────────┘
                               ↓
                    录制帧 →（评测时）common 3DGS backend → PSNR/SSIM/LPIPS
                    原生地图 → 截止时刻直接打分
```

## 2 · 数学核心

📌 **Napkin Formula**：

$$W=\frac{T_{\text{method}}+T_{\text{refused}}}{T_{\text{move}}}\quad\Longrightarrow\quad \text{“每飞一秒，等几秒”}$$

一句话直觉：**W 是等待的汇率**。W=0.12 意味着飞满 300 s 只花了约 36 s 在等；W=11.72 意味着飞 1 s 要等 11.7 s，300 s 预算里只够飞 23 s。

**目标**：在 live clock 下比较"计算慢"和"规划差"这两种完全不同的失败。

**公式与变量**：

- `T_move`：方法的指令正在执行的秒数之和（全 flights 汇总）。
- `T_method`：方法欠着一个答案的秒数（含悬停时的思考）。
- `T_refused`：提案被 safety check 拒绝后损失的时间。
- `T_platform`：等下一次决策请求的时间，**不记在任何方法头上**。
- 无量纲；从不移动的方法 W = ∞；**与运动重叠的思考不计费**。

配套的两条打分式：

$$C=\frac{1}{|\mathcal{P}|}\sum_{p\in\mathcal{P}}\max_j \operatorname{vis}(p,j),\qquad \operatorname{vis}(p,v)=1 \text{ 需 } z_v(p)\in[0.2,6]\text{m},\ \cos\iota>0.1,\ |D_v(p)-z_v(p)|\le\max(\varepsilon_a,\varepsilon_r z_v(p))$$

其中 ε_a = 3 cm、ε_r = 0.02，𝒫 由 1 m 栅格、两个高度、每点 16 个视向的参考视图反投影后 4 cm 体素下采样得到，且每个点必须被**另一位置**的参考视图确认。

视图目标排序：

$$s(v)=\frac{m(v)\,U(v)+\lambda N_{\text{path}}(\pi_v)}{1+T_{\text{fly}}(\pi_v)},\qquad U(v)=\lambda N_{\mathcal{E}}(v)+\sum_{p\in\mathcal{M}(v)}\bigl(1-R_p(v)\bigr)$$

λ=1000 让"探索量"主导，第二项（R3CON 的 renderability 补集）只在探索量接近时排先后；分母把"能看见多少"直接折算成"每秒能看见多少"。这是 W 的微观版本：**局部也在做 gain-per-time**。

**直觉**：整套数学没有一处是新优化目标，全部是把"时间"写进分母或写进状态机。

## 3 · 带数字走一遍（玩具设定，非论文数字）

设预算 T = 100 s，只有两个方法。

**方法 A（阻塞式）**：每个决策想 2 s，然后把无人机飞 5 s。共 10 个决策。
- T_move = 10 × 5 = 50 s，T_method = 10 × 2 = 20 s，假定 2 次提案被拒各损失 5 s → T_refused = 10 s。
- W = (20 + 10)/50 = **0.60**。

**方法 B（异步）**：边飞边算，思考完全落在运动窗口内；每 0.5 s 应答一次，中位耗时 0.04 s。假设同样飞 90 s，被拒 3 s。
- W = (0 + 3)/90 = **0.033**。

再套覆盖率的玩具算例：𝒫 共 1000 个参考点，A 的帧覆盖其中 520 个 → C = 52.0%；B 覆盖 590 个 → C = 59.0%。若场景里"每多飞 1 m 多看到 0.6 个 coverage 点"（论文在真实实验里报的是这个量级的关系：同一场景内多飞 1 m 多 0.60 个点），则 A 与 B 之间 40 s 的运动差 ≈ 20 m ≈ 12 个点——**与 W 的差同向同量级**。

这个玩具要说明的只有一件事：W 从 0.60 降到 0.033 不需要算法更聪明，只需要**让计算和运动重叠**。

## 4 · 工程视角

| 项目 | 数值 | 说明 |
|---|---|---|
| 决策请求频率 | 2 Hz | 平台统一提供；方法答完才会被再问一次 |
| RGB 流 | 10 Hz，640×480，75° 水平 FOV | 全方法一致 |
| IMU | 100 Hz | 由**实际执行的运动**导出并加噪，样本延迟一个采样周期 |
| Think loop 单次 goal job | 约 2 s（从未触及 8 s 上限） | 目标列表中位每 4.3 s 更新一次 |
| Act loop 应答 | 中位 0.04 s | 四次应答中约三次维持当前指令 |
| 轨迹 | 6 s 视界，剩 2.5 s 交接，0.5 m/s² | 交接不停机，且始终留有安全停车余地 |
| Thinking overhead W | RAUM **0.12**；ActiveGS 0.85；R3CON 0.89；GAVIS 11.72 | 论文报告值 |
| 运动时长 | RAUM **266 s / 300 s**；R3CON 151；ActiveGS 149 | 论文报告值 |
| 提案拒绝率 | 所有方法 **18–59%** | 论文报告值 |
| 硬件 | AMD Ryzen 9 9950X + NVIDIA RTX 5090，32 GB system RAM | 每个 flight 独占一张 5090 |
| 组网 | 模拟器与方法**分进程**，ROS 2 消息 | 方法无法拖慢时钟 |
| 仿真器 | Habitat-Sim 0.3.3 + Habitat-GS；Ubuntu 24.04 / Python 3.12；RAUM 用 PyTorch 2.8 + CUDA 12.8 | 论文报告 |
| 硬件敏感性 | 仅 **5%** 的 RAUM flight 依赖计算速度；七个 baseline 为 34–91% | 一阶估计（Fig. S4） |
| 显存占用 | 论文未报告 | — |
| 吞吐 / 端到端 FPS | 论文未报告 | 平台以 2 Hz 决策 + 10 Hz 感知为节拍 |

**Trade-off 读法**：这套设计的代价是**结果绑定机器**。论文自己承认 "It is hardware-bounded, so a result belongs to the computer on which it was measured"，并给出 tier 机制：同 GPU 型号 + CPU 档位内排名，入档需通过三项检查（单核 Python 循环 2×10⁷ 次不超过本文 1.02 s 的 1.5 倍；单 flight 丢 tick ≤ 1%、99% 帧在 0.25 s 内交付；重飞 FisherRF 与 R3CON 各 24 flights，落在两个标准差内）。**这是一个可以照着落地的评测治理方案**，值得单独记住。

## 5 · 数据与评测

**场景（6 个，逐字）**

| 场景 | 来源 | 类型 | 可达面积 / 体积 | 天花板 | 参考点数 |
|---|---|---|---|---|---|
| `apartment_1` | Habitat assets | mesh | 65 m² / 129 m³ | 2.6 m | 0.23 M |
| `17DRP5sb8fy` | Matterport3D | mesh | 89 m² / 148 m³ | 2.4 m | 0.32 M |
| `skokloster-castle` | Habitat assets | mesh | 100 m² / 307 m³ | 3.9 m | 0.39 M |
| `interior_0637` | InteriorGS | 3DGS | 129 m² / 255 m³ | 2.7 m | 1.32 M |
| `interior_0007` | InteriorGS | 3DGS | 214 m² / 698 m³ | 4.3 m | 2.85 M |
| `interior_0044` | InteriorGS | 3DGS | 376 m² / 1,831 m³ | 6.5 m | 4.48 M |

选场景的原则是让每个"塑造飞行"的因素都出现在两端：三房间公寓 ↔ 21×23 m 量级超市大厅；低天花板 ↔ 7 m 以上高厅；多房间 ↔ 开放大厅；满货架 ↔ 白墙。

**动态等级**：D0 静止；D1–D3 逐级**嵌套叠加**，保持下级的路线、速度、相位，再加新的。D3 为三到六人 + 三到五个刚体。物体刻意不只在
地面运动，还穿空、贴墙走——为了让"按语义类先验 mask 掉动态类"这条捷径失效（能 mask 行人，mask 不掉一个箱子）。

**评测设置（讲条件）**

- **规模**：9 个方法（RAUM、random walk、ActiveGS、R3CON、TRACE、ActiveGAMER、MAGICIAN、FisherRF、GAVIS）× 6 场景 × 4 等级 × 3 次重复 = **648 flights**，其中 **642 valid**（GAVIS 在 `skokloster-castle` 的 D1、D2 无有效 flight，按缺失处理而非记 0）。
- **预算**：T = 300 s 墙钟，不是路径长度换算。
- **双路打分**：① *acquisition quality*——截止后用**同一套** 3DGS 后端（gsplat，3000 iter，贪心选帧间隔 ≥1 s，约 285 个训练视图，640×480，用给定 GT pose+depth 初始化）重建录制的帧；② *native map*——方法自己的地图在截止时刻的状态；截止后精修的结果作为**第三路单独标注、不参与排名**。
- **留出视图**：144 个 cube views（4,000 个可导航点 farthest-point 稀化到 24 个位置 × 6 面，90°、512×512）+ 每个场景 160 个 regional 候选（2/3 弥散、1/3 贴近 distractor 路线并瞄准它），按"该等级下 distractor 覆盖 ≥40% 图像"标 severe、"从不覆盖且 0.25 m 内无接近"标 clean，各取至多 20 个。
- **coverage 参考**：所有参考视图与留出视图在任何方法起飞**之前**就已固定。
- **公平性声明**：每个既有方法跑其最新发布代码、一个 adapter、算法不改、保留其原本设计的传感配置；拒绝对方法做 benchmark 调参。

**主结果（逐字，论文 Table 1）**

| Method | GT-free(pose/depth/box) | PSNR↑ | SSIM↑ | LPIPS↓ | Coverage(%)↑ | Native PSNR↑ | W↓ | Moving(s)↑ |
|---|---|---|---|---|---|---|---|---|
| Random walk | ✓ | 14.34 ± 0.17 | 0.474 | 0.610 | 36.4 ± 1.2 | – | 0.62 | 170 |
| FisherRF | ○ | 14.65 ± 0.22 | 0.487 | 0.556 | 29.5 ± 1.0 | 13.59 | 5.90 | 43 |
| ActiveGS | ○ | 20.02 ± 0.03 | 0.663 | 0.412 | 52.1 ± 1.4 | 15.96 | 0.85 | 149 |
| ActiveGAMER† | – | 17.09 ± 0.19 | 0.590 | 0.476 | 41.9 ± 0.8 | 13.96 | 2.83 | 66 |
| MAGICIAN† | – | 14.70 ± 0.03 | 0.469 | 0.528 | 30.4 ± 0.3 | – | 3.10 | 72 |
| GAVIS | ○ | 13.55 ± 0.25 | 0.445 | 0.610 | 25.8 ± 0.9 | 10.64 | 11.72 | 23 |
| TRACE | ○ | 17.55 ± 0.14 | 0.578 | 0.480 | 41.2 ± 1.3 | 14.43 | 1.55 | 113 |
| R3CON | ○ | 19.83 ± 0.29 | 0.671 | 0.419 | 58.7 ± 1.7 | – | 0.89 | 151 |
| **RAUM** | **✓✓✓** | **21.09 ± 0.16** | **0.709** | **0.368** | **59.1 ± 1.5** | 15.96 (17.84*) | **0.12** | **266** |

读法：RAUM 是唯一既无 pose 也无 depth 的方法，却在 common backend 上比 ActiveGS 高 **1.1 dB**、比 R3CON 高 **1.3 dB**；覆盖率与 R3CON 相差 **0.4 个点**，领先 ActiveGS **7 个点**；同时比 R3CON 多飞 **115 s**。三个先前方法（FisherRF、GAVIS、MAGICIAN）覆盖率**低于 random walk**。

**几个需要记住的条件性结论**

- 动态视图上优势最大：D1–D3 平均，RAUM **22.43 dB** > ActiveGS 21.13 > R3CON 19.54（severe views）。
- 分场景不一边倒：RAUM 在三个 mesh 场景覆盖最高（88.5 / 71.2 / 89.9 %），R3CON 在三个 3DGS 场景最高。`interior_0044` 差距来自**抬头**：参考面 43% 在 4 m 以上，4 m 以下 RAUM 与 R3CON 观察到 19.8 vs 20.0 个点，4 m 以上 8.4 vs 19.9；R3CON 有一半帧 pitch 超过 +20°，RAUM 只有 14%。
- 静态等级 D0 RAUM 领先 8.6 个点（62.5% vs ActiveGS 53.9%）；D0→D3 覆盖从 62.5% 掉到 57.0%，路径从 65.4 m 缩到 56.4 m。
- **scene box 是要申报的输入**：R3CON 在四个场景上无 GT box 时平均丢 **15.7 个覆盖点**、**3.1 dB**——不是因为它规划变笨，而是它被"未知体素"吸引到建筑外，然后被 safety check 反复拒绝、原地卡死。
- 时间-覆盖关系：8 个带 planner 的方法里，运动时长与覆盖率的 Spearman 相关 **0.93**、与 PSNR **0.95**。最活跃与最不活跃方法之间覆盖差 **33 个点**，而最好的三个方法之间只差 **7.0 个点**。

## 6 · 能力与失败模式

**能做**

- 在无 box、无 GT pose、无 GT depth 下完成室内主动重建，截止时刻原生地图 15.96 dB 与用 GT pose+depth 构建的 ActiveGS 原生图持平；再精修约半分钟可达 17.84 dB（不参与排名）。
- 位姿精度：mesh 场景关键帧 RMSE 3.9–6.8 cm，六场景均值 10.3 cm。
- 原生地图**抗 distractor 残留**：在 distractor 扫过的空间里占据率 2.07%，而其自身 floaters 水平是 1.35%，相对匹配对照的 excess 在每个距离带都 ≤ 0；相反，用 GT pose+depth 构建的 ActiveGS 与 TRACE 在该空间分别是其 floaters 水平的 **28× 和 36×**。这说明**精确位姿深度本身并不能把行人挡在地图外**。
- 时间效率：W=0.12；一阶估计下仅 5% 的 flight 依赖计算速度，而 baseline 为 34–91%。

**不能做 / 失败模式（具体）**

1. **不抬头**：目标视图 pitch 上限 +23°，规划地图在起点上方 3.9 m 封顶。`interior_0044` 的 4 m 以上表面只观察到 8.4 个点（R3CON 19.9）。这是纯粹的"往哪看"问题，不是运动量问题。
2. **3DGS 场景位姿退化**：`interior_0007` RMSE **22.3 cm**、`interior_0044` **14.6 cm**，对镜面墙与亮面地板敏感。
3. **开局 metric scale 初始化**：靠一段垂直 stroke + 360° 转向让尺度可观测，花掉 21.5 s，首个 goal job 在 25.5 s。`interior_0637` 每次 flight 都要第二次 stroke，规划推迟到约 **47 s**；更严重的是有 **4 次** flight 接受了错误尺度因而根本没起飞（36 次给 GT pose+depth 的 flight 没有一次这样）。
4. **不预测 distractor 运动**：所有 planner 都在"已经看见的地图"上选路，而 safety check 是按"无人机经过时行人在哪"测的。论文的原话是没有方法能可靠地把提案从 distractor 旁边引开；D3 下每个方法 8–30% 的受检运动因移动的人或物被拒。RAUM 唯一占优的是**被拒的代价**——一次拒绝只花一个决策槽（约在遭遇期间 3/4 时间在动），阻塞式方法则在遭遇期间有一半以上时间静止。
5. **原生地图 floaters**：自由空间里的浮点比多数 GT 位姿地图多（2.07% vs 1.35% 的对照水平），只是浮点**不与 distractor 位置相关**。
6. **view planner 的组件单独都不显著**：explore set、gain-per-time 排序、room 权重各自 ablation 都落在重复飞行散布内；三者一起换掉才掉 4.9 个覆盖点与 1.4 dB。说明这套 planner 是"互相兜底"的组合，不是单点魔法。

### 隐含假设 (Hidden Assumptions)

- **"世界不会等你"但仍是一个礼貌的仿真世界**：distractor 走 authored routes（脚本化路线），D3 的"穿空、贴墙"是刻意 stress test，不是日常场景模型。真实人群有交互、会因无人机改变行为——这里没有。
- **安全由平台保证，方法只负责提案**：safety check 用 5 cm 体素 + 球体扫掠 + distractor 未来包围盒，且 unknown 体素按 occupied 处理。也就是说方法**不需要自己保证不撞**，只需要"提一个能过的方案"。真实部署里没有这层保护网。
- **传感器标定是干净的**：IMU 噪声模型（白噪声 0.002 m/s²/√Hz、2×10⁻⁴ rad/s/√Hz；bias 随机游走 4×10⁻⁴ m/s³/√Hz、10⁻⁵ rad/s²/√Hz）作为**标定值直接交给方法**，没有安装偏差、时间同步误差、卷帘快门。
- **3DGS 场景可当真值用**：评测把渲染的干净视图当 ground truth，并用"申报的物理内壁轴对齐盒"排除镜面后的虚拟几何。真值本身带渲染偏差（这也是 coverage 只能**场景内**比较的原因）。
- **评测者拥有方法没有的东西**：coverage 参考需要 distractor-free 的干净深度渲染，留出视图在起飞前固定。真实世界没有这个 oracle。
- **reliability 权重 ≈ 隐式 distractor 判别器**：w 来自跨视图特征一致性，因此"一直不动的人"和"箱子"不会被它剔除——它只对**运动**敏感，不对**语义**敏感。
- **blocking 方法与异步方法被放在同一张表里比较**：论文明确说 8 个 baseline 里有 7 个是阻塞式。这在协议上是公平的（都受同一时钟约束），但要清楚：这张表测的是"整包系统在实时约束下的表现"，不是"view selection 算法本身的优劣"。

## 7 · 与相关工作对比

| 维度 | ActiveBench + RAUM | ActiveGS | R3CON | TRACE / MAGICIAN | ActiveGAMER | FisherRF / GAVIS | DynActiveGS |
|---|---|---|---|---|---|---|---|
| 位姿 | **估计（RGB-IMU）** | GT | GT（代码隐含） | GT | GT | GT | 估计 |
| 深度 | **估计（单目）** | RGB-D | RGB-D | RGB-D | RGB-D | RGB-D | RGB-D |
| 场景范围 | **不给（可选 40×40×10 m 无信息盒）** | Box | Box（代码隐含） | Box | Box（强依赖） | Box | 未说明 |
| 动态 | **人 + 刚体，4 级** | 静态 | 静态 | 静态 | 静态 | 静态 | 人 |
| 时间预算 | **一条 live clock，hardware-in-the-loop** | 映射+规划实测+路径换算 | 同左 | 同左 | step | step | step |
| 视角自由度 | 5 | 5 | 5 | 5 / 3d–5d | 5 | 3–6 | 3d |
| 平台 | 无人机仿真 | 无人机仿真 | 无人机仿真 | 无人机仿真 | 无人机仿真 | 地面/仿真 | 地面机器人 |

**面试 Tip**：如果被问"ActiveBench 和 ActiveGS / R3CON 有什么本质区别，不都是主动重建吗？"——不要答"它更真实"。要答：**它把三个输入从"环境免费给的"改成"必须申报的"**（场景范围、位姿、深度），并把**时间变成统一货币**（原地旋转、思考、被拒都计费）。所以在这张表上，ActiveGS 拿 GT pose+RGB-D+box 拿到 20.02 dB / 52.1% 覆盖，RAUM 什么都不拿拿到 21.09 dB / 59.1%，差别不在 view scoring，在**它多飞了 117 s**。补一句加分：论文自己的 ablation 说 RAUM 的位姿深度估计只让原生地图掉 2.9 dB，覆盖率只差 1.2 个点（在散布内）——**估计误差买的是地图保真度，不是采集能力**。

## 8 · GitHub-validated pitfalls (atlas 联动, 2026-12-09)

**诚实标注**：本论文全文给出的链接是项目页 `https://stevenlk.xyz/activebench`，**未出现 github.com 链接**，也没有 commit hash 或 issue 编号。因此官方 repo 的 issue 流无法核实，以下 pitfall **不由 issue 验证，而是由 §6 的失败模式 + §1/§4 的方法约束机械推导**，标注为 `UNVERIFIED`。

**P1 — "给个无信息的大盒子"不是中性的，它会反转某些 planner 的行为**
推导链：§6 失败模式"R3CON 无 GT box 丢 15.7 个点、3.1 dB" + §1.1 约束"scene-agnostic box 固定为 40×40×10 m 且必须包住所有场景"。机制在正文写得很清楚：R3CON 的探索项偏好未知体素；在紧盒子里这些是"没去过的房间"，在比建筑大的盒子里它们变成"头顶和墙外的空间"——`interior_0007` 里 **91%** 的被拒运动是往上飞、飞出建筑进入盒子上方的空腔；`17DRP5sb8fy` 里则是贴着墙反复提同一个提案。**工程含义**：把自己的 planner 接进 ActiveBench 时，别把 adapter 当纯格式转换——box 的**底面高度、顶面高度、绝对尺度**会被实现隐式消费（ActiveGAMER 用盒底算候选高度；MAGICIAN 用盒子做单位世界归一化，40 m 盒下网格步长 6.7 m，邻节点直线不可达）。这两个方法因此只能保留 GT box 并标 †。

**P2 — live clock 让"结果"变成硬件属性，跨机器比数字会直接错**
推导链：§4 约束"计算耗时按当前机器真实时间计费，模拟器与方法分进程" + §6 事实"RAUM 只有 5% 的 flight 依赖计算速度，baseline 34–91%"。机制：**同一个可执行文件在不同 GPU 上的 W、moving、coverage 都不同**，且方向不对称——对 FisherRF 这种重计算方法，计算慢 10% 就少飞约 3.5 s（等于它两个标准差）；对 R3CON 则几乎不动。**工程含义**：复现时必须跑论文 §A.2 的三项入档检查（单核 2×10⁷ 次 Python 循环 ≤ 1.5×1.02 s；丢 tick ≤ 1%、99% 帧 ≤ 0.25 s 交付；重飞 FisherRF 与 R3CON 各 24 flights 落在 2σ 内），否则你测到的是自己的机器。

**P3 — 少了"离开 / 释放 / 搁置"三条规则，系统会安静地卡死在你自己的噪声上**
推导链：§6 失败模式"单目深度在近处把自由格标成占据 → 所有路线过不了准入 → 无人机悬停" + §4/§1.2 约束"证据栅格用 hit/free 时间戳，且重建时整格清空"。消融给出了量级：去掉三条规则后 36 次 flight 里有 **7 次只飞 10–30 m**，这些 flight 的提案被拒率超过 **80%**（因为"指令从未启动"的目标会在每个决策被重新提出）；整体表现降到 53.0% 覆盖、19.42 dB、W=0.34，加回规则后 W=0.13、+6.8 个点、+1.9 dB。**工程含义**：把 RAUM 的 Act loop 移植到真机时，`Leaving`（允许"从不比起点更近"地退开）、`Release`（同房间目标立即释放，异房间保留 10 s）、`Set aside`（未启动的指令的目标不再重发）这三条不是锦上添花，而是**防悬停的必要条件**；另外注意 `Leaving` 的监测窗口只覆盖"下一个 2.5 s"，且容差是 1 cm、0.5 m 内要回到全 clearance。

**P4 — 开局 21.5 s 是硬开销，低天花板与弱纹理场景直接把它翻倍**
推导链：§6 失败模式"`interior_0637` 每次 flight 都要第二次 stroke，规划 47 s 才开始；4 次 flight 接受错误尺度未起飞" + §F.1 约束"垂直 stroke up 1.0 m → down 0.4 m → up，结束时在起点上方 0.4 m，同时转 360°（≤20°/s）；低天花板时改飞 lower stroke（峰值 0.7 m）"。**工程含义**：300 s 预算里这段是纯支出，且它**不可并行化**（尺度未可观测时不敢前进/侧移）。在 2.4 m 天花板的 `17DRP5sb8fy` 上要额外 0.5 s；若你的场景天花板低于 1.4 m 或纹理极弱，这条流程没有备选方案——这是论文自陈的 limitation 之一。

---

[← Back to reconstruction README](./README.md)

> **Status**：v0.1 · 基于 arXiv:2612.04350v1 全文 · 未在真机复现的数字标 `UNVERIFIED`；§8 无 GitHub issue 可验证，pitfall 均由 §6 失败模式与 §4 方法约束推导。

[//]: # "<!-- source: https://arxiv.org/abs/2612.04350 -->"
