# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 5375 papers · 2026-07-08 → 2026-12-08 · ⚡ 404 · 🔧 3562 · 📖 1409

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  ██████·················· 349
learned                    ███████████████████····· 1162
hybrid                     ████████████············ 755
generative                 ██████·················· 365
3R-SLAM-hybrid             ························ 16
VLA                        ████████████████████████ 1487
world-model-as-policy      █████████··············· 560
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W43 | W44 | W45 | W46 | W47 | W48 | W49 | W50 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 18 | 24 | 23 | 14 | 19 | 18 | 12 | 7 |
| learned | 84 | 76 | 67 | 43 | 54 | 51 | 58 | 33 |
| hybrid | 60 | 30 | 39 | 32 | 21 | 40 | 36 | 23 |
| generative | 24 | 8 | 14 | 20 | 24 | 20 | 27 | 11 |
| 3R-SLAM-hybrid | · | · | · | · | · | 1 | 1 | · |
| VLA | 111 | 82 | 75 | 54 | 84 | 76 | 90 | 31 |
| world-model-as-policy | 34 | 23 | 29 | 13 | 34 | 41 | 29 | 17 |
| **total** | **331** | **243** | **247** | **176** | **236** | **247** | **253** | **122** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 689
fixed-lag                  █······················· 40
incremental                ██████████·············· 619
per-scene                  ███████████████········· 896
feed-forward               ████████████████████████ 1421
temporal-transformer-rolling ███████████············· 680
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 1912
navigation                 ██████████·············· 833
spatial-reasoning          ██████·················· 447
reconstruction             ████···················· 336
pose                       ███····················· 250
tracking                   ██······················ 172
mapping                    █······················· 107
VSLAM                      █······················· 93
depth                      █······················· 71
VIO                        █······················· 67
occupancy                  ························ 28
SfM                        ························ 15
VO                         ························ 15
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1253
scene-graph                ████████················ 396
pointmap                   ██████·················· 322
sparse                     █████··················· 268
3DGS                       █████··················· 247
mesh                       ███····················· 167
BEV                        ██······················ 128
voxel                      ██······················ 109
implicit-sdf               █······················· 53
NeRF                       █······················· 30
HD-map                     ························ 25
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 1803
multi-modal                ██████████████████······ 1374
RGBD                       ██████·················· 469
LiDAR                      █······················· 105
IMU                        █······················· 51
event                      █······················· 49
stereo                     █······················· 48
4D-radar                   ························ 26
sonar                      ························ 12
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[SyncWorld: Visual Calibration Enables World Models as Zero-Shot Simulators](https://arxiv.org/abs/2609.09155)** — `world-model-as-policy` · 2026-12-08
  - _把「視覺校準片段」作為 in-context 介面，將 embodiment/camera 相關的 action-visual 映射外顯化，使同一個 action-conditioned world model 免訓練即可跨未見場景/視角零樣本 rollout，並據此做 test-time policy improvement——是 action-grounded world model 的新方法軸（in-context action calibration），而非僅換場景應用。_
- **[Generate, Track, Match (GTM): Zero-Shot 3D Shape Correspondence via Video Generation](https://arxiv.org/abs/2612.05610)** — `generative` · 2026-12-08
  - _把預訓練影片模型的時序一致性當作零樣本對應先驗，開出「生成過渡—追蹤—反投影」的新方法軸，免對應訓練、類別模板與變形擬合。_
- **[Game Agents Are Zero-Shot Robot Agents: Gamified Embodiment Alignment for Contact-Rich Manipulation](https://arxiv.org/abs/2612.10228)** — `VLA` · 2026-12-08
  - _反轉 embodiment 對齊方向——不把模型適配機器人，而是把機器人感知/動作映進商業 3D 遊戲的觀測-動作流形，讓遊戲預訓練基礎 agent 在零機器人示範、零權重更新下做即時接觸豐富操作，開了一條『遊戲預訓練→機器人』的新預訓練來源軸，解了 VLA 必須靠大量遙操作軌跡的既有瓶頸。_
- **[FAR-1: a robotics-native omni-model](https://arxiv.org/abs/2612.06623)** — `VLA` · 2026-12-07
  - _開『robotics-native omni-model』新軸：以同一個 autoregressive any-to-any 模型原生統一 text/image/depth/seg/action，並證明世界模型生成不損感知理解，超越既有 specialist/VLM backbone 的分工範式。_
- **[AnyAmber++: Diffusion Filtering with Recurrent Conditioning for Versatile Anonymous Bearing and Range based Localization](https://arxiv.org/abs/2612.06974)** — `generative` · 2026-12-07
  - _將 recurrently conditioned conditional diffusion 作為非高斯定位信念濾波器，在無初始位姿且 bearing 關聯未知的 range-based 定位中聯合位姿估計與匿名 bearing 關聯，開闢『diffusion filtering + typed temporal graph 跨配置預訓練』的新方法軸。_
- **[Beyond Generative Modeling: Harnessing Visual Latent Dynamics for Action Learning](https://arxiv.org/abs/2612.07087)** — `world-model-as-policy` · 2026-12-07
  - _把 world-action model 的預測目標從生成式去噪軌跡改為前饋視覺潛在差分（VLD），開闢非生成式世界模型驅動動作學習的新方法軸，並實證其優於生成式與未來特徵目標。_
- **[Denoising Predictive Coding: End-to-End Generative World Models](https://arxiv.org/abs/2612.07941)** — `world-model-as-policy` · 2026-12-07
  - _把擴散式視頻生成模型的去噪損失本身當成潛空間預測編碼誤差，使世界模型的高層表徵與動力學端到端聯合學習，解掉既有隨機世界模型「表徵在學動力學前已被凍結」這條長期限制，開出『生成式去噪 = JEPA 預測編碼』的新方法軸。_
- **[A Simple World Action Model](https://arxiv.org/abs/2612.07966)** — `VLA` · 2026-12-07
  - _它拆掉了 WAM 的核心複雜度軸（未來想像 + 迭代動作去噪 + 視覺微調）：凍結視覺特徵 + 單一 L1 回歸、單次前向即可匹配領先 WAM，量化地回答了「顯式未來想像/世界建模對動作預測是否必要」這一既有爭議，並在真機 conveyor 上以 60% vs 0% 暴露既有範式的失效邊界。_

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._