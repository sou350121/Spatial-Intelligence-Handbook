# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 5783 papers · 2026-07-08 → 2026-12-17 · ⚡ 437 · 🔧 3876 · 📖 1470

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  █████··················· 372
learned                    ██████████████████······ 1256
hybrid                     ████████████············ 832
generative                 ██████·················· 390
3R-SLAM-hybrid             ························ 16
VLA                        ████████████████████████ 1637
world-model-as-policy      █████████··············· 600
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W44 | W45 | W46 | W47 | W48 | W49 | W50 | W51 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 24 | 23 | 14 | 19 | 18 | 12 | 20 | 10 |
| learned | 76 | 67 | 43 | 54 | 51 | 58 | 74 | 54 |
| hybrid | 30 | 39 | 32 | 21 | 40 | 36 | 61 | 40 |
| generative | 8 | 14 | 20 | 24 | 20 | 27 | 23 | 13 |
| 3R-SLAM-hybrid | · | · | · | · | 1 | 1 | · | · |
| VLA | 82 | 75 | 54 | 84 | 76 | 90 | 114 | 70 |
| world-model-as-policy | 23 | 29 | 13 | 34 | 41 | 29 | 37 | 23 |
| **total** | **243** | **247** | **176** | **236** | **247** | **253** | **329** | **210** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ███████████············· 747
fixed-lag                  █······················· 40
incremental                ███████████············· 694
per-scene                  ███████████████········· 951
feed-forward               ████████████████████████ 1562
temporal-transformer-rolling ███████████············· 720
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 2121
navigation                 ██████████·············· 883
spatial-reasoning          █████··················· 474
reconstruction             ████···················· 370
pose                       ███····················· 276
tracking                   ██······················ 190
mapping                    █······················· 121
VSLAM                      █······················· 94
depth                      █······················· 75
VIO                        █······················· 68
occupancy                  ························ 30
VO                         ························ 17
SfM                        ························ 15
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1355
scene-graph                ███████················· 415
pointmap                   ██████·················· 346
sparse                     █████··················· 290
3DGS                       █████··················· 265
mesh                       ███····················· 188
BEV                        ██······················ 138
voxel                      ██······················ 122
implicit-sdf               █······················· 57
NeRF                       █······················· 30
HD-map                     ························ 26
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 1940
multi-modal                ███████████████████····· 1517
RGBD                       ██████·················· 507
LiDAR                      █······················· 114
IMU                        █······················· 60
stereo                     █······················· 53
event                      █······················· 51
4D-radar                   ························ 27
sonar                      ························ 12
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[RoboWorld4D: A Coherent 4D World Model Toward Real-Time Scene Forecasting for Robotic Manipulation](https://arxiv.org/abs/2612.23210)** — `world-model-as-policy` · 2026-12-17
  - _把 world model 從「重算力生成影片／密集 flow」推向單次 feed-forward、可在任意 query 點輸出 metric 3D 軌跡的 4D 預測，並以無需 object mask 的 Rigid Motion Coupling（可微配准拉齊剛體共動）解掉「計算成本 vs 物理／度量精度」的取捨，再把 3D goal flow 接入 10Hz 閉環策略——新軸在 feed-forward metric 4D world model 這一條與其作為即時政策引導的新能力。_
- **[A Few Minutes of Robot Motion Make Location Words Usable for a VLA](https://arxiv.org/abs/2612.23524)** — `VLA` · 2026-12-17
  - _它沒有加新模組，而是換掉 VLA 的空間介面：用 SAM2+depth 從單一操作員標記算出「夾爪相對方向詞」＋隨手移動的相機裁切，再配 18 分鐘無抓取腳本運動資料，把 LIBERO-Object 上 0/400 的位置交換泛化抬到 67.8%（指錯干擾物 81.2% 會被引走），並量化既有路線重播捷徑（90.8%），是「少樣本機器人運動取代人類示範、讓語言位置詞可被空間接地」這條新能力軸。_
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

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._