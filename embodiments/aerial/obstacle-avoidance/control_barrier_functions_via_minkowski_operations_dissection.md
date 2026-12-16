[//]: # "<!-- ontology-5axis
problem: navigation
representation: n/a
sensor: n/a
paradigm: geometric
time: filter-streaming
ref: ../../cheat-sheet/ontology.md §5
-->"

# 基于 Minkowski 操作的精确有符号距离控制屏障函数：多面体间安全导航 (Exact Signed-Distance Control Barrier Functions via Minkowski Operations for Safe Navigation among Polytopes)

> **发布时间**：2026（arXiv:2608.02886，按 arXiv ID 推断）
> **论文 / 模型名**：SD-NCBF（Signed-Distance Nonsmooth Control Barrier Function）
> **核心定位**：把多面体机器人与多面体障碍之间的精确 SDF 及其 SE(2) 梯度，通过 Minkowski 差分空间中的伴随凸规划统一起来，做成可恢复碰撞的 NCBF 安全滤波器；相较平滑近似更不保守，相较精确几何但梯度近似的 MDF/SDF-CBF 给出闭式解析梯度。

多面体机器人在多面体障碍间导航时，球/椭球或 LSE 平滑会改变真实几何、带来保守性；而直接使用 GJK/EPA 或多面体 MDF/SDF 又会遇到隐式距离、不可微与梯度近似问题。本文在 Minkowski 差分空间 \(\mathcal&#123;M&#125;_&#123;\mathcal&#123;D&#125;&#125;\) 中用 dist-QP 与 depth-LP 两个伴随凸规划给出精确 SDF，并用敏感性分析推导出跨安全、接触、穿透三种情形的统一闭式梯度，进而合成 CLF-NCBF-QP。

## X-Ray 开场

这篇论文要解决的是：**多面体机器人与多面体障碍之间，如何用精确 SDF 构造可实时求解的 CBF，而不是用保守的平滑外形替代真实几何**。作者把 set-to-set 距离转成 \(\mathcal&#123;M&#125;_&#123;\mathcal&#123;D&#125;&#125;\) 空间中“原点到配置障碍 CO”的 point-to-set 距离，用 dist-QP 算安全分支、用 depth-LP 算穿透分支，再用 KKT 敏感性分析把两支统一成同一个 active-constraint 梯度公式。对 spatial AI / 机器人安全控制研究者而言，关键意义是：**精确几何 + 可微优化可以进入实时安全滤波器，而且精确旋转梯度会暴露出此前被近似梯度掩盖的 GKC 局部极小**。

## 📍 研究全景时间线

```text
CO / Minkowski sum / GJK / EPA
        │  把 set-to-set 碰撞转为 point-to-set containment
        ▼
经典 CBF / NCBF
        │  C^1 CBF；或 Filippov + 广义梯度处理非光滑
        ▼
平滑近似线：LSE / 多项式 / 椭球
        │  易接入 CBF，但改变真实几何，保守
        ▼
精确几何线：MDF-CBF / SDF-CBF
        │  保留几何，但梯度用下界或线性化
        ▼
本文前作 [24]：CO + SD-NCBF
        │  已有精确 SDF 思路；旋转梯度为近似
        ▼
本文：精确 SDF + 统一精确梯度 + SE(2) 闭式旋转梯度
        │  安全/接触/穿透统一；揭示 GKC local minimum
        ▼
局限：2D 旋转梯度闭式成立；3D 旋转敏感性未闭合；局部 QP 仍有死锁
```

本文位于“精确几何 CBF”这条支线的关键节点：它不是简单把 SDF 塞进 CBF，而是把 **距离、穿透深度、梯度、控制 QP** 放进同一个 \(\mathcal&#123;M&#125;_&#123;\mathcal&#123;D&#125;&#125;\) 计算管线里。局限也很明确：闭式旋转梯度依赖 2D CO 的边来源结构，3D 仅给出未来工作；CLF-NCBF-QP 仍是局部反应式方法。

## 1 · 核心架构 / 方法总览

### 1.1 系统/组件对比表

| 模块 | 输入 | 输出 | 训练 / 推理（在线） | 关键点 |
|---|---|---|---|---|
| CO 构造 | 机器人 H-rep \(\mathcal&#123;R&#125;(\bm&#123;x&#125;)\)、障碍 H-rep \(\mathcal&#123;O&#125;_j\) | 配置障碍 \(\mathcal&#123;O&#125;^c=\mathcal&#123;O&#125;\oplus(-\mathcal&#123;R&#125;)\) 的 H-rep \((\mathbf&#123;A&#125;^c,\mathbf&#123;b&#125;^c)\) | 无训练；在线 | 2D 凸多边形 CO 最多 \(\ell_r+\ell_o\) 条边，可在 \(O(\ell_r+\ell_o)\) 时间构造 |
| dist-QP | CO H-rep；原点 \(0\) | 最近点 \(\bm&#123;z&#125;^*\)、QP 乘子 \(\bm&#123;\lambda&#125;_&#123;\mathcal&#123;I&#125;&#125;^*\)、距离 \(\|\bm&#123;z&#125;^*\|_2\) | 无训练；在线 | 安全分支；若原点在 CO 内则平凡返回 \(\bm&#123;z&#125;^*=0\) |
| depth-LP | CO H-rep；原点 \(0\) | 穿透深度 \(s^*\)、LP 对偶 \(\nu_&#123;\mathcal&#123;I&#125;&#125;^*\)、witness point \(\bm&#123;z&#125;_i^*\) | 无训练；在线 | 穿透分支；\(|\mathcal&#123;I&#125;^&#123;\mathrm&#123;LP&#125;&#125;|>1\) 时 witness point 不唯一 |
| pseudo-QP 映射 | depth-LP 的 \((s^*,\nu_&#123;\mathcal&#123;I&#125;&#125;^*)\) | 伪 QP 乘子 \(\lambda_&#123;\mathcal&#123;I&#125;&#125;^*=2s^*\nu_&#123;\mathcal&#123;I&#125;&#125;^*\)、\(\bm&#123;z&#125;^*\) | 无训练；在线 | 把穿透分支对齐到 dist-QP 的 stationarity 形式 |
| 统一梯度 | \(\bm&#123;z&#125;^*\)、active CO constraints、\(\partial\mathbf&#123;A&#125;_&#123;\mathcal&#123;I&#125;&#125;^c/\partial\bm&#123;x&#125;\)、\(\partial\mathbf&#123;b&#125;_&#123;\mathcal&#123;I&#125;&#125;^c/\partial\bm&#123;x&#125;\) | \(\nabla h=(\partial h/\partial\bm&#123;p&#125;,\partial h/\partial\theta)\) | 无训练；在线 | 安全、接触、穿透统一；2D 旋转梯度闭式 |
| CLF-NCBF-QP | \(h_a\)、\(\nabla h_a\)、CLF \(V\)、控制约束 | \(\bm&#123;u&#125;^*(\bm&#123;x&#125;)\)、松弛变量 \(\delta\) | 无训练；在线 | 对 almost-active set \(\tilde&#123;\mathcal&#123;A&#125;&#125;(\bm&#123;x&#125;)\) 施加 NCBF 约束 |

### 1.2 关键机制

**⚡ Eureka Moment：** 把穿透深度写成 \(\mathcal&#123;M&#125;_&#123;\mathcal&#123;D&#125;&#125;\) 空间里的 point-depth LP，并用 pseudo-QP 乘子 \(\lambda_&#123;\mathcal&#123;I&#125;&#125;^*=2s^*\nu_&#123;\mathcal&#123;I&#125;&#125;^*\) 把穿透分支“伪装”成单 active dist-QP，于是安全、接触、穿透三种状态都能用同一个 active-constraint 梯度公式 \(\frac&#123;\partial h&#125;&#123;\partial \bm&#123;x&#125;&#125;=\frac&#123;(\bm&#123;\lambda&#125;_&#123;\mathcal&#123;I&#125;&#125;^*)^\top&#125;&#123;2\|\bm&#123;z&#125;^*\|_2&#125;(\frac&#123;\partial\mathbf&#123;A&#125;_&#123;\mathcal&#123;I&#125;&#125;^c&#125;&#123;\partial\bm&#123;x&#125;&#125;\bm&#123;z&#125;^*-\frac&#123;\partial\mathbf&#123;b&#125;_&#123;\mathcal&#123;I&#125;&#125;^c&#125;&#123;\partial\bm&#123;x&#125;&#125;)\) 计算。

第二个关键洞见是：**精确旋转梯度不是装饰项**。之前 [24] 用近似旋转敏感性，低估了旋转效应，反而把 GKC 局部极小掩盖了；本文的精确 \(\partial h/\partial\theta\) 才把它暴露出来。

### 1.3 信息流 ASCII 图

```text
机器人 H-rep R(x)      障碍 H-rep O_j
        \                  /
         ▼                ▼
      CO: O_j^c = O_j ⊕ (-R(x))    （在 M_D-space 中，机器人缩为原点）
                 │
        ┌────────┴────────┐
        ▼                 ▼
   dist-QP (安全)     depth-LP (穿透/接触)
   min ||z||^2         max s
   A^c z <= b^c        ||a_i^c|| s <= b_i^c
        │                 │
        │                 ▼
        │          witness z* + pseudo-QP λ*
        └────────┬────────┘
                 ▼
     统一 active-constraint 梯度
     ∂h/∂x = λ_I^T/(2||z*||) (∂A_I^c/∂x z* - ∂b_I^c/∂x)
                 │
                 ▼
        almost-active set A~(x)
                 │
                 ▼
   CLF-NCBF-QP: min u^T H u + p δ^2
   s.t. CLF ≤ δ,  L_f h_a + L_g h_a u ≥ -γ h_a + ε
                 │
                 ▼
              u*(x)
```

## 2 · 数学核心

**📌 Napkin Formula：**

\[
\mathrm&#123;sd&#125;(\mathcal&#123;R&#125;,\mathcal&#123;O&#125;)
=\mathrm&#123;sd&#125;(\bm&#123;0&#125;,\mathcal&#123;O&#125;^&#123;c&#125;)
=\begin&#123;cases&#125;
+\|\bm&#123;z&#125;^*\|_2,& \bm&#123;0&#125;\notin\mathcal&#123;O&#125;^&#123;c&#125;\\
-\|\bm&#123;z&#125;^*\|_2,& \bm&#123;0&#125;\in\mathcal&#123;O&#125;^&#123;c&#125;
\end&#123;cases&#125;,
\qquad
h(\bm&#123;x&#125;)=\mathrm&#123;sd&#125;(\bm&#123;0&#125;,\mathcal&#123;O&#125;^c(\bm&#123;x&#125;))-d_&#123;\mathrm&#123;safe&#125;&#125;
\]

直觉：**在 \(\mathcal&#123;M&#125;_&#123;\mathcal&#123;D&#125;&#125;\) 空间里，机器人是一个点，障碍被膨胀成 CO；SDF 就是原点到 CO 边界的带符号欧氏投影长度。**

### 2.1 目标

要为一个控制仿射系统

\[
\dot&#123;\bm&#123;x&#125;&#125;=f(\bm&#123;x&#125;)+g(\bm&#123;x&#125;)\bm&#123;u&#125;
\]

构造安全集 \(C=\&#123;\bm&#123;x&#125;\mid h(\bm&#123;x&#125;)\ge 0\&#125;\)，其中 \(h\) 是精确 SDF 减去安全裕度 \(d_&#123;\mathrm&#123;safe&#125;&#125;\)。由于多面体 SDF 只在几乎所有点可微，不能直接用经典 \(C^1\) CBF，要用 nonsmooth CBF 与广义梯度。

### 2.2 两个伴随凸规划

**安全分支：dist-QP**

\[
\min_&#123;\bm&#123;z&#125;&#125;\ \|\bm&#123;z&#125;\|_2^2
\quad \mathrm&#123;s.t.&#125;\quad \mathbf&#123;A&#125;^&#123;c&#125;(\bm&#123;x&#125;)\bm&#123;z&#125;\le \mathbf&#123;b&#125;^&#123;c&#125;(\bm&#123;x&#125;)
\]

最优解 \(\bm&#123;z&#125;^*\) 是原点到 CO 的欧氏投影；若不相交，\(\bm&#123;z&#125;^*\in\mathrm&#123;bd&#125;(\mathcal&#123;O&#125;^c)\)，且 \(\mathrm&#123;dist&#125;=\|\bm&#123;z&#125;^*\|_2\)。

**穿透分支：depth-LP**

\[
\max_&#123;s\in\mathbb&#123;R&#125;^+&#125;\ s
\quad \mathrm&#123;s.t.&#125;\quad
\|\mathbf&#123;a&#125;^&#123;c&#125;_i(\bm&#123;x&#125;)\|_2 s\le b^&#123;c&#125;_i(\bm&#123;x&#125;),\quad i=1,\ldots,\ell_c
\]

其闭式最优值为 \(s^*=\min_i b_i^c/\|\mathbf&#123;a&#125;_i^c\|_2\)，即原点到 CO 最近超平面的距离。若 active set 只有一个约束，可恢复 witness point：

\[
\bm&#123;z&#125;^*_i=\mathrm&#123;proj&#125;_&#123;\mathcal&#123;H&#125;_i&#125;(\bm&#123;0&#125;)
=\frac&#123;b_i^c&#125;&#123;\|\mathbf&#123;a&#125;_i^c\|_2^2&#125;(\mathbf&#123;a&#125;_i^c)^\top
\]

### 2.3 统一梯度

对安全分支的 dist-QP，值函数敏感性给出

\[
\frac&#123;\partial h&#125;&#123;\partial \bm&#123;x&#125;&#125;
=\frac&#123;(\bm&#123;\lambda&#125;_&#123;\mathcal&#123;I&#125;&#125;^*)^\top&#125;&#123;2\|\bm&#123;z&#125;^*\|_2&#125;
\left(
\frac&#123;\partial\mathbf&#123;A&#125;_&#123;\mathcal&#123;I&#125;&#125;^c&#125;&#123;\partial\bm&#123;x&#125;&#125;\bm&#123;z&#125;^*
-\frac&#123;\partial\mathbf&#123;b&#125;_&#123;\mathcal&#123;I&#125;&#125;^c&#125;&#123;\partial\bm&#123;x&#125;&#125;
\right)
\]

其中 \(\mathcal&#123;I&#125;\) 是 active constraint set，\(\bm&#123;\lambda&#125;_&#123;\mathcal&#123;I&#125;&#125;^*\) 在安全情况是 QP 对偶乘子，在穿透情况是 LP-induced pseudo-QP 乘子 \(\lambda_&#123;\mathcal&#123;I&#125;&#125;^*=2s^*\nu_&#123;\mathcal&#123;I&#125;&#125;^*\)。

**变量说明：**
- \(\bm&#123;z&#125;^*\)：原点到 CO 的 witness point / 投影点，或穿透分支恢复出的 witness point；
- \(\bm&#123;\lambda&#125;_&#123;\mathcal&#123;I&#125;&#125;^*\)：统一 active multiplier；
- \(\mathbf&#123;A&#125;_&#123;\mathcal&#123;I&#125;&#125;^c,\mathbf&#123;b&#125;_&#123;\mathcal&#123;I&#125;&#125;^c\)：CO 的 active 约束；
- \(\partial \mathbf&#123;A&#125;_&#123;\mathcal&#123;I&#125;&#125;^c/\partial \bm&#123;x&#125;\)：active CO 边如何随机器人状态变化。

**直觉：** SDF 的导数不是对 \(\bm&#123;z&#125;^*\) 求导本身，而是“**active 边界随状态移动的速度**”在法向上的投影；pseudo-QP 的作用就是让穿透分支也长得像安全分支的 KKT 结构。

### 2.4 空间与旋转梯度

对纯平移：

\[
\frac&#123;\partial h&#125;&#123;\partial \bm&#123;p&#125;&#125;=
\begin&#123;cases&#125;
-\mathrm&#123;sgn&#125;(\mathrm&#123;sd&#125;(\mathcal&#123;R&#125;,\mathcal&#123;O&#125;))\dfrac&#123;(\bm&#123;z&#125;^*)^\top&#125;&#123;\|\bm&#123;z&#125;^*\|_2&#125;,&\bm&#123;z&#125;^*\neq 0\\[4pt]
\dfrac&#123;\mathbf&#123;a&#125;_&#123;\mathcal&#123;I&#125;&#125;^c&#125;&#123;\|\mathbf&#123;a&#125;_&#123;\mathcal&#123;I&#125;&#125;^c\|_2&#125;,&\bm&#123;z&#125;^*=0
\end&#123;cases&#125;
\]

两种情况下都有 \(\|\partial h/\partial\bm&#123;p&#125;\|_2=1\)，符合欧氏 SDF 的 eikonal 性质。

对 2D 旋转：

\[
\frac&#123;\partial h&#125;&#123;\partial \theta&#125;
=\frac&#123;\partial h&#125;&#123;\partial \bm&#123;p&#125;&#125;\bm&#123;\ell&#125;^&#123;\perp&#125;,
\qquad
\bm&#123;\ell&#125;=\mathbf&#123;r&#125;^*-\bm&#123;p&#125;
\]

其中 \(\mathbf&#123;r&#125;^*\) 是机器人上的 witness point，\(\bm&#123;q&#125;^&#123;\perp&#125;=(-q_2,q_1)\)。这个式子依赖 2D CO 边来源：机器人 sourced edge 随旋转转动，障碍 sourced edge 只被机器人 witness vector 平移。

## 3 · 带数字走一遍

以下为**玩具设定**，不是论文实验数字，用来说明 dist-QP / depth-LP / 统一梯度。

设机器人是边长 1 的正方形，机身局部坐标

\[
\mathcal&#123;R&#125;_0=[-0.5,0.5]\times[-0.5,0.5]
\]

障碍是

\[
\mathcal&#123;O&#125;=[2,3]\times[-1,1]
\]

先令机器人位置 \(\bm&#123;p&#125;=(0,0)\)，不发生旋转。其反射仍为正方形，因此 CO 为

\[
\mathcal&#123;O&#125;^c=\mathcal&#123;O&#125;\oplus(-\mathcal&#123;R&#125;_0)
=[1.5,3.5]\times[-1.5,1.5]
\]

H-rep 可写为

\[
x\le 3.5,\quad -x\le -1.5,\quad y\le 1.5,\quad -y\le 1.5
\]

原点在 CO 外。最近点是左边界与 \(y=0\) 的交点：

\[
\bm&#123;z&#125;^*=(1.5,0),\qquad \|\bm&#123;z&#125;^*\|_2=1.5
\]

对应 active constraint 为 \(-x\le -1.5\)，即 \(\mathbf&#123;a&#125;=(-1,0), b=-1.5\)。于是

\[
\mathrm&#123;sd&#125;=+\|\bm&#123;z&#125;^*\|_2=1.5
\]

若 \(d_&#123;\mathrm&#123;safe&#125;&#125;=0\)，则 \(h=1.5>0\)。

现在把机器人推到 \(\bm&#123;p&#125;=(2,0)\)，两集合相交。此时

\[
\mathcal&#123;O&#125;^c=[-0.5,1.5]\times[-1.5,1.5]
\]

原点在 CO 内。四条边到原点的距离分别为 \(0.5,1.5,1.5,1.5\)，故

\[
s^*=0.5,\qquad \mathrm&#123;sd&#125;=-0.5
\]

最近边是 \(-x\le 0.5\)，其 witness point 为

\[
\bm&#123;z&#125;^*=s^*\frac&#123;\mathbf&#123;a&#125;^\top&#125;&#123;\|\mathbf&#123;a&#125;\|_2&#125;
=0.5\cdot(-1,0)=(-0.5,0)
\]

于是

\[
\|\bm&#123;z&#125;^*\|_2=0.5,\qquad h=-0.5
\]

这就是穿透情形：\(h&lt;0\)，但仍可微，仍可用统一公式给梯度。

对纯平移，\(\partial\mathbf&#123;A&#125;_&#123;\mathcal&#123;I&#125;&#125;^c/\partial\bm&#123;p&#125;=0\)，\(\partial\mathbf&#123;b&#125;_&#123;\mathcal&#123;I&#125;&#125;^c/\partial\bm&#123;p&#125;=-\mathbf&#123;A&#125;_&#123;\mathcal&#123;I&#125;&#125;^c\)。代入统一梯度式可得安全与穿透两种情形都返回

\[
\frac&#123;\partial h&#125;&#123;\partial\bm&#123;p&#125;&#125;=(-1,0)
\]

直觉：机器人向右平移会靠近障碍（安全时）或加深穿透（穿透时），所以 \(h\) 对 \(p_x\) 的梯度是负的。接触边界 \(\bm&#123;z&#125;^*=0\) 处，由 Theorem 4 的极限式也给出同一个方向：

\[
\frac&#123;\partial h&#125;&#123;\partial\bm&#123;x&#125;&#125;
=-\frac&#123;1&#125;&#123;\|\mathbf&#123;a&#125;_&#123;\mathcal&#123;I&#125;&#125;^c\|_2&#125;\frac&#123;\partial b_&#123;\mathcal&#123;I&#125;&#125;^c&#125;&#123;\partial\bm&#123;x&#125;&#125;
\]

这就是“安全—接触—穿透统一梯度”的最小数值演示。

## 4 · 工程视角

| 项目 | 论文报告内容 | 说明 |
|---|---|---|
| 仿真环境 | MATLAB；`quadprog` 解 dist-QP 与 CLF-NCBF-QP；`linprog` 解 depth-LP；`ode45` 积分 | 全部为数值仿真，不是真机实验 |
| 控制频率 | 200 Hz | 按频率换算控制周期约 5 ms；但论文未报告单步求解耗时 |
| 计算平台 | Intel i7-8700 6-core 3.2 GHz CPU，32 GB RAM | 这是实验机器配置，不是方法最低要求 |
| 延迟 / FPS / 吞吐 | 论文未报告 | 只给出与 [13] 的相对关系：其 runtime 几乎为本文的一半 |
| VRAM / 内存占用 | 论文未报告 | 只报告了实验机 32 GB RAM |
| 每步求解次数 | 每个障碍先解一次 dist-QP 或 depth-LP 得 \(h\)，再解一次 CLF-NCBF-QP；多障碍按 pairwise 约束 | 论文未报告固定 QP 迭代次数 |
| 纯平移 CO 优化 | 论文指出纯平移时 CO 可按位置参数化并只构造一次，但实现未利用该性质 | 因此 runtime 仍有工程优化空间 |
| 2D/3D | 闭式 SE(2) 旋转梯度在 2D 成立；3D 旋转敏感性未直接推广 | 3D 中非平行边对可产生继承自两集合之外法向的新 CO 面 |

**Trade-off：**
- **安全性 vs 保守性**：平滑近似（如 LSE）计算便宜，但改变几何；本文精确 SDF 更不保守，但每步要解凸规划。
- **精确梯度 vs 在线成本**：闭式梯度避免了 KKT 矩阵求逆，但需要维护 active set、almost-active set 和 CO 边来源。
- **局部安全 vs 全局规划**：CLF-NCBF-QP 是实时安全滤波/补丁，不是全局路径规划器；多障碍下仍需处理局部极小和不可行性。
- **采样保持**：控制按 \(\Delta t\) 分段常值，状态在每段起点固定；论文明确提醒 inter-sampling effects 可能导致不可行。

## 5 · 数据与评测

本文**没有数据集 / benchmark**，全部是 MATLAB 数值仿真案例。评测设置如下（数字逐字取自全文）：

| 案例 | 设置 | 对比 / 结果 |
|---|---|---|
| VII-A 单积分器 / 纯平移 | diamond-shaped robot；\(\bm&#123;x&#125;=[x,y]^\top,\ \dot&#123;\bm&#123;x&#125;&#125;=\bm&#123;u&#125;\)；\(\bm&#123;x&#125;(0)=(1,7)\)，\(\bm&#123;x&#125;_g=(7,1)\)；\(u_&#123;\max&#125;=-u_&#123;\min&#125;=5\) m/s；\(d_&#123;\mathrm&#123;safe&#125;&#125;=0,\ p=8,\ \kappa=2,\ \gamma=5,\ \epsilon=0\) | 与 [13]（LSE 欠近似 SDF 的 CBF）比较；本文轨迹更紧、更不保守；[13] runtime 几乎为本文一半，但 buffer 不足时在 \(t=0.88\) 轻微擦碰障碍 |
| VII-B1 单障碍 unicycle | rectangular robot；\(\bm&#123;x&#125;_0=(-2.5,3.75,\pi/9)\)，\(\bm&#123;x&#125;_g=(10,10)\)；\(u_&#123;1,\max&#125;=-u_&#123;1,\min&#125;=10\) m/s，\(u_&#123;2,\max&#125;=-u_&#123;2,\min&#125;=\pi/2\) rad/s；\(d_&#123;\mathrm&#123;safe&#125;&#125;=0,\ p=1,\ \kappa=1.5,\ \gamma=5,\ \epsilon=0\) | 与 [18] 的 duality-MDF-CBF 比较；4-gon 与 6-gon 障碍下本文更快、轨迹更紧；6-gon 情形 [18] 更易不可行 |
| VII-B2 不安全初值恢复 | \(\bm&#123;x&#125;_0=(-3.75,2.55,\pi/5)\)，\(\bm&#123;x&#125;_g=(8,10)\)；\(u_&#123;1,\max&#125;=-u_&#123;1,\min&#125;=10\) m/s，\(u_&#123;2,\max&#125;=-u_&#123;2,\min&#125;=\pi\) rad/s；\(d_&#123;\mathrm&#123;safe&#125;&#125;=0,\ p=10,\ \kappa=2,\ \gamma=1,\ \epsilon=0.2\) | 机器人初始在碰撞中；先禁用 CLF 优先恢复；到 \(t=2.5\) 成功解除碰撞，\(h\) 从负变正 |
| VII-B3 maze-like 环境 | 5 个凸多边形障碍；\(\bm&#123;x&#125;_0=(1,1,\pi/12)\)，\(\bm&#123;x&#125;_g=(10,10.3)\)；\(p=8,\ \kappa=2,\ \gamma=10,\ \epsilon=0\) | 逐个障碍施加 \(h_j\) 约束；窄通道通过；所有 \(h_j\) 保持为正 |

**评测条件说明：**
- 所有案例均无可视/激光等感知模型；障碍信息假定可直接获得。
- 论文未报告汇总成功率、平均跟踪误差、平均求解时间等统计指标；结果主要通过轨迹、控制输入曲线、\(h(t)\) 曲线和可行性展示。
- 比较对象按论文参考文献： [13] 为 Molnar 的 LSE 欠近似 SDF-CBF；[18] 为 Thirugnanam et al. 的 duality-MDF-CBF。

## 6 · 能力与失败模式

### 6.1 能做

- **精确多面体 SDF**：对凸多面体机器人与凸多面体障碍，在 \(\mathcal&#123;M&#125;_&#123;\mathcal&#123;D&#125;&#125;\) 空间用 dist-QP 与 depth-LP 计算精确有符号距离。
- **安全/接触/穿透统一梯度**：通过 pseudo-QP 映射把 depth-LP 的 LP 对偶转成 QP 形式，得到同一个 active-constraint 梯度式。
- **非保守机动**：相比 LSE 欠近似和 MDF 梯度下界，轨迹更紧，能利用更窄通道。
- **碰撞恢复**：因为使用 SDF 而不是只用 MDF，初始在障碍内部时仍可计算 \(h&lt;0\) 与梯度，配合 \(\epsilon>0\) 可从 unsafe set 恢复。
- **多障碍安全**：对每个障碍逐一施加 NCBF 约束；maze 案例中 5 个障碍同时约束。
- **识别 GKC 局部极小**：精确旋转梯度揭示了由机器人几何与非完整运动学耦合导致的局部极小，并给出 susceptible 条件：\(\beta(\bm&#123;n&#125;_&#123;\mathcal&#123;R&#125;&#125;)&lt;\pi/2\) 且 \(\bm&#123;n&#125;_&#123;\mathcal&#123;R&#125;&#125;^\top\bm&#123;n&#125;_&#123;\mathcal&#123;O&#125;&#125;&lt;0\)。

### 6.2 不能做 / 失败模式

- **骨架与临界角不可微**：当原点落在 CO 的 skeleton \(\mathcal&#123;S&#125;(\mathcal&#123;O&#125;^c)\) 上，\(\bm&#123;x&#125;\in\mathcal&#123;X&#125;_&#123;\mathcal&#123;S&#125;&#125;\)，witness point 不唯一；当机器人边与障碍边平行，\(\theta\in\Theta^*\)，CO 边来源切换。此时 SDF 可能不可微，需用广义梯度。
- **critical point 可阻断纯平移恢复**：若广义梯度集合包含 \(0\)，即 \(\bm&#123;0&#125;\in\partial_&#123;\bm&#123;p&#125;&#125;\Phi\)，则没有局部方向能证明 \(\Phi\) 增加，安全恢复可能被阻塞。
- **GKC local minimum**：对 acute \(\beta&lt;\pi/2\) 的机器人形状，当旋转梯度把机器人驱向 parallel-edge configuration 时，heading 可能被锁向障碍；若此时 heading 指向障碍，机器人继续平移并向障碍内挤压，最终在边界上停滞。论文 Fig. 8(a) 的 acute case 展示了这种陷阱；orthogonal 与 obtuse 形状则因平行对齐后 heading 切向或远离障碍而避免。
- **超参数 \(\gamma\) 会诱发/改变 GKC 旋转**：\(\gamma\) 较小时 NCBF 在更远的安全距离就激活，机器人可能先做出“朝障碍方向转”的反直觉避障动作；\(\gamma\) 较大时激活延迟，避免不必要旋转。论文 Fig. 9 展示同一设置下轨迹显著不同。
- **局部 QP 的固有限制**：CLF-NCBF-QP 是局部反应式的；即使点质量机器人也可能在障碍边界附近死锁。精确几何只会增加陷阱类型，不能替代全局规划器。
- **采样间不可行性**：论文明确指出 improper parameters 会造成 inter-sampling effects 导致的 infeasibility。
- **3D 旋转梯度未闭合**：Proposition 3 的推导依赖 2D M-sum 边来源结构；3D 中非平行边对可以生成新 CO 面，其法向不继承自任一集合，因此不能直接把 \(\partial h/\partial\theta=\partial h/\partial\bm&#123;p&#125;\,\bm&#123;\ell&#125;^&#123;\perp&#125;\) 用到 3D。
- **非凸集合需分解**：论文假设机器人和障碍为凸多面体；非凸但不是 fractal 的集合需要凸分解后 pairwise 评估 Lemma 1，工程上会带来组合复杂度。

### 隐含假设 (Hidden Assumptions)

1. **凸性假设**：机器人与每个障碍都是紧凸多面体，且内部非空；CO 也是凸多面体。
2. **静态已知障碍**：障碍是静态的，信息对机器人可获得；没有建模感知噪声、延迟或未知障碍。
3. **H-rep 最小且光滑**：所有多面体 H-rep 都是 minimal；\(\mathcal&#123;R&#125;(\bm&#123;x&#125;)\) 的 H-rep 对 \(\bm&#123;x&#125;\) 为 \(C^1\)；CO 的 H-rep 对几乎所有 \(\bm&#123;x&#125;\) 连续可微。
4. **正则性假设**：dist-QP / depth-LP 在几乎所有 \(\bm&#123;x&#125;\) 上满足 LICQ 与 strict complementarity；因此 active set 大小满足 \(1\le|\mathcal&#123;I&#125;|\le d\)。局部梯度公式还要求 active set 在邻域内不变。
5. **无退化/退化可接受**：平行边合并会使 CO H-rep 少于 \(\ell_r+\ell_o\) 行，这些是零测集；论文用广义梯度处理，但并未给出通用离散实现中的完整退化枚举策略。
6. **安全恢复条件**：\(\epsilon>0\) 的有限时间恢复依赖 QP 持续可行，且不遇到 unsafe critical point；若遇到 critical point，恢复保证不成立。
7. **2D 闭式旋转**：Proposition 3 及 GKC 几何条件均在 2D polygon / SE(2) 下成立；3D 旋转敏感性是未来工作。
8. **单一机器人**：框架按单机器人 + 多静态障碍给出；多机器人交互是未来工作。
9. **模型精确可信**：安全保证依赖控制仿射模型 \(f,g\) 的准确性；没有鲁棒性/扰动建模。
10. **实时性通过仿真验证**：论文没有真机实验，也没有报告单步求解时延；200 Hz 是仿真循环率，不等于嵌入式部署保证。

## 7 · 与相关工作对比

| 方法线 | 代表 | 度量 | 几何是否精确 | 梯度是否精确闭式 | 定义空间 | 碰撞恢复展示 | 主要限制 |
|---|---|---|---|---|---|---|---|
| 平滑近似 | Peng et al. [12] | MDF | × | √ | \(\mathcal&#123;W&#125;\)-space | × | 多边形被平滑，改变几何 |
| 平滑近似 | Wu et al. [15] | SDF | × | √ | \(\mathcal&#123;M&#125;_&#123;\mathcal&#123;D&#125;&#125;\)-space | × | LSE-smoothed lower bound，保守 |
| 平滑近似 | Molnar [13] | SDF | × | √ | \(\mathcal&#123;W&#125;\)-space | × | 欠近似；参数敏感，可能擦碰 |
| 平滑近似 | Usevitch & Sahleen [14] | MDF | × | × | \(\mathcal&#123;W&#125;\)-space | × | 隐式/非精确梯度 |
| 缩放因子 | Dai & Wei et al. [22,16] | Scaling factor | × | × | \(\mathcal&#123;W&#125;\)-space | × | 几何不精确 |
| 精确几何 + 近似梯度 | Thirugnanam et al. [18,21] | MDF | √ | ×（lower bound） | \(\mathcal&#123;W&#125;\)-space | × | 弱凸集合只能用梯度下界 |
| 精确几何 + 近似梯度 | Singletary et al. [20] | SDF | √ | ×（linearization） | \(\mathcal&#123;W&#125;\)-space | × | CBF 梯度线性化 |
| 本文 | SD-NCBF | SDF | √ | √ | \(\mathcal&#123;M&#125;_&#123;\mathcal&#123;D&#125;&#125;\)-space | √ | 2D 旋转闭式；3D 未闭合；局部 QP 仍有死锁 |

论文 Table I 的核心结论是：**Ours 是表中唯一同时满足 exact geometry、exact analytical gradient、\(\mathcal&#123;M&#125;_&#123;\mathcal&#123;D&#125;&#125;\)-space，并实际演示 collision recovery 的方法**；其 SDF 是 implicit（通过凸规划定义），但梯度是闭式解析的。

**面试 Tip：** 如果被问“为什么不直接用 LSE 平滑或 GJK/EPA？”可以答：LSE/多项式平滑会改变真实几何并引入保守性，且边界平滑也不能全局解决 SDF 在 skeleton 上的非光滑；GJK/EPA 能在 \(\mathcal&#123;W&#125;\) 空间算精确距离/穿透，但安全与穿透缺乏统一凸规划梯度结构。本文在 \(\mathcal&#123;M&#125;_&#123;\mathcal&#123;D&#125;&#125;\) 空间把 dist-QP 与 depth-LP 做成 companion programs，再用 sensitivity analysis 得到统一个 active-constraint 梯度，代价是每步要解小凸规划并维护 active set；换来的是精确几何、闭式 SE(2) 梯度、可恢复碰撞，以及能识别 GKC 局部极小。

## 8 · GitHub-validated pitfalls (atlas 联动, 2026-12-16)

截至 **2026-12-16**，论文全文只给出视频链接 `https://youtu.be/D0zVswzyxaE`，**未出现 github.com 链接**；因此无法核验官方 repo、commit 或社区 issue 流。以下 pitfall 由 §6 失败模式 + 本文方法约束推导，**未经 issue 验证**。

1. **只取单个 active constraint 会漏掉广义梯度的其余分支**  
   机制链：§6 指出 \(\bm&#123;x&#125;\in\mathcal&#123;X&#125;_&#123;\mathcal&#123;S&#125;&#125;\) 时 depth-LP 有多个 active constraints，\(\theta\in\Theta^*\) 时旋转敏感性有多个极限分支；方法约束 Corollary 2 / Remark 7 要求对 almost-active set \(\tilde&#123;\mathcal&#123;A&#125;&#125;(\bm&#123;x&#125;)\) 中每个 \(a\) 都施加 \(L_f h_a+L_g h_a\bm&#123;u&#125;\ge-\gamma h_a+\epsilon\)。若实现只取 argmin 的那一条 CO 边，就会漏掉另一个分支的法向约束；在骨架或平行边临界角附近，QP 可能选出只满足一个分支的控制，从而违反另一个分支的 NCBF 条件，表现为安全边界抖动、约束切换时不可行，或在恢复过程中重新进入碰撞。

2. **穿透分支的 witness point 不唯一时，单约束 pseudo-QP 映射失效**  
   机制链：§6 指出 \(|\mathcal&#123;I&#125;^&#123;\mathrm&#123;LP&#125;&#125;|>1\) 时 \(s^*\) 唯一但 witness point \(\bm&#123;z&#125;^*_i\) 不唯一；而 Lemma 5 的伪乘子 \(\lambda_&#123;\mathcal&#123;I&#125;&#125;^*=2s^*\nu_&#123;\mathcal&#123;I&#125;&#125;^*\) 是在单 active constraint 下构造的。若在骨架附近直接任取一个 active 边并套用 (30)/(36)，得到的并不是广义梯度凸包中的正确分支，旋转梯度可能符号错误；后果是 GKC 临界构型附近会把机器人往错误方向转，或在本应被 critical point 阻塞的恢复情形中误判“仍可恢复”。

3. **把 2D 闭式旋转梯度直接移植到 3D / 任意 CO 面**  
   机制链：§6 与 Remark 6 明确指出 Proposition 3 依赖 2D M-sum 的“CO 边来自机器人边或障碍边”这一性质；3D 中非平行边对会产生既不继承机器人边也不继承障碍边法向的新 CO 面。若工程实现仍用 \(\partial h/\partial\theta=\partial h/\partial\bm&#123;p&#125;\,\bm&#123;\ell&#125;^&#123;\perp&#125;\) 并假设每个 active CO face 都能追溯到单一机器人或障碍特征，则在 3D 或非 2D 边界结构上会错误计算旋转/姿态敏感性，导致 CBF 约束方向错误；该问题需要完整的 3D active feature 来源分析与新的敏感性公式，论文将其留作未来工作。

---

[← Back to navigation README](./README.md)

> **Status**：v0.1 · 基于 arXiv 全文 · 未在真机复现的数字标 `UNVERIFIED`；本文实验均为 MATLAB 数值仿真，未报告的单步延迟、VRAM、吞吐等已写「论文未报告」。

[//]: # "<!-- source: https://arxiv.org/abs/2608.02886 -->"
