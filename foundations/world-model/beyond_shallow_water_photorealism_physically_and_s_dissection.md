[//]: # "<!-- ontology-5axis
problem: navigation
representation: n/a
sensor: IMU
paradigm: geometric
time: filter-streaming
ref: ../../cheat-sheet/ontology.md §5
-->"

# 超越浅水照片级真实感：面向深海机器人的物理与传感器锚定仿真 (Beyond Shallow-Water Photorealism: Physically and Sensor-Grounded Simulation for Deep-Sea Robotics)

> **发布时间**：2026（arXiv:2608.26888；按编号对应 2026-08，全文未给具体日期）
> **论文 / 模型名**：Stonefish deep-sea extension（基于 Stonefish 的深海扩展；论文未给单独模型名）
> **核心定位**：解决深海仿真中“视觉真实感不等于物理、传感器真实感”的痛点；相比 HoloOcean、OceanSim、DAVE 等仅提供简化 IMU、DVL、磁力计与浅水视觉，本文在 Stonefish 上加入随机 IMU、DVL 漂移、磁干扰、面元高阶水动力、Bekker 土力学与深海光学链路，同时声称保持实时仿真兼容性。
> **五轴坐标**：problem=navigation · representation=n/a · sensor=IMU · paradigm=geometric · time=filter-streaming

深海 AUV、ROV、lander 的长航时导航与学习型自主性，最怕仿真器把传感器误差和环境力建模成理想白噪声；本文的结论是，物理与传感器锚定比照片级渲染更决定 sim-to-real 的可信度。

## X-Ray 开场

这篇论文要解决的是：深海机器人仿真器普遍把预算花在浅水照片级渲染上，却把 IMU 漂移、DVL 慢变 bias、磁干扰、深度相关水动力和海底接触力简化掉，导致长航时导航与学习型自主性在仿真中过于乐观。作者在 Stonefish 上做物理与传感器锚定的扩展：统一随机 IMU、DVL、磁力计模型、面元高阶水动力、Bekker 土力学、可配置水下相机与 DeepSea 渲染链路。对 spatial AI 研究者，它的意义在于提供一个能暴露“误差如何随时间与深度累积”的闭环测试台，它并不只是另一个渲染器。

## 📍 研究全景时间线

```text
（按综述脉络排列；论文未给精确年份）

[早期] 通用 ROS 水下仿真（DAVE）
   │
   ├──► [中期] 物理优先基座 Stonefish（刚体/水动力/ROS）
   │
   ├──► [近期] 游戏引擎 / GPU 视觉仿真（HoloOcean / OceanSim）
   │
   ├──► [近期] RL 吞吐导向（MarineGym）
   │
   └──► [本文] Stonefish 深海扩展：
        IMU/DVL/Mag 随机误差 + 面元水动力 + Bekker 土力学 + DeepSea 光学
```

**本文位置**：把“视觉真实感”降级，把“力与测量误差过程”升级；面向 long-duration navigation、contact-rich interaction 与 learning-based autonomy。

**本文局限**：论文明确仍缺 complex fluid–structure interactions 与 full environmental stochasticity；相机不显式模拟 light propagation through water、housing、air，不支持 flat/dome-port refraction；实时性只有定性声明，未给延迟、FPS、硬件或显存数字。

## 1 · 核心架构 / 方法总览

### 1.1 系统 / 组件对比

| 模块 | 输入 | 输出 | 训练与推理差异 |
|---|---|---|---|
| IMU 随机模型 | 真值角速度、加速度、温度、振动参数 | 含 scale/misalignment、bias random walk、Gauss–Markov 噪声、温度漂移、振动、量化与限幅的测量 | 无训练阶段；推理时按仿真步更新 bias 与 Gauss–Markov 状态 |
| DVL 模型 | 真值速度、水流速度、四波束方向、bias 随机游走参数 | 底跟踪/水跟踪三轴速度、逐波束速度 | 无训练阶段；推理时更新慢变 bias 并投影到波束 |
| 磁力计模型 | 纬度/经度/高度/时间、WMM/IGRF、硬铁偶极、软铁矩阵、姿态 | 传感器系三轴磁场，供航向估计 | 无训练阶段；推理时按位置、姿态与干扰变换 |
| 水动力模型 | 三角网格、局部流场、深度密度、C_L/C_M | 逐面阻力、lift、Magnus、附加质量、Coriolis 力与力矩 | 无训练阶段；推理时逐面元累加 |
| 土力学模型 | 网格面穿透深度、地形法向、接触点速度、Bekker 参数 | 法向压力、剪切极限、切向阻力、法向阻尼 | 无训练阶段；推理时接触面累加，无离散接触模式 |
| 相机与畸变 | GLTF/GLB 场景、相机内参、k1-k3/p1-p2 | RGB/深度、径向/切向畸变图像 | 无训练阶段；推理时在 OpenGL 管线内渲染 |
| DeepSea 图像链 | Stonefish RGB/深度、光照/散射参数 | 深海增强相机流 | 无训练阶段；ROS 图像管线后处理 |

### 1.2 关键机制

**⚡ Eureka Moment：深海自主性的瓶颈不是画面不够像，而是 IMU/DVL/磁力计的误差过程和水动力/接触力没有被建模成会随时间和深度累积的物理量；把这几类过程塞进实时仿真器，比继续堆渲染特效更能改变 sim-to-real 结论。**

关键机制拆开看：

- **统一随机传感器框架**：IMU 不只加白噪声，还加 scale/misalignment、bias random walk、Gauss–Markov 有色噪声、温度漂移、振动、量化与限幅；DVL 加慢变 bias 并输出 per-beam 速度；磁力计加 WMM/IGRF 与 hard-/soft-iron 干扰。
- **面元累加物理**：水动力与土力学都在车辆三角网格的 submerged face 上求值；这样能处理部分浸没、空间变化流场和从自由流到着底的平滑过渡。
- **深度相关但不加状态**：密度用 pycnocline 线性 ramp，压力用 bulk modulus 压缩因子 κ(d) 缩放 added mass 和 added inertia；论文强调“不引入额外状态变量”。
- **渲染解耦**：Stonefish 原生渲染保留 Jerlov water types；DeepSea 通过 ROS 图像管线接在 RGB/深度之后，做 illumination、scattering、radiometric attenuation。

### 1.3 信息流 / 架构图

```text
[任务/环境]
   │
   ├─► 流场：背景流 + 深度剪切
   ├─► 密度/压力：pycnocline + bulk modulus
   ├─► 地形：Bekker 土参数
   └─► 地磁：WMM/IGRF + hard/soft iron
          │
          ▼
[Stonefish 刚体 + 面元累加]
   ├─► 阻力 / lift / Magnus / Coriolis
   ├─► 附加质量 / 附加惯量（depth-scaled）
   └─► 法向压力 / 剪切极限 / 阻尼
          │
          ▼
[真值运动：v, ω, a]
   │
   ├─► IMU 随机误差链 ──► ω_meas, a_meas
   ├─► DVL 4-beam + bias ──► v_DVL, per-beam
   └─► 磁力计干扰链 ──► B_sensor
          │
          ▼
[相机：OpenGL 畸变渲染] ──► RGB/Depth ──► [DeepSea ROS 图像链] ──► 增强相机流
```

## 2 · 数学核心

📌 **Napkin Formula**：$\mathbf{y}_{\text{sensor}}=\mathcal{F}(\mathbf{x}_{\text{true}};\Theta)+\mathbf{b}(t)+\mathbf{n}_{\text{GM}}(t)+\mathbf{n}(t)$，其中 bias 做随机游走、力按面元累加；长航时误差主要来自“会积分”的 bias，而不是“可平均掉”的白噪声。

### 2.1 IMU：从白噪声到有色噪声与 bias 随机游走

**目标**：让模拟 IMU 同时复现短时 ARW、长时 bias instability / rate random walk、温漂与振动。

**公式**：

$$
\boldsymbol{\omega}_{s}=\mathbf{M}(\mathbf{I}+\mathbf{S})\boldsymbol{\omega}_{\text{true}},\qquad
\mathbf{a}_{s}=\mathbf{M}(\mathbf{I}+\mathbf{S})\mathbf{a}_{\text{true}}
$$

$$
\mathbf{b}(t+\Delta t)=\mathbf{b}(t)+\boldsymbol{\eta}\sqrt{\Delta t},\qquad
\mathbf{n}^{\text{GM}}(t+\Delta t)=\phi\mathbf{n}^{\text{GM}}(t)+\sqrt{1-\phi^2}\mathbf{w}(t)
$$

$$
\boldsymbol{\omega}_{\text{meas}}=\boldsymbol{\omega}_{s}+\mathbf{b}_{\omega}+\mathbf{n}^{\text{GM}}_{\omega}+\mathbf{n}_{\omega},\qquad
\mathbf{a}_{\text{meas}}=\mathbf{a}_{s}+\mathbf{b}_{a}+\mathbf{n}^{\text{GM}}_{a}+\mathbf{n}_{a}
$$

**变量**：$\mathbf{M}$ 为 misalignment matrix，$\mathbf{S}$ 为对角 scale factor；$\mathbf{b}$ 为 slow bias；$\boldsymbol{\eta}\sim\mathcal{N}(0,\sigma_{\text{bias}}^2)$；$\phi$ 为 Gauss–Markov 相关系数；$\mathbf{w}(t)\sim\mathcal{N}(0,\sigma^2)$；$\mathbf{n}$ 为 additive white noise。温度项为 $(T-T_{\text{ref}})\mathbf{k}_T$，振动项为 $\mathbf{A}_v\sin(2\pi f_v t)$。

**直觉**：白噪声在平均后会缩小，但 bias random walk 在积分后变成位置漂移；Gauss–Markov 项让 Allan deviation 曲线出现 MEMS 传感器的“拐点”和斜率，而不再是纯白噪声的一条线。

### 2.2 DVL 与磁力计：慢变 bias 与方向相关干扰

**目标**：DVL 的长期漂移不能靠 ad hoc drift-rate；磁力计不能只给一个固定全局参考向量。

**DVL 公式**：

$$
v_{\text{beam},i}=\mathbf{v}_{\text{true}}\cdot\mathbf{d}_i+\delta v_i,\qquad
\mathbf{v}_{\text{meas}}=\mathbf{v}_{\text{true}}-\mathbf{v}_{\text{water}}+\boldsymbol{\eta}
$$

$$
\mathbf{b}(t+\Delta t)=\mathbf{b}(t)+\boldsymbol{\xi}\Delta t,\qquad
\mathbf{v}_{\text{DVL}}=\mathbf{v}_{\text{true}}+\mathbf{b}(t)+\boldsymbol{\eta}
$$

$$
v_{\text{beam},i}^{\text{DVL}}=(\mathbf{v}_{\text{true}}+\mathbf{b}(t))\cdot\mathbf{d}_i+\eta_i
$$

**变量**：$\mathbf{d}_i$ 为相对垂向倾斜 $\theta$ 的四个声学波束方向；$\delta v_i,\eta_i$ 为波束噪声；$\mathbf{v}_{\text{water}}$ 为采样水流速度；$\boldsymbol{\xi}$ 为零均值小随机增量。

**磁力计公式**：

$$
\mathbf{B}_{\text{earth}}=\mathrm{WMM}(\text{lat},\text{lon},h,t),\qquad
\mathbf{B}_{\text{dist}}=\mathbf{S}\left(\mathbf{B}_{\text{earth}}+\mathbf{B}_{\text{HI}}\right)
$$

**变量**：$\mathbf{B}_{\text{HI}}$ 为硬铁偶极场；$\mathbf{S}$ 为 soft-iron 线性畸变矩阵（注意与 IMU 的 scale factor 不是同一个 S）；最后用 $\mathbf{R}_{\text{sensor}}$ 旋转到传感器系并加零均值噪声、限幅。

**直觉**：DVL bias 慢变，积分后表现为单调漂移；磁干扰投影到水平面后，会把倾角与各向异性变成与姿态相关的 yaw 误差。

### 2.3 水动力、密度与压力：面元求值 + 深度压缩

**目标**：把力算在真实三角网格面上，并让密度、压力、流场随深度变化。

**密度、压力与压缩**：

$$
\rho(z)=\rho_{0}+\Delta\rho_{\mathrm{pyc}}\frac{\min(z,z_{\mathrm{pyc}})}{z_{\mathrm{pyc}}},\qquad
p(d)=\int_{0}^{d}\rho(z)g\,dz,\qquad
\kappa(d)=1-\frac{p(d)}{K}
$$

$$
\mathbf{M}_{a}(d)=\kappa(d)\mathbf{M}_{a}^{(0)},\qquad
\mathbf{I}_{a}(d)=\kappa(d)\mathbf{I}_{a}^{(0)}
$$

**变量**：$z$ 为深度，$z_{\mathrm{pyc}}$ 为 pycnocline 深度（论文称约 first 1000 m），$\Delta\rho_{\mathrm{pyc}}$ 为最大密度增量（论文称 up to 0.3% above surface value），$K$ 为 effective bulk modulus；$\mathbf{M}_a^{(0)},\mathbf{I}_a^{(0)}$ 为名义水面附加质量与附加惯量。

**面元 lift / Magnus / Coriolis**：

$$
\mathbf{v}_{c}=\mathbf{v}_{\text{fluid}}(\mathbf{r}_{c})-\left(\mathbf{v}+\boldsymbol{\omega}\times(\mathbf{r}_{c}-\mathbf{r}_{CG})\right)
$$

$$
\mathbf{d}_{\text{lift}}=\frac{\mathbf{n}\times\hat{\mathbf{v}}_{c}}{\|\mathbf{n}\times\hat{\mathbf{v}}_{c}\|},\qquad
A_{\text{proj}}=A\left(1-\left|\mathbf{n}\cdot\hat{\mathbf{v}}_{c}\right|\right)
$$

$$
\mathbf{F}_{\text{lift}}=\frac{1}{2}\rho_{\text{eff}}C_{L}A_{\text{proj}}\|\mathbf{v}_{c}\|^{2}\mathbf{d}_{\text{lift}},\qquad
\mathbf{T}_{\text{lift}}=(\mathbf{r}_{c}-\mathbf{r}_{CG})\times\mathbf{F}_{\text{lift}}
$$

$$
\mathbf{F}_{\text{Magnus}}=C_{M}\rho_{\text{eff}}A\|\mathbf{v}_{c}\|\left(\boldsymbol{\omega}\times\mathbf{v}_{c}\right),\qquad
\mathbf{T}_{\text{Magnus}}=(\mathbf{r}_{c}-\mathbf{r}_{CG})\times\mathbf{F}_{\text{Magnus}}
$$

$$
\mathbf{F}_{\text{coriolis}}=-m(\boldsymbol{\omega}\times\mathbf{v}),\qquad
\mathbf{T}_{\text{coriolis}}=-(\mathbf{I}\boldsymbol{\omega})\times\boldsymbol{\omega}
$$

**变量**：$\mathbf{n}$ 为面法向；$\hat{\mathbf{v}}_c$ 为相对速度单位向量；$A$ 为面面积；$C_L$ 为升力系数；$C_M$ 为 calibrated Magnus coefficient，论文称其隐含 characteristic length scaling；$m$ 为质量，$\mathbf{I}$ 为惯量张量。

**直觉**：面元累加能处理部分浸没和空间变化流场；lift 在流向与法向对齐时自动消失；Magnus 与 Coriolis 补上旋转运动带来的横向力/力矩；深度压力效应只缩放 added mass 和 added inertia，不增加状态变量。

### 2.4 土力学：Bekker 压力–沉陷 + 剪切极限 + 阻尼

**目标**：landing、resting、sampling、benthic operation 的接触力，不能靠离散碰撞模式。

**公式**：

$$
p_{s}(z)=\left(\frac{k_{c}}{b}+k_{\phi}\right)z^{n},\qquad b=\sqrt{A}
$$

$$
\mathbf{F}_{\text{soil}}^{(n)}=p_{s}(z)A\mathbf{n}_{s},\qquad
\tau_{\max}=c+p_{s}(z)\tan\phi
$$

$$
\mathbf{F}_{\text{soil}}^{(t)}=-\tau_{\max}A\frac{\mathbf{v}_{t}}{\|\mathbf{v}_{t}\|},\qquad
\mathbf{F}_{\text{soil}}^{(d)}=-c_{d}A\left(\mathbf{v}_{c}\cdot\mathbf{n}_{s}\right)\mathbf{n}_{s}
$$

**变量**：$z$ 为穿透深度，$b=\sqrt{A}$ 为特征接触宽度；$k_c,k_\phi$ 为 cohesive/frictional stiffness 参数；$n$ 为 sinkage exponent；$c$ 为 soil cohesion；$\phi$ 为 internal friction angle；$c_d$ 为 damping coefficient；$\mathbf{v}_t$ 为接触点切向速度；$\mathbf{n}_s$ 为地形局部法向。

**直觉**：法向压力随沉陷按幂律增长；切向阻力受 Mohr–Coulomb 剪切极限约束；速度比例阻尼保证数值耗散；同一面元累加框架使自由流与着底状态平滑切换。

## 3 · 带数字走一遍

**玩具设定（不是论文复现）**：静止 DVL，采样间隔 $\Delta t=1$ s，白噪声标准差取论文评估中的短时噪声量级 $0.02$ m/s；观测 $T=3$ h $=10800$ s。另设一个“慢变 bias 随机游走”，每小时增量标准差 $s_b=0.0003$ m/s，按分段常数近似手算。

**白噪声**：平均速度的标准差为 $0.02/\sqrt{10800}\approx1.92\times10^{-4}$ m/s；因为每个 1 s 样本贡献 $0.02$ m 的位置增量，积分位置的标准差为 $0.02\sqrt{10800}\approx2.08$ m。它看起来不小，但这是随机游走，长期平均会继续收缩，且没有单调偏置。

**bias 随机游走**：设第 $k$ 小时的 bias 为 $b_k=\sum_{i=1}^{k}\xi_i$，$\xi_i$ 的标准差为 $0.0003$ m/s。3 h 位置误差为 $3600\sum_{k=1}^{3}b_k=3600(3\xi_1+2\xi_2+\xi_3)$，其标准差为

$$
3600\times0.0003\times\sqrt{9+4+1}\approx4.04\ \text{m}
$$

**读法**：白噪声的关键词是“可平均、随机游走”；bias random walk 的关键词是“慢变、会积分、不会自动抵消”。论文在 §5 报告 3 h 静止 DVL 的漂移为 old $0.21$ m/h、new $0.56$ m/h，正是想说明：新模型把“可被平均掉的噪声”变成“会累积的 bias”；这里的 2.08 m / 4.04 m 只是机制演示，不是论文结果。

## 4 · 工程视角

| 维度 | 论文是否报告 | 可确认的约束 / 含义 |
|---|---|---|
| 单步延迟 / FPS / 吞吐 | 论文未报告；只声称设计为与 real-time simulation 兼容 | 无法从论文判断 per-face 水动力/土力学在目标 CPU/GPU 上的余量 |
| 硬件型号 / VRAM / 内存 | 论文未报告 | 无法给出机载或工作站部署档位 |
| GLTF/GLB 加载 | 论文称复杂场景可 in a matter of seconds 导入，含 millions of triangles；未给具体秒数与硬件 | 单次加载不是闭环瓶颈，但未量化 |
| 附加计算 | 面元水动力/土力学、DVL per-beam、IMU/DVL bias 状态；压力效应用 scalar κ，无额外状态 | 复杂度随网格面数与接触面数增长；论文未给复杂度曲线 |
| 渲染链路 | DeepSea 通过 ROS 图像管线后处理；论文未报告延迟/同步指标 | 图像链与物理时钟可能解耦 |
| 训练成本 | 不适用（本文无学习型训练） | 只提供仿真环境；RL 训练成本论文未报告 |
| 部署约束 | 无 flat/dome-port refraction；无 full light propagation through water/housing/air；无 full PBR（planned future work） | 对玻璃罩折射敏感的水下视觉任务需另建模型 |

## 5 · 数据与评测

| 评测对象 | 数据 / 设置 | 结果 / 指标 | 备注 |
|---|---|---|---|
| IMU | over 9 h of data from a real JIMS-80 IMU、original Stonefish IMU、new model；Allan variance | old gyro ARW approximately $1.6\times10^{-3}$ rad/s，bias instability $\sim3\times10^{-5}$ rad/s；new ARW $\sim5\times10^{-4}$ rad/s，bias instability $10^{-5}$–$10^{-6}$ rad/s；与 JIMS-80 stochastic structure closely matching | 论文明确 values illustrative，参数 fully tunable |
| DVL | Stationary DVL validation over 3 hours：zero-velocity time series 与 dead-reckoning drift | 平均速度：old $7.0\times10^{-6}$ m/s，new $2.8\times10^{-5}$ m/s；短时噪声 std $\approx0.02$ m/s；3 h drift：old $0.21$ m/h，new $0.56$ m/h | 新模型表现为 bias-driven、单调累积漂移 |
| 磁力计 | magnetometer-only tilt-compensated yaw estimator；3D AUV trajectory at 45° latitude | 简化固定参考模型产生 systematic yaw bias 与 heading-dependent oscillatory errors；提出模型 heading error bounded、centered near zero | 论文未报告具体角度数值 |
| Lift / Magnus | validated against ANSYS CFD simulations and experimental measurements obtained from a free-fall deep-sea lander；Fig. 7 up to 3000 m depth | 论文未报告定量误差指标 | 结果以轨迹与 yaw evolution 展示 |
| 土力学 | Fig. 8 Soil–vehicle interaction forces | 论文未报告标准 benchmark 指标 | 展示纵向 traction 先超阻力再稳态、横向对称 |
| 渲染 / 加载 | GLTF/GLB/OBJ 不同格式与 triangle count；Fig. 9 distortion 与 DeepSea 配置 | 论文称加载 in a matter of seconds；无精确数值 | 未报告 FPS、延迟、显存 |
| 端到端导航 / 感知 / RL | 全文未报告标准 benchmark 或端到端指标 | 论文未报告 | 本文定位为仿真基础设施，不是下游 SOTA 对比 |

## 6 · 能力与失败模式

### 能做

- **长航时 IMU 误差过程**：ARW、bias instability、bias random walk、Gauss–Markov colored noise、温度漂移、振动、量化与 range clipping。
- **DVL 真实漂移结构**：bottom-track 与 water-track、四波束 per-beam 输出、慢变 bias random walk；3 h 静止验证显示 old white-noise 模型会 artificial drift cancellation。
- **磁力计干扰**：WMM/IGRF 纬度相关地磁、hard-iron 偶极、soft-iron 线性矩阵；45° 纬度航向估计显示简化模型会产生系统 yaw bias。
- **面元水动力**：lift、Magnus、Coriolis、深度密度、压力压缩下的 added mass/added inertia；可在三角网格上处理部分浸没与空间变化流。
- **Bekker 土力学**：法向压力–沉陷、Mohr–Coulomb 剪切极限、法向阻尼；支持 seabed crawler 与 landing/resting 场景。
- **光学与内容管线**：GLTF/GLB 导入、OpenCV radial–tangential 畸变、rectilinear/fisheye/wide-angle、Jerlov water types 原生渲染、DeepSea ROS 图像链。

### 不能做 / 未覆盖

- **F1 传感器默认值迁移**：论文强调参数可调且 Allan 结果 illustrative；把默认参数当作目标传感器会错配长航时漂移。
- **F2 视觉链路解耦**：DeepSea 是 ROS 图像管线后处理，不反馈物理；论文未报告延迟/同步指标。
- **F3 面元水动力标定与网格依赖**：lift/Magnus 按面元累加，$C_M$ 隐含特征长度标定；换网格、尺度或未标定系数会改变侧向漂移与 yaw。
- **F4 土力学参数迁移**：Bekker 参数均质且静态；换底质需重标 $k_c,k_\phi,n,c,\phi$；论文未报告复杂土壤塑性/再压实记忆。
- **F5 环境与结构耦合**：无 full fluid–structure interaction；无 full environmental stochasticity；相机不模拟 housing/port refraction 与 full light propagation；无 full PBR。

### 隐含假设 (Hidden Assumptions)

- **H1**：传感器噪声/漂移参数可在目标规格下校准；默认参数不代表所有 MEMS 或 DVL；未建模跨传感器相关性。
- **H2**：环境流场由背景流 + 深度剪切组成；密度用线性 pycnocline ramp + 常 bulk modulus $K$；未覆盖时变湍流、内波等 full stochasticity。
- **H3**：硬铁为静态偶极、软铁为线性矩阵；WMM/IGRF 提供平滑地磁；未建模动态磁化/退磁或时变基础设施。
- **H4**：$C_L,C_M$ 按几何/标定常数使用，且面元累加足以代表体尺度效应；网格分辨率与尺度变化会进入结果。
- **H5**：地形为均质 Bekker 参数、静态压力–沉陷关系；接触阻尼保证耗散；未报告非均质底质与塑性记忆。
- **H6**：相机模型是 calibrated approximation；无 housing/glass/air 折射、无 full light propagation；DeepSea 只做图像级 radiometric 后处理。
- **H7**：real-time 兼容性是设计目标，不是本文量化结论；延迟/吞吐/硬件均未报告。

## 7 · 与相关工作对比

| 平台 | 物理 / 水动力 | IMU | DVL | 磁力计 | 深海光学 / 土力学 |
|---|---|---|---|---|---|
| Stonefish (Ours) | 面元水动力 + lift/Magnus/Coriolis + 深度密度/附加质量 | 物理 MEMS：scale/misalignment、bias RW、Gauss–Markov、温度、振动 | 4-beam、bottom/water-track、per-beam、bias RW | WMM/IGRF + hard/soft iron | DeepSea 渲染；Bekker 土力学；声称实时兼容（未量化） |
| HoloOcean | 游戏/GPU 视觉路线，深海水动力与长期传感支持有限 | 理想 IMU + 可配置 Gaussian noise 与 bias | 声学 DVL，带噪声与距离限制 | 固定全局参考向量 + 可选噪声；论文称无纬度变化与 hard/soft iron | 视觉丰富，偏浅水感知 |
| OceanSim | 物理启发渲染；车辆动力学/水动力/长期传感建模受限 | 无 | 4-beam Janus DVL、自适应更新率、beam dropouts、噪声 | 无 | GPU 渲染；有限传感器集合 |
| DAVE | ROS 集成水生仿真，环境交互与传感简化 | 无 | Gazebo DVL：真值速度 + Gaussian noise；高度由 4 RaySensors | 无 | 通用/浅水，深海效应有限 |
| MarineGym | 高性能 RL，训练效率优先 | 论文未报告 | 论文未报告 | 论文未报告 | 传感与环境细节让位于吞吐 |

**面试 Tip**：被问“为什么深海仿真不继续堆照片级渲染”时，先答“深海视觉是衰减/后向散射/低 SNR 问题，导航是 IMU 长漂移 + DVL 间歇观测问题；视觉真实感不能替代传感器误差过程和水动力/接触力”。再举本文三类证据：9 h JIMS-80 Allan deviation、3 h 静止 DVL 漂移、45° 纬度磁力计航向；最后主动补边界：无 full FSI、无 port refraction、实时性未量化。

## 8 · GitHub-validated pitfalls (atlas 联动, 2026-12-29)

论文全文未出现本方法 `github.com` repo 链接；唯一外部链接是 Khronos GLTF（`https://www.khronos.org/gltf/`），与本方法 repo 无关。因此无法按社区 issue 流写实；以下 3 条由 §6 的失败模式与方法约束推导，未经 issue 验证。

- **P1 · 默认 IMU/DVL 参数不是“JIMS-80 复刻”**：论文明确所有 noise/drift parameters fully parametrizable，且 Allan 对比中的 values illustrative。若把默认参数直接用于另一颗 MEMS 或另一台 DVL，bias RW 与 Gauss–Markov 相关时间不匹配，长航时位置漂移会被低估或高估（源自 §6 F1/H1）。
- **P2 · DeepSea 视觉增强与物理/传感器时钟解耦**：Stonefish 发布 RGB/Depth，DeepSea 在 ROS 图像管线中处理后 republish；论文未报告延迟/同步指标，且相机不模拟 housing/port refraction 与 light propagation。把增强图像当作与 IMU/DVL 严格同钟的“真实相机”，会引入时序与几何假设（源自 §6 F2/F5/H6）。
- **P3 · Lift/Magnus 结果依赖网格与系数标定**：论文把 $C_M$ 描述为 calibrated coefficient，并称其隐含 characteristic length scaling；力按 submerged mesh face 累加。换网格分辨率、车辆尺度或未重新标定 $C_L/C_M$，侧向漂移与 yaw 会变化；论文只给 ANSYS CFD 与 free-fall lander 验证，不给通用系数（源自 §6 F3/H4）。

---

[← Back to Navigation README](./README.md)
> **Status**：v0.1 · 基于 arXiv 全文 · 未在真机复现的数字标 `UNVERIFIED`

[//]: # "<!-- source: https://arxiv.org/abs/2608.26888 -->"
