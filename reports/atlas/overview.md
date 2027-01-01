# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 6405 papers · 2026-07-08 → 2027-01-01 · ⚡ 505 · 🔧 4324 · 📖 1576

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  █████··················· 401
learned                    ██████████████████······ 1390
hybrid                     ████████████············ 923
generative                 ██████·················· 436
3R-SLAM-hybrid             ························ 18
VLA                        ████████████████████████ 1873
world-model-as-policy      █████████··············· 680
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W46 | W47 | W48 | W49 | W50 | W51 | W52 | W53 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 14 | 19 | 18 | 12 | 20 | 14 | 11 | 14 |
| learned | 43 | 54 | 51 | 58 | 74 | 63 | 72 | 55 |
| hybrid | 32 | 21 | 40 | 36 | 61 | 48 | 47 | 37 |
| generative | 20 | 24 | 20 | 27 | 23 | 15 | 22 | 22 |
| 3R-SLAM-hybrid | · | · | 1 | 1 | · | 1 | · | 1 |
| VLA | 54 | 84 | 76 | 90 | 114 | 95 | 120 | 99 |
| world-model-as-policy | 13 | 34 | 41 | 29 | 37 | 32 | 46 | 27 |
| **total** | **176** | **236** | **247** | **253** | **329** | **268** | **318** | **255** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 848
fixed-lag                  █······················· 45
incremental                ███████████············· 795
per-scene                  ███████████████········· 1058
feed-forward               ████████████████████████ 1721
temporal-transformer-rolling ███████████············· 779
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 2418
navigation                 █████████··············· 956
spatial-reasoning          █████··················· 539
reconstruction             ████···················· 434
pose                       ███····················· 301
tracking                   ██······················ 212
mapping                    █······················· 139
VSLAM                      █······················· 104
depth                      █······················· 85
VIO                        █······················· 74
occupancy                  ························ 33
VO                         ························ 19
SfM                        ························ 17
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1496
scene-graph                ███████················· 456
pointmap                   ██████·················· 392
sparse                     █████··················· 314
3DGS                       █████··················· 304
mesh                       ████···················· 224
BEV                        ██······················ 150
voxel                      ██······················ 129
implicit-sdf               █······················· 62
NeRF                       ························ 31
HD-map                     ························ 30
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 2195
multi-modal                ███████████████████····· 1700
RGBD                       ██████·················· 574
LiDAR                      █······················· 132
IMU                        █······················· 67
stereo                     █······················· 61
event                      █······················· 50
4D-radar                   ························ 31
sonar                      ························ 13
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[PreMo: Decoding Motion Trajectory from Frozen Vision Language Models for Robot Manipulation](https://arxiv.org/abs/2612.47921)** — `VLA` · 2027-01-01
  - _把「frozen VLM 隱藏狀態已編碼動作軌跡」做成可讀出的新介面軸：前綴可執行的粗到細 B-spline 軌跡 tokenization，任一切片都能解出完整軌跡，單次 prefill 即可輸出粗軌跡再由幾何條件策略續寫，取代慢速文字指令生成（時間減 54%、成功率 +8.8pp、真機 93.3%）。_
- **[WeaveWAM: Weaving Public Human and Robotic Data into a Causal World Action Model](https://arxiv.org/abs/2612.48085)** — `world-model-as-policy` · 2027-01-01
  - _它引入了一類此前不存在的世界動作模型能力：以序列原點錨定的自生成視覺目標 + 非對稱 block-causal attention，把預測視界與控制刷新率解耦、讓動作專家可在不跑未來視頻生成的情況下做閉環更新，並用 3D 手-相機重建與手→夾爪橋接把 6 萬小時公開人類第一人稱視頻與機械數據統一訓練成 31B causal WAM。_
- **[VisionCoder: Reinforcing Physical Understanding by Reconstructing the World as Executable Code](https://arxiv.org/abs/2612.48731)** — `generative` · 2027-01-01
  - _提出「可執行模擬程式碼」作為 3D 表徵、以物理引擎執行可行性/動力學作為可驗證 RL 獎勵，開出第三條物理理解監督軸（既非 QA 也非機器人軌跡），不依賴標註/參考代碼/軌跡即可隨 3D 資產擴展，且單物體重建訓練零樣本遷移到空間問答與操作任務——這是既有軌道（題問答無交互、agentic 訓練綁 embodiment）都做不到的。_
- **[Do We Need Agents at Test Time? Rethinking Agentic Vision-and-Language Navigation](https://arxiv.org/abs/2612.49133)** — `VLA` · 2027-01-01
  - _提出 A2G：把 agentic 推理從測試時 online LLM 決策整體移到 offline 多智能體協作編譯成可執行的政策圖，以零 online planning-agent 呼叫在 R2R-CE Val-Unseen 取得 82.1% SR（僅用 5% 訓練數據）並超越所有 online-agent 方法——開出「消除 test-time 推理計算」這條新軸，並對『VLN 是否需要在測試時部署規劃代理』這一爭議給出可量化的否定答案。_
- **[Can Large Language Models Directly Construct Neural Robot Policies?](https://arxiv.org/abs/2612.45610)** — `VLA` · 2026-12-31
  - _提出 weight-space programming，讓 LLM 直接設計網路並設定權重、以閉環執行軌跡迭代修正，完全不靠梯度式策略訓練，且單一凍結參數跨 40 個 LIBERO 任務，開闢「免梯度直接構造機器人策略」的新方法軸。_
- **[SchemaRUA: Bootstrapping and Re-Bootstrapping Motor Skills for Robot-Use Agents](https://arxiv.org/abs/2612.45878)** — `generative` · 2026-12-31
  - _新增了一條持續終身技能庫軸：以凍結基礎模型從空庫自我開機（bootstrapping）、僅憑無故障標註的運動報告在短時校準行走（零新模型呼叫）下偵測結構性故障並重寫、同時封存舊步態而不遺忘，量化解掉既有 RUA「原地覆寫腳本、遇結構故障即崩」的既有做不到的事（返回試驗回收 745/768 vs 435/768）。_
- **[One Action Protocol for All Robots](https://arxiv.org/abs/2612.45982)** — `VLA` · 2026-12-31
  - _提出可擴展的 111D 統一動作介面 + 每機 bounded whole-body 最佳化/幾何手部重定向的 System0 執行層，把「上游動作意圖」與「硬體致動」解耦，首次在臂/多指手/移動操作器/四足/人形上讓凍結的 System1 策略零樣本跨三種異質構型遷移——開的是跨具身動作協定與獨立演化的執行層這條新軸，而非又一個 VLA 應用。_
- **[Code-Guided Policy Learning](https://arxiv.org/abs/2612.46251)** — `VLA` · 2026-12-31
  - _開了一條新軸：以 LLM coding agent 生成的可執行程式作為 closed-loop programmatic teacher，用 privileged simulator state 對 RGB 神經策略做 on-policy 蒸餾，並讓 agent 依學生失敗反覆改寫教師程式——取代「agent 直接控機器（高延遲）」與「離線示範蒸餾（轉移弱）」兩種既有做法，3–4.5M 參數即達 98.4%/94.4%。_

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._