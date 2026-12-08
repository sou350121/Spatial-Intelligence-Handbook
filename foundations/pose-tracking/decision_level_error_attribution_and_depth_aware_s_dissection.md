[//]: # "<!-- ontology-5axis
problem: tracking
representation: n/a
sensor: mono
paradigm: hybrid
time: filter-streaming
ref: ../../cheat-sheet/ontology.md §5
-->"

# 单目 RGB 人体跟踪的决策级误差归因与深度感知安全评估 (Decision-Level Error Attribution and Depth-Aware Safety Evaluation of Monocular RGB Human Tracking for Autonomous Robot Navigation)

> **发布时间**：2026（arXiv:2610.40199；全文未标注具体上线日期）
> **论文 / 模型名**：本文不提出新网络；被评估链路 = YOLOv8m-Pose + &#123;M0 geometric / M1 ground-plane / M2 Depth Anything V2&#125; + 常速 Kalman filter + &#123;lateral / planar / margin&#125; 停止规则
> **核心定位**：把单目 RGB 人体跟踪从「RMSE 精度指标」搬到「机器人的二元 stop/proceed 决策」上评估，并用两因子 Shapley 把决策误差拆成规则几何与感知两份——证明 lateral-only 规则的 0% 漏检是**几何必然**（与感知无关），而真实视频里一阶危险来自**漏检**。

单目相机不测深度，但它的误差最终只通过一个二元决策作用到机器人身上；用 RMSE 报结果的惯例恰恰抹掉了这个不对称。本文的结论先行：lateral 规则不会漏危险，是因为 `d_lat ≤ d` 恒成立，而它 5.6–31.9% 的停止精度也是同一个几何事实的另一面；真正把 FNR 推到 38.8%–77.5% 的是检测召回（0.43 / 0.26）。

## X-Ray 开场

它问的是一个可测的窄问题：当「单目 RGB 估计行人位置 + 一条 stop/proceed 规则」驱动机器人时，决策错误里有多少来自**规则几何**、多少来自**漏检**、多少来自**定位误差**？答案靠 Proposition 1（lateral 距离是 planar 距离的下界，`|Δᵀe| ≤ ‖Δ‖`）加一个两因子 Shapley 分解给出：lateral 规则的规则份额对 FNR 是负的（它靠多停少漏），对 FPR 是正的；感知份额对 FNR 是 +47.8 pp 量级（Zara01 / M1），其中 33.0 pp 来自「压根没有估计」。对 spatial AI 研究者意味着：**perception 的精度指标与下游离散决策之间不是单调映射**，评测必须带上规则几何做因子分解，否则你会把几何保守性误读成传感器性能。

## 📍 研究全景时间线

```
2019  MonoLoco（单目 3D 行人定位 + 不确定度）────────────────┐
2020  OpenTraj（ETH/UCY 带 homography 的统一封装）            │ 单目行人定位线
2020  planner-centric metrics（Philion）/ planning-aware 评测 │
2024  Depth Anything V2（relative inverse depth 通用深度）    │
2026  [本文] 决策级归因 + 深度感知安全评估  ◀── 你在读这里      │
      ├─ Proposition 1：lateral ≤ planar（Cauchy–Schwarz）
      ├─ 两因子 Shapley：φrule / φperc，perc 再拆 no-est / loc
      └─ 三场景 × 三种局部化 × 三种规则 × 四个阈值
本文局限：机器人静止且为半径 0.30 m 的圆盘；真值是 2.5 Hz 人工标注而非
mocap；仅 2 个场景跑通完整 RGB 链路；检测器 COCO 预训练未微调；机器人与
行人关联用标注做 oracle；全部为离线分类，非碰撞避免实证。
```

## 1 · 核心架构 / 方法总览

### 1.1 系统组件对比

| 模块 | 输入 | 输出 | 训练 / 推理差异 |
|---|---|---|---|
| 检测与关键点：YOLOv8m-Pose（官方 v8.3.0 checkpoint） | 720×576 视频帧，推理尺寸 1280 px | 人体框 + 17 关键点（conf 阈值 0.25，NMS IoU 0.7） | **零微调**（COCO 预训练）；推理经 NumPy 重实现（BN 折进卷积、DFL box 解码、Ultralytics 关键点解码 + NMS），仅在 Ultralytics 样例图上做过定性校验 |
| M0 geometric（复现 [6]） | 垂直鼻-膝像素跨度 `h_px`，假定 65° 水平 FOV | 地面平面位置 | `Z = f·H_real/h_px`，`H_real = 0.9 m`；原作的 min–max 归一化与 median-ratio 深度尺度**用了被评测的真值**，本文改为只用 calibration half 拟合的仿射映射（column→lateral，Z→depth） |
| M1 ground plane | 参考像素 + 场景 homography | 地面平面位置 | 无可拟合参数；参考点（ankle midpoint / nose / box bottom）在 calibration half 上按 median error 选：**Zara01 选踝中点（ankle midpoint），Hotel 选鼻（nose）** |
| M2 learned depth | Depth Anything V2-Small 的相对逆深度（脚踝中点采样） | 地面平面位置 | 由 `d = a/(δ − t) + c` 在 calibration half 上鲁棒拟合到深度坐标；**metric 变体在本文环境中下载不到**，故必须走这个标定 |
| 跟踪 / 预测 | 每行人量测序列 | 滤波位置 + 未来位置 | 地面平面常速 Kalman filter，`Δt = 0.4 s`；量测协方差取各方法 calibration-half 残差经验协方差；过程噪声强度在 `{0.05, …, 4} m²s⁻³` 中于 calibration half 选；最多 coast 过 2 次漏检 |
| 决策规则 | 位置（GT / 估计）+ 机器人位置 `r`, 半径 `R = 0.30 m` | STOP / PROCEED | lateral（式 2）、planar（式 1）、margin 规则 `d̂ − kσ̂ < τ`，`k ∈ {0.5,1,2}`，`τ ∈ {0.30,0.50,0.75,1.00} m` |
| 评测与归因 | 上述四元组（输入×方法×规则×阈值） | FNR/FPR/精度/事件/Shapley 份额 | 机器人按 1 m 栅格铺在可行走区域（取标注位置 2–98 百分位，保留距某标注 ≤ 1 m 的节点） |

三个隐含的「固定住」环节值得注意：**关键点置信度 &lt; 0.5 就算该样本无估计**；**无估计 ⇒ PROCEED**；**检测与标注的关联用 Hungarian（投影标注与框中心距离，按框高归一化，gate 0.8）**——这是 oracle 关联，把身份错误从定位误差里剥了出去。

### 1.2 关键机制

**⚡ Eureka Moment：一条 lateral-only 距离规则之所以「零漏检」，不是因为它保守得好，而是因为 `|Δᵀe| ≤ ‖Δ‖` 是 Cauchy–Schwarz 的直接推论；同一个不等式同时解释了它高昂的误停——它停的是整条无限长的条带，而不是一个圆盘。**（在均匀占位假设下，正确停的占比就是面积比 `π(τ+R)/(2D)`，随场景变深而下降、随阈值升高而上升，**与传感器无关**。）

配套的第二个洞见是归因方式：因为 `E(GT, plan) = 0`（planar 规则在标注输入上按构造精确），两因子 Shapley 直接**分割**了部署系统的误差，不需要任何近似；且要算两次——一次在全部样本上（漏检算进感知份额），一次只在有估计的样本上（隔离纯定位误差）。

### 1.3 信息流

```
video ──► YOLOv8m-Pose(1280px) ──► keypoints ──conf<0.5──► [no estimate] ──► PROCEED
                 │                                            ▲
                 ├─► M0 geometric  : Z=fH/h_px, affine calib ──┤
                 ├─► M1 ground plane: homography(ref pixel) ───┤ (oracle-assoc.
                 └─► M2 DA-V2 depth : d=a/(δ-t)+c, calib ──────┘  by annotation)
                                    │
                                    ▼
                    Kalman CV (Δt=0.4 s, coast≤2) ──► p̂(t), σ̂
                                    │
        ┌───────────────────────────┼────────────────────────┐
        ▼                           ▼                        ▼
  lateral |Δᵀe|−R < τ        planar ‖Δ‖−R < τ        d̂ − kσ̂ < τ
        └───────────────────────────┴────────────────────────┘
                                    ▼
                   STOP / PROCEED  ──► 事件级 + 机器人级指标
                                    ▼
        两因子 Shapley：φ_rule / φ_perc（→ no-est / loc 再拆）
```

## 2 · 数学核心

📌 **Napkin Formula**：`d_lat = |Δᵀe| − R ≤ ‖Δ‖ − R = d` —— 条带恒含圆盘，所以 lateral 规则的 STOP 集合是 planar 的超集；于是同一输入上 `FN_lat ≤ FN_pl` 且 `FP_lat ≥ FP_pl`，而 `p̂ = p` 时 `FN_lat = 0`。

**目标**：把部署系统相对理想系统的误差变化 `E(RGB, lat) − E(GT, plan)` 无损拆成「规则」与「感知」两个可解释份额。

**公式**（`E` 为 FNR 或 FPR）：

```
φ_rule = ½ [ (E_GT,lat − E_GT,plan) + (E_RGB,lat − E_RGB,plan) ]
φ_perc = ½ [ (E_RGB,plan − E_GT,plan) + (E_RGB,lat − E_GT,lat) ]
φ_rule + φ_perc = E_RGB,lat − E_GT,plan
```

**变量说明**：`Δ = p − r`；`e` 为相机横向（图像列方向）的地面单位向量；`R` 机器人半径；`τ` clearance 阈值；正样本（unsafe）定义 `d < τ`；`FN` = unsafe 却 PROCEED，`FP` = safe 却 STOP；`σ̂` 为滤波器位置标准差（未滤波输入用标定 RMS 误差）。

**直觉**：`φ_rule` 是「同一条规则在理想输入上带来的误差变化」与「同一条规则在真实输入上带来的误差变化」的均值——它衡量规则几何**本身**的倾向（lateral 对 FNR 有利、对 FPR 有害）；`φ_perc` 是「同一份输入在两条规则下带来的误差变化」的均值，衡量输入质量的代价。因为 `E(GT, plan) = 0`，两者恰好铺满部署误差。

**进一步划分感知份额**（仅在 planar 规则下）：`FNR = no-estimate 部分 + wrong-estimate 部分`，因为「无估计 ⇒ PROCEED」是决策约定而不是定位错误。

**精度侧副产品**：均匀占位下 lateral 停止的正确率 `≈ π(τ+R)/(2D)`，`D` 为沿深度方向的占位长度（`D ≫ τ+R`）。

## 3 · 带数字走一遍

**(a) 几何：一个玩具场景（自设，非论文数字）。** 机器人 `r = (0,0)`，`R = 0.30 m`，`τ = 0.50 m`。

- 行人 A：横向 0.20 m、深度 3.00 m ⇒ `d = √(0.04+9.00) − 0.30 = 3.033 − 0.30 = 2.73 m`（安全）；`d_lat = 0.20 − 0.30 = −0.10 → < τ` ⇒ **STOP**。典型几何型误停：人在 3 m 外、横向差 20 cm。
- 行人 B：横向 0.50 m、深度 0.20 m ⇒ `d = √(0.25+0.04) − 0.30 = 0.539 − 0.30 = 0.24 m`（危险）；`d_lat = 0.50 − 0.30 = 0.20 → < τ` ⇒ **STOP**。危险不漏。
- 结论与 Proposition 1 一致：lateral 的 STOP 集合 ⊇ planar 的 STOP 集合；误停来自「条带减圆盘」那一块。

**(b) Shapley：用论文真实数字验算（Zara01 / M1 / τ = 0.5 m / FNR）。** 取 `E(GT,plan) = 0.0%`、`E(GT,lat) = 0.0%`、`E(RGB,plan) = 56.7%`、`E(RGB,lat) = 38.8%`：

```
φ_rule = ½[(0.0 − 0.0) + (38.8 − 56.7)] = ½(−17.9) = −8.95 ≈ −8.9 pp
φ_perc = ½[(56.7 − 0.0) + (38.8 − 0.0)] = ½(95.5) = +47.75 ≈ +47.8 pp
合计   = 38.8 pp  ✓ 与部署 FNR 完全对上
```

再拆感知：`33.0 pp` 来自无估计样本、`23.7 pp` 来自估错的样本（两者之和 56.7 = planar 下的 FNR）。**一句话读法**：lateral 规则替感知背了 8.9 pp 的锅（负的规则份额），代价是把 FPR 抬高 6.87 pp。

**(c) 上界直觉**：`CV on GT` 在 Zara01 的 2.0 s 预测 RMSE 是 `0.39 m`，而 Kalman 从 M1 输入出发是 `1.46 m`——差的那一截是**量测误差**，不是运动模型。

## 4 · 工程视角

论文只报告了受限环境下的实测耗时，且明确声明「这些计时反映受限环境，而非模型在机器人硬件上的可达速度」：

| 项 | 论文报告值 | 备注 |
|---|---|---|
| 硬件 | 2-core CPU，无 GPU | 全文明确 |
| YOLOv8m-Pose（NumPy 端口，1280 px） | **4.3 s / 帧**（720×576） | 推导：≈0.23 帧/秒；`UNVERIFIED`（非机器人端到端速率） |
| Depth Anything V2-Small（ONNX Runtime, 518×518） | **0.9 s** | 单次深度推理 |
| 局部化 / 滤波 / 决策 | 论文原文：**negligible** | 未给具体数字 |
| GPU 上的延迟 / FPS / 显存 / 机器人端功耗 | **论文未报告** | 不要自行填数 |
| 端到端控制周期、制动距离、控制频率 | **论文未报告** | 论文只做离线分类 |

可落地的三点 trade-off：

1. **算力几乎全在检测上**：4.3 s/帧里深度只占 0.9 s，局部化与决策可忽略；因此「换更好的局部化方法」在算力上近乎免费，**换检测器/输入分辨率才是成本项**。
2. **分辨率不是超参，是安全参数**：1280 px 是为抬召回而定的（默认 640 px 在这些俯视视角上「near-zero recall」）；降分辨率省的是延迟，付的是 FNR。
3. **conservatism 的两种买法不等价**：显式 `kσ̂` margin 只在估计器不确定度小时高效（M1，`σ̂ ≈ 0.30 m`）；估计器差时（M0 标定误差 `1.24 m` / `0.98 m`）margin 把误停乘上 `2.4–3.3` 倍——**没有哪种规则能补回传感器没测到的量**。

## 5 · 数据与评测

**数据来源（逐字）**：ETH Walking Pedestrians 的 `seq_eth`、`seq_hotel` + UCY 的 `zara01`，经 OpenTraj 仓库（commit `97ec1d5`）获取。每个场景提供静态俯视相机视频、image→ground 的 homography、2.5 Hz 人工标注的地面米制位置。

| Scene | Duration (s) | People | Annot. | Robots | Eval. people | Det. recall |
|---|---|---|---|---|---|---|
| ETH | 773 | 360 | 8908 | 130 | – | not run† |
| Hotel | 722 | 390 | 6544 | 78 | 187 | 0.26 |
| Zara01 | 360 | 148 | 5024 | 99 | 78 | 0.43 |

† 原文脚注：YOLOv8m-Pose 在近天顶视角的 **6 帧探针、1280 px** 上召回为 **0.09**；ETH 仅用于 ground-truth 输入实验。

**被排除/未获取**：`zara02`、`students03` 因未通过 image–world 约定检查（把标注投到帧上核对）被排除；HumanEva-I、Human3.6M、JRDB、CMU Panoptic 因注册或网络不可达未使用，作者称其为「intended next validation sets」。

**评测设置（讲条件）**：

- **切分**：每个场景按中位帧切 calibration half / evaluation half，评测半区只保留**从未出现在标定半区的行人 ID**；仿射映射、参考点选择、Kalman 噪声全部只用标定半区。
- **机器人**：录制里没有任何机器人。在可行走区域铺 1 m 栅格放静止圆盘 `R = 0.30 m`；每个 (pedestrian, robot, frame) 三元组是一个决策样本。
- **关联**：Hungarian，投影标注与框中心距离按框高归一化，gate 0.8 ⇒ oracle 关联。
- **区间**：决策指标用**连续 10 s 时间块**的 bootstrap（1000 次重采样，因视频帧强相关，绝不把帧当独立）；定位/预测误差用**行人级** bootstrap。作者声明这些区间是近似的，不做总体显著性声明。
- **事件级**：unsafe event = 同一 (pedestrian, robot) 对的极大连续 unsafe 段，段内无 STOP 即算 missed；unnecessary-stop episode = 极大连续 FP 段。

**关键数字（逐字）**：标注输入下 lateral 规则在全部 12 个 scene–threshold cell（共 73026 个 unsafe events）**FNR 全为 0.0**，停止精度 `5.6%–31.9%`；uniform-occupancy 模型预测 vs 实测（τ = 0.5 m）为 `7.5% / 21.4% / 20.9%` vs `7.5% / 20.0% / 18.8%`（ETH / Hotel / Zara01）。定位：M1 planar RMSE `0.59 m`（Zara01）、`0.51 m`（Hotel），M0 `1.72 / 1.39 m`，M2 `0.81 / 0.68 m`。决策（τ = 0.5 m，Kalman 滤波，M1）：planar FNR `56.7% / 77.5%`、精度 `64.5% / 63.8%`；lateral FNR `38.8% / 70.6%`、精度 `17.4% / 16.8%`。预测（M1，Kalman CV）planar RMSE 从 0.4 s 的 `0.64 m` 长到 2.0 s 的 `1.46 m`（Zara01），Hotel `0.62 → 2.06 m`。

## 6 · 能力与失败模式

**能做**：

- 给出**几何定理级**的结论：lateral 规则的零漏检不依赖传感器（准确输入下严格成立）。
- 用**同一份数据**把决策误差分成规则/感知两份，并给出带时间块区间的点估计（如 M1/Zara01：`φ_rule = −8.9 pp`、`φ_perc = +47.8 pp`）。
- 在**统一决策指标**下横比三种局部化：M1 优于 M0 与校准后的 Depth Anything V2（`0.59 / 0.51 m` vs `1.72 / 1.39 m` vs `0.81 / 0.68 m`），且 M1 只需场景 homography、无需拟合参数。
- 给出可操作的调参结论：有 M1 时 `2σ̂` margin 在 **8/8** 个 scene–threshold cell 上 FNR 不高于 lateral，且在 **7/8** 上 FPR 更低（唯一例外是 Hotel、τ = 0.3 m）；机器人层面在 Zara01 把不必要停止时间砍掉约 40%。

**不能做 / 失败模式（具体）**：

- **漏检是一阶误差**：检测召回 `0.43`（Zara01）、`0.26`（Hotel）。M1/Zara01 的 FNR `38.8%` 中 `33.0 pp` 来自「无估计」，`23.7 pp` 来自「估错」；Hotel 更极端（`64.2` 与 `13.3`）。
- **俯视/近天顶视角的检测崩坏**：默认 640 px 输入下「每个模型每个场景最多五个检测」，ETH 近天顶视角在 1280 px 的 6 帧探针召回也只有 `0.09`。
- **M0 的深度偏差**：depth bias `0.69 m`（Zara01）、`0.12 m`（Hotel），planar RMSE 达米级；`+1σ̂/+2σ̂` margin 把它变成误停放大器（FPR `0.62 → 12.51` 之类）。
- **关键点覆盖不足**：Hotel 需要「有置信度的鼻 + 双膝」，M1 覆盖率仅 `15.8%`（Zara01 `40.1%`）；对齐标注惯例（Hotel 标的是头部像素）会继承视差。
- **预测不能靠学习**：`CV on GT` 的 2.0 s 误差只有 `0.39 / 0.50 m`，说明误差被量测噪声主导；作者因此**没有训练**学习型预测器。
- **感知份额可以为负，且不是好消息**：`φ_perc(FPR) = −1.12 pp`（M1/Zara01），只因为「漏掉的人不会触发停止」。

### 隐含假设 (Hidden Assumptions)

1. **单人单点**：行人被压成一个地面点（踝中点 / 鼻 / 框底），忽略人体体积、姿态与臂展。
2. **机器人是静止圆盘**：`R = 0.30 m`，栅格摆放，不含运动学、制动距离或反应延迟；clearance `d = ‖p−r‖ − R` 与速度无关。
3. **oracle 关联**：检测与标注用真值关联（gate 0.8），系统性排除了 ID 交换、未标注行人与误检行人；MOT 层面的失败被移出评估范围。
4. **标注即真值**：ETH/UCY 是 2.5 Hz 人工标注经 homography 投影，非 motion capture；标注点、时间、homography 的自身误差未量化，但**被计入每一个报出的误差里**（论文 Fig. 2 可见部分标注与脚部有明显偏移）。
5. **静止相机 + 场景固定 homography**：M0/M2 的映射是**场景特定**的，无法做跨相机测试。
6. **「无估计 ⇒ PROCEED」** 是一个决策约定，把 coverage 问题直接翻译成漏检。
7. **时间块 bootstrap 只给近似区间**，作者明确不作总体显著性声明。
8. **所有机器人交互都是模拟的**，输出是离线决策分类，**不是碰撞避免的证据**。

## 7 · 与相关工作对比

| 维度 | 常规感知评测（RMSE/MAE/ADE/FDE） | planner-centric / planning-aware 评测 | 安全监控（SSM、安全区分类） | 前作 [6]（单被试 PoC） | **本文** |
|---|---|---|---|---|---|
| 度量的对象 | 轨迹/位置误差 | 对规划器的影响 | 整系统的精度/召回/F1 | 决策级但仅 1 人 1 场 | 决策级 + 因子归因 |
| 是否分离规则几何与感知 | 否 | 部分（规划器为黑箱） | 否（评整系统） | 否（只能列三个候选解释） | **是**（两因子 Shapley，精确可加） |
| 真值 | 多变 | 多变 | 相机/激光 | OptiTrack，120 Hz 顶视 | ETH/UCY 人工标注 2.5 Hz |
| 机器人 | — | 可含 | 通常含 | 有半径、无机器人 | 静止圆盘，模拟摆放 |
| 主要结论 | 精度数字 | 检出误差对规划的影响 | 区域分类性能 | 0.0% FN + 65.0% FP（无法解释） | 0% 漏检是几何必然；漏检主导危险；margin 优于丢深度（仅对好估计器） |

**面试 Tip**：被问「这篇和 planner-centric metrics 有什么区别」时，别答「都是任务导向评测」。要点是：planner-centric 把感知误差穿过一个**规划器黑箱**去加权，仍是单一标量；本文把**规则本身**当成一个可做 Shapley 分解的因子，因此能说「这个 0% 漏检是 Cauchy–Schwarz 的推论，不是你的传感器好」——归因是**可加的、可验证的**，而且能用 ground-truth 输入那一臂把规则与感知彻底分开。

## 8 · GitHub-validated pitfalls (atlas 联动, 2026-12-08)

**repo 状态**：本文**没有给出作者自己的代码仓库**。全文出现的唯一 `github.com` 字符串是参考文献 [17] 里 YOLOv8 的 `ultralytics/ultralytics`（且为纯文本，不是指向本文产物的超链接）——按本 atlas 的判定规则，这**不构成 repo 信号**。因此以下三条 pitfall 由 §6 失败模式 + §1.1 的方法约束**推导**，**未经任何 issue 流验证**，请勿当作社区确认的 bug。

1. **把 1280 px 降成默认 640 px，会静默地把定位误差问题换成漏检问题。** 约束：检测推理尺寸被**固定为 1280 px**，且用的是 COCO 预训练、**未微调**的 YOLOv8m-Pose；失败模式：默认 640 px 输入下「每模型每场景最多五个检测」，近天顶的 ETH 视角即使 1280 px、6 帧探针召回也只有 `0.09`。工程后果：召回下降 → 「无估计 ⇒ PROCEED」→ FNR 直接抬升（Hotel 已有 `64.2 pp` 的 FNR 来自无估计）。**结论：改分辨率必须重报 FNR，不能只看延迟。**
2. **换参考关键点就会击穿 coverage，且这个选择是场景相关的。** 约束：关键点置信度 `< 0.5` 即判无估计；参考点在 calibration half 上按 median error 选（**Zara01 → ankle midpoint，Hotel → nose**），Hotel 因为标注记的是头部像素，用鼻才与标注惯例一致但「需要置信的鼻 + 双膝」。失败模式：M1 覆盖率在 Hotel 仅 `15.8%`（Zara01 `40.1%`）。工程后果：换场景/换数据集时不重选参考点，coverage 与 FNR 会同时漂移；且鼻点会继承该标注惯例的视差。
3. **Depth Anything V2 的「开箱即用」路线在本环境走不通，必须做逐场景鲁棒标定。**你约束：metric 变体**下载不到**，只能用 relative inverse depth 并在 calibration half 上鲁棒拟合 `d = a/(δ − t) + c`；映射是**场景特定**的（M0/M2 因此无法做跨相机测试）。失败模式：M2 的 planar RMSE `0.81 / 0.68 m` 虽优于 M0 的 `1.72 / 1.39 m`，但仍劣于 M1 的 `0.59 / 0.51 m`；在 M2 上加 `2σ̂` margin 的收益是 **mixed（8 个 cell 里 6 个 FNR 不升、4 个 FPR 更低）**，远不如 M1 的 8/8 与 7/8。工程后果：别把「接了 foundation depth model」当成局部化问题已解，标定与 σ̂ 的可信度才是 margin 是否划算的前提。

（补充一条环境性注意，同样非 issue 验证：正文明确 **PyTorch 无法安装**，检测是 NumPy 重实现，仅「在 Ultralytics 样例图上检查过」；论文**未报告**与官方 PyTorch 前向的数值一致性对比——复现时不要把本文的检测数字当作官方实现的基准。）

---

[← Back to tracking README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文（截断版）· 未在真机复现；`4.3 s/帧`、`0.9 s` 为论文原文报告值（2-core CPU、无 GPU），由 `4.3 s/帧` 换算的「≈0.23 帧/秒」标 `UNVERIFIED`；GPU 延迟 / FPS / 显存 / 机器人端控制周期**论文未报告**。

[//]: # "<!-- source: https://arxiv.org/abs/2610.40199 -->"
