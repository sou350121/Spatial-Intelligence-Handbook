<div align="center">

<img src="./assets/readme-cover.svg" alt="Spatial Intelligence Handbook — cross-embodiment spatial AI" width="100%">

[入门路线](#where-to-start) · [全书目录](#repository-map) · [论文地图](./reports/atlas/overview.md) · [每周进展](./reports/weekly/)

</div>

# 地图准，就能飞稳吗？

机械臂抓杯子前，可以先从几个角度拍照，再重建桌面。无人机穿过门框时，必须边飞边判断自己的位置和姿态。

**先读这篇**　[**VGGT 能替代无人机的 VIO 吗？**](./crossing/slam-vio-migration/vggt_vs_drone_vio.md)

文中的无人机方案用视觉惯性里程计（VIO）持续跟踪位姿，用 VGGT 定期重建周围环境。换成桌面抓取或水下导航，这样分工还合适吗？

- **选传感器**　[车载激光雷达能上无人机吗？](./crossing/sensor-stack-matrix/sensor_budget_matrix_v1.md) 对照量程、重量和功耗。
- **接入 VLA**　[看准了杯子，为什么还会抓偏？](./bridge-to-vla/feature-cloud-to-action.md) 核对点云与[动作策略](https://github.com/sou350121/VLA-Handbook)的坐标系和长度单位。
- **跟进研究**　[近期哪些方法收录得多？](./reports/atlas/overview.md#paradigm-drift-by-week) 先看 Atlas 的逐周统计，再读[周报](./reports/weekly/)里的争议。

<a id="where-to-start"></a>

## 从哪里开始

<details>
<summary><strong>按顺序读</strong> · 从重建到定位，约 30 分钟</summary>

**30 分钟建立框架** — 按依赖顺序,每篇回答上一篇读完后自然产生的问题:

1. [**3DGS family**](./foundations/3dgs-family/) `5 min` — 比较 3DGS 与 NeRF 的表示、重建和部署取舍。
2. [**VGGT — feed-forward 3D 的范式转移**](./foundations/feed-forward-3d/) `10 min` — 了解前馈几何路线如何与重建、SLAM 及空间表示配合。
3. [**VGGT 能替代 drone VIO 吗?**](./crossing/slam-vio-migration/vggt_vs_drone_vio.md) `10 min` — **本书代表作**。同一个问题在 manipulation / aerial / marine 上的答案完全不同:Jetson Orin 上 100ms 够不够、scale ambiguity 怎么和 IMU/GNSS 融合、比 VINS-Mono 强在哪、坑在哪。
4. [**sensor budget matrix**](./crossing/sensor-stack-matrix/) `5 min` — 一张矩阵看懂为何 manipulation 不用 LiDAR、drone 不用 RGBD、水下不用 RGB。

</details>

<details>
<summary><strong>按方向读</strong> · 六类读者的入门路线</summary>

**或者按角色选入口:**

| 你是 | 起点 |
|---|---|
| 跨 embodiment 转岗的算法工程师 | [`crossing/slam-vio-migration/`](./crossing/slam-vio-migration/vggt_vs_drone_vio.md) — 同源问题在不同 embodiment 的解空间为何差这么大 |
| 找下一个 paper idea 的研究者 | [`crossing/failure-modes-atlas/`](./crossing/failure-modes-atlas/) — 跨 embodiment failure mode 对比图就是 idea 来源 |
| 传感器 / 硬件团队 | [`foundations/sensor-physics/`](./foundations/sensor-physics/) `★ 独家轴` — 学界综述写不出的 SWaP-C 工程账 |
| 无人机 / aerial autonomy | [`embodiments/aerial/`](./embodiments/aerial/) — 维护者深度锚点,其他 embodiment 的 1.5–2× 深度 |
| 补 SE(3) / BA / 3D 数学基础 | [`foundations/spatial-math/`](./foundations/spatial-math/) — 所有 SLAM/VIO 的数学骨架 |
| 从 VLA 侧来,想接 3D 表示 | [`bridge-to-vla/`](./bridge-to-vla/) — feature cloud → action head 的两端契约 |

</details>

> 完整 6 场景分流见 [`ONBOARDING.md`](./ONBOARDING.md)。按 GitHub 各目录 README 浏览，或用仓库文件搜索定位主题。

<a id="the-atlas--a-map-not-a-list"></a>

## 用 Atlas 查论文

[打开论文地图](./reports/atlas/overview.md) · [查看逐周分布](./reports/atlas/overview.md#paradigm-drift-by-week) · [五轴分类](./cheat-sheet/ontology.md) · [原始记录](./reports/atlas/atlas.jsonl)

Atlas 按 problem / representation / sensor / paradigm / time 五轴组织论文记录。完整坐标和评级以 JSONL 为准；按时间比较时，应区分来源日期、历史补录及未标注项，不能把静态示意图当实时趋势。

## 持续更新与本地检索

[每周进展](./reports/weekly/) · [每日收录](./reports/spatial-daily/) · [按日期查报告](./reports/README.md#自动报告目录-report-archive)

找某篇论文时，可以用标题、模型名或 arXiv 编号搜索仓库，也可以在下载后的文件夹里全文检索。实际方法取舍仍需回到对应文章、论文与实验条件。

<details>
<summary>历史快照 · 2026-10-20 的统计口径与补录记录</summary>

## 2026-10-18 内容更新

- [历史论文补录](./reports/spatial-daily/2026-10-18.md)：补回 2026-10-04—10-17 来源日期范围内的 317 篇收录，补录时间与论文日期分开标记，不并入当周新增趋势。
- [CBF-guided diffusion 安全轨迹规划](./embodiments/aerial/obstacle-avoidance/safer_trajectory_planning_with_cbf_guided_diffusio_dissection.md)：本篇仅覆盖已核查的 v1，不将后续版本的结果混入。
- [报告归档](./reports/README.md) 与各目录 README 提供 GitHub 导航；根入口以本仓为准。

> 统计快照：2026-10-20。`foundations/` 为 153 篇（排除 README、overview 与 github_failure_atlas）；全仓有 133 个 `*_dissection.md` 文件。Atlas 的 3,665 条记录是坐标源条目数，包含不同评级，不等于精选深度文章数。

</details>

<a id="repository-map"></a>

## 全书目录

先查共用算法，再比较不同平台的约束。要解决具体部署问题，可直接进入对应的机器人平台目录。

<details>
<summary><b><code>foundations/</code></b> · 多个平台共用的基础方法 · <code>13 zones · 201 篇</code></summary>

3DGS / VGGT / Depth Foundation / 经典 SLAM 这些原语 —— 无论做 manipulation、aerial 还是 marine 最终都回到这里。学界按 "方法" 切,本书把所有 embodiment 共用的底层收齐一份,让上层不必重复造轮子。

| 入口 | 说明 |
|---|---|
| [`feed-forward-3d/`](./foundations/feed-forward-3d/) | VGGT 解构 — CVPR 2025 best,范式转移信号 |
| [`3dgs-family/`](./foundations/3dgs-family/) | 3DGS 与 NeRF 的表示及部署取舍 |
| [`depth-foundation/`](./foundations/depth-foundation/) | Depth Anything v2 — 相对 vs 度量深度的现场 trap |
| [`sensor-physics/`](./foundations/sensor-physics/) | `★` 独家轴 — 学界写不出的 SWaP-C 物理 |
| [`spatial-math/`](./foundations/spatial-math/) | SE(3) / BA / IMU preintegration 数学骨架 |

</details>

<details>
<summary><b><code>crossing/</code></b> · 在不同平台上比较同一个问题</summary>

把各 embodiment 的同类问题按适用条件横向对比。写入门槛极高:必须跨 ≥3 embodiment、每 embodiment 附论文来源、至少 1 个工程数字、文末必须有 Boundary 段。

| wedge | 一句话 |
|---|---|
| [`slam-vio-migration/`](./crossing/slam-vio-migration/vggt_vs_drone_vio.md) `★` | 桌面 → 户外 → 空中 → 水下 同源问题不同解 |
| [`sensor-stack-matrix/`](./crossing/sensor-stack-matrix/) | 各 embodiment 用什么 sensor、为什么、SWaP-C 对比 |
| [`scale-comparison/`](./crossing/scale-comparison/) | 1cm → 1000km,同一问题在不同尺度怎么变形 |
| [`representation-migration/`](./crossing/representation-migration/) | 3DGS / VGGT 在各 embodiment 的部署对比 |
| [`failure-modes-atlas/`](./crossing/failure-modes-atlas/) | 不同 embodiment 的空间失败方式总图 |

</details>

<details>
<summary><b><code>embodiments/</code></b> · 按机器人平台查找应用</summary>

同一类空间问题在不同 embodiment 上 scale / sensor / dynamics / failure mode 截然不同。`manipulation` · `humanoid-legged` · `ground-mobile` · `driving` · **`aerial` ★**(维护者深度锚点)· `marine`(视觉退化 contrasting case)。AR/VR 作为 `crossing/` 对比案例提及,不独立成 embodiment。

</details>

<details>
<summary><b>支撑目录</b> — bridge-to-vla · benchmarks · companies · deployment · cheat-sheet · reports</summary>

| 目录 | 内容 |
|---|---|
| [`bridge-to-vla/`](./bridge-to-vla/) | 3D 表示怎么接到 [VLA-Handbook](https://github.com/sou350121/VLA-Handbook) 的 action policy(两端契约) |
| [`benchmarks/`](./benchmarks/) | ScanNet++ / EuRoC / nuScenes / AQUALOC — 拆 *条件 + 失败模式 + 真机 gap*,不只是 leaderboard |
| [`companies/`](./companies/) | World Labs / Cosmos / Skydio / Wayve / Tesla — 谁的 stack 值得抄 |
| [`deployment/`](./deployment/) | hardware-selection · 多模态同步 · calibration · compute-budget · failure-modes |
| [`cheat-sheet/`](./cheat-sheet/) | timeline · representation 速查 · sensor budget matrix · [ontology v3.2](./cheat-sheet/ontology.md) |
| [`reports/`](./reports/) | [每日收录](./reports/spatial-daily/) · [每周进展](./reports/weekly/) · [论文地图](./reports/atlas/overview.md) |

</details>

<a id="照见-trilogy--三册一体"></a>

## 把感知、动作和生成连起来

同一篇论文，在这三本手册里有三个读法。本册看机器人如何感知环境，另外两册分别看如何采取动作和生成可控场景。

[感知与动作的接口](./bridge-to-vla/feature-cloud-to-action.md) · [VLA 手册](https://github.com/sou350121/VLA-Handbook) · [物理可控生成手册](https://github.com/sou350121/Physics-Controllable-Generation-Handbook)

<details>
<summary>对照三册的研究范围</summary>

| 册 | 角色 | 管什么 | 仓库 |
|---|---|---|---|
| VLA-Handbook | **action** | action policy(diffusion / flow / RL) | [github](https://github.com/sou350121/VLA-Handbook) |
| **Spatial-Handbook** *(本仓)* | **perception** | world representation(3DGS / VGGT / depth / sensor 物理) | [github](https://github.com/sou350121/Spatial-Intelligence-Handbook) |
| Physics-Gen-Handbook | **generation** | 物理可控生成(video WM / diff-sim / neural surrogate) | [github](https://github.com/sou350121/Physics-Controllable-Generation-Handbook) |

在 [VLA 接口目录](./bridge-to-vla/)查找跨册案例，或先读[分工与边界](./bridge-to-vla/overview.md)。

</details>

<a id="why-this-exists"></a>

## 为什么跨平台读论文

从厘米到公里、从地下到空中,桌面机械臂、无人机、自动驾驶、水下机器人都把物理空间变成可推理的表示。但
manipulation 圈的 SLAM 综述里没有 outdoor,AD 圈的 BEV 综述里没有 manipulation,drone 圈和水下圈几乎不读
对方的论文。**这本 handbook 聚焦同一类空间问题在不同 embodiment 下的表示、传感器与部署取舍。**

**A cross-embodiment spatial-AI handbook.**
SLAM, VIO, 3D reconstruction, sensor stacks and deployment traps — read side by side across
manipulation · aerial · driving · marine, on one shared 3DGS / VGGT / depth-foundation layer.

- **跨 embodiment 对照.** 把 manipulation / driving / aerial / marine 的同类问题放在 `crossing/` 比较，并明确条件和边界。
- **工程导向.** 深度文章按模板整理表示选型、关键超参、shape sanity-check 与部署陷阱；未复现或未验证的数字以正文标注为准。
- **持续维护.** 精选论文收录在每日归档或深度文章中。来源日期、版本和历史补录分别记录。

<a id="contributing"></a>

## 参与贡献

[CC BY 4.0](./LICENSE) · 欢迎通过 Issue 或 PR 补充论文解读、真机经验、传感器选型实测与跨平台对比。

- [`ONBOARDING.md`](./ONBOARDING.md) — 6 场景分流入口
- [`AGENTS.md`](./AGENTS.md) — dissection 模板 + 文档分层 + 自动 audit 规则
- [贡献指南](./CONTRIBUTING.md) · [维护者手册](./MAINTAINER.md) · [检查记录](https://github.com/sou350121/Spatial-Intelligence-Handbook/actions)
- 自动化工具请先阅读 [内容保护规则](./AGENTS.md) 与 [集成说明](./docs/pulsar-integration.md)。

<div align="center">
<br/>
<a href="./foundations/overview.md">Foundations</a> ·
<a href="./crossing/slam-vio-migration/vggt_vs_drone_vio.md">Crossing ★</a> ·
<a href="./reports/atlas/overview.md">Atlas</a> ·
<a href="./bridge-to-vla/">Bridge to VLA</a> ·
<a href="./ONBOARDING.md">Reading guide</a>
</div>
