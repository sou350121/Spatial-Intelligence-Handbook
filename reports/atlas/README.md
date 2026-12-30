# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 6281 papers · 2026-07-08 → 2026-12-30 · ⚡ 489 · 🔧 4240 · 📖 1552

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  █████··················· 391
learned                    ██████████████████······ 1368
hybrid                     ████████████············ 907
generative                 ██████·················· 427
3R-SLAM-hybrid             ························ 18
VLA                        ████████████████████████ 1822
world-model-as-policy      █████████··············· 666
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W46 | W47 | W48 | W49 | W50 | W51 | W52 | W53 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 14 | 19 | 18 | 12 | 20 | 14 | 11 | 4 |
| learned | 43 | 54 | 51 | 58 | 74 | 63 | 72 | 33 |
| hybrid | 32 | 21 | 40 | 36 | 61 | 48 | 47 | 20 |
| generative | 20 | 24 | 20 | 27 | 23 | 15 | 22 | 13 |
| 3R-SLAM-hybrid | · | · | 1 | 1 | · | 1 | · | 1 |
| VLA | 54 | 84 | 76 | 90 | 114 | 95 | 120 | 46 |
| world-model-as-policy | 13 | 34 | 41 | 29 | 37 | 32 | 46 | 13 |
| **total** | **176** | **236** | **247** | **253** | **329** | **268** | **318** | **130** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 824
fixed-lag                  █······················· 42
incremental                ███████████············· 774
per-scene                  ███████████████········· 1040
feed-forward               ████████████████████████ 1694
temporal-transformer-rolling ███████████············· 766
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 2355
navigation                 ██████████·············· 940
spatial-reasoning          █████··················· 530
reconstruction             ████···················· 424
pose                       ███····················· 296
tracking                   ██······················ 204
mapping                    █······················· 134
VSLAM                      █······················· 101
depth                      █······················· 84
VIO                        █······················· 73
occupancy                  ························ 33
VO                         ························ 19
SfM                        ························ 17
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1469
scene-graph                ███████················· 448
pointmap                   ██████·················· 383
sparse                     █████··················· 308
3DGS                       █████··················· 298
mesh                       ████···················· 218
BEV                        ██······················ 149
voxel                      ██······················ 126
implicit-sdf               █······················· 60
NeRF                       █······················· 31
HD-map                     ························ 29
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 2145
multi-modal                ███████████████████····· 1667
RGBD                       ██████·················· 567
LiDAR                      █······················· 130
IMU                        █······················· 65
stereo                     █······················· 56
event                      █······················· 50
4D-radar                   ························ 31
sonar                      ························ 13
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[SLALOM: Streaming Localization And Long-term Object Mapping from Video](https://arxiv.org/abs/2612.42257)** — `3R-SLAM-hybrid` · 2026-12-30
  - _首次把 feed-forward 多視圖 transformer 的 amodal 3D cuboid + 語意嵌入輸出接進一個持續存在的實例級物件地圖，並以長程物件關聯當作約束回灌增量 camera-object factor graph，使物件測繪與定位雙向互強——在純 RGB streaming、無 GT 位姿下同時給出軌跡與持久物件地圖（此前的 feed-forward 3R 只有場景幾何、沒有可跨時序追蹤的物件身份），開的是「物件級持久表示作為定位錨點」這條新軸。_
- **[DexHarness: Harness Learning for Dexterous Manipulation](https://arxiv.org/abs/2612.42300)** — `VLA` · 2026-12-30
  - _開出「凍結前沿模型權重、改為訓練 agent harness」這條新方法軸：coding agent 兩階段（預訓練抽取共享操作原理/可重用工具 → 並行後訓練任務策略併入技能庫）把 15 個 Dexterous 任務平均成功率 44.7%→76.3%，且無需再優化即可跨版本、跨具身（模擬與真機、不同運動學/相機/手數）遷移，解決既有 action model 在多指精細協調上做不到的事。_
- **[ThinkBackVLA: Reason What Broke, Return to the Familiar for Retraining-Free Adaptation to Compound Mid-Task Changes](https://arxiv.org/abs/2612.42533)** — `VLA` · 2026-12-30
  - _開了一條新軸：不是微調也不是加提示，而是在凍結 VLA 的輸入空間做『場景正典化 + 動作回傳』的免訓練測試時適應，並用四段式計畫(what/from where/how/to where)定位斷裂子目標，做到複合中途變更下 69% 成功率（語言提示 1%、先把機械手移過去 21%），解決了既有 frozen policy 在陌生場景必然失敗、且『正確思考』本身不足以驅動執行這個長期卡點。_
- **[PhyStory Technical Report: Persistent Chronological Memory and Real-Time Egocentric World Modeling](https://arxiv.org/abs/2612.42818)** — `generative` · 2026-12-30
  - _以「按時間順序保留的長期記憶」作為方法軸的核心：每 30 fps 的 chunk 都對帶有相機位姿、手部骨架和時間戳的 2,048 幀歷史做端到端注意力（約 17 分鐘），而非既有世界模型的 camera-overlap 檢索或滑動窗，讓模型在物體離開視野後仍能回想起互動後的場景狀態；並用 FlowDelta 線性注意力 + block-sparse 混合骨幹把長歷史變為可負擔，再蒸餾出 3-step 實時版本。_
- **[Dive2Sky: Onboard Closure for Agent-Operated Aerial Manipulation](https://arxiv.org/abs/2612.42826)** — `VLA` · 2026-12-30
  - _開了一條新能力軸：把通用 computer-use agent 的操作契約改成「hover-to-hover 原子技能 + 機上驗證與拒答」的 onboard closure，解掉 agent 需要可凍結中間狀態、而空中機械臂只能懸停的既有不可能，並以全機身旋翼淨空預檢與機上失敗偵測保證接觸安全。_
- **[Giving LLM Agents a Body: Zero-Shot Whole-Body Operation of Humanoid Robots](https://arxiv.org/abs/2612.43096)** — `VLA` · 2026-12-30
  - _把 VLA 範式換成「CLI agent + 短指令工具層 + 每次動作回執（位移/缺失/指尖觸覺）」的閉環自糾錯介面，實現零機器人訓練的全身 loco-manipulation，且在未見任務上 70.0%→68.3% 幾乎不衰減（VLA 86%→33.3% 崩塌），是 VLA→agentic-LLM-as-policy 這條新方法軸上的具體能力突破。_
- **[Relay Forcing: Real-Time Streaming Video Generation at 1.58 NFE](https://arxiv.org/abs/2612.43772)** — `world-model-as-policy` · 2026-12-30
  - _提出 Relay Forcing：先在學生的 streaming regime 內預訓練 relay teacher，使 DMD 蒸餾同質化，只專注減步；新增「trajectory head + 1.58 NFE unroll 8 ODE steps」的蒸餾軸，有別於既有異質蒸餾（同時要處理 bidirectional→causal 注意力與 exposure bias），並達到 27.3/25.2 FPS 即時串流生成。_
- **[Gamma-Zero ($γ_0$): A Coarse-to-Fine World-Action Model for Humanoid Loco-Manipulation](https://arxiv.org/abs/2612.44265v1)** — `world-model-as-policy` · 2026-12-29
  - _提出「interaction-mediated asymmetric attention」把「手-物互動意圖」與「全身運動實現」解耦——同一互動可由多種全身動作實現，因而能直接用 11,000 小時以人為中心的 egocentric 人類示範（含不同程度動作標註）訓練三層（System2 世界預測→System1 全身動作→System0 高頻控制器）world-action model，開了一條繞開人形全身示範成本的全新學習軸線。_

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._