# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 5444 papers · 2026-07-08 → 2026-12-09 · ⚡ 410 · 🔧 3613 · 📖 1421

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  ██████·················· 350
learned                    ███████████████████····· 1175
hybrid                     ████████████············ 766
generative                 ██████·················· 370
3R-SLAM-hybrid             ························ 16
VLA                        ████████████████████████ 1519
world-model-as-policy      █████████··············· 567
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W43 | W44 | W45 | W46 | W47 | W48 | W49 | W50 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 18 | 24 | 23 | 14 | 19 | 18 | 12 | 8 |
| learned | 84 | 76 | 67 | 43 | 54 | 51 | 58 | 46 |
| hybrid | 60 | 30 | 39 | 32 | 21 | 40 | 36 | 34 |
| generative | 24 | 8 | 14 | 20 | 24 | 20 | 27 | 16 |
| 3R-SLAM-hybrid | · | · | · | · | · | 1 | 1 | · |
| VLA | 111 | 82 | 75 | 54 | 84 | 76 | 90 | 63 |
| world-model-as-policy | 34 | 23 | 29 | 13 | 34 | 41 | 29 | 24 |
| **total** | **331** | **243** | **247** | **176** | **236** | **247** | **253** | **191** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 696
fixed-lag                  █······················· 40
incremental                ██████████·············· 631
per-scene                  ███████████████········· 904
feed-forward               ████████████████████████ 1443
temporal-transformer-rolling ███████████············· 691
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 1957
navigation                 ██████████·············· 843
spatial-reasoning          ██████·················· 450
reconstruction             ████···················· 339
pose                       ███····················· 253
tracking                   ██······················ 175
mapping                    █······················· 107
VSLAM                      █······················· 93
depth                      █······················· 71
VIO                        █······················· 68
occupancy                  ························ 28
SfM                        ························ 15
VO                         ························ 15
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1271
scene-graph                ████████················ 401
pointmap                   ██████·················· 326
sparse                     █████··················· 272
3DGS                       █████··················· 247
mesh                       ███····················· 169
BEV                        ██······················ 131
voxel                      ██······················ 111
implicit-sdf               █······················· 53
NeRF                       █······················· 30
HD-map                     ························ 26
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 1820
multi-modal                ███████████████████····· 1406
RGBD                       ██████·················· 477
LiDAR                      █······················· 105
IMU                        █······················· 54
event                      █······················· 49
stereo                     █······················· 48
4D-radar                   ························ 26
sonar                      ························ 12
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[StateWAM: Persistent World State for World Action Models](https://arxiv.org/abs/2612.11841)** — `world-model-as-policy` · 2026-12-09
  - _首度為 world-action model 引入顯式持久 3D 世界狀態（voxel 融合＋可見性修正過期證據＋proprioception 條件化記憶），開出「跨決策狀態保持」這條新軸，使全視角遮蔽零樣本成功率 +24.3pp、長時程 +42.5pp——此前 WAM 完全做不到。_
- **[Kinodynamic Motion Diffusion via Temporal-Difference Learning](https://arxiv.org/abs/2612.12040)** — `world-model-as-policy` · 2026-12-09
  - _把 TD 學習接進 motion diffusion world model：value function 承載 horizon 使 world model 可小、並以 Rolling Value Guidance 在噪聲幀上做 value-gradient 步，解了既有 diffusion 規劃器無法到達預測窗外目標、且計畫不可執行的問題；新增『value 承載 horizon + kinodynamic transition（tracker/物理放進 transition）』這條方法軸。_
- **[WrenchVLA: Learning Direct Wrench Control from Motion Demonstrations](https://arxiv.org/abs/2612.12116)** — `VLA` · 2026-12-09
  - _把 VLA 的動作空間從 pose trajectory 改為 end-effector wrench（力／力矩直控），並用可微分機器人模型＋動力學損失，僅靠既有的動作示範即可訓練，繞開了 wrench 標註稀缺的限制，解決了既有 VLA「無法直接命令接觸力、只能交給低層控制器」的缺口。_
- **[SAM 4D: Temporally Coherent Online Object Reconstruction](https://arxiv.org/abs/2612.12129)** — `generative` · 2026-12-09
  - _首次把 consistency 的信號來源從外部幾何估計器（mono depth / VGGT）換成單圖 3D 生成器自身可線性解碼的 visibility 內部表示，並利用 pose→shape 的注意力非對稱性只穩定 shape token，使原本 per-frame 的生成器成為 online streaming 的時序一致重建器——這是新的一致性來源軸與串流能力，而非既有範例的場景套用。_
- **[Contact as a Unified World-Model Interface for Humanoid Whole-Body Interaction](https://arxiv.org/abs/2612.12429)** — `world-model-as-policy` · 2026-12-09
  - _把世界模型的環境表徵從「機器人狀態 + 局部地形高度」換成「成對 body-surface contact token」，並用可微幾何查詢把尚未接觸的鄰近面也編碼進去，因而能在撞擊前預測接觸、用同一組 token 同時預測機器人與可移動物體狀態、且讓策略梯度穿過接近中的幾何——這是一條此前人形世界模型做不到的表徵軸（靜態地形與可移動物體統一介面 + 接觸前瞻）。_
- **[SyncWorld: Visual Calibration Enables World Models as Zero-Shot Simulators](https://arxiv.org/abs/2609.09155)** — `world-model-as-policy` · 2026-12-08
  - _把「視覺校準片段」作為 in-context 介面，將 embodiment/camera 相關的 action-visual 映射外顯化，使同一個 action-conditioned world model 免訓練即可跨未見場景/視角零樣本 rollout，並據此做 test-time policy improvement——是 action-grounded world model 的新方法軸（in-context action calibration），而非僅換場景應用。_
- **[Generate, Track, Match (GTM): Zero-Shot 3D Shape Correspondence via Video Generation](https://arxiv.org/abs/2612.05610)** — `generative` · 2026-12-08
  - _把預訓練影片模型的時序一致性當作零樣本對應先驗，開出「生成過渡—追蹤—反投影」的新方法軸，免對應訓練、類別模板與變形擬合。_
- **[Game Agents Are Zero-Shot Robot Agents: Gamified Embodiment Alignment for Contact-Rich Manipulation](https://arxiv.org/abs/2612.10228)** — `VLA` · 2026-12-08
  - _反轉 embodiment 對齊方向——不把模型適配機器人，而是把機器人感知/動作映進商業 3D 遊戲的觀測-動作流形，讓遊戲預訓練基礎 agent 在零機器人示範、零權重更新下做即時接觸豐富操作，開了一條『遊戲預訓練→機器人』的新預訓練來源軸，解了 VLA 必須靠大量遙操作軌跡的既有瓶頸。_

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._