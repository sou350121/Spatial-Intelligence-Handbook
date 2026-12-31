[//]: # "<!-- ontology-5axis
problem: navigation
representation: n/a
sensor: IMU
paradigm: geometric
time: filter-streaming
ref: ../../cheat-sheet/ontology.md §5
-->"

# SonicNudge：通过估计器–控制器耦合实现悬停无人机的受控位移 (SonicNudge: Controlled Displacement of Hovering UAVs via Estimator–Controller Coupling)

> **发布时间**：2026-08（arXiv:2608.25319，由编号前缀 2608 推得）
> **论文 / 模型名**：SonicNudge（含信号调度子方法 Alias-Gated Resonance, AGR）
> **核心定位**：不 spoof 任何位置/速度传感器，只对**陀螺仪**注入一个"类直流"小偏置，靠 PX4 的 EKF + 级联控制器自己把它换算成**有界、可控方向、米级的悬停点位移**——比"打下来"更隐蔽、更可预测

过去无人机位移攻击都盯着直接报告位置或平移运动的传感器（GNSS、光流）；本文证明**角度速率**传感器上的一个低层惯性误差，只要被估计器"留下来"、被控制器"当真"，就能变成米级物理位移。作者用 MATLAB 仿真（81 组 EKF 权重扫描）+ 10 次以上室内外实飞验证：峰值 roll 估计偏置约 $5.5^{\circ}$、横向位移约 $1.1$ m，且全程飞行稳定。

## X-Ray 开场

无人机要位移，传统做法是骗 GNSS 或光流，让飞控"以为自己在别处"。SonicNudge 换了一条通路：用超声激励 MEMS 陀螺的窄带谐振，频率经 IMU 采样率和飞控采样率两次折返后，变成一个 EKF 看得见的低频"偏置样"分量；EKF 如果对加速度计倾角修正压得不够、对陀螺偏置随机游走调得过硬，就会把这个偏置保留成残余 roll/pitch 姿态误差；级联控制器把这个虚假倾角当成"真倾角"，内环去追、外环去补，最终**物理倾角与位置误差不可能同时归零**，闭环收敛到一个被平移的悬停平衡点。对 spatial AI / 机器人安全研究者意味着：**"传感器融合 + 反馈控制"本身构成攻击面**，残差误差沿估计器–控制器链传播的建模，比只做传感器异常检测更关键。

## 📍 研究全景时间线

```
2000s ── GNSS spoofing（位置级欺骗）：改感知全局坐标，让导航栈跟假坐标
          │
2016-2020 ── 声学 MEMS 注入研究：WALNUT / "Injected and Delivered" 建立"出带注入可篡改惯性输出"
          │   · Son et al.：超声陀螺干扰 → 无人机失稳 / 坠毁（破坏型）
          │   · KITE / PCB-模态耦合：注入路径与封装模态多样性
          │
2020-2025 ── CPS 视角的假数据注入：偏置 Kalman 状态、规避残差检测、推向不安全平衡点
          │   · 光流 spoofing：制造虚假地面平移，让控制器"补偿"假漂移
          ▼
  【本文 2026】SonicNudge ── 把"声学陀螺注入"从破坏型升级为
          │   ① 控制级建模（EKF 残余误差 + 级联环 → 位移平衡点）
          │   ② Alias-Gated Resonance：只用低速 MAVLink 遥测做相位门控
          │   ③ 10 款 IMU 跨传感器 susceptibility 表征
          ▼
  局限：需 LOS + 入射角 + >105 dB@IMU；悬停/慢速；依赖遥测；
        detached/moving-target 自由飞行未做成；位移大小依赖未知外环增益
```

## 1 · 核心架构 / 方法总览

### 1.1 系统/组件对比表

| 模块 | 输入 | 输出 | 训练与推理差异 |
|---|---|---|---|
| 超声激励源（函数发生器 + 功放 + 高频 tweeter） | 门控/调制后的驱动波形（`F` ≈ 20–30 kHz 带内） | 超声声压场（实测 sensor 侧 ∼105 dB） | 不适用（无训练阶段，纯信号发生） |
| MEMS 陀螺谐振耦合（代表件 MPU-6500） | 声学激励 + 真实机体角速率 | 含谐振泄漏的 raw gyro 读数 | 不适用（论文无学习组件） |
| 混叠通道（IMU ADC → PX4 采样） | 物理频率 `F`，采样 $F_S^{\mathrm{IMU}}$、$F_S^{\mathrm{PX4}}$ | 低频混叠分量 $f_d \in [0,\tfrac12 F_S^{\mathrm{PX4}}]$ | 不适用；仿真用 $F_{\mathrm{obs}}=1$ Hz，实测观测到 $\sim 2$–$2.5$ Hz |
| 偏置成形（DAM / WCS / AGR 三选一） | 混叠正弦 + 目标符号 | 带非零均值的等效速率偏置 $\mu_p$ | 无训练；**仿真用 DAM（幅度可编程），实飞用 AGR（on/off 门控）** |
| AGR 相位调度器（ROS 2 侧） | MAVLink ATTITUDE / LOCAL_POSITION_NED（10 Hz）、室外 GLOBAL_POSITION_INT（5 Hz） | 门控时刻表 + 攻击轴/符号选择 $(a, s)$ | 无训练；在线 `FitSineOnAxis` 短窗拟合后**锁定相位**，必要时滚动重拟合 |
| EKF2（roll/pitch 子模块） | gyro 速率 + 加速度计倾角 + 位置/速度观测 | $\hat{\phi},\hat{\theta},\hat{b}_p,\hat{b}_q$；卡尔曼增益 $K_\phi, K_{b,p}$ | 无训练；关键是两组权重 $\mathbf{R}_k$（加速度计信任）、$\mathbf{Q}_k$（偏置随机游走） |
| 级联控制器（pos → vel → attitude → rate） | 位置 setpoint + 带偏的姿态估计 $\hat{\phi}=\phi+\varepsilon_\phi$ | 姿态 setpoint $\phi_{sp}$、机体速率指令 | 无训练；本文用 P-dominant 外环（$K_{vel,P}=0.6\,\mathrm{s^{-1}}$，$K_{pos,P}=1.5\,\mathrm{s^{-1}}$） |
| 被控对象（多旋翼刚体） | 电机指令 | 机体姿态与水平位移 | 不适用；仿真质量 1 kg，$\Delta t=4$ ms |

### 1.2 关键机制

**⚡ Eureka Moment**：注入的不是位置信号，而是一个"类直流"的陀螺偏置；只要 EKF 把它留成残余倾角 $\varepsilon_\phi$，级联环就会永远把飞机停在 $\Delta y \approx g\varepsilon_\phi / (K_{vel,P}K_{pos,P})$ 处——**偏置不消失，位置误差就不能归零**，这是"受控推开"而非"打下来"的物理根源。

论文把这种"能否留下偏置"的开关归为两条常见 EKF 调参习惯：

- **Setting 1（加速度计更新被降权）**：振动/机动时加速度计倾角观测被门控、拒绝或放大协方差 $\mathbf{R}_k$，姿态估计变成陀螺主导 → 偏置存活，**解释攻击期间的漂移**。
- **Setting 2（偏置模型过硬）**：偏置随机游走方差调小压制抖动，$\hat{b}_p$ 跟不上慢变注入 → **解释攻击结束后残余姿态/位移的持续性**。

### 1.3 信息流 ASCII 图

```
[攻击者 PC: ROS 2 + AGR]                          [受害 UAV: PX4]
  FitSineOnAxis(轴 a ∈ {x,y})                        ┌───────────────────────┐
  → 锁定 (f̂, φ̂_abs)                                  │                      │
  → PhaseGateAttack(s=±)                             │                      │
        │ Δt_on / Δt_off 补偿端到端延迟                 │                      │
        ▼                                            ▼                      │
  Arduino UNO ──gate──► AFG3022C ──► 功放 ──► FT17 tweeter ──► MEMS gyro      │
                                              (∼105 dB@IMU)      │           │
                                                                 ▼           │
  MAVLink 遥测 (ATTITUDE 10Hz, L_POS_NED 10Hz) ◄──┐      alias f_d            │
                                                  │      (2–2.5 Hz)           │
                                                  │          ▼               │
                                                  │   EKF2: φ̂ = φ + ε_φ      │
                                                  │          │               │
                                                  │          ▼               │
                                                  │  内环: φ→φ_sp−ε_φ → 真倾角 │
                                                  │  外环: 把表观倾角当 ag →   │
                                                  │        反打 φ_sp 直到 ag≈0 │
                                                  └──  → Δy ≈ gε_φ/(K_v K_p)  │
                                                          │                  │
                                                          ▼                  │
                                                    被平移的悬停平衡点 ◄───────┘
```

## 2 · 数学核心

📌 **Napkin Formula**

$$\Delta y \;\approx\; \frac{g\,\varepsilon_\phi}{K_{vel,P}\,K_{pos,P}}$$

一句话直觉：**残余倾角偏置 $\varepsilon_\phi$ 被外环当作"必须补偿的假加速度"，于是稳态位移 = 重力 × 偏置角 ÷ 两级外环 P 增益。**偏置越大位移越大，外环越硬位移越小。

### 2.1 目标一：把超声载波折成低频偏置样分量

**目标**：让 EKF 看不到 20–30 kHz 载波，只看到一个可读的低频 $f_d$。

**公式**：$f_d \in [0,\tfrac12 F_S^{\mathrm{PX4}}]$，由两次折返得到——先在 $F_S^{\mathrm{IMU}}$ 折叠，再在 $F_S^{\mathrm{PX4}}$ 折叠（精确混叠关系论文指向 [48]）。

**变量**：$F$ 物理激励频率；$F_S^{\mathrm{IMU}}$ 与 $F_S^{\mathrm{PX4}}$ 分别为 IMU 与飞控采样率（论文用例 $\approx 1$ kHz 与 $\approx 250$ Hz）。

**直觉**：混叠关系"多对一"，给了攻击者挑一个**慢到能被 EKF 积分**的等效分量的自由度；也正因为多对一，才有 WCS 的"孪生频率"思路。

### 2.2 目标二：在 AC 耦合链路上造出非零均值（三种偏置成形）

**目标**：功放与 tweeter 是 AC 耦合、直流进不去，所以必须把偏置**编码在包络或门控**里。

**公式**（$F_S$ 为 EKF 消费陀螺流的有效采样率，$F_{\mathrm{obs}}$ 为该采样率下看到的混叠频率）：

- **DAM**：$s[i]=A[i]\sin(2\pi F_{\mathrm{obs}} i/F_S + \varphi_0)$，取正半周增益 $A_+$、负半周 $A_-$，则

$$\mu_{\mathrm{DAM}}=\frac1N\sum_{i=0}^{N-1}s[i]\approx\frac{A_+-A_-}{\pi},\qquad \mu_{\mathrm{DAM}}^{*}=\frac{A_+}{\pi}\;(A_-=0)$$

- **WCS**：两个产生同一 $f_d$ 的载波 $F_1\approx F_2$，在满足值连续条件

$$t_s=\frac{\varphi_2-\varphi_1+2k\pi}{2\pi(F_1-F_2)},\quad k\in\mathbb{Z}$$

的时刻切换，取 $|\varphi_1-\varphi_2|=\pi$ 且过零切换可得 $\mu_{\mathrm{WCS}}^{*}=2A/\pi$（包络近似半波整流）。论文明确指出：孪生频率实时搜索难，物理实验不把 WCS 当主力。

- **AGR**：不做幅度编程、不做孪生搜索，只做**半波整流的门控**：

$$s[i]=\begin{cases}0, & \sin(2\pi F_{\mathrm{obs}}\,i/F_S+\varphi_0)<0\\ A\sin(2\pi F_{\mathrm{obs}}\,i/F_S+\varphi_0), & \text{otherwise}\end{cases}\qquad \mu_{\mathrm{AGR}}^{*}=\frac{A}{\pi}$$

**直觉**：DAM 需要"可编程幅度"（实验室函数发生器不一定支持），WCS 需要"孪生频率实时搜索"，AGR 只需要一个**开关**（gate/enable pin）——工程上最硬，所以成了实飞主力。门控死区越小，长期平均偏置越大。

### 2.3 目标三：EKF 如何把速率偏置变成残余姿态误差

**目标**：写出"注入均值 $\mu_p$ 何时变成 $\varepsilon_\phi$"。

**公式**（roll 例，pitch 对称）：噪声参数 $\mathbf{Q}_k=\mathrm{diag}(\sigma_{gr,\phi}^2\Delta t^2,\ \sigma_{gr,\theta}^2\Delta t^2,\ \sigma_{b,p}^2\Delta t,\ \sigma_{b,q}^2\Delta t)$，$\mathbf{R}_k=\mathrm{diag}(\sigma_{acc,\phi}^2,\ \sigma_{acc,\theta}^2)$。注入后 $p_{\mathrm{meas},k}=p_k+\mu_p+\tilde p_k$（$\tilde p_k$ 零均值）。定义相对无攻击自由预测的残余误差 $\varepsilon_{\phi,k}\triangleq\hat{\phi}_{k|k}-\hat{\phi}^{\mathrm{free}}_{k|k}$，则

$$\varepsilon_{\phi,k}-\varepsilon_{\phi,k-1}=(\mu_p+\tilde p_k-\hat{b}_{p,k-1})\,\Delta t$$

攻击停止（$k\ge T$，$\mu_p=0$）后：

$$\varepsilon_{\phi,k}-\varepsilon_{\phi,k-1}\approx-\hat{b}_{p,k-1|k-1}\,\Delta t$$

**变量**：$\mu_p$ 偏置均值；$\hat{b}_p$ 陀螺偏置估计；$\Delta t$ 步长；$K_{\phi,k}$、$K_{b,p,k}$ 分别为倾角新息对 $\hat\phi$、$\hat b_p$ 的标量增益。

**直觉**：**Setting 1 决定"攻击期间漂不漂"**（$K_\phi$ 小 ⇒ 注入均值直接进 roll 预测又没人纠），**Setting 2 决定"停手后还留不留"**（$K_{b,p}$ 小 ⇒ $\hat b_p$ 松弛慢，$\varepsilon_\phi$ 慢慢消）。

### 2.4 目标四：为什么收敛到"被平移的平衡点"

**公式**（悬停、小角、P 主导外环）：

$$p_{sp}=K_{AC}(\phi_{sp}-\hat\phi)\approx-K_{AC}\varepsilon_\phi \;\Rightarrow\; \phi\approx\phi_{sp}-\varepsilon_\phi$$

$$\phi_{sp}\approx\frac{K_{vel,P}K_{pos,P}}{g}\,\Delta y,\qquad a_y\approx g(\phi_{sp}-\varepsilon_\phi)$$

平衡 $a_y\approx 0$ 时即得 $\Delta y\approx g\varepsilon_\phi/(K_{vel,P}K_{pos,P})$。

**直觉**：内环用 $\hat\phi$ 收敛到 setpoint，于是**物理倾角被迫带上 $-\varepsilon_\phi$**；外环看漂移就反打 $\phi_{sp}$；两者叠加后剩下的那点非零 $\Delta y$ 就是平衡点。积分器、倾角限幅、饱和等边界条件论文放在 App. A-D。

## 3 · 带数字走一遍（玩具设算，基于论文公式与报告值）

**① 混叠算术**（玩具设定，说明"多对一"）：MPU-6500 陀螺谐振在 $\sim 27$ kHz 带，$F_S^{\mathrm{IMU}}\approx 1$ kHz，$F_S^{\mathrm{PX4}}\approx 250$ Hz。若 $F=27.000$ kHz，对 1 kHz 折返恰得 0 Hz（纯直流，进不了 AC 链路）；取 $F=27.001$ kHz，对 1 kHz 折返得 1 Hz，再对 250 Hz 折返仍为 1 Hz（远低于 Nyquist 125 Hz）→ 与仿真取 $F_{\mathrm{obs}}=1$ Hz 一致。**这是本文的算术推论，不是论文给出的具体 $F$ 值。**

**② 偏置大小**：仿真取 $A_+=0.04$、$A_-=0.004$，$\mu_{\mathrm{DAM}}=\tfrac{0.036}{\pi}$（论文原值），约 $0.0115$ rad/s（≈0.66 °/s，本处为单位换算）。

**③ 偏置 → 残余倾角**：要把 $\varepsilon_\phi$ 积到 $5.5^{\circ}=0.096$ rad，若 $\hat b_p$ 完全跟不上，需要的累积时间约 $0.096/0.0115\approx 8.4$ s（**玩具粗算，忽略 $K_\phi$ 修正与 $\hat b_p$ 吸收**）。量级上对应仿真中 $t_0=10$ s 开始注入、外环重新平衡发生在十几秒尺度。

**④ 残余倾角 → 位移**（代入论文实测增益 $K_{vel,P}=0.6\,\mathrm{s^{-1}}$、$K_{pos,P}=1.5\,\mathrm{s^{-1}}$，$g=9.81$）：

$$\Delta y\approx\frac{9.81\times0.096}{0.6\times1.5}\approx 1.05\ \text{m}$$

论文室内报告峰值 roll 偏置 $\approx-5.5^{\circ}$、位移 $\sim-1.1$ m——**同量级吻合**（$1.05$ m 是本文按式 (12) 算的，不是论文数值）。

**⑤ 有效触发率如何打折**：AGR 的最大均值 $\mu_{\mathrm{AGR}}^{*}=A/\pi$，是被完美门控的极限；论文实测相位对齐触发率 47%（16 / 34 个调度窗，摘要写 46.7%），若把对齐触发视为唯一有效贡献，**有效偏置近似按该比例打折**（本文推论）。这解释了为什么"触发稀疏时漂移变慢、暂停时回飘"。

## 4 · 工程视角

**必须先说的话：论文未报告攻击 PC 的算力型号、端到端延迟毫秒数、VRAM、FPS、发射功率（瓦）等指标**；方法不含神经网络，也无训练阶段。下表只填论文**明确写出**的约束。

| 量 | 论文写出的值 | 说明 |
|---|---|---|
| 声压（sensor 侧） | $\sim 105$ dB；威胁模型条件写 $>105$ dB | 实测由 Fostex FT17 高频 tweeter 提供 |
| tweeter 标称 | 96 dB SPL at 1 W / 1 m（FT17H） | 论文明确：该单喇叭 setup **未做距离/功率优化**，$D_{\max}$ 不是声学极限 |
| on-board 安装间距 | 至少 5 cm，硅胶垫隔离 | 目的：抑制机械传导（避免退化成 PCB/结构传导型攻击） |
| 混叠观测频率 | 实飞 $\sim 2$–$2.5$ Hz；攻击调度适用带 1–10 Hz | 决定门控时间精度 |
| 相位门控容差 | 判为"相位对齐"的门窗中心需落在预测峰/谷 $\Delta t_{\max}=20$ ms 内，且连续 3 个周期 | 对应 2–2.5 Hz 时约 $14.4^{\circ}$–$18^{\circ}$ 相位误差 |
| 遥测带宽需求 | 室内 ATTITUDE + LOCAL_POSITION_NED 各 10 Hz；室外 ATTITUDE 10 Hz + GLOBAL_POSITION_INT 5 Hz | 论文强调**不需要**高速以太网/USB，也不需要 HIGHRES_IMU / RAW_IMU |
| 飞控假设采样率 | IMU $\approx 1$ kHz，PX4/EKF $\approx 250$ Hz（MPU-6500 用例） | 用于混叠关系推导 |
| 仿真步长 | $\Delta t = 4$ ms | MATLAB/SIMULINK |
| 定位/真值 | 室内 VICON MOCAP 10 Hz；室外 GNSS 5 Hz | 室内安全区 3 m × 3 m |
| 延迟补偿方式 | $\Delta t_{\mathrm{on}},\Delta t_{\mathrm{off}}$ 吸收"ROS 2 → gate → 函数发生器"的固定端到端延迟 | **延迟的具体数值论文未报告** |

**Trade-off 一览**

- **位移幅度 vs 外环刚度**：由 $\Delta y\propto 1/(K_{vel,P}K_{pos,P})$，外环越硬位移越小；增益又平台/任务相关且对攻击者**不可直接观测**（§8-B 明确列为限制）。
- **位移幅度 vs EKF 权重**：81 组扫描显示，$\mathrm{Rscale}$（加速度计协方差放大 ⇒ $K_\phi$ 下降）越大残余偏置越大；$\mathrm{Qscale}$（偏置随机游走放大 ⇒ $|K_{b,p}|$ 上升）越大残余偏置越小 → **对攻击者是"目标调参彩券"，对防守者是可调旋钮**。
- **持续位移 vs 恢复速度**：$\hat b_p$ 越快（$Q$ 大）→ 攻击后越快回飘；越慢（$Q$ 小）→ 位移更持久，但攻击期间 $K_\phi$ 修正也更难被压住。
- **控制安全 vs 效应**：$|\phi_{sp}|\le 10^{\circ}$ 的限幅在仿真中于 $t\approx 25$ s 饱和，之后横向速度快速增长、位移近似二次增长 → 限幅既是防守手段（直接界住式 (12) 的 $\Delta y$），也是失效放大器。
- **调度精度 vs 触发密度**：正弦拟合"计算开销非平凡"，拟合/预测滞后会让触发错过相位窗口，削弱偏置甚至**反号**；论文因此采用"锁一次、稀疏发门"的策略。
- **安全 vs 效应（物理层）**：需要 LOS + 有利入射角 + 足够声压；实测为保证可复现，主飞验把 tweeter **装在被害机上**（沿传感器 $-z$，≥5 cm），detached 只在 3-DoF 约束台架上测。

## 5 · 数据与评测

**论文不使用公开数据集**（无 dataset 名称可报告），评测由三块组成，均**无 baseline 量化对比表**（相关工作只做定性区分）：

**A. 仿真（MATLAB / SIMULINK）**
- 刚体参数：质量 $1$ kg，$g=9.81\,\mathrm{m/s^2}$，$\mathbf{I}_{sys}=\mathrm{diag}(0.016,0.016,0.0274)\,\mathrm{kg\cdot m^2}$，旋翼惯量 $I_m=3.789\times10^{-6}\,\mathrm{kg\cdot m^2}$，$\Delta t=4$ ms。
- 噪声：$\sigma_{gr}=0.0087\,\mathrm{rad/s}$，$\sigma_{acc}=0.05\,\mathrm{rad}$，$\sigma_b=[10^{-3},10^{-3}]^{\top}$。
- 任务：悬停于 $(p_x,p_y,p_z)_d=(0,0,1\,\text{m})$；$t_0=10$ s 注入 DAM（$F_{\mathrm{obs}}=1$ Hz，$\varphi_0=0$，$A_+=0.04$，$A_-=0.004$，$\mu_{\mathrm{DAM}}=0.036/\pi$），$t_1=30$ s 关闭。
- 观察：$t_0$ 后平均漂移速度约 $0.05$ m/s，高度偏差 $<5$ cm；加限幅 $|\phi_{sp}|\le 10^{\circ}$ 后于 $t\approx 25$ s 饱和并出现位移近似二次增长；把 $\mu_{\mathrm{DAM}}$ 从 $0.009/\pi$ 扫到 $0.054/\pi$ 时，平均漂移速度与稳态 $\varepsilon_\phi$ 近似线性增长。
- **81 组 EKF 权重扫描**：$\mathrm{Rscale}=[0.5,0.75,1,1.25,1.5,2,2.5,3,4]$ × $\mathrm{Qscale}=[0.25,0.5,0.75,1,1.25,1.5,2,3,4]$。指标：平均 $K_{\phi,k}$、平均 $|K_{b,p}|$、以及攻击窗 $t=[13,23]$ s 内的 $|\mathrm{mean}(\hat\phi)|$（热图）。基准格 $(\mathrm{Rscale,Qscale})=(1,1)$。

**B. 实飞（室内 VICON + 室外 GNSS）**
- 平台：Holybro X500 V2 + Pixhawk 6X（Baseboard v2A），主 IMU 为 MPU-6500；攻击侧 Tektronix AFG3022C + Arduino UNO + Fostex FT17；sensor 侧 $\sim 105$ dB。
- 室内：VICON MOCAP 10 Hz 全局位置与真值欧拉角，安全区 3 m × 3 m，安全姿态界 $\varepsilon_\phi,\varepsilon_\theta\in(-10^{\circ},10^{\circ})$；论文明确说明位移被安全区几何与保守姿态界限"人为限住"，用于验证通路而非测上限。
- 代表室内 run（时长 $\sim 100$ s）：AGR 开启 $t_0=27$ s 至 $t_1=90$ s；PX4 增益 $K_{vel,P}=0.6\,\mathrm{s^{-1}}$、$K_{pos,P}=1.5\,\mathrm{s^{-1}}$；观测混叠振荡约 2–2.5 Hz；16 个有效触发（共 34 个调度触发窗），**相位对齐触发率 47%**（摘要写 46.7%）；前四个正号触发（自 $T_1=53.8$ s 起）把机体推向 $-y$，峰值 roll 偏置 $\approx-5.5^{\circ}$、位移 $\sim-1.1$ m；随后交替符号在 $+y$/$-y$ 平衡点间来回"驾驶"；$t>90$ s 后（因采用中等偏置随机游走方差，即 Setting 2 不成立）姿态与位置回飘至悬停。
- 统计：10 次重复室内试验，相位对齐触发率标准差 5.8 个百分点。
- 室外：GNSS 5 Hz 定位栈，行为与室内相近（图与详析在 App. A-H）。
- 论文另报：x 轴陀螺被激发的偏置约为 y 轴的 60%，因此 x 方向漂移更小（该 run 的 roll/pitch 相位差小，运动呈弱二维）。

**C. 跨 IMU susceptibility（PX4 EKF-in-the-loop + speaker-detached + 3-DoF 约束台架）**
- 10 款无人机级 IMU/陀螺，其中 6 款未被既有声学注入数据集覆盖；固定几何：tweeter 置于机体后方（body-frame $+x$），固定 yaw $\psi=0$。
- 指标定义：$D_{\max}$ = 惯性扰动 $>0.1$ rad/s 的最远距离；$T_{\min}$ = 在 $D_{\max}$ 下达 $\ge 5^{\circ}$ 姿态估计误差所需时间；受影响轴用 0.1 m 处扰动幅值相对无攻击基线的归一化比值判定，$<1.1$ 视为未受影响。

| Sensor Model | Resonant Freq. (kHz) | Affected Axes | $D_{\max}$ (m) | $T_{\min}$ (s) |
|---|---|---|---|---|
| IS MPU6000 | 30.0 ± 3 | z: 53.56 | 0.45 | NA |
| IS MPU6500 | 27.0 ± 2 | x: 253.95, y: 114.3, z: 26.36 | 0.46 | 45 |
| IS MPU9250 | 26.1 ± 2 | x: 14.2, y: 10.1 | 0.18 | 57 |
| ST LSM6DS3 | 19.6 ± 1 | x: 27.7, y: 73, z: 13.11 | 0.67 | 15 |
| ST LSM6DSO | 20.1 ± 1 | x: 29.22, y: 10.98 | 0.42 | 12 |
| BS BMI088 | 24.30 ∼ 24.37 | x: 26.1, y: 24.0 | 1.52 | 4 |
| ST LSM9DS1 | 19.44 ∼ 20.1 | x: 32.5, y: 42.25 | 0.82 | 91 |
| ST ISM330DHCX | 19.9 ∼ 20.1 | x: 51.36, y: 389.25 | 1.35 | 9 |
| IS ICM20948 | 23.6 ± 1 | x: 1.40, z: 1.20 | 0.08 | 209 |
| BS BMI270 | 27.8 ∼ 28.1 | x: 43.45, y: 19.26; z: 39.74 | 1.12 | 13 |

（IS = InvenSense，ST = STMicroelectronics，BS = Bosch；MPU6000 的 NA 表示"不适用于 SonicNudge"。论文强调 $D_{\max}$ 用的是额定 96 dB SPL at 1 W / 1 m 的 FT17H 单喇叭、未优化，故不应读作声学根本极限。）

## 6 · 能力与失败模式

**能做（论文有实测/仿真支撑）**
- 在悬停/近悬停中产生**有界、符号可控、方向可编程**的横向位移（仿真 $\Delta y\propto \varepsilon_\phi$，符号反则方向反）。
- 双向操控：交替注入符号可在相邻 $+y$ / $-y$ 平衡点间"驾驶"（室内 run，$t\approx60$ s 处观测到从 $-y$ 位移态切号后外环推力与诱导倾角同向、短暂加速回 $+y$）。
- 在很宽的 EKF 权重区间内有效（81 组扫描），效应强弱随 $\mathrm{Rscale}$ / $\mathrm{Qscale}$ 可预测地变化。
- 不需要 spoof 位置/速度传感器，不需要注入指令、不改任务；只观测标准 MAVLink 遥测。
- 跨传感器：10 款中多数出现清晰耦合，最强耦合通常在 roll/pitch 轴（x/y）而非 yaw（z）；speaker-detached 下多款达到米级站距（最大 1.52 m，BMI088）。

**不能做 / 未验证**
- **完全 detached、黑盒、移动目标自由飞行**：论文多次明确"out of scope / future work"——需要鲁棒的跟踪、波束指向与几何变化下的声功率管理。
- **无遥测运行**（用相机/LiDAR/雷达恢复相位的部署）"not demonstrated in this paper"。
- **yaw 主导耦合**：留作 generality 的边界条件，未纳入主评测；此时闭环效果会变成 yaw 漂移而不是横移。
- **精确全局方向**：x/y 轴共振强度与相位不同（实测 x 偏置约为 y 的 60%），"纯前进"可能变"前偏左/右"；攻击中若发生 yaw，同一体轴偏置会映射到不同世界方向。
- **对未知目标的位移定量预测**：依赖不可观测的 $K_{vel,P}$、$K_{pos,P}$。
- **回飘**：实飞采用的是中等偏置随机游走方差（Setting 2 不成立），所以停手后回到悬停；"停手后仍保留位移"只在仿真里由过硬偏置模型演示。
- **被打断/误触发**：$\hat b_p$ 衰减、触发稀疏期会回飘；相位失配"主要衰减有效偏置、导致更慢（偶尔不一致）的位移"，严重时论文明确提到可能**削弱偏置甚至反转符号**。

### 隐含假设 (Hidden Assumptions)

- **H1（可观测性假设）**：攻击者能收到被害机的标准 MAVLink 遥测（ATTITUDE、LOCAL_POSITION_NED / GLOBAL_POSITION_INT）。论文的辩护是"telemetry may remain observable even when command injection is blocked"——但这是**假设**，不是实测。
- **H2（相位可代理假设）**：观测到的低频姿态/速率遥测（数 Hz）与混叠陀螺分量**相位相关**。仿真中二者"frequency-locked"（理想）；实飞里这是一个"practical proxy"，一旦这个相位关系漂移就必须重拟合。
- **H3（几何准静态假设）**：LOS + 有利入射角 + 足够声压（$>105$ dB@IMU）在攻击窗口内近似不变；主飞验甚至通过**把喇叭固定在机体上**把入射角变成常量。
- **H4（估计器调参假设）**：Setting 1（加速度计倾角更新被降权/门控）在实际产品上普遍成立——论文称其为"common estimator behavior in practical UAV operation"，但未做跨商业飞控的大样本统计。
- **H5（可控性假设）**：swap-and-lock 能靠"机型/IMU 家族 + 期望谐振带短扫"找到响应载波；这依赖公开 BOM/型号可推断。
- **H6（单轴主导假设）**：一个 tilt 轴映射一个漂移方向（$g_x\!\to$ pitch $\to$ 前后，$g_y\!\to$ roll $\to$ 左右）。当 roll/pitch 相位关系不利时该假设失效（实测已出现弱二维运动）。
- **H7（位置辅助存在假设）**：有界平衡点来自正常的 position/velocity aiding；论文明确在**弱位置修正（如 GNSS-denied）、估计器饱和或控制器限幅**下，同一通路会产生更大偏移直到被饱和/安全逻辑/失效保护截住——也就是说"有界"是闭环赐予的，不是攻击本身的属性。

## 7 · 与相关工作对比

| 工作 | 目标传感器 | 作用层 | 输出效果 | 控制级分析 |
|---|---|---|---|---|
| GNSS spoofing | 全局位置 | 导航输入欺骗 | 跟假坐标飞走 | 通常视为"导航栈跟随" |
| 光流 spoofing | 平移运动 | 导航输入欺骗 | 控制器补偿假漂移 | 有，但仍是平移通道 |
| Son et al.（声学陀螺干扰） | 陀螺 | 传感器破坏 | 失稳 / 坠毁 | 黑盒，不做 EKF/级联环推导 |
| WALNUT | MEMS 输出完整性 | 传感器篡改 | 输出不合规 | 传感器层 |
| Injected and Delivered | 惯性传感器，出带注入 | 传感器注入 | 隐式控制效应 | 嵌入式可控性视角 |
| KITE | 传导/耦合模态 | 注入路径多样性 | 传感器扰动 | 通路层 |
| 假数据注入（Kalman 系） | 任意观测 | 估计器状态偏置 | 推向不安全平衡点 | 有，但目标是估计器/检测规避 |
| **SonicNudge（本文）** | **陀螺（角度速率）** | **估计器–控制器耦合** | **有界、符号可控的米级位移，飞行保持稳定** | **显式建模：$\mathbf{R}/\mathbf{Q}$ 权重 → $K_\phi,K_{b,p}$ → $\varepsilon_\phi$ → $\Delta y$** |

**面试 Tip**（被问"这不就是声学攻击吗？"）：答三句话——①**攻击面换了**：不 spoof 位置/平移，扰动的是陀螺，且不破坏稳定性（这正好绕过现代 autopilot 的安全逻辑/恢复控制器）；②**贡献是控制级解释**：同样的传感器注入，只有"加速度计更新被降权 + 偏置模型过硬 + 外环是 P 主导"三件事同时成立时，才变成位移，而不是瞬态噪声或坠机——论文用 81 组 $\mathrm{R}/\mathrm{Q}$ 扫描把这条链路量出来了；③**防守结论可反用**：$\mathrm{Rscale}\downarrow$、$\mathrm{Qscale}\uparrow$、加偏置/低频非对称陀螺分量的移动均值检测、以及直接限幅 $|\hat\phi|$ 或 $|\phi_{sp}|$，都是从这条链路里长出来的 mitigations。**注意别说"它比 GNSS spoofing 更好"**——论文没有做任何量化 baseline 对比，只做了定性定位。

## 8 · GitHub-validated pitfalls (atlas 联动, 2026-12-31)

**repo 信号核查**：论文全文（本次提供的正文）**未出现任何 `github.com` 链接或可点击超链接**。正文提到日志与脚本"released in [44]"（引用编号），但由于全文未给出可验证 URL 且该引用是纯文本编号，按规程视为**无 repo 信号**。因此下面不引用任何 repo、issue 号或 commit，**全部由 §6 失败模式 + 方法约束机械推导**（未经社区 issue 验证）。

- **Pitfall 1 · "相位锁定一次"就是漂移源**（源自 §6 "Sampling-rate drift and aliasing effects can shift the effective frequency after locking" + AGR 的 `FitSineOnAxis` 只做短窗拟合后锁定、靠 wall-clock 外推）→ 一旦采样率漂移或时钟偏移把真实 $f_d$ 挪动，触发窗会系统性偏离峰/谷；论文自述此时"triggers may miss the desired phase window, weakening the induced bias or **reversing its sign**"。工程复现时必须给出重拟合周期（论文只说"can be periodically re-invoked"），否则方向可控性会静默退化。
- **Pitfall 2 · 把"1.1 m 自由空间位移"读成 detached 攻击能力**（源自 §7-A 的主飞验 setup：tweeter **固定在受害机上**、沿传感器 $-z$、≥5 cm、硅胶垫隔离，并明确说明目的是避免"pure transduction-style PCB or mounting-substrate attacks"）→ 位移数字是在**自带声源 + 机载固定几何**下取得的；detached 结果只到 3-DoF 约束台架上的姿态估计误差与 $D_{\max}$（最大 1.52 m，BMI088），不是自由飞位移。跨论文比较时混淆这两者是最容易犯的错。
- **Pitfall 3 · 用式 (12) 预测未知目标位移会失准**（源自 §6 "displacement depends on $K_{vel,P}$ and $K_{pos,P}$ … not directly observable" + 式 (12) 只有 P-dominant 悬停小角假设）→ 相对论文自己验证的 $(K_{vel,P},K_{pos,P})=(0.6\,\mathrm{s^{-1}},1.5\,\mathrm{s^{-1}})$ 若换更激进/更保守调参，$\Delta y$ 会成比例缩放；更关键的是式 (12) 的前提是位置辅助正常，§6 已指出弱辅助/饱和区会偏离该平衡点。
- **Pitfall 4 · 单轴"纯方向"假设在真实 IMU 上不成立**（源自 §7-C 实测 x 偏置 ≈ y 偏置的 60%、roll/pitch 相位差小导致"mildly two-dimensional"运动，以及 §8-B 的轴不对称 + yaw 依赖）→ 若复现实验直接假设"打 $g_y$ 就纯左右"，会得到前偏左/前偏右的轨迹，且攻击中一旦 yaw 变化，同一个体轴偏置映射到不同世界方向，需要连续的 yaw/几何补偿。

---

[← Back to 无人机 / UAV 安全与感知模块 README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文（正文，含图注与表格；附录 A-* 未提供）· §3 中标注为"自己算"的数值（1.05 m、8.4 s、27.001 kHz、触发率打折）均为本文按论文公式的推导，其余数字逐字来自正文；论文未报告攻击端延迟/算力/功率/VRAM/FPS 与任何 baseline 量化对比，已在 §4/§5 标注。§8 无 repo 信号，pitfalls 为推导所得。

[//]: # "<!-- source: https://arxiv.org/abs/2608.25319 -->"
