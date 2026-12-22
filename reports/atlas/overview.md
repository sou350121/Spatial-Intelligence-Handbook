# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 5971 papers · 2026-07-08 → 2026-12-22 · ⚡ 456 · 🔧 4017 · 📖 1498

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  █████··················· 379
learned                    ██████████████████······ 1302
hybrid                     ████████████············ 862
generative                 ██████·················· 404
3R-SLAM-hybrid             ························ 17
VLA                        ████████████████████████ 1699
world-model-as-policy      █████████··············· 626
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W45 | W46 | W47 | W48 | W49 | W50 | W51 | W52 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 23 | 14 | 19 | 18 | 12 | 20 | 14 | 3 |
| learned | 67 | 43 | 54 | 51 | 58 | 74 | 63 | 37 |
| hybrid | 39 | 32 | 21 | 40 | 36 | 61 | 48 | 22 |
| generative | 14 | 20 | 24 | 20 | 27 | 23 | 15 | 12 |
| 3R-SLAM-hybrid | · | · | · | 1 | 1 | · | 1 | · |
| VLA | 75 | 54 | 84 | 76 | 90 | 114 | 95 | 40 |
| world-model-as-policy | 29 | 13 | 34 | 41 | 29 | 37 | 32 | 17 |
| **total** | **247** | **176** | **236** | **247** | **253** | **329** | **268** | **131** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 774
fixed-lag                  █······················· 41
incremental                ███████████············· 725
per-scene                  ███████████████········· 985
feed-forward               ████████████████████████ 1608
temporal-transformer-rolling ███████████············· 735
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 2209
navigation                 ██████████·············· 902
spatial-reasoning          █████··················· 492
reconstruction             ████···················· 394
pose                       ███····················· 283
tracking                   ██······················ 199
mapping                    █······················· 125
VSLAM                      █······················· 97
depth                      █······················· 79
VIO                        █······················· 71
occupancy                  ························ 31
VO                         ························ 17
SfM                        ························ 16
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1400
scene-graph                ███████················· 428
pointmap                   ██████·················· 356
sparse                     █████··················· 296
3DGS                       █████··················· 278
mesh                       ███····················· 198
BEV                        ██······················ 142
voxel                      ██······················ 124
implicit-sdf               █······················· 59
NeRF                       █······················· 30
HD-map                     ························ 27
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 2020
multi-modal                ███████████████████····· 1570
RGBD                       ██████·················· 527
LiDAR                      █······················· 121
IMU                        █······················· 63
stereo                     █······················· 54
event                      █······················· 51
4D-radar                   ························ 28
sonar                      ························ 12
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[Retriever: Composing the Perception-Reasoning-Action Loop for Long-Horizon Manipulation](https://arxiv.org/abs/2607.17213)** — `VLA` · 2026-12-22
  - _提出 Flows（帶顯式時鐘與同步策略的有狀態因果流函數）這一新的時間組合抽象軸：把過去埋在 schedule-dependent glue 裡的異步感知—記憶—VLM 規劃—技能—控制迴路，形式化為具函數確定性的可執行計算圖，首次讓長時程閉環物理管線同時具備可重放、可調試與可微分，屬既有 robotics 無法做到的新能力。_
- **[Action-coordinate world models for precise control from offline data](https://arxiv.org/abs/2612.29612)** — `world-model-as-policy` · 2026-12-22
  - _提出 action-coordinates 潛在表示（動作線性作用、目標恆在原點），把規劃結構從 planner 搬進表示本身，並給出存在性/可學習性理論與封閉式最優策略——在 world model 的表示軸上開出一個此前沒有的方法軸，讓高維視覺觀測下的精確控制不再依賴 planner 走路徑。_
- **[C4RT: Complete 4D Reconstruction and Tracking, No Surface Left Behind](https://arxiv.org/abs/2612.29812)** — `generative` · 2026-12-22
  - _首個像素對齊的完整（amodal）4D 重建與追蹤：生成式編碼器抽樣相機空間 3D latent set，Ray 解碼器沿每條光線輸出多個表面交點（含被遮擋表面），Motion 解碼器可跨幀追蹤可見與隱藏點——把既有 depth/point-tracker 只能覆蓋可見表面的範式推上遮擋幾何這條新軸。_
- **[CoWM-Forecast: A Collaborative Occupancy World Model for Dynamic 4D Scene Forecasting](https://arxiv.org/abs/2612.29959)** — `generative` · 2026-12-22
  - _首次把 ego-only 的 occupancy world model 擴展為 V2V 協同預測：用共享 codebook 的離散 BEV token 在通訊受限下壓縮傳輸，並以跨智能體上下文編碼器融合鄰車觀測，解掉單車遮擋/超視距無法預測的既有瓶頸——新在「協同多智能體 + 帶寬受限 token 傳輸」這條方法軸，而非僅換場景。_
- **[Masked Video-Action Prediction](https://arxiv.org/abs/2612.29977)** — `world-model-as-policy` · 2026-12-22
  - _把前向預測、逆動力學（動作推斷）與規劃統一進同一個雙向 masked Transformer：規劃變成遮罩填補的單次前向推理（1.8 ms、免 CEM 搜索），並指出「動作盲」崩潰的兩個成因（block-span masking + visual-only 正則）——在新軸「planning as masked inference」上給出可量化的新能力。_
- **[Designing JEPAs for Control: Spectral Geometry and Controllable Affine Dynamics](https://arxiv.org/abs/2612.31136)** — `world-model-as-policy` · 2026-12-22
  - _為 JEPA 潛空間世界模型給出可量化理論保證：用 relation-Dirichlet 目標導出 eigengap 相依的譜子空間穩定性界，並以正交基變換下的 Brunovský 實現構造一族保證 Kalman 可控性的仿射潛動力學，同時保持潛距與座標條件數——把「潛空間表徵幾何是否適合控制」這個長期靠經驗試錯的問題變成可解析刻畫與可保證可控性的設計軸。_
- **[Hyper-Dynamic Robot Manipulation](https://arxiv.org/abs/2612.29536)** — `world-model-as-policy` · 2026-12-21
  - _首次把「旁觀式場景動力學（exo-dynamics，看物體飛行）與本體動作動力學（ego-dynamics，RL in sim）」兩段解耦，開出超動態操作（數 m/s、亞秒反應）這條新學習軸：完全不需要人類遙操作示範（遙操作本身跟不上、示範會漏掉技能），在接球/擋劍/行走交接上達到勝過遙操作品質的成功率，並量化指出 VLA 與手調物理參數 RL 在此 regime 全面失效——這是對「示範 imitation 為唯一路徑」的範式替代，而非既有方法換場景。_
- **[ShadowMimic: Frozen Proprioceptive Dynamics for Humanoid Motion Tracking and Structured Hardware Adaptation](https://arxiv.org/abs/2612.29589)** — `world-model-as-policy` · 2026-12-21
  - _把 world-model 從依賴特權模擬器狀態推進到純本體感知的凍結動力學預測器，並讓它在兩個時間尺度上復用——在線延遲補償與無動捕/無力矩傳感器的盲式執行器識別，再用結構化物理代理做閉環策略自適應（胸口負載下 G1 即可完成動作而無需安全停機），開啟了「機上自我診斷＋硬件自適應」這條新方法軸，並給出哪類動力學誤差對閉環真正重要的可量化結論。_

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._