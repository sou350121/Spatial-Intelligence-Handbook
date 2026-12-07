# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 5322 papers · 2026-07-08 → 2026-12-07 · ⚡ 401 · 🔧 3529 · 📖 1392

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  ██████·················· 348
learned                    ███████████████████····· 1148
hybrid                     ████████████············ 743
generative                 ██████·················· 357
3R-SLAM-hybrid             ························ 16
VLA                        ████████████████████████ 1473
world-model-as-policy      █████████··············· 555
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W43 | W44 | W45 | W46 | W47 | W48 | W49 | W50 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 18 | 24 | 23 | 14 | 19 | 18 | 12 | 6 |
| learned | 84 | 76 | 67 | 43 | 54 | 51 | 58 | 19 |
| hybrid | 60 | 30 | 39 | 32 | 21 | 40 | 36 | 11 |
| generative | 24 | 8 | 14 | 20 | 24 | 20 | 27 | 3 |
| 3R-SLAM-hybrid | · | · | · | · | · | 1 | 1 | · |
| VLA | 111 | 82 | 75 | 54 | 84 | 76 | 90 | 17 |
| world-model-as-policy | 34 | 23 | 29 | 13 | 34 | 41 | 29 | 11 |
| **total** | **331** | **243** | **247** | **176** | **236** | **247** | **253** | **67** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 678
fixed-lag                  █······················· 40
incremental                ██████████·············· 609
per-scene                  ███████████████········· 888
feed-forward               ████████████████████████ 1410
temporal-transformer-rolling ███████████············· 671
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 1896
navigation                 ██████████·············· 826
spatial-reasoning          ██████·················· 436
reconstruction             ████···················· 331
pose                       ███····················· 248
tracking                   ██······················ 166
mapping                    █······················· 105
VSLAM                      █······················· 93
depth                      █······················· 69
VIO                        █······················· 67
occupancy                  ························ 27
SfM                        ························ 15
VO                         ························ 15
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1240
scene-graph                ████████················ 390
pointmap                   ██████·················· 318
sparse                     █████··················· 264
3DGS                       █████··················· 244
mesh                       ███····················· 164
BEV                        ██······················ 125
voxel                      ██······················ 108
implicit-sdf               █······················· 53
NeRF                       █······················· 30
HD-map                     ························ 25
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 1778
multi-modal                ██████████████████······ 1360
RGBD                       ██████·················· 462
LiDAR                      █······················· 104
IMU                        █······················· 51
event                      █······················· 48
stereo                     █······················· 48
4D-radar                   ························ 26
sonar                      ························ 12
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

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
- **[RobotZero: Learning Embodiment-Agnostic Action-Contact World Modeling from Human Videos](https://arxiv.org/abs/2612.03019)** — `world-model-as-policy` · 2026-12-03
  - _開了一條『embodiment-agnostic 稠密 action–contact 表徵』新軸：以相機座標系的稠密表面法向(VGA)+無關節索引的接觸場(VCF)為共享 action 介面，僅用人類 egocentric 影片後訓練即可零機器人參數更新地遷移到夾爪/靈巧手/人形——解了過去必須靠 embodiment-specific action interface + 機器人互動資料才能建模的跨具身遷移問題。_
- **[MetricBridge: Metric State Readout from a Frozen Embodied Model for Multi-Embodiment Manipulation](https://arxiv.org/abs/2612.03290)** — `VLA` · 2026-12-03
  - _提出「凍結 VLA 特徵 → 顯式度量狀態」的讀取介面：以僅 0.4% 可訓練參數從凍結 4B backbone 讀出物件/末端位姿與動力學狀態，並以之作為跨三種具身的共享策略介面，還用逐組件消融把 WidowX 失敗歸因到抓取物件位姿——開了一條「顯式度量狀態讀出 + 凍結模型跨具身共享策略」的新軸，而非又一個端到端 VLA 微調刷榜。_
- **[Beyond Text Coordinates: A Dorsal Pathway for Vision-Language-Action Models](https://arxiv.org/abs/2612.03325)** — `VLA` · 2026-12-03
  - _它在凍結的 VLM 隱狀態上加入「背側通路」typed 幾何介面（正規化點、OFG 熱圖、VTG waypoints），令語言只能經可檢視的幾何瓶頸到達控制；從而不只是換用 text-coordinate 或 opaque action tokens，還提供可量化的消融（移除 typed tokens 掉 25.0–44.1 點、LIBERO-Goal 80.8%→9.0%），顯示 VLA 空間 grounding 有了新軸線，即顯式且可檢視的幾何讀出。_

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._