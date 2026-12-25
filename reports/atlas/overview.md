# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 6155 papers · 2026-07-08 → 2026-12-25 · ⚡ 476 · 🔧 4149 · 📖 1530

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  █████··················· 387
learned                    ██████████████████······ 1336
hybrid                     ████████████············ 887
generative                 ██████·················· 414
3R-SLAM-hybrid             ························ 17
VLA                        ████████████████████████ 1778
world-model-as-policy      █████████··············· 654
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W45 | W46 | W47 | W48 | W49 | W50 | W51 | W52 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 23 | 14 | 19 | 18 | 12 | 20 | 14 | 11 |
| learned | 67 | 43 | 54 | 51 | 58 | 74 | 63 | 72 |
| hybrid | 39 | 32 | 21 | 40 | 36 | 61 | 48 | 47 |
| generative | 14 | 20 | 24 | 20 | 27 | 23 | 15 | 22 |
| 3R-SLAM-hybrid | · | · | · | 1 | 1 | · | 1 | · |
| VLA | 75 | 54 | 84 | 76 | 90 | 114 | 95 | 120 |
| world-model-as-policy | 29 | 13 | 34 | 41 | 29 | 37 | 32 | 46 |
| **total** | **247** | **176** | **236** | **247** | **253** | **329** | **268** | **318** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 802
fixed-lag                  █······················· 42
incremental                ███████████············· 755
per-scene                  ███████████████········· 1015
feed-forward               ████████████████████████ 1662
temporal-transformer-rolling ███████████············· 752
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 2302
navigation                 ██████████·············· 927
spatial-reasoning          █████··················· 511
reconstruction             ████···················· 408
pose                       ███····················· 291
tracking                   ██······················ 201
mapping                    █······················· 129
VSLAM                      █······················· 98
depth                      █······················· 83
VIO                        █······················· 72
occupancy                  ························ 33
VO                         ························ 18
SfM                        ························ 16
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1445
scene-graph                ███████················· 440
pointmap                   ██████·················· 371
sparse                     █████··················· 305
3DGS                       █████··················· 285
mesh                       ███····················· 210
BEV                        ██······················ 146
voxel                      ██······················ 126
implicit-sdf               █······················· 59
NeRF                       ························ 30
HD-map                     ························ 29
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 2088
multi-modal                ███████████████████····· 1632
RGBD                       ██████·················· 549
LiDAR                      █······················· 126
IMU                        █······················· 65
stereo                     █······················· 55
event                      █······················· 50
4D-radar                   ························ 30
sonar                      ························ 13
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[WorldRUA: Zero-Shot Robot-Use Agents with a Built-in World Model](https://arxiv.org/abs/2612.38306)** — `world-model-as-policy` · 2026-12-25
  - _開了一條新軸：讓語言模型 agent 邊行動邊自增長一個持久、跨任務保留的場景世界模型，並以「plan sufficiency / foveated model」只建模決定下一步所需的精度、在不確定時主動移動相機求解，把世界模型當成真機執行前的安全認證器——解決了 robot-use agent 只能在機器人上試錯且每個任務重學的既有缺陷（90.6% vs 85.0%，省 37% 時間，同 agent model 下）。_
- **[Transductive Generative Modeling: Learning Robot Policies that can Extend to Unseen Conditions](https://arxiv.org/abs/2612.38386)** — `VLA` · 2026-12-25
  - _提出 transductive 重參數化：把分佈外（OOS）條件表示為 in-support 錨點加位移，並在擴散/flow matching 的去噪場上做學習式雙線性校正（含 expressivity 分析與 Taylor 解釋），開創了生成式策略 OOS 泛化的新方法軸，而非僅是把既有策略套用到新場景。_
- **[Fine-Tuning World Models Without Losing Their Sense of External Forces](https://arxiv.org/abs/2612.38820)** — `world-model-as-policy` · 2026-12-25
  - _開新的訓練方法軸：將原世界模型自身的力估計作為微調輔助輸入、使用時置零，在無力傳感器下保住外部力感知，解決微調後未記錄外力被吸收為「自身運動」而檢出率從98%崩到2%的既有失敗模式（恢復至100%），屬此前不存在的能力。_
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

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._