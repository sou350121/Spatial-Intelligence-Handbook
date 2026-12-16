# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 5724 papers · 2026-07-08 → 2026-12-16 · ⚡ 434 · 🔧 3830 · 📖 1460

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  █████··················· 368
learned                    ██████████████████······ 1240
hybrid                     ████████████············ 822
generative                 ██████·················· 388
3R-SLAM-hybrid             ························ 16
VLA                        ████████████████████████ 1614
world-model-as-policy      █████████··············· 596
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W44 | W45 | W46 | W47 | W48 | W49 | W50 | W51 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 24 | 23 | 14 | 19 | 18 | 12 | 20 | 6 |
| learned | 76 | 67 | 43 | 54 | 51 | 58 | 74 | 37 |
| hybrid | 30 | 39 | 32 | 21 | 40 | 36 | 61 | 30 |
| generative | 8 | 14 | 20 | 24 | 20 | 27 | 23 | 11 |
| 3R-SLAM-hybrid | · | · | · | · | 1 | 1 | · | · |
| VLA | 82 | 75 | 54 | 84 | 76 | 90 | 114 | 47 |
| world-model-as-policy | 23 | 29 | 13 | 34 | 41 | 29 | 37 | 18 |
| **total** | **243** | **247** | **176** | **236** | **247** | **253** | **329** | **149** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 738
fixed-lag                  █······················· 40
incremental                ███████████············· 680
per-scene                  ███████████████········· 946
feed-forward               ████████████████████████ 1536
temporal-transformer-rolling ███████████············· 718
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 2089
navigation                 ██████████·············· 872
spatial-reasoning          █████··················· 471
reconstruction             ████···················· 365
pose                       ███····················· 273
tracking                   ██······················ 189
mapping                    █······················· 117
VSLAM                      █······················· 93
depth                      █······················· 75
VIO                        █······················· 68
occupancy                  ························ 30
VO                         ························ 17
SfM                        ························ 15
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1338
scene-graph                ███████················· 414
pointmap                   ██████·················· 340
sparse                     █████··················· 289
3DGS                       █████··················· 262
mesh                       ███····················· 187
BEV                        ██······················ 136
voxel                      ██······················ 119
implicit-sdf               █······················· 56
NeRF                       █······················· 31
HD-map                     ························ 26
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 1915
multi-modal                ███████████████████····· 1500
RGBD                       ██████·················· 499
LiDAR                      █······················· 113
IMU                        █······················· 59
stereo                     █······················· 52
event                      █······················· 51
4D-radar                   ························ 27
sonar                      ························ 12
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[Ego-Dynamics-Augmented World Model for Autonomous Driving with Zero-Shot Cross-Embodiment Adaptation](https://arxiv.org/abs/2607.13410)** — `world-model-as-policy` · 2026-12-16
  - _在 BEV 世界模型的潛在分佈上引入物理啟發的自車動力學上下文（側向動力學 + 神經輪胎力 + 在線 neural-ODE 系統辨識），把自車運動從場景動力學的轉移熵中解耦，首次讓 WM 策略在不重訓的情況下零樣本遷移到不同底盤（微車到巴士）——新增的是「embodiment 條件化 + 在線底盤參數辨識」這條方法軸，解了先前跨平台必須逐平台重訓的既有限制。_
- **[Robotic Reward-R1: RL-Based Reward Model Training for World-Model-Driven VLA Policy](https://arxiv.org/abs/2612.19314)** — `world-model-as-policy` · 2026-12-16
  - _在 world-model-as-policy 的獎勵軸上開新路：以 GRPO+CoT 訓練的 VLM 進度獎勵模型取代每個任務套件各自標註訓練的成功分類器，實現跨未見任務套件的零樣本獎勵（LIBERO 三套件 87.5/93.8/71.9% vs 分類器隨機水平 44-51%），解除了「想像式 RL 只能在訓練套件內使用」的既有瓶頸，且作獎勵驅動 VLA 策略優化可追平同域分類器（60.0% vs 60.3%）。_
- **[Bri4Dge: Bridging Agent Reasoning with World Model Prediction through 4D Point Steering](https://arxiv.org/abs/2612.19475)** — `world-model-as-policy` · 2026-12-16
  - _把世界模型的未來預測顯式化為可編輯的 metric 4D 點軌跡，讓 agent 對幾何計畫做介入式修正，再把修正後的點 latent 解碼成動作，開啟「可檢視、可糾錯的幾何式世界模型」這條新軸，解決純像素預測無法被檢查與修正的既有缺陷，並在長時序組裝任務給出 20.8%→47.5% 的可量化增益。_
- **[LRTI: Latent Real-Time Iteration for Per-Step Feedback in World-Model Planning](https://arxiv.org/abs/2612.19749)** — `world-model-as-policy` · 2026-12-16
  - _把經典 MPC 的 real-time iteration 遷移到凍結 image world model 的潛在計劃上：每步只需一次前向 rollout + 一階 Gauss-Newton 修正，即獲得逐步視覺閉環回饋，無需反傳、重訓或重新搜索，解了『世界模型搜索太貴、只能開環執行動作塊』這一既有瓶頸，並以 1/14 模型調用量追平逐步重規劃。_
- **[SemAct-VLA: Causal Mask-to-Action Tuning for Online Target Rebinding](https://arxiv.org/abs/2612.21044)** — `VLA` · 2026-12-16
  - _把 VLA 的「當前作用目標」從語言條件隱式編碼中外置成可變的 open-vocabulary mask binding，並以 post-switch 軌跡做因果調校，使「動作已開始後再換目標」成為先前 VLA 不具備的可干預能力——新在目標承諾與動作生成解耦這條軸（非單純場景應用）。_
- **[EdiTok: Learning to Edit 3D Scenes in Token Space](https://arxiv.org/abs/2612.17889)** — `generative` · 2026-12-15
  - _將 3D 場景編輯從 per-instance 優化 / 2D 逐幀編輯轉為「在緊湊 token 空間中學習生成式場景更新」：以單張編輯後視角為條件，用 Diffusion Transformer 直接變換場景 token，做到跨未見編輯類型泛化與多輪編輯，是此前 3D 場景更新做不到的新能力軸。_
- **[Topology Governs Steerability: Geometry and Causal Control of Physical Variables in V-JEPA 2](https://arxiv.org/abs/2612.18975)** — `world-model-as-policy` · 2026-12-15
  - _它把表徵流形拓撲（方向成閉環、速度/加速度為開曲線）當成世界模型可控性的判準：線性編輯產生 off-manifold「幽靈狀態」且下游注意力衰減 75%，而 on-manifold 週期 spline 編輯保留 76%（3.6x）——開了一條拓撲感知潛空間干預的新方法軸（雖僅在玩具合成 testbed 驗證）。_
- **[Support-Constrained RL Enables Real-World Policy Improvement without Real-World Experience](https://arxiv.org/abs/2606.27475)** — `generative` · 2026-12-14
  - _提出 support-constrained RL（SCORE），以 flow steering 把模擬中的 RL 探索限制在生成式基礎策略的 support（modes）內，在不蒸餾、不改動基礎策略、不需真機 RL 訓練的前提下把真機靈巧操作成功率 38.6%→89.3%，開了一條「以生成式策略支援集作為 RL 探索約束」的新軸，同時解掉 sim 動力學被利用與正則化過度約束兩個既有痛點。_

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._