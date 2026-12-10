# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 5512 papers · 2026-07-08 → 2026-12-10 · ⚡ 414 · 🔧 3669 · 📖 1429

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  █████··················· 354
learned                    ██████████████████······ 1186
hybrid                     ████████████············ 782
generative                 ██████·················· 372
3R-SLAM-hybrid             ························ 16
VLA                        ████████████████████████ 1546
world-model-as-policy      █████████··············· 575
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W43 | W44 | W45 | W46 | W47 | W48 | W49 | W50 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 18 | 24 | 23 | 14 | 19 | 18 | 12 | 12 |
| learned | 84 | 76 | 67 | 43 | 54 | 51 | 58 | 57 |
| hybrid | 60 | 30 | 39 | 32 | 21 | 40 | 36 | 50 |
| generative | 24 | 8 | 14 | 20 | 24 | 20 | 27 | 18 |
| 3R-SLAM-hybrid | · | · | · | · | · | 1 | 1 | · |
| VLA | 111 | 82 | 75 | 54 | 84 | 76 | 90 | 90 |
| world-model-as-policy | 34 | 23 | 29 | 13 | 34 | 41 | 29 | 32 |
| **total** | **331** | **243** | **247** | **176** | **236** | **247** | **253** | **259** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 708
fixed-lag                  █······················· 40
incremental                ███████████············· 645
per-scene                  ███████████████········· 912
feed-forward               ████████████████████████ 1464
temporal-transformer-rolling ███████████············· 697
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 1997
navigation                 ██████████·············· 847
spatial-reasoning          █████··················· 454
reconstruction             ████···················· 342
pose                       ███····················· 254
tracking                   ██······················ 177
mapping                    █······················· 110
VSLAM                      █······················· 93
depth                      █······················· 72
VIO                        █······················· 68
occupancy                  ························ 28
VO                         ························ 16
SfM                        ························ 15
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1290
scene-graph                ████████················ 405
pointmap                   ██████·················· 329
sparse                     █████··················· 275
3DGS                       █████··················· 250
mesh                       ███····················· 171
BEV                        ██······················ 131
voxel                      ██······················ 112
implicit-sdf               █······················· 54
NeRF                       █······················· 30
HD-map                     ························ 26
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 1838
multi-modal                ███████████████████····· 1432
RGBD                       ██████·················· 484
LiDAR                      █······················· 107
IMU                        █······················· 55
event                      █······················· 49
stereo                     █······················· 48
4D-radar                   ························ 26
sonar                      ························ 12
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[Dataset as Policy: Generalizing Dexterity through Agentic Composition](https://arxiv.org/abs/2612.14378)** — `VLA` · 2026-12-10
  - _提出 Dataset as Policy：把 300 小時示範切成 contact snippets 並建成可組合圖，讓 coding agent 以立體視覺與觸覺擬合、規劃並補寫動作，首次實現零策略訓練、零新示範下跨未見物體與任務的靈巧操作泛化（新軸：agentic composition of contact motions）。_
- **[Large Language Models Can Edit Robot Policies in Weight Space](https://arxiv.org/abs/2612.14417)** — `VLA` · 2026-12-10
  - _開啟以 LLM 在權重空間即時改寫已部署控制策略（System 2 直接改 System 1 權重）的新能力軸，無需重訓或故障類型資訊即可在 32 個故障中恢復 30 個並產生訓練未學過的行為。_
- **[Loss Goes Down, the Robot Picks the Wrong Bowl: Embodied Priors Make Coding Agents Lifelong Robot Learners](https://arxiv.org/abs/2612.14682)** — `VLA` · 2026-12-10
  - _將 agentic embodied continual learning 形式化為序列決策問題，並提出以具身先驗（操作階段結構、反事實探針鏈、配對驗證）作為編碼代理的觀測介面，解決「loss 下降但機器人拿錯物件」的既有盲點，開闢持續 VLA 學習中『用什麼信號判斷遺忘』的新軸。_
- **[StateWAM: Persistent World State for World Action Models](https://arxiv.org/abs/2612.11841)** — `world-model-as-policy` · 2026-12-09
  - _首度為 world-action model 引入顯式持久 3D 世界狀態（voxel 融合＋可見性修正過期證據＋proprioception 條件化記憶），開出「跨決策狀態保持」這條新軸，使全視角遮蔽零樣本成功率 +24.3pp、長時程 +42.5pp——此前 WAM 完全做不到。_
- **[Kinodynamic Motion Diffusion via Temporal-Difference Learning](https://arxiv.org/abs/2612.12040)** — `world-model-as-policy` · 2026-12-09
  - _把 TD 學習接進 motion diffusion world model：value function 承載 horizon 使 world model 可小、並以 Rolling Value Guidance 在噪聲幀上做 value-gradient 步，解了既有 diffusion 規劃器無法到達預測窗外目標、且計畫不可執行的問題；新增『value 承載 horizon + kinodynamic transition（tracker/物理放進 transition）』這條方法軸。_
- **[WrenchVLA: Learning Direct Wrench Control from Motion Demonstrations](https://arxiv.org/abs/2612.12116)** — `VLA` · 2026-12-09
  - _把 VLA 的動作空間從 pose trajectory 改為 end-effector wrench（力／力矩直控），並用可微分機器人模型＋動力學損失，僅靠既有的動作示範即可訓練，繞開了 wrench 標註稀缺的限制，解決了既有 VLA「無法直接命令接觸力、只能交給低層控制器」的缺口。_
- **[SAM 4D: Temporally Coherent Online Object Reconstruction](https://arxiv.org/abs/2612.12129)** — `generative` · 2026-12-09
  - _首次把 consistency 的信號來源從外部幾何估計器（mono depth / VGGT）換成單圖 3D 生成器自身可線性解碼的 visibility 內部表示，並利用 pose→shape 的注意力非對稱性只穩定 shape token，使原本 per-frame 的生成器成為 online streaming 的時序一致重建器——這是新的一致性來源軸與串流能力，而非既有範例的場景套用。_
- **[Contact as a Unified World-Model Interface for Humanoid Whole-Body Interaction](https://arxiv.org/abs/2612.12429)** — `world-model-as-policy` · 2026-12-09
  - _把世界模型的環境表徵從「機器人狀態 + 局部地形高度」換成「成對 body-surface contact token」，並用可微幾何查詢把尚未接觸的鄰近面也編碼進去，因而能在撞擊前預測接觸、用同一組 token 同時預測機器人與可移動物體狀態、且讓策略梯度穿過接近中的幾何——這是一條此前人形世界模型做不到的表徵軸（靜態地形與可移動物體統一介面 + 接觸前瞻）。_

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._