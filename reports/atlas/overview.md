# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 6341 papers · 2026-07-08 → 2026-12-31 · ⚡ 497 · 🔧 4277 · 📖 1567

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  █████··················· 394
learned                    ██████████████████······ 1380
hybrid                     ████████████············ 912
generative                 ██████·················· 433
3R-SLAM-hybrid             ························ 18
VLA                        ████████████████████████ 1851
world-model-as-policy      █████████··············· 671
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W46 | W47 | W48 | W49 | W50 | W51 | W52 | W53 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 14 | 19 | 18 | 12 | 20 | 14 | 11 | 7 |
| learned | 43 | 54 | 51 | 58 | 74 | 63 | 72 | 45 |
| hybrid | 32 | 21 | 40 | 36 | 61 | 48 | 47 | 26 |
| generative | 20 | 24 | 20 | 27 | 23 | 15 | 22 | 19 |
| 3R-SLAM-hybrid | · | · | 1 | 1 | · | 1 | · | 1 |
| VLA | 54 | 84 | 76 | 90 | 114 | 95 | 120 | 76 |
| world-model-as-policy | 13 | 34 | 41 | 29 | 37 | 32 | 46 | 18 |
| **total** | **176** | **236** | **247** | **253** | **329** | **268** | **318** | **192** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 834
fixed-lag                  █······················· 44
incremental                ███████████············· 781
per-scene                  ███████████████········· 1052
feed-forward               ████████████████████████ 1708
temporal-transformer-rolling ███████████············· 772
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 2392
navigation                 █████████··············· 942
spatial-reasoning          █████··················· 534
reconstruction             ████···················· 430
pose                       ███····················· 298
tracking                   ██······················ 207
mapping                    █······················· 135
VSLAM                      █······················· 103
depth                      █······················· 85
VIO                        █······················· 73
occupancy                  ························ 33
VO                         ························ 19
SfM                        ························ 17
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1482
scene-graph                ███████················· 452
pointmap                   ██████·················· 388
sparse                     █████··················· 311
3DGS                       █████··················· 302
mesh                       ████···················· 221
BEV                        ██······················ 149
voxel                      ██······················ 127
implicit-sdf               █······················· 60
NeRF                       █······················· 31
HD-map                     ························ 30
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 2171
multi-modal                ███████████████████····· 1684
RGBD                       ██████·················· 571
LiDAR                      █······················· 131
IMU                        █······················· 65
stereo                     █······················· 60
event                      █······················· 50
4D-radar                   ························ 31
sonar                      ························ 13
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[Can Large Language Models Directly Construct Neural Robot Policies?](https://arxiv.org/abs/2612.45610)** — `VLA` · 2026-12-31
  - _提出 weight-space programming，讓 LLM 直接設計網路並設定權重、以閉環執行軌跡迭代修正，完全不靠梯度式策略訓練，且單一凍結參數跨 40 個 LIBERO 任務，開闢「免梯度直接構造機器人策略」的新方法軸。_
- **[SchemaRUA: Bootstrapping and Re-Bootstrapping Motor Skills for Robot-Use Agents](https://arxiv.org/abs/2612.45878)** — `generative` · 2026-12-31
  - _新增了一條持續終身技能庫軸：以凍結基礎模型從空庫自我開機（bootstrapping）、僅憑無故障標註的運動報告在短時校準行走（零新模型呼叫）下偵測結構性故障並重寫、同時封存舊步態而不遺忘，量化解掉既有 RUA「原地覆寫腳本、遇結構故障即崩」的既有做不到的事（返回試驗回收 745/768 vs 435/768）。_
- **[One Action Protocol for All Robots](https://arxiv.org/abs/2612.45982)** — `VLA` · 2026-12-31
  - _提出可擴展的 111D 統一動作介面 + 每機 bounded whole-body 最佳化/幾何手部重定向的 System0 執行層，把「上游動作意圖」與「硬體致動」解耦，首次在臂/多指手/移動操作器/四足/人形上讓凍結的 System1 策略零樣本跨三種異質構型遷移——開的是跨具身動作協定與獨立演化的執行層這條新軸，而非又一個 VLA 應用。_
- **[Code-Guided Policy Learning](https://arxiv.org/abs/2612.46251)** — `VLA` · 2026-12-31
  - _開了一條新軸：以 LLM coding agent 生成的可執行程式作為 closed-loop programmatic teacher，用 privileged simulator state 對 RGB 神經策略做 on-policy 蒸餾，並讓 agent 依學生失敗反覆改寫教師程式——取代「agent 直接控機器（高延遲）」與「離線示範蒸餾（轉移弱）」兩種既有做法，3–4.5M 參數即達 98.4%/94.4%。_
- **[Deixis: Following Counterfactual Robot Instructions through Two Points](https://arxiv.org/abs/2612.46275)** — `VLA` · 2026-12-31
  - _把語言條件從 policy 的 token 通道剝離，改成由 VLM pointer 輸出兩個空間指點（pick/place）作為唯一的 deictic 介面，首次讓凍結 policy 透過重訓 pointer 即可泛化到反事實與否定指令（negation 由 ~10% → ~80%），開了一條「指點式 grounding 與動作解耦」的新軸並解掉 VLA 忽略指令的長期病灶。_
- **[SLALOM: Streaming Localization And Long-term Object Mapping from Video](https://arxiv.org/abs/2612.42257)** — `3R-SLAM-hybrid` · 2026-12-30
  - _首次把 feed-forward 多視圖 transformer 的 amodal 3D cuboid + 語意嵌入輸出接進一個持續存在的實例級物件地圖，並以長程物件關聯當作約束回灌增量 camera-object factor graph，使物件測繪與定位雙向互強——在純 RGB streaming、無 GT 位姿下同時給出軌跡與持久物件地圖（此前的 feed-forward 3R 只有場景幾何、沒有可跨時序追蹤的物件身份），開的是「物件級持久表示作為定位錨點」這條新軸。_
- **[DexHarness: Harness Learning for Dexterous Manipulation](https://arxiv.org/abs/2612.42300)** — `VLA` · 2026-12-30
  - _開出「凍結前沿模型權重、改為訓練 agent harness」這條新方法軸：coding agent 兩階段（預訓練抽取共享操作原理/可重用工具 → 並行後訓練任務策略併入技能庫）把 15 個 Dexterous 任務平均成功率 44.7%→76.3%，且無需再優化即可跨版本、跨具身（模擬與真機、不同運動學/相機/手數）遷移，解決既有 action model 在多指精細協調上做不到的事。_
- **[ThinkBackVLA: Reason What Broke, Return to the Familiar for Retraining-Free Adaptation to Compound Mid-Task Changes](https://arxiv.org/abs/2612.42533)** — `VLA` · 2026-12-30
  - _開了一條新軸：不是微調也不是加提示，而是在凍結 VLA 的輸入空間做『場景正典化 + 動作回傳』的免訓練測試時適應，並用四段式計畫(what/from where/how/to where)定位斷裂子目標，做到複合中途變更下 69% 成功率（語言提示 1%、先把機械手移過去 21%），解決了既有 frozen policy 在陌生場景必然失敗、且『正確思考』本身不足以驅動執行這個長期卡點。_

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._