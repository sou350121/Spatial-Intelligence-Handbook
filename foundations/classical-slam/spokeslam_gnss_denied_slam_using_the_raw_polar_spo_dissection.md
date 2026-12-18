[//]: # "<!-- ontology-5axis
problem: VSLAM
representation: BEV
sensor: multi-modal
paradigm: geometric
time: fixed-lag
ref: ../../cheat-sheet/ontology.md §5
-->"

# SpokeSLAM：使用船用 X 波段雷达原始极坐标 spokes 的无 GNSS SLAM (SpokeSLAM: GNSS-Denied SLAM using the Raw Polar Spokes of a Marine X-Band Radar)

> **发布时间**：2026（arXiv:2612.26667；论文提交 IEEE；REFRACT 数据集记录于 2026 年 5–7 月）
> **论文 / 模型名**：SpokeSLAM
> **作者 / 机构**：Jan Steckel（Cosys-Lab, University of Antwerp；Flanders Make Strategic Research Centre）
> **核心定位**：在 GNSS 被干扰/欺骗/失效时，直接用船用 X 波段雷达的**原始极坐标 spokes** 做 SLAM，解决慢旋转、变量程、扫描内运动与 compass bias 四个痛点；带 compass 时在 REFRACT 九个 run 上 drift 与 ATE 均低于 LodeStar、DRO、KISS-ICP，且是唯一在九个 run 上全部保持跟踪的方法。

船用 X 波段雷达几乎装在每艘商船上，雾、雨、夜间都能工作；但现有船用雷达 odometry/SLAM 大多先把数据转成固定量程的 Cartesian 图像，丢掉了每条 spoke 的时间戳与量程信息，因此无法补偿一次旋转内的船体运动，也难以适应操作员临时改变量程。SpokeSLAM 的结论是：回到原始极坐标采样，把“每条 spoke 的距离、方位、时间”显式建模，才能在慢旋转、变量程、低分辨率回波下保持可用的无 GNSS 定位与建图。

## X-Ray 开场

船用 X 波段雷达转得很慢（约 0.4–0.5 Hz），船在一次旋转中会移动约十米、转向可达几十度；同时操作员会把量程从港口内的几百米改到海上的几十公里。传统方法把雷达数据转成固定像素的 Cartesian 图像，既丢掉了每条 spoke 的测量时间，也丢掉了变量程信息，所以扫描内运动无法补偿、长量程下场景被裁掉。SpokeSLAM 直接在原始 polar spokes 上做 per-spoke 运动补偿、用方位剖面循环相关先估 yaw、再用固定滞后因子图融合点配准、raw polar 稠密 warp、惯性和带在线 bias 的 compass，并用循环位置识别与可撤销闭环组管理回环。对 spatial AI 研究者，关键启示是：与其在 Cartesian 图上堆网络，不如回到传感器的原始时空采样结构，把 yaw、compass bias、变量程这些几何可观测性显式写进因子图。

## 📍 研究全景时间线

```text
汽车 W-band 雷达 SLAM 线
  CFEAR / DRO / KISS-ICP 等
  │  固定分辨率、快旋转、数百米场景
  │  CFEAR: oriented surface points + keyframes + sweep motion compensation
  │  DRO: raw polar intensities + continuous-time trajectory
  ▼
船用 X-band 雷达线
  LodeStar → X-Factor / XPRESS
  │  Cartesian 固定像素；LodeStar 用 circular correlation + point registration
  │  把一次旋转当 snapshot；不补偿扫描内运动；不处理变量程；不用 heading sensor
  │  MOANA / Pohang Canal 只给 Cartesian 图，没有 raw spokes 与时间戳
  ▼
REFRACT 数据集（2026，原始 polar spokes：2048 spokes × 1024 bins，4-bit）
  │  13 runs，9 runs 用于评测：241 km / 17.6 h
  ▼
SpokeSLAM（2026）
  │  raw polar spokes
  │  per-spoke motion compensation
  │  yaw from circular correlation of azimuth profiles
  │  fixed-lag factor graph + dense polar warp + compass bias
  │  circular place recognition + group-managed loop closure
  ▼
本文局限
  - 4 个 offshore runs 未评测（多为 ≥20 km 量程，静态回波少、其他船主导）
  - compass bias 与 yaw 只在“和”上可观；bias 可吸收慢 yaw drift
  - 最长 run 0715 闭环未降 ATE；部分 revisit 被漏检
  - 重定位实验重叠有限，作者称 preliminary
  - 未检测运动船只；未来才加 IMU
```

## 1 · 核心架构 / 方法总览

### 1.1 系统/组件对比表

| 模块 | 输入 | 输出 | 训练 / 推理差异 | 关键约束 |
|---|---|---|---|---|
| 原始 polar spokes | 雷达网络日志：每次旋转 2048 spokes × 1024 range bins，4-bit 强度 | 每条 spoke 的 `(r, θ, τ_m)` 检测 | 无训练；直接读取原始采样 | bearing 是 head-up（相对船头）；spoke 时间由 rotation 结束时刻反推 |
| Per-spoke 检测与运动补偿 | 单条 spoke 的强度、`τ_m`、smoother 预测的 twist `ξ` | 补偿到旋转结束时刻的检测 `p = E(τ_m ξ) q`；再聚合成 oriented surface points | 无训练；在线几何变换 | 假设一次旋转内 twist 恒定；混合量程旋转视为 missing data |
| Yaw circular correlation | 当前/上一旋转的 azimuth profile `a(m)`，只在共同 range interval 上求和 | yaw 变化 `Δα` | 无训练；FFT 互相关 + 抛物线插值 | shift 限制在预测值附近 20 deg/s；边界峰值拒绝 |
| 固定滞后因子图 | kinematic factors、inertia factors、registration factors、yaw factors、可选 compass/bias | 每旋转的 pose `X_t`、twist `ξ_t`、compass bias `b_t` | 无训练；GTSAM 在线优化 | 每次加入新旋转后优化最近 400 s，老状态边缘化 |
| 稠密 polar warp | 当前旋转与 keyframe 的原始 polar 图像 | 第二个 registration factor `Ẑ_{j,t}` | 无训练；GPU 上 Gauss-Newton，coarse-to-fine | 512 azimuths × 1024 range samples；Huber loss；两个 registration 协方差加倍 |
| Compass with online bias | heading `h_t`、yaw `α_t` | bias `b_t` | 无训练；Huber kernel + random walk | 无 GNSS 时只能观测 `α_t + b_t`；首帧 yaw 固定为首个 compass 读数，bias 从 0 开始 |
| Keyframe submap / polar descriptor | 运动补偿后的检测，前后各 6 次旋转堆叠 | 24 个对数 ring（40 m–6 km）× 90 个 azimuth sector 的 occupancy descriptor | 无训练；在线构建 | ring 以米为单位，变量程 keyframe 可在共同 ring 上比较 |
| 循环位置识别 | 新 keyframe 与历史 keyframe 的 polar descriptor | similarity + relative yaw；最多 5 个候选 | 无训练；FFT circular cross-correlation | 阈值 0.35；self-match 约 2；metric verification 后才接受 |
| 鲁棒闭环组 | 连续 keyframe 的 accepted links | link groups（tentative/active/withdrawn） | 无训练；GNC 审计 | 至少两个不共享旋转的 query submaps 才 tentative；&lt;3 links 永久撤回 |
| Pose graph / occupancy map | 所有 keyframe、odometry、active loop links | 全局轨迹与 occupancy grid | 无训练；GNC 加权 | 闭环、重定位、joint map 都使用 radar + compass 的 odometry |

### 1.2 关键机制

**⚡ Eureka Moment：把每条 spoke 当作带时间戳的极坐标测量，先按 SE(2) twist 把检测补偿到旋转结束时刻，再在共同距离区间上用 azimuth profile 的循环相关先解 yaw；这样固定滞后因子图才能在慢旋转、变量程、长量程下把平移和惯性接起来。**

具体说，传统方法在 Cartesian 图上做配准，一次旋转内的运动被“压平”成一个 snapshot；SpokeSLAM 则保留 `τ_m`，把扫描内运动变成显式的 SE(2) 变换，再用“先 yaw、后平移”的解耦方式扩大收敛域。长量程下 3° 的 yaw 就能把 3 km 处回波移动 150 m 以上，直接点配准会掉出收敛域；循环相关先在极坐标方位维上把 yaw 锁住，点配准和稠密 warp 才有机会工作。

### 1.3 信息流 ASCII 图

```text
raw polar spokes (r, θ, τ_m)
        │
        ▼
检测：intensity ≥ 8，且 r 超过 near field（8 bins 或 40 m 取大）
        │
        ▼
per-spoke motion compensation
  q = [r cosθ, r sinθ, 1]^T
  p = E(τ_m · ξ_pred) · q
        │
        ├──────────────────────────────┐
        ▼                              ▼
oriented surface points          raw polar images
（cell = 2×range bin，至少 3 m）        │
        │                              │
        ├─ 与 keyframes 做 point-to-line registration
        ├─ 与 keyframes 做 dense polar warp（GPU Gauss-Newton）
        ├─ inertia factors（vx, vy, ω 的加速度约束）
        ├─ yaw factors（Δα，std = 1°）
        └─ 可选 compass factor（h_t = α_t + b_t + η_t）
        │
        ▼
fixed-lag factor graph（GTSAM，最近 400 s 优化，老状态边缘化）
        │
        ▼
pose X_t, twist ξ_t, bias b_t
        │
        ▼
map keyframes（每 100 m 或 15°）
        │
        ▼
submap（前后 6 次旋转）+ polar descriptor（24 rings × 90 sectors）
        │
        ▼
circular place recognition → metric verification → link groups
        │
        ▼
robust pose graph → occupancy grid / joint map
```

## 2 · 数学核心

📌 **Napkin Formula**：

\[
\boxed&#123;\;
\vec p=\mathcal E(\tau_m\vec\xi)\,\vec q,\qquad
\tau_m=-\left(1-\frac&#123;m&#125;&#123;M&#125;\right)T_&#123;\mathrm&#123;rot&#125;&#125;
\;&#125;
\]

\[
\boxed&#123;\;
\Delta\alpha=\frac&#123;2\pi&#125;&#123;M&#125;\arg\max_&#123;\ell&#125;\sum_&#123;m=1&#125;^&#123;M&#125;a_t(m)\,a_&#123;t-1&#125;(m-\ell)
\;&#125;
\]

一句话：**先用 spoke 时间戳把极坐标检测按 twist 补偿到旋转结束时刻，再用方位剖面循环相关求 yaw，最后把配准、惯性、yaw、compass bias 都写成因子图残差。**

### 2.1 逐 spoke 运动补偿

- **目标**：同一旋转内，不同 spoke 是在不同时间测到的；船在旋转中移动/转向，必须把它们统一到同一个 body frame 时刻。
- **公式**：

\[
\tau_m=-\left(1-\frac&#123;m&#125;&#123;M&#125;\right)T_&#123;\mathrm&#123;rot&#125;&#125;
\tag&#123;1&#125;
\]

\[
\vec q=
\begin&#123;bmatrix&#125;
r\cos\theta\\
r\sin\theta\\
1
\end&#123;bmatrix&#125;
\tag&#123;2&#125;
\]

\[
\vec p=\mathcal E\left(\tau_m\cdot\vec\xi\right)\cdot\vec q
\tag&#123;3&#125;
\]

- **变量说明**：`m ∈ {1,…,M}`，`M=2048`；`τ_m` 是第 `m` 条 spoke 相对“旋转结束时刻”的时间；`T_rot` 是旋转周期；`r` 是距离；`θ` 是相对船头的方位（向 port 为正）；`ξ = [vx, vy, ω]^T` 是 body twist；`E(·)` 是 SE(2) 指数映射，输出 3×3 homogeneous matrix。
- **直觉**：一条在旋转早期测到的远距离回波，如果不补偿，会带着几十度的 yaw 误差落在 body frame 里；`E(τ_m ξ)` 把它“推到”旋转结束时刻，等价于 lidar odometry 的 sweep motion compensation。

### 2.2 方位剖面循环相关求 yaw

- **目标**：长量程下直接点配准对 yaw 很敏感；先在极坐标方位维上求旋转变化，扩大收敛域。
- **公式**：

\[
a(m)=\sum_&#123;n\in\mathcal D_m&#125;r_n
\tag&#123;4&#125;
\]

\[
\Delta\alpha=
\frac&#123;2\pi&#125;&#123;M&#125;\arg\max_&#123;\ell&#125;
\sum_&#123;m=1&#125;^&#123;M&#125;a_t(m)\cdot a_&#123;t-1&#125;(m-\ell)
\tag&#123;5&#125;
\]

- **变量说明**：`D_m` 是第 `m` 条 spoke 上、位于两次旋转共同 range interval 内的检测集合；`r_n` 是检测距离；`a_t`、`a_{t-1}` 是当前/上一旋转的 azimuth profile；`ℓ` 是整数 spoke shift；索引按 `M` 取模。FFT 计算互相关，抛物线插值细化峰值，得到 sub-spoke 分辨率。
- **直觉**：按距离加权使远回波主导，远回波对小 yaw 更敏感；只在共同距离区间求和，使不同 range setting 的两次旋转仍可比较。shift 搜索限制在运动预测附近的 20 deg/s，边界峰值拒绝。

### 2.3 固定滞后因子图

- **目标**：单次旋转在长量程下只能把平移约束到 1–2 个 range bin（例如 9.5 km 量程下约 10–20 m），与船在一次旋转中的移动量相当；必须用更长基线和惯性。
- **公式**：

\[
\vec y^&#123;\,\mathrm&#123;kin&#125;&#125;_t=
\mathcal L\left(X_t^&#123;-1&#125;X_&#123;t+1&#125;\right)-\Delta t_t\cdot\vec\xi_t
\tag&#123;6&#125;
\]

\[
\vec y^&#123;\,\mathrm&#123;in&#125;&#125;_t=\vec\xi_&#123;t+1&#125;-\vec\xi_t
\tag&#123;7&#125;
\]

\[
\vec y^&#123;\,\mathrm&#123;reg&#125;&#125;_&#123;j,t&#125;=
\mathcal L\left(Z_&#123;j,t&#125;^&#123;-1&#125;X_j^&#123;-1&#125;X_t\right)
\tag&#123;8&#125;
\]

- **变量说明**：`X_t` 是旋转 `t` 的 pose；`L(·)` 是 SE(2) 对数映射；`Δt_t` 是相邻旋转时间差；`Z_{j,t}` 是当前旋转与 keyframe `j` 的 point-to-line registration 结果；`y^kin`、`y^in`、`y^reg` 都是零均值高斯残差。惯性因子的标准差为 surge `0.15 m/s²`、sway `0.1 m/s²`、yaw `0.5 deg/s²`。配准因子带 Cauchy kernel，协方差来自配准 Hessian。
- **直觉**：kinematic factor 让“pose 差”与“twist 积分”一致；inertia factor 限制 twist 变化；registration factor 把当前旋转与多个 keyframe 的配准结果拉进图里。每个旋转配准最近 3 个 keyframe，以及距离为 range setting 的 10% 和 30% 的 2 个更老 keyframe，基线可达数公里。GTSAM 固定滞后平滑器每次优化最近 400 s，老状态边缘化。

### 2.4 稠密 polar warp 与 compass bias

- **稠密 warp**：静态反射体在 keyframe `j` 中的位置

\[
\vec q\,^&#123;\prime&#125;=
\mathcal E\left(-\tau_&#123;m^&#123;\prime&#125;&#125;\cdot\vec\xi_j\right)\cdot
Z_&#123;j,t&#125;\cdot
\mathcal E\left(\tau_m\cdot\vec\xi_t\right)\cdot\vec q
\tag&#123;9&#125;
\]

其中 `τ_{m'}` 是 keyframe spoke `m'` 的时间，通过两次 fixed-point 迭代在 warped azimuth 上求得。然后最小化 robust intensity difference：

\[
\hat Z_&#123;j,t&#125;=\arg\min_Z
\sum_n \rho\left(I_t(\theta_n,r_n)-I_j(\theta'_n,r'_n)\right)
\tag&#123;10&#125;
\]

`ρ` 是 Huber loss；GPU 上 Gauss-Newton，coarse-to-fine，图像为 512 azimuths × 1024 range samples。连续旋转之间式 (9) 退化为 acoustic flow，但长量程下船移动小于一个 range bin，所以只对 keyframe 做 warp。

- **Compass bias**：

\[
h_t=\alpha_t+b_t+\eta_t
\tag&#123;11&#125;
\]

\[
b_&#123;t+1&#125;=b_t+w_t
\tag&#123;12&#125;
\]

`η_t` 标准差 1°；`w_t` 方差 `σ_b²·Δt_t`，`σ_b = 0.1 deg/√s`。无 GNSS 时只能观测 `α_t + b_t`，所以首帧 yaw 固定为首个 compass 读数，bias 从 0 开始。

## 3 · 带数字走一遍

以下为**玩具设定**，不是论文实验数字，只用于说明机制。

设一次旋转 `M = 2048` 条 spoke，旋转周期 `T_rot = 2.0 s`；取第 `m = 512` 条 spoke：

\[
\tau_m=-\left(1-\frac&#123;512&#125;&#123;2048&#125;\right)\cdot 2.0
= -(0.75)\cdot 2.0 = -1.5\ \mathrm&#123;s&#125;
\]

假设在距离 `r = 2000 m`、方位 `θ = 0` 处有一个回波：

\[
\vec q = [2000,\ 0,\ 1]^T
\]

设船体 twist 为 `vx = 2 m/s`、`vy = 0`、`ω = 10 deg/s = 0.1745 rad/s`。在 `τ_m = -1.5 s` 内，yaw 变化约 `-15°`；用式 (3) 的 SE(2) 指数映射把该检测补偿到旋转结束时刻，得到近似

\[
\vec p \approx [1928.9,\ -518.0,\ 1]^T
\]

与原始 `q` 的位移约

\[
\sqrt&#123;(2000-1928.9)^2 + (0-(-518.0))^2&#125;
\approx 523\ \mathrm&#123;m&#125;
\]

也就是说，如果不做 per-spoke 补偿，一个 2 km 处的回波在一次旋转内就会偏出约 523 m；这远大于长量程下的 1–2 个 range bin。另一个尺度是方位分辨率：

\[
360^\circ / 2048 \approx 0.176^\circ/\text&#123;spoke&#125;
\]

15° 的 yaw 变化约对应 `15 / 0.176 ≈ 85.3` 条 spoke；FFT 循环相关加抛物线插值可以做到 sub-spoke。因子图里，yaw factor 的标准差是 1°，所以 `Δα = 15°` 会作为一个强约束进入平滑器；如果 twist 预测错，inertia factor 的 `0.5 deg/s²` yaw 加速度标准差会限制它一次跳变太多。

## 4 · 工程视角

| 项目 | 论文给出的值 | 工程解读 |
|---|---|---|
| 实现语言 / 后端 | Python + GTSAM | 在线因子图优化；Python 层有开销，但固定滞后限制图规模 |
| 单次旋转延迟 | 中位数 `1.4 s`（radar only），`1.6 s`（with compass）；这是 `18 runs started together on one machine` 的结果 | 不是单 run 独占机器的理想延迟；论文未报告单 run 独占时的延迟 |
| 旋转周期 | `1.9 to 2.6 s` | 带 compass 时，`1.6 s` 在九个 run 中的六个低于旋转周期；论文明确说“below the rotation period on six of the nine runs” |
| 固定滞后窗口 | 每次加入旋转后优化最近 `400 s`，更老状态边缘化 | 控制计算量；不是全图 batch 优化 |
| 配准 keyframe 密度 | 每 `3%` 的 range setting 一个，且每次 range setting 变化时新增 | 变量程下保持基线；每个旋转配准最近 3 个 + 2 个更老 keyframe（10%/30% range setting） |
| 闭环 keyframe 密度 | 每 `100 m` 行程或 `15°` 转向 | 控制 descriptor 数量；闭环候选最多 5 个 |
| 稠密 warp 计算 | GPU 上 Gauss-Newton，coarse-to-fine；512 azimuths × 1024 range samples | 论文未报告 GPU 型号、VRAM、峰值内存 |
| 内存 / VRAM | 论文未报告 | 不能从文本推断部署内存 |
| 吞吐 / FPS | 论文未报告 | 只报告“每旋转中位数秒数”，不是 FPS |
| 硬件型号 | 论文未报告 | 只写“one machine”“a second one”，未给 CPU/GPU 型号 |
| 可重复性 | 同一代码和数据在两台机器上给出不同轨迹；run 0715 ATE `270 m` vs `150 m`，十次随机末位扰动为 `133–234 m`；run 0728 为 `262–1398 m` | 浮点舍入/并行调度会影响长轨迹；工程评测应做重复实验，不能只看单次小数 |

**Trade-off 总结**：固定滞后 400 s + keyframe 抽样 + 每旋转只配准 5 个 keyframe，换来有界计算；代价是长轨迹的全局一致性依赖闭环与 place recognition。论文没有声称在九个 run 上都实时：带 compass 的 `1.6 s` 只在六个 run 上低于旋转周期。若要在更紧的嵌入式预算上部署，需要优化 Python/GTSAM 与 GPU warp 的调度（这是工程推论，论文未给出嵌入式实验）。

## 5 · 数据与评测

### 5.1 数据集：REFRACT

| 项目 | 论文中的事实 |
|---|---|
| 数据集 | `REFRACT` |
| 记录时间 | `May and July 2026` |
| 平台 | `Ocqueteau 645`，`6.5 m` 小型船 |
| 区域 | `Oosterschelde`、`Zeeland coast`、`North Sea` offshore |
| 传感器 | `Navico HALO 20` pulse compression X-band radar；GNSS、heading sensor、AIS |
| 雷达格式 | 每次旋转 `2048 spokes by 1024 range bins with 4-bit intensities` |
| 量程设置 | `400 m` 到 `27.5 km`；range bin 从 `0.4 m`（400 m setting）到 `27 m`（27.5 km setting） |
| 旋转周期 | `1.9 to 2.6 s` |
| 数据规模 | 13 runs；本文用 9 个 coastal/estuary runs，覆盖 `241 km` 和 `17.6 hours` |
| 量程变化 | 13 runs 共 `162` 次；9 个 run 中 `77` 次 |
| 船舶运动难度 | 10% 的旋转中 heading 变化 `>4.3 degrees`；1% 中 `>16.5 degrees`；yaw rate 可达 `24 degrees per second`；2 km 处回波在一次扫描内可被 smear 数百米 |
| compass 问题 | 磁 compass 误差非恒定；run 0502 两次访问同一地点间变化约 `3 degrees`；run 0704a 五分钟内变化约 `18 degrees`；原因包括磁 deviation、电力线、compass 安装变化 |
| 量程定标 | 记录 ranges 偏短；与 chart 岸线拟合得尺度 `1.02`；再用 run 0704b 的 GNSS 估计一个常数 `1.025`，所有方法都乘该常数 |
| 排除 | 4 个 offshore runs（多为 `20 km` 以上量程）未用于 odometry 评测；每个 run 首尾 docking 段用 GNSS speed 找出并排除 |
| 数据性质 | 自然航行/钓鱼，不是为 SLAM 录制：无计划回环、无 calibration maneuvers、无固定 range setting；钓鱼行程含 repeated short drifts over wrecks |

### 5.2 评测设置

- **实时顺序**：所有方法按时间顺序、一次旋转接一次旋转处理，模拟实时系统。
- **开发/测试划分**：run `0704b` 和 run `0703` 的前 `450` 次旋转用于 odometry 开发；闭环阈值在 run `0502` 上调，之后固定用于其他 run；“两个 query submaps”规则是在看到 run `0715` 结果后加入的。
- **GNSS 用途**：除一个 range constant 和 docking 段识别外，GNSS 只作为 ground truth；联合地图只用 GNSS 做一次 rigid alignment 到 chart。
- **指标**：
  - **ATE**：整条轨迹 rigid 2D 对齐到 GNSS 后的 RMS 位置误差。
  - **Drift**：所有 `1 km` GNSS 路径段上的平均位移误差 / 段长，在 aligned frame 中计算；每第五次旋转起一段；速度 `<1 m/s` 的段排除。
- **baselines**：
  - `LodeStar`：X-Factor 的 odometry，船用 X-band 的 SOTA；接收 head-up Cartesian 图 `2048 × 2048`，像素 `2.71 m`，每次旋转覆盖最多 `2.8 km`。
  - `adaptive LodeStar`：像素大小跟随每次旋转的 range setting；点缩放回 `2.71 m` 图像的长度单位，使 metric 参数保持原值。
  - `DRO`：把本文 polar grid 重采样到其 range resolution，并使用式 (1) 的 spoke times；长度统一除以 `23 m`。
  - `KISS-ICP`：输入本文检测及其 spoke times；长度统一除以 `28 m`。
  - 所有方法都接收 calibrated ranges；baseline 代码移植到无 ROS 的 command-line build，算法和默认参数不变。
- **补充变体**：LodeStar 还有“每个 run 一个像素大小”的第三变体，只在 supplementary material 中报告，图 3 未画。

### 5.3 主要结果（按论文原文条件）

**Odometry（带 compass）**：

- 带 compass 的 SpokeSLAM 在**所有九个 run** 上 drift 和 ATE 均低于所有 baseline；`median drift of 4.0 percent per kilometer compared to 49 to 108 percent for the baselines`。
- 它是唯一在每个 run 上 drift 都低于 `30 percent per kilometer` 的方法，作者称 this is “keeping track”。
- 仅 radar（无 compass）时，drift 在九个 run 中的 **七个** 低于所有 baseline；例外是 run `0502`（LodeStar with one pixel size per run 的 drift 相近）和 run `0703`（原始 LodeStar drift 更低）。
- `adaptive LodeStar` 在其中三个 run 上是最低 drift 的 baseline，但在九个 run 中的六个 loses track。
- 带 compass 的 ATE 在九个 run 的 `90 repetitions` 中均低于所有 baseline；最小 margin 是 run `0502` 的 `3 percent`。
- 敏感性：run `0715` 的 ATE 在用于全部结果的机器上为 `270 m`，第二台机器上 `150 m`，十次随机末位扰动为 `133–234 m`；run `0728` 十次重复为 `262–1398 m`，作者明确说“the results that rest on this run alone are uncertain”。

**消融（Table I，六个 run 的均值）**：

| Variant | Drift (%) | ATE (m) |
|---|---:|---:|
| Full system (radar + compass) | 5.8 | 302 |
| No dense warping | 10.9 | 345 |
| No per-spoke motion compensation | 7.8 | 514 |
| No yaw from circular correlation | 34.7 | 1168 |
| Only the last keyframe | 7.0 | 237 |
| No inertia factors | 11.4 | 720 |
| Compass with bias held at zero | 4.2 | 115 |
| No compass (radar only) | 14.1 | 1006 |

作者总结：yaw from circular correlation 影响最大，去掉后 mean drift 从 `5.8` 升到 `34.7` percent per kilometer；去掉 compass、inertia 或 dense warping，mean drift 是全系统的 `1.9 to 2.4 times`；per-spoke motion compensation 在这六个 run 上影响较小，主要来自 run `0728`。注意表中 `Only the last keyframe` 的 ATE `237 m` 低于 Full 的 `302 m`，作者正文未展开解释这一均值现象。

**闭环（Table II，九个 run，keyframe-only ATE）**：

| Run | ATE odom. (m) | ATE SLAM (m) | Accepted correct/wrong/not scored | Active correct/wrong/not scored |
|---|---:|---:|---:|---:|
| 0502 | 197 | 25 | 124/0/0 | 118/0/0 |
| 0627 | 67 | 67 | 5/7/0 | 0/0/0 |
| 0703 | 558 | 558 | 5/8/0 | 0/0/0 |
| 0704a | 346 | 117 | 45/1/12 | 26/0/5 |
| 0704b | 68 | 68 | 8/0/0 | 0/0/0 |
| 0715 | 269 | 294 | 45/1/1 | 34/0/0 |
| 0724b | 26 | 26 | 0/0/0 | 0/0/0 |
| 0724c | 24 | 24 | 0/0/0 | 0/0/0 |
| 0728 | 1289 | 1290 | 7/0/0 | 7/0/0 |

- 269 个 accepted loop links 中 `17` 个错误；作者说 group 规则把所有错误 link 都挡在最终图外。
- run `0502`：ATE `197 → 25 m`；run `0704a`：`346 → 117 m`，但作者说大部分增益依赖一个“only just kept”的 link group。
- run `0715`（最长，`60 km`）：active links 精确，但 ATE `269 → 294 m`，未下降反而略升；active links 都在 run 中部，最大误差在起点/终点；船回到起点附近但 place recognition 没找到 link。
- run `0728`：active links 对 ATE 几乎无改变，因为最后一次 revisit 后 heading 继续 drift。
- 另外五个 run：没有回到已知地点，或没有 accepted link 保持 active。

**重定位（kidnapped boat）**：

- 用四个共享 Oosterschelde 路线的 run：`0627`、`0703`、`0704a`、`0704b`；每个 query keyframe 与另一 run 的所有 keyframe 匹配，translation search 扩大到共同 range 的 `12 percent`（`400 m` 到 `1.5 km`）。
- 连续三个匹配给出同一地图 pose（`60 m`、`5 degrees` 内）才声明重定位。
- `461` 个 accepted matches 中 `443` 个正确；`217` 次 relocalizations 全部正确。
- `807` 个起点中，一半在 `6.6 km` 内重定位，`43 percent` 在 `5 km` 内，`16 percent` 在 run 结束前从未重定位。
- 这些结果只依赖 `76` 个不同 relocalizations；三个 pair 几乎完全依赖单个 relocalization；run `0704a` 在 `0703` 地图中只有 `10 percent` 的起点能重定位。
- 作者明确说：由于 run 间重叠有限，该重定位评测是 preliminary。

**联合地图**：

- 九个 run 中七个连成一个地图，覆盖 `96 percent` 的所有 keyframes；短 run `0724b`、`0724c` 未放置，因为 place recognition 没找到 link。
- run 间 `490` 个 links 中 `475` 个正确。
- 对 GNSS 做一次 rigid alignment 后，ATE 为 `993 m`，因为 run `0728` 只靠起点附近五个正确 link 连接。
- 去掉 run `0728` 后，其余六个 run 的 ATE 为 `137 m`；但这依赖 run `0715` 的两个 link，没有它们 ATE 翻倍到 `273 m`。
- 联合解还会扭曲 run `0627`；图 1 的地图在“看到结果后”去掉了 run `0728`。

## 6 · 能力与失败模式

### 6.1 能做什么

- **无 GNSS 的船用雷达 odometry**：直接消费 raw polar spokes，不依赖 Cartesian 重采样；per-spoke motion compensation 处理慢旋转内运动。
- **变量程适应**：yaw 循环相关只在共同 range interval 上计算；polar descriptor 的 ring 以米为单位；surface point 的 cell 大小跟随当前 range bin，参数不随量程改。
- **带在线 compass bias 的融合**：把 compass 作为带 random walk bias 的因子；无 GNSS 时仍能利用 compass 的短期信息。
- **闭环与全局图**：circular place recognition + metric verification + group-managed links；在 run 0502 和 0704a 上明显降 ATE。
- **跨 run 重定位**：在共享 Oosterschelde 路线的四个 run 上，无先验位置地重定位；`217` 次重定位全部正确。
- **联合地图**：九个 run 中七个连成一个地图，`96 percent` keyframes 进入；run 间 `475/490` links 正确。

### 6.2 不能做什么 / 失败模式

1. **offshore 长量程场景未评测**：四个 offshore runs 被排除，多数旋转在 `20 km` 以上量程；那里静态回波少、其他船主导，作者说需要 moving target detection。
2. **heading 是核心瓶颈**：无 GNSS 时只有 radar 和 compass 测 yaw；compass bias 的 random walk 可以吸收 radar 的慢 yaw drift。估计 bias 在 run `0728` 达到约 `-100 degrees`，在 run `0703` 达到约 `-73 degrees`，作者说这对 compass 不合理。
3. **compass bias 不一定改善**：消融中“bias held at zero”平均最好（`4.2%`、`115 m`），但在全部九个 run 上，它使四个 run 的 ATE 升高（最多 `97 percent`），另四个降低（最多 `85 percent`）。作者还测试了把 bias 拉回初值的模型（标准差 `8 degrees`），因使 run `0703`、`0704a`、`0715`、`0728` 的 ATE 升高 `2.5 to 3.1` 倍而被拒绝。
4. **闭环不保证降 ATE**：run `0715` 的 ATE 从 `269` 升到 `294 m`；run `0728` 的 active links 几乎不改变 ATE；run `0703` 的 group 规则把错误 link 挡住的同时也把正确 link 撤掉（accepted `5/8/0`，active `0/0/0`）。
5. **place recognition 漏检**：作者明确说 within-run 和 between-run 都漏掉很多 revisit；run `0715` 起点/终点附近没有找到 link，导致最大误差无法被闭环修正。
6. **港口短量程 descriptor 误匹配**：在 harbor 最短 setting 下，polar descriptor 产生错误候选；group 规则把它们挡在最终图外，但也一起挡掉了 run `0703` 的正确 link。
7. **重定位覆盖有限**：`16 percent` 起点从未重定位；`0704a` 在 `0703` 地图中只有 `10 percent` 起点重定位；结果只依赖 `76` 个不同 relocalizations，作者称 preliminary。
8. **实时性不保证**：带 compass 的 `1.6 s` 中位数只在九个 run 的六个低于旋转周期；这是 `18 runs started together on one machine` 的测量。论文未报告单 run 独占或嵌入式硬件的延迟。
9. **数值可重复性差**：同一代码/数据在两台机器上 ATE 不同（run 0715：`270 m` vs `150 m`）；run 0728 十次重复 `262–1398 m`。
10. **不检测运动船只**：作者在 future work 中才计划 detection of moving vessels；当前 registration 假设静态结构。

### 隐含假设 (Hidden Assumptions)

- **静态世界假设**：point-to-line registration 和 dense polar warp 都假设回波来自静态反射体；波浪、雨、其他船只是 clutter，当前没有 moving target detection。
- **一次旋转内 twist 恒定**：式 (3) 用常数 `ξ` 在 `τ_m` 上积分；实际 yaw rate 可达 `24 deg/s`，一次旋转内可能变化，但方法只取 smoother 预测的 twist 和 `Δα` 的 yaw rate。
- **spoke 时间模型正确**：假设 logger 按“从船头开始、最后一条 spoke 到达时打时间戳”组装旋转，式 (1) 才成立；Cartesian 图像会丢失这一信息。
- **head-up bearing**：假设方位相对船头，雷达图像随船旋转；若数据是 north-up 或经过其他坐标变换，式 (2) 的 body frame 定义要改。
- **compass bias 慢变且初始为零**：式 (12) 是 random walk；首帧 yaw 固定为首个 compass 读数，bias 从 0 开始。若初始 compass 已经有较大偏差，这个偏差会进入全局 yaw 基准。
- **无 GNSS 时 yaw 与 bias 不可分**：只能观测 `α_t + b_t`；bias 可以吸收 radar 的慢 yaw drift，这是 run 0728/0703 出现不合理 bias 的机制。
- **range 尺度是全局常数**：所有 ranges 乘 `1.025`，由 run `0704b` 的 GNSS 一次估计；假设不同 run/量程下尺度误差可用同一常数修正。
- **闭环阈值可迁移**：阈值在 run `0502` 上调，之后固定用于其他 run；group 规则在看过 run `0715` 后加入“两个不共享旋转的 query submaps”条件。
- **平面运动**：pose 和 rigid motion 都是 SE(2) 的 3×3 矩阵；没有 roll/pitch 自由度。
- **keyframe/描述子覆盖足够**：polar descriptor 只覆盖 `40 m` 到 `6 km` 的 24 个对数 ring；更远或更近的结构不在 descriptor 中。

## 7 · 与相关工作对比

| 方法 | 雷达/数据表示 | 扫描内运动补偿 | 变量程 | yaw / heading | 闭环 / SLAM | 本文中的定位 |
|---|---|---|---|---|---|---|
| `CFEAR` | 汽车 W-band FMCW；oriented surface points，对 keyframes 配准 | 有，补偿 sweep 内运动 | 固定分辨率，数百米场景 | 依赖配准 | 无完整 SLAM | 汽车雷达思路，不能直接处理船用慢旋转/变量程 |
| `DRO` | 原始 polar intensities；continuous-time trajectory | 有连续时间轨迹 | 固定分辨率，数百米场景 | 连续时间估计 | 无完整 SLAM | 本文实验中“does not carry over”到船用 X-band 设置 |
| `KISS-ICP` | 通用 point cloud；带 motion compensation | 有 | 通用但默认参数面向小场景 | 依赖点云配准 | 无 | 本文 baseline；输入本文检测与 spoke times，长度除以 `28 m` |
| `LodeStar` | 船用 X-band；head-up Cartesian 图，固定像素 `2.71 m`，每次旋转最多 `2.8 km` | 无；一次旋转当 snapshot | 否；固定像素 | circular correlation on Cartesian descriptor；不用 compass | 作为 X-Factor 的 odometry | 船用 X-band odometry 的 SOTA；本文主要 baseline |
| `adaptive LodeStar` | 同上，但像素大小跟随每次旋转 range setting | 无 | 部分（像素自适应） | 同上 | 作为 odometry | 本文 baseline 变体；三个 run 最低 drift，但六个 run loses track |
| `X-Factor` | 船用 X-band 完整 SLAM；用 LodeStar 作为 odometry | 继承 LodeStar | 继承 LodeStar | 继承 LodeStar | 有 | 作者称“most complete marine X-band SLAM system to date”；本文未作为实验 baseline 运行 |
| `SpokeSLAM` | **raw polar spokes**，保留 `(r, θ, τ_m)` | **per-spoke SE(2) 补偿** | **是**：共同 range interval + 米制 polar descriptor + cell 跟随 range bin | **azimuth profile circular correlation + 可选 compass bias** | **circular place recognition + group-managed loop closure + joint map** | 本文方法；带 compass 时九个 run 全部 keeping track |

**面试 Tip**：如果被问“SpokeSLAM 为什么能赢 LodeStar”，不要只答“用了原始数据”。标准答法是：**LodeStar 在固定像素 Cartesian 图上工作，丢掉了每条 spoke 的时间戳，所以不能做扫描内运动补偿；固定 `2.71 m` 像素在长量程下只能看 `2.8 km` 的 crop。SpokeSLAM 用 `τ_m` 做 per-spoke SE(2) 补偿，用共同距离区间的 azimuth profile 循环相关先锁 yaw，再用固定滞后因子图融合点配准、raw polar 稠密 warp、惯性和带 online bias 的 compass；因此变量程和慢旋转下仍能保持 track。** 追问 caveat 时补：**compass bias 与 yaw 只在和上可观，bias 可能吸收慢漂移；offshore 四个 run 未评测；闭环在 0715 上甚至略升 ATE。**

## 8 · GitHub-validated pitfalls（atlas 联动，2026-12-18）

论文正文给出了官方代码与补充材料地址：`https://github.com/Cosys-Lab/SpokeSLAM`。本次输入只包含论文全文，未包含该 repo 的社区 issue 流，因此下面不是 issue 验证，而是由 §6 失败模式 + 方法约束推导的工程坑。

1. **Pitfall：不要假设每个 rotation 都可用——range setting 在旋转中变化时，该旋转被当成 missing data。**
   - **推导**：§IV-B 明确写：当操作员在一次旋转中改变 range setting，部分 spokes 是旧 setting，SpokeSLAM “treat such a mixed rotation as missing data and let the motion model carry the vessel across it”。§5 又给出九个 run 中 range setting 变化 `77` 次（13 runs 共 `162` 次）。因此工程管线不能假设“每次旋转都有完整一致的极坐标图像”，必须处理被跳过的旋转、keyframe 时间间隔变化和 motion model 连续外推。混合旋转越多，固定滞后图越依赖惯性和运动模型。

2. **Pitfall：compass bias 不能无条件放开——无 GNSS 时它可能与 radar yaw drift 不可分。**
   - **推导**：§6 失败模式：无 GNSS 时只能观测 `α_t + b_t`，random walk bias 可以吸收 radar 的慢 yaw drift；论文在 run `0728` 估计出约 `-100 degrees`、run `0703` 约 `-73 degrees` 的 bias，作者说“not plausible for a compass”。§2.4 的式 (11)–(12) 又给 bias 随机游走自由度。工程后果：打开 bias 估计不保证更好；消融中 `bias held at zero` 平均最好（`4.2%`、`115 m`），但在九个 run 上对四个 run 升高 ATE（最多 `97 percent`）、对四个降低（最多 `85 percent`）。需要外部 heading/IMU、bias 先验或观测性检查。

3. **Pitfall：闭环组规则可能撤掉正确链接，闭环不保证降低 ATE。**
   - **推导**：§6 失败模式：run `0703` 的 accepted links 是 `5/8/0`（correct/wrong/not scored），但 active 变成 `0/0/0`；作者说 group 规则把错误候选挡在最终图外，同时“together with the correct links on run 0703”。§V-C 的约束是：group 至少在两个不共享旋转的 query submaps 上出现才 tentative；当 links 不符合当前估计就移除；少于 3 个 links 永久撤回；阈值在 run `0502` 上调，两个 query submaps 规则是在看到 run `0715` 后加入。结果 run `0715` 的 ATE 从 `269` 升到 `294 m`。工程后果：不要把“闭环模块”当成单调降误差的开关；需要监控 active link 数、group 撤回原因和逐 run 的 ATE 变化。

---
[← Back to VSLAM README](./README.md)
> **Status**：v0.1 · 基于 arXiv 全文 · 未在真机复现的数字标 `UNVERIFIED`

[//]: # "<!-- source: https://arxiv.org/abs/2612.26667 -->"
