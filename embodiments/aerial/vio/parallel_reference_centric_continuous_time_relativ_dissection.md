[//]: # "<!-- ontology-5axis
problem: VIO
representation: n/a
sensor: IMU
paradigm: geometric
time: fixed-lag
ref: ../../cheat-sheet/ontology.md §5
-->"

# CT-RIO：面向多机器人并行的参考中心连续时间相对定位（Parallel Reference-Centric Continuous-Time Relative Localization with Augmented Clamped Non-Uniform B-Splines）

> **发布时间**：2026-02（arXiv:2602.22006；据 arXiv 编号推断，全文未显式给出日期）
> **论文 / 模型名**：CT-RIO / Parallel Reference-Centric Continuous-Time Relative Localization with Augmented Clamped Non-Uniform B-Splines
> **核心定位**：它要消除多机器人连续时间相对定位中的“非均匀 B-spline 查询延迟 + 紧耦合优化延迟”，并在异步测量与机器人间时钟偏移下，比 DT 的 CREPES-X 更高频、更低延迟、更准；摘要称高速运动下提升最高 60%。

多机器人相对定位的痛点是异步测量与机器人间时钟偏移：DT 方法要把异步观测插值/预积分到关键帧，unclamped NUBS 又有固有查询延迟，紧耦合优化在多机器人下很慢。CT-RIO 的结论是：用 Clamped NUBS（C-NUBS）把可查询端点钉在最新 knot，配合闭式 extension/shrinkage 与 robot-wise IA-BCD，可以在线联合估计 6-DoF 相对位姿和时钟偏移，并保持高频低延迟输出。

## X-Ray 开场

它解决的是多机器人相对定位中“不同机器人测量异步到达、时钟有偏移、连续时间方法又慢又有延迟”的问题。它提出用 C-NUBS 表示相对轨迹、用闭式扩展/收缩保持曲线形状、用 knot-keyknot 保留稀疏 keyknot，并把紧耦合优化拆成机器人级子问题做异步并行 IA-BCD。对 spatial AI 研究者意味着：连续时间表示不再只是“离线校准/后处理工具”，而可以作为高频在线多机器人状态估计器的主干，前提是把查询延迟、边界形状一致性和并行优化一起设计。

## 📍 研究全景时间线

```text
[CT B-spline SLAM / 标定]
  B-spline 可直接在测量原始时间戳求值，支持多率/异步测量与时间偏移联合估计
          ↓
[NUBS / 运动自适应 knot]
  非均匀 knot 把建模能力集中到高动态段，提升精度与效率
  但 unclamped NUBS 需要未来 knot，存在 k-2 个 knot 间隔的查询延迟
          ↓
[多机器人 DT 相对定位：CREPES / CREPES-X]
  distance + bearing + IMU 紧耦合，但异步观测需插值/预积分，关键帧外信息被丢弃
  时间偏移多依赖专用同步硬件或短时恒速假设
          ↓
[CT-RIO, 2026]
  C-NUBS 消除查询延迟
  + 闭式 extension/shrinkage 保持形状
  + knot-keyknot 高频扩展、稀疏保留
  + reference-centric factor graph + IA-BCD 并行
          ↓
本文局限：仍为 reference-centric；未做 loop-closure SLAM；未做完全分布式/可认证收敛
```

## 1 · 核心架构 / 方法总览

### 1.1 系统 / 组件对比表

| 模块 | 输入 | 输出 | 训练与推理差异 |
|---|---|---|---|
| C-NUBS 轨迹表示 | 时间戳、knot 向量、控制点 | 相对位姿、速度、加速度及解析导数 | 无离线训练；推理时在线查询、扩展、收缩并参与优化 |
| knot-keyknot 管理器 | 新 IMU 时间戳、相对运动强度 | 新 knot、是否保留为 keyknot | 无离线训练；推理时按阈值在线决策并触发扩展/收缩 |
| 相对 IMU 预积分初始化 | 参考机器人与目标机器人的 IMU、上一 keyknot 状态 | 新控制点初值 | 无离线训练；推理时用于扩展初始化，不替代优化 |
| 因子图构建 | bearing、distance、IMU、偏置、参考机器人 IMU 样条 | 残差块与解析雅可比 | 无离线训练；推理时构建/增量更新因子图 |
| IA-BCD 子问题求解 | 单机器人轨迹块及其关联因子 | 该机器人轨迹的异步更新 | 无离线训练；推理时多线程异步求解 |
| Full-batch 全局优化 | 全量窗口因子图 | 全局一致轨迹、时间偏移更新 | 无离线训练；推理时周期性运行，纠偏 IA-BCD |
| 时间偏移初始化/更新 | NTP 先验、异步测量时间戳 | 机器人间时钟偏移 $\tau$ | 无离线训练；推理时先初始化，后续周期性精化 |
| 虚拟扩展模块 | 滞后轨迹、最新 IMU 预测 | 对齐时间窗的临时样条段 | 无离线训练；推理时临时构造因子，优化后收缩 |

### 1.2 关键机制

**⚡ Eureka Moment：C-NUBS 的重复末端 knot 把可查询区间“夹”到最新 knot，消除 unclamped NUBS 的 $k-2$ 个 knot 间隔查询延迟；再用只改最后 $k-2$ 个控制点的闭式 extension/shrinkage 保持曲线形状，使“每 IMU 一个 knot、窗口内只留 sparse keyknot”成为可行。**

- **Clamped + 闭式扩展/收缩**：C-NUBS 末端 knot 重复 $k$ 次，曲线可求值到最新 knot；新 knot 到来时，只调整最后 $k-2$ 个控制点，保持旧曲线形状。
- **knot-keyknot 策略**：每个 IMU 测量都扩展一个 knot，但滑动窗口内只保留满足相对旋转/平移阈值或时间下界的 keyknot；新 knot 未保留时用闭式收缩退回上一个 keyknot。
- **Reference-centric 因子图**：以参考机器人 $s$ 的时钟与坐标系为基准，联合估计其他机器人的相对轨迹、时钟偏移 $\tau$、IMU 偏置，以及参考机器人的辅助 IMU 样条。
- **IA-BCD + Hybrid**：把全问题拆成 $n-1$ 个机器人级子问题异步并行求解；另一个线程周期性做 full-batch 优化，保证全局一致性。
- **虚拟扩展**：某机器人轨迹尚未扩展到当前优化时刻时，用最近 IMU 预测临时补齐，使跨机器人因子可以构建；优化后收缩回最新 keyknot。

### 1.3 信息流 ASCII 图

```text
各机器人传感器
  ├─ IMU 100 Hz ───────────────┐
  ├─ UWB distance 100 Hz ──────┤
  └─ bearing 50 Hz ────────────┤
                               ↓
                    按本地时钟打时间戳并广播
                               ↓
参考机器人 s 上的 CT-RIO
  ├─ NTP 先验 + 单帧闭式估计 → 初始化轨迹与 τ
  ├─ 每个 IMU 到达 → 相对 IMU 预积分 → C-NUBS 闭式扩展
  ├─ knot-keyknot：决定保留 or 闭式收缩
  ├─ 虚拟扩展：对齐滞后轨迹
  ├─ 因子图：bearing + distance + relative IMU + bias + sIMU
  ├─ IA-BCD 线程：机器人级子问题异步并行
  └─ Full-batch 线程：周期性全局优化 + τ 精化
                               ↓
        最新相对位姿 + 完整轨迹 + 机器人间时间偏移 τ
```

## 2 · 数学核心

📌 **Napkin Formula**：$\min_{\mathcal X^\kappa}\sum \|r_b\|^2_{\Sigma_b}+\sum\|r_d\|^2_{\Sigma_d}+\sum\|r_i\|^2_{\Sigma_i}+\sum\|r_{sIMU}\|^2_{\Sigma_i}+\sum\|r_{ib}\|^2_{\Sigma_{ib}}$，其中每个测量用修正时刻 $t_c={}^{s}\tau_j+{}^{j}t_m$ 查询样条。

**目标**：在滑动窗口 $[t_\kappa-\Delta,t_\kappa]$ 内，联合估计每个机器人的相对轨迹控制点、时钟偏移 $\tau$ 与 IMU 偏置，使 bearing、distance、相对 IMU、偏置随机游走和参考机器人 IMU 残差最小。

**公式**：

$$
\min_{\mathcal X^\kappa}\Big\{
\sum \|\mathbf r_b\|_{\Sigma_b}^2
+\sum \|\mathbf r_d\|_{\Sigma_d}^2
+\sum \|\mathbf r_i\|_{\Sigma_i}^2
+\sum \|\mathbf r_{sIMU}\|_{\Sigma_i}^2
+\sum \|\mathbf r_{ib}\|_{\Sigma_{ib}}^2
\Big\}
$$

其中 bearing 残差与 distance 残差的核心形式为：

$$
\mathbf r_b
=
({}^{s}\mathbf R_j^{t_c})^\top
\frac{{}^{s}\mathbf p_k^{t_c}-{}^{s}\mathbf p_j^{t_c}}
{\|{}^{s}\mathbf p_k^{t_c}-{}^{s}\mathbf p_j^{t_c}\|_2}
-\widehat{\mathbf z_b}_{jk}^{t_m}
$$

$$
\mathbf r_d
=
\|{}^{s}\mathbf p_k^{t_c}-{}^{s}\mathbf p_j^{t_c}\|_2
-\widehat{\mathbf z_d}_{jk}^{t_m}
$$

C-NUBS 闭式扩展的关键递推为：

$$
\tilde{\mathbf p}_i^r
=
\frac{\tilde{\mathbf p}_i^{(r-1)}-(1-\alpha_i^r)\tilde{\mathbf p}_{i-1}^r}
{\alpha_i^r},
\qquad
\alpha_i^r
=
\frac{t'_{[n+1]}-t'_{[i]}}
{t'_{[i+r+1]}-t'_{[i]}}
$$

**变量说明**：$\mathcal X^\kappa$ 是第 $\kappa$ 个滑动窗口的优化变量集合；${}^{s}\Phi_j^\kappa$ 是机器人 $j$ 相对参考机器人 $s$ 的样条控制点；${}^{s}\tau_j^\kappa$ 是机器人 $j$ 相对参考时钟的偏移；${}^{j}\mathbf b_a^\kappa,{}^{j}\mathbf b_\omega^\kappa$ 是 IMU 偏置；$\Psi^\kappa$ 是参考机器人 $s$ 的辅助 IMU 样条；$t_m$ 是测量本地时间戳，$t_c$ 是补偿后的参考时钟时间；$k$ 是 B-spline 阶数，CT-RIO 中轨迹用 $k=4$ C-NUBS，参考机器人 IMU 用 $k=3$ 均匀 B-spline。

**直觉**：B-spline 的局部支持意味着一个测量只约束附近 $k$ 个控制点；C-NUBS 的末端重复 knot 让“最新测量时刻”可直接求值，不需要等未来 knot。闭式扩展/收缩只改边界控制点，相当于在不扰动旧轨迹的前提下“接上一段/剪掉一段”。时间偏移不是事后对齐，而是通过 $t_c=\tau+t_m$ 直接进入残差，用样条对时间的解析导数联合优化。

## 3 · 带数字走一遍

> 以下为玩具设定，不是论文实验数字；论文实验数字见 §5。

**玩具 1：查询延迟。** 设阶数 $k=4$，knot 间隔 $100\,\mathrm{ms}$。unclamped NUBS 的可查询区间落后最新 knot $(k-2)\times 100\,\mathrm{ms}=200\,\mathrm{ms}$；C-NUBS 因末端 knot 重复 $k$ 次，最新 knot、最新传感器时间、可求值时间重合，查询延迟为 $0$。

**玩具 2：时间偏移如何污染 bearing。** 设机器人 $j$ 的本地测量时间戳为 $t_m=10.000\,\mathrm{s}$，真实时钟偏移为 $\Gamma=0.263\,\mathrm{s}$，则真实参考时钟时间为：

$$
t_c=10.000+0.263=10.263\,\mathrm{s}
$$

若初始估计 $\tau=0$，估计器会在 $10.000\,\mathrm{s}$ 查询样条。设相对速度约 $1\,\mathrm{m/s}$，则相对位置查询错位约 $1\times 0.263=0.263\,\mathrm{m}$。若机器人间距离约 $5\,\mathrm{m}$，对应 bearing 角度误差约：

$$
\arctan(0.263/5)\approx 0.0526\,\mathrm{rad}\approx 3.01^\circ
$$

若每次 $\tau$ 的更新被限制在 $[-\Delta t_j,\Delta t_j]$，且 $\Delta t_j=0.1\,\mathrm{s}$，则从 $0$ 走到 $0.263\,\mathrm{s}$ 至少需要 3 次有界更新；这正是论文用“有界更新 + 多次优化”避免查询时间一次跳变、改变控制点关联的直觉。

## 4 · 工程视角

| 项目 | 论文报告 | 说明 |
|---|---|---|
| 计算平台 | Intel NUC，Intel i7-1260P CPU，8 GB RAM；真实序列 profile 为 16 logical cores | 论文两处分别给出；未报告 GPU |
| 实时阈值 | IMU-rate 小于 10 ms；Camera-rate 小于 20 ms；Real-time 小于 100 ms；大于 100 ms 为 Non-real-time | Fig. 13 caption |
| 10 设备、1 s 窗口处理时间 | DT Build 3.0 ms / Solve 20.2 ms；CT-BCD Build 6.8/3.2 ms（Standard/Incremental）/ Solve 8.7 ms；CT-Full Build 18.3/11.1 ms / Solve 134.4 ms | Table II，原文数字 |
| 10 机器人自适应 knot 中位求解时间 | CT-BCD：8.97 / 10.55 / 11.59 ms；CT-Full：103.19 / 130.51 / 162.24 ms（Smooth / Moderate / Aggressive） | Table III |
| 5 s 窗口处理时间 | DT Build 14.4 ms / Solve 102.8 ms；CT-BCD Build 31.7/3.1 ms / Solve 41.9 ms；CT-Full Build 91.2/11.1 ms / Solve 674.5 ms | Table II |
| CPU / RAM | 5 设备 Hybrid 200 ms：core usage 1.71，总 CPU 10.70%，Peak RAM 0.193 GiB；10 设备 Hybrid 500 ms：5.38，33.60%，0.333 GiB | Table XIV |
| Full-batch 间隔建议 | 5 设备默认 200 ms；10 设备一次 full-batch 需大于 400 ms，500 ms 为最短可行间隔 | 原文文字 |
| 端到端 FPS / 输出延迟分布 | 论文未报告 | 仅报告求解时间与实时阈值，不编造 FPS |
| 视觉前端延迟 | bearing 约在相机触发后 0.6 ms 打时间戳；完整 bearing-ID 观测约 7.5 ms 内可用 | 真实实验 timing |
| 时间偏移收敛 | 摘要报告可从 263 ms 收敛到 sub-millisecond within 3 s | 这是收敛时间，不是处理延迟 |

**Trade-off 解读**：

- **CT-BCD vs CT-Full**：10 设备、1 s 窗口下，CT-BCD Solve 8.7 ms，CT-Full 134.4 ms；CT-BCD 用机器人级子问题换实时性，CT-Full 用全局耦合换精度。Hybrid 用周期性 full-batch 纠偏，5 设备默认 200 ms 间隔。
- **窗口长度**：三种方法都随窗口线性增长；CT-BCD 5 s 窗口 Solve 41.9 ms，CT-Full 674.5 ms。增量构建把 CT 的 Build 压到接近常数（5 s 时 CT-BCD 3.1 ms，CT-Full 11.1 ms）。
- **机器人数量**：原文称 DT 在约 18 devices 超过 100 ms，CT-Full 约 10 devices 超过实时约束、超过 20 devices 接近 1 s；CT-BCD 即使 20 devices 仍保持 below 25 ms。
- **IA-BCD-only 的边界**：超过 10 robots 时求解器无法在每次扩展都完成优化，最新输出误差会反弹；因此生产部署不能只跑 IA-BCD，必须配 full-batch。
- **内存不是主瓶颈**：10 设备 Hybrid 500 ms 的 Peak RAM 0.333 GiB；主要成本是 CPU 调度与 full-batch 频率，而不是内存。

## 5 · 数据与评测

### 5.1 数据组成

| 数据 | 组成与设置 | 关键条件 |
|---|---|---|
| 合成基准 | 随机 6-order $SE(3)$ B-spline；knot interval 1 s；位置控制点在 $10\times10\times10\,\mathrm{m}^3$ 均匀采样；旋转控制点按 [57] 生成 | Bearing 50 Hz、Distance 100 Hz、Acc 100 Hz、Gyro 100 Hz；噪声分别 2.00°、0.10 m、0.10 m/s²、0.01 rad/s；keyknot/keyframe 10 Hz；除时间偏移实验外时钟同步；不建模 timestamp jitter、传输延迟、遮挡/漏检 |
| MILUV 公开数据集 | 3 架 UAV、6-DoF、机载 IMU、机器人间 UWB ranging、动捕 ground truth；合成 bearing 50 Hz、2° Gaussian；只用 direct TWR 的 tags 10、20、30；丢弃 passive-listening 与其他 tags | 16 个序列中用 8 个；6 个因动捕不连续排除，2 个因 UWB 稀疏（约 0.13 Hz per robot pair，gap 超过 15 s）排除；保留序列平均 173.5 s、平均相对速度 0.77 m/s、UWB rate 3.2 Hz |
| 真实实验 | $10\times20\times3\,\mathrm{m}^3$ 动捕环境；CREPES-X 设备部署在 handheld、UAV、UGV；场景含 LOS、NLOS、SDM、HDM、TEN、TUS | Bearing 50 Hz、Distance 100 Hz、Acc 100 Hz、Gyro 100 Hz；bearing 在相机触发后约 0.6 ms 打时间戳、完整观测约 7.5 ms 可用；TUS 仅用 Wi-Fi 同步（数十 ms），其余用 UWB 同步；有线同步提供 sub-millisecond 时间偏移 ground truth |

### 5.2 评测设置

- **指标**：按 [56] 协议，在 Device 0 局部坐标系下计算相对位姿的 Absolute Trajectory Error（ATE），采用与 [17] 相同公式；同时报告 latest output 与 complete trajectory 的 RMSE。
- **对比方法**：CREPES（pairwise ESKF + PGO 后端）、CREPES-X-MFTO（keyframe DT 紧耦合优化）、CT-BCD (I)（IA-BCD-only）、CT-BCD (H) / CT-Full (H)（Hybrid）、CT-Full (F)（Full-Batch-Only）、CT-Uncl（unclamped 变体）、CT-Full-P / CT-Uncl-P（IMU propagation 基线）。
- **窗口设置**：真实实验中 CREPES-X 与 CT-Full 用 3 s 窗口，CT-BCD 用 1 s 窗口；合成/公开基准多默认 1 s 窗口，另有 3 s、5 s、5.5 s 的窗口分析。
- **运行时间**：包含问题构建与求解；平台为 Intel NUC i7-1260P CPU、8 GB RAM。

### 5.3 关键结果（逐字引用原文数字）

- **MILUV**：CT-Full latest output 平均位置/旋转 RMSE 为 16.0 cm / 1.7°；DT 为 24.1 cm / 2.9°；CREPES 为 50.7 cm / 4.6°。原文称 CT-Full 相比 DT 降低约 34% / 43%，相比 CREPES 降低约 68% / 64%。完整轨迹从 DT 的 23.5 cm / 2.9° 降到 CT 的 9.2 cm / 1.6°。
- **真实实验 latest output**：CT-Full (H) 相比 CREPES 总体提升 62% / 45%，相比 CREPES-X 总体提升 34% / 6%；在 HDM 中 CT-Full (H) 为 12.7 cm / 2.2°，CREPES-X 为 19.9 cm / 2.5°；在 TEN 中为 5.6 cm / 2.2° 对 12.4 cm / 2.4°。
- **时间偏移**：TUS_1 的 Device 4，CREPES-X 为 31.5 cm / 24.4°，CT-Full 为 17.4 cm / 23.9°，启用 $\tau$ 估计后为 8.9 cm / 2.0°；估计 $\tau=239.3\pm0.8\,\mathrm{ms}$，真实 $\tau=239\,\mathrm{ms}$。原文称所有 TUS 序列偏差在 1 ms 内。
- **合成时间偏移**：1000 ms 偏移下 DT 出现米级 RMSE，CT-Full 仍保持准确；原文称 CT-Full 保持 RMSE below 0.014 m，1000 ms 情况下需要 20–34 步 full-batch 优化收敛。
- **边界更新消融**：5000 次 order-4 spline extension 试验中，naive extension 的最大位置/旋转偏差为 0.534 m 和 $1.12\times10^{-2}$ rad；tail refitting 偏差低于 $10^{-10}$；解析操作按构造精确，平均 0.94 μs，tail refitting 为 150.84 μs，约 1/161。
- **闭环控制**：CREPES 的 XY tracking RMSE / $\mathrm{CVaR}_{0.95}$ 为 55.6 / 70.0 cm；CREPES-X-P 为 8.9 / 16.0 cm；CT-Uncl-P 为 9.9 / 22.6 cm；CT-Full-P 为 7.9 / 16.7 cm；CT-BCD (H) 为 6.1 / 10.6 cm。

## 6 · 能力与失败模式

### 6.1 能做

- **多率异步测量直接约束轨迹**：bearing 50 Hz、distance 100 Hz、IMU 100 Hz 在各自原始时间戳查询样条，不依赖关键帧插值；合成与真实实验都保留异步观测。
- **在线联合时间偏移估计**：TUS 中初始数十到数百 ms 的偏移，在启用 $\tau$ 后估计值与真值偏差在 1 ms 内；合成 1000 ms 偏移也能收敛。
- **高速/高动态相对定位**：HDM 中 CT-Full (H) 12.7 cm / 2.2°，优于 CREPES-X 的 19.9 cm / 2.5°；摘要称高速运动下提升最高 60%。
- **十设备异构平台**：TEN 场景含 2 UAV、4 UGV、4 handheld；CT-Full (H) 5.6 cm / 2.2°，CREPES-X 12.4 cm / 2.4°。
- **高实时可扩展性**：CT-BCD 在 20 devices 仍保持 below 25 ms（合成 scalability 分析），适合机器人级并行更新。
- **闭式边界操作的高精度与低开销**：解析 extension/shrinkage 精确保持旧曲线；与 tail refitting 相比，精度相同但单次 0.94 μs vs 150.84 μs。

### 6.2 不能做 / 失败模式

- **IA-BCD-only 在困难观测下会退化**：NLOS 与 HDM 中 CT-BCD (I) 可能低于 CREPES-X；超过 10 robots 时最新输出误差反弹，求解器无法每次扩展都优化。Hybrid 的 full-batch 纠偏是必要补丁。
- **Full-Batch-only 不具备实时可扩展性**：约 10 devices 超过实时约束，超过 20 devices 接近 1 s；十设备一次 full-batch 大于 400 ms。
- **unclamped NUBS + propagation 会放大误差**：CT-Uncl-P 平均位置 RMSE 13.6 cm，CT-Full-P 9.4 cm，CT-BCD 7.5 cm；CT-Uncl-P 相对 CT-BCD 在五场景中增加 25%–166%。根因是参考旋转误差导致位置误差随传播时长与机器人间距离增长。
- **稀疏 UWB / 长时间通信中断不在鲁棒性范围内**：MILUV 中约 0.13 Hz、gap 超过 15 s 的序列被排除；论文明确 controlled robustness to network delay and dropout 超出范围，长通信停顿等效为测量中断。
- **遮挡/无 bearing 时不加因子**：真实视觉前端若因遮挡或观测不足没有有效检测，该时间戳不加 bearing factor；不是“自动补观测”。
- **reference-centric 的结构性限制**：参考机器人轨迹被锚定为 $\mathbf p_s=0,\mathbf R_s=I$；参考旋转不确定性会让 robocentric 传播误差随距离和时长增长；没有 loop closure、没有概率边缘化、没有完全分布式可认证收敛。
- **关键参数是经验设置**：keyknot 阈值 $\epsilon_p=0.08\,\mathrm{m}$、$\epsilon_R=2.5^\circ$、$t_{\max}=200\,\mathrm{ms}$ 在所有实验中作为参考值；论文承认 keyknot 选择是经验设计，未做信息增益原则化。

### 隐含假设 (Hidden Assumptions)

- **参考机器人可作时钟与坐标系基准**：所有样条相对参考机器人 $s$ 参数化，$s$ 的位姿被固定为 $\mathbf p_s(t)=0,\mathbf R_s(t)=I$；估计器运行在 $s$ 上，假设参考轨迹不确定性可忽略或由外部提供。
- **外参已知**：传感器外参离线标定，遵循 [17] 的做法；状态中不估计外参。
- **每机器人传感器配置固定**：每机器人一个 IMU、一个 UWB、一个 camera；distance 模型是单外参 scalar range，bearing 是带 ID 的归一化 3-D bearing。
- **时间偏移有界且局部关联稳定**：每次 $\tau_j$ 更新限制在 $[-\Delta t_j,\Delta t_j]$，假设偏移不会一次跳变到改变因子关联控制点的程度；初始偏移由 NTP 提供数十 ms 级先验。
- **IMU 偏置模型**：窗口内偏置常数，跨窗口按随机游走；IMU 噪声按高斯建模。
- **参考机器人 IMU 需要辅助样条**：为避免相对 IMU 残差协方差依赖优化变量，额外引入参考机器人 $\omega_s,\mathbf a_s$ 的 $k=3$ 均匀 B-spline 作为辅助变量。
- **滑动窗口边界用固定控制点近似**：直接固定每条样条最先 $k-1$ 个控制点，而不是 Schur complement 概率边缘化；不保留被移除状态的不确定性与交叉相关。
- **无 loop closure / 无全局地图**：系统是 relative-inertial odometry，不是带回环的 SLAM；结论明确把 loop-closure SLAM 的一致性、边缘化、信息保持列为未来工作。
- **仿真条件理想化**：合成基准假设时钟同步（除时间偏移实验）、无 timestamp jitter、无传输延迟、无场景相关测量缺失；真实实验才覆盖 TCP 到达偏斜与遮挡。
- **实验平台与运动条件**：真实实验在 $10\times20\times3\,\mathrm{m}^3$ 动捕环境，传感器为 CREPES-X 设备；结论外推到更大空间、更恶劣通信/遮挡需谨慎。

## 7 · 与相关工作对比

| 方法 | 轨迹表示 | 异步测量处理 | 时间偏移 | 优化与并行 | 规模/实时 | 关键差异 |
|---|---|---|---|---|---|---|
| CREPES | DT pairwise ESKF + PGO | 滤波器/PGO 关联 | 未建模/不报告 | pairwise ESKF，后端 PGO | 真实实验可用；TEN 中 37.9 cm / 5.4° | 无 IMU 偏置估计导致速度偏置，闭环控制误差大 |
| CREPES-X MFTO | keyframe DT 紧耦合最小二乘 | 插值/预积分到关键帧 | 依赖 UWB 同步硬件；不估计 $\tau$ | 紧耦合 DT 优化 | 约 18 devices 超过 100 ms | 丢弃部分帧间观测；高速/时偏场景退化 |
| CT-Uncl-P | unclamped NUBS | 原生时间戳求值，但查询有延迟 | 联合估计 | full-batch + IMU propagation | 查询延迟导致传播区间长 | 与 CT-Full 拟合精度接近，但最新输出更差 |
| CT-Full-P | C-NUBS + propagation | 原生时间戳，clamped 可查最新 knot | 联合估计 | full-batch + 传播 | 全局精度高，但 full-batch 慢 | 去掉 support-induced propagation interval，但仍有传播误差 |
| CT-BCD (I) | C-NUBS | 原生时间戳 | 共享预拟合 $\tau$ | IA-BCD-only | 最快；>10 robots 误差反弹 | 对观测质量敏感，NLOS/HDM 可能低于 CREPES-X |
| CT-Full (H) | C-NUBS | 原生时间戳 | 联合估计 + 周期精化 | Hybrid | 精度最好；full-batch 受限规模 | 继承 full-batch 精度与 IA-BCD 实时性 |
| CT-RIO Hybrid | C-NUBS + knot-keyknot + 虚拟扩展 | 原生时间戳 + 异步扩展 | 在线联合估计 | IA-BCD + 周期 full-batch | 五设备 200 ms 默认；十设备 500 ms 最短可行 | 本文完整系统；仍是 reference-centric |

**面试 Tip**：被问到“clamping 是不是提高了 B-spline 拟合精度”时，答：不是。原文明确说 clamping 的收益不在建模能力，而在消除 support-induced propagation interval；CT-Uncl 与 CT-Full 的优化状态精度接近（7.1 cm / 2.2° vs 6.8 cm / 2.1°），但最新输出 CT-BCD 7.5 cm 优于 CT-Full-P 9.4 cm、CT-Uncl-P 13.6 cm。真正价值是“最新相对状态直接吸收 inter-robot 测量”，而不是靠开环 IMU 传播。

## 8 · GitHub-validated pitfalls (atlas 联动, 2027-01-01)

论文在正文中给出 `https://github.com/anonymous/anonymous`，但这是匿名占位链接；论文未提供可验证的 commit、issue 流或维护记录。截至 2027-01-01，不能把它当作已发布的官方 repo 或社区 issue 证据。以下 3 条为**由 §6 失败模式 + §1 方法约束推导**的工程 pitfall，未经 issue 验证。

1. **只做 naive C-NUBS extension，不做最后 $k-2$ 个控制点的闭式 unclamping**：论文明确 C-NUBS 添加末端控制点会改变最后 $k-1$ 段形状；5000 次 order-4 试验中 naive extension 最大偏差 0.534 m / $1.12\times10^{-2}$ rad，CT-BCD 位置 RMSE 增加约 19%–54%。实现时必须按 Proposition 1 的递推更新边界控制点，否则旧优化结果被“悄悄改写”。
2. **生产环境只跑 IA-BCD-only，不配周期性 full-batch**：§6 已给出 IA-BCD-only 在 NLOS/HDM 下可能低于 CREPES-X、超过 10 robots 时无法每次扩展都优化；方法约束是子问题共享预拟合 $\tau$ 与参考 IMU 样条，弱耦合全局目标。工程上必须保留 full-batch 线程，并按设备数选间隔（5 设备 200 ms，10 设备 500 ms）。
3. **让 $\tau$ 无界更新或跳过 NTP 先验**：方法把 $\tau_j$ 每次更新限制在 $[-\Delta t_j,\Delta t_j]$，否则查询时间一次跳变会改变因子关联的控制点集合；合成 1000 ms 偏移需要 20–34 步 full-batch，真实 TUS 初始偏移数十到数百 ms。若初始化没有 NTP 先验或把有界更新去掉，容易出现“控制点关联错位 + 优化不收敛”的工程故障。

---

[← Back to vio README](./README.md)
> **Status**：v0.1 · 基于 arXiv 全文 · 未在真机复现的数字标 `UNVERIFIED`

[//]: # "<!-- source: https://arxiv.org/abs/2602.22006 -->"
