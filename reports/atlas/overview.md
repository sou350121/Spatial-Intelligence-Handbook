# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 6094 papers · 2026-07-08 → 2026-12-24 · ⚡ 470 · 🔧 4100 · 📖 1524

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  █████··················· 385
learned                    ██████████████████······ 1323
hybrid                     ████████████············ 875
generative                 ██████·················· 412
3R-SLAM-hybrid             ························ 17
VLA                        ████████████████████████ 1757
world-model-as-policy      █████████··············· 643
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W45 | W46 | W47 | W48 | W49 | W50 | W51 | W52 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 23 | 14 | 19 | 18 | 12 | 20 | 14 | 9 |
| learned | 67 | 43 | 54 | 51 | 58 | 74 | 63 | 59 |
| hybrid | 39 | 32 | 21 | 40 | 36 | 61 | 48 | 35 |
| generative | 14 | 20 | 24 | 20 | 27 | 23 | 15 | 20 |
| 3R-SLAM-hybrid | · | · | · | 1 | 1 | · | 1 | · |
| VLA | 75 | 54 | 84 | 76 | 90 | 114 | 95 | 99 |
| world-model-as-policy | 29 | 13 | 34 | 41 | 29 | 37 | 32 | 35 |
| **total** | **247** | **176** | **236** | **247** | **253** | **329** | **268** | **257** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 789
fixed-lag                  █······················· 42
incremental                ███████████············· 743
per-scene                  ███████████████········· 1005
feed-forward               ████████████████████████ 1646
temporal-transformer-rolling ███████████············· 748
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 2278
navigation                 ██████████·············· 917
spatial-reasoning          █████··················· 507
reconstruction             ████···················· 403
pose                       ███····················· 286
tracking                   ██······················ 200
mapping                    █······················· 129
VSLAM                      █······················· 98
depth                      █······················· 81
VIO                        █······················· 71
occupancy                  ························ 32
VO                         ························ 17
SfM                        ························ 16
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1429
scene-graph                ███████················· 435
pointmap                   ██████·················· 369
sparse                     █████··················· 301
3DGS                       █████··················· 282
mesh                       ███····················· 208
BEV                        ██······················ 143
voxel                      ██······················ 126
implicit-sdf               █······················· 59
NeRF                       █······················· 30
HD-map                     ························ 28
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 2063
multi-modal                ███████████████████····· 1619
RGBD                       ██████·················· 544
LiDAR                      █······················· 124
IMU                        █······················· 64
stereo                     █······················· 55
event                      █······················· 50
4D-radar                   ························ 28
sonar                      ························ 13
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[MemSeek: Learning Whole-Body Search and Spatial-Memory Recall for Humanoid VLAs](https://arxiv.org/abs/2612.36166)** — `VLA` · 2026-12-24
  - _在單一 VLA policy 中引入 map-anchored object memory 的 gated recall 分支並與主動視覺搜尋協調，讓 policy 能對當前視野外（不在影像中）的目標規劃全身動作——這是純反應式 VLA 此前做不到的能力軸。_
- **[4DTac: Imagining Touch from Visual Geometry for Contact-Rich Manipulation](https://arxiv.org/abs/2612.36281)** — `world-model-as-policy` · 2026-12-24
  - _把觸覺改寫成可從視覺幾何＋運動學渲染出的「偽觸覺」模態（4D tactile），讓世界動作模型在完全沒有觸覺硬體下獲得接觸感知能力——開了一條新的感測模態合成軸，並在 UniVTAC 上以無感測器超越讀真實觸覺的 TacDyn-WAM、真機零樣本 63.3%→73.3%。_
- **[Mira-Action: Canonical Visual Action Maps for Robotic World Models](https://arxiv.org/abs/2612.36781)** — `world-model-as-policy` · 2026-12-24
  - _把機器人動作重編碼為像素對齊的 canonical coordinate map 作為視覺動作表徵，使低維 embodiment-specific 指令能與視頻擴散先驗在同一視覺空間對齊，並帶來零訓練（基於 canonical 表面對應的最佳化求解）解碼與跨 embodiment 共用格式這條新方法軸。_
- **[World Representation Policy: Predictive World Modeling for Scalable Robot Learning Beyond Visual Reconstruction](https://arxiv.org/abs/2612.36783)** — `world-model-as-policy` · 2026-12-24
  - _把 world model 的預測空間從像素/外觀重建軸轉移到 action-relevant 的語義-時空-幾何表徵空間，解了「只能靠機器人軌跡做 scaling」的瓶頸——純 ego-video 預訓練即可媲美機器人軌跡預訓練（10k h ≈ 1k h），是明確的新方法軸與新能力，非場景套用。_
- **[Physical intelligence through interaction and unified belief-grounded reasoning](https://arxiv.org/abs/2612.37187)** — `world-model-as-policy` · 2026-12-24
  - _把「互動觀察到的物理後果」做成統一的 belief-grounding 在線更新機制，在隱藏且非穩態的物理（質量分佈/摩擦）下無需逐配置訓練即可泛化到剛體推物、毛巾展開、液體擦拭等異質系統，開出物理智能中「互動式物理信念精煉」這條新軸，解了既有固定物理/任務專屬模型無法在操弄中即時適應的問題。_
- **[When World Models Stall: Execution-Conditioned Planning in Latent Space](https://arxiv.org/abs/2612.37206)** — `world-model-as-policy` · 2026-12-24
  - _把 episode 自身的執行歷史（stall 偵測、已試狀態記憶、未完成本體感覺目標加權）變成潛空間 world-model 規劃的糾正信號，為原本 Markovian/無記憶的 latent MPC 目標開啟了一條新的非馬可夫規劃軸，且零學習參數即可消除極限環 stall——這是既有 latent 規劃器做不到的能力。_
- **[Canonical Observation Pretraining for Visuomotor Control](https://arxiv.org/abs/2612.31736)** — `VLA` · 2026-12-23
  - _將視角變化顯式建模為 SO(3) 旋轉並把特徵 warp 到共享 canonical frame，把「視角」保留為可恢復潛變量而非靠渲染/等變架構/3D 輸入硬編碼，無需 pose 即可在未見視角上泛化（78% vs 50%），開了一條 view-canonicalization pretraining 的新方法軸。_
- **[Act by Drawing: Robot Actions as Pixels for World Action Models](https://arxiv.org/abs/2612.32223)** — `world-model-as-policy` · 2026-12-23
  - _把動作與本體狀態直接渲染成視頻畫布內的 canonical action panel 像素，使預訓練視頻生成器零改動即可充當策略（無獨立 action module/token、無非視覺損失、解析式解碼），首次在純視頻生成目標下統一單臂/雙臂/手持三類 embodiment——開的是「action-as-pixel」這條新表示軸。_

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._