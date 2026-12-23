# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 6033 papers · 2026-07-08 → 2026-12-23 · ⚡ 461 · 🔧 4057 · 📖 1515

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  █████··················· 382
learned                    ██████████████████······ 1316
hybrid                     ████████████············ 867
generative                 ██████·················· 409
3R-SLAM-hybrid             ························ 17
VLA                        ████████████████████████ 1727
world-model-as-policy      █████████··············· 633
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W45 | W46 | W47 | W48 | W49 | W50 | W51 | W52 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 23 | 14 | 19 | 18 | 12 | 20 | 14 | 6 |
| learned | 67 | 43 | 54 | 51 | 58 | 74 | 63 | 52 |
| hybrid | 39 | 32 | 21 | 40 | 36 | 61 | 48 | 27 |
| generative | 14 | 20 | 24 | 20 | 27 | 23 | 15 | 17 |
| 3R-SLAM-hybrid | · | · | · | 1 | 1 | · | 1 | · |
| VLA | 75 | 54 | 84 | 76 | 90 | 114 | 95 | 69 |
| world-model-as-policy | 29 | 13 | 34 | 41 | 29 | 37 | 32 | 24 |
| **total** | **247** | **176** | **236** | **247** | **253** | **329** | **268** | **195** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 783
fixed-lag                  █······················· 42
incremental                ███████████············· 731
per-scene                  ███████████████········· 993
feed-forward               ████████████████████████ 1629
temporal-transformer-rolling ███████████············· 740
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 2242
navigation                 ██████████·············· 909
spatial-reasoning          █████··················· 501
reconstruction             ████···················· 401
pose                       ███····················· 283
tracking                   ██······················ 199
mapping                    █······················· 126
VSLAM                      █······················· 98
depth                      █······················· 81
VIO                        █······················· 71
occupancy                  ························ 32
VO                         ························ 17
SfM                        ························ 16
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1409
scene-graph                ███████················· 429
pointmap                   ██████·················· 365
sparse                     █████··················· 298
3DGS                       █████··················· 280
mesh                       ███····················· 204
BEV                        ██······················ 143
voxel                      ██······················ 125
implicit-sdf               █······················· 59
NeRF                       █······················· 30
HD-map                     ························ 28
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 2040
multi-modal                ███████████████████····· 1594
RGBD                       ██████·················· 537
LiDAR                      █······················· 124
IMU                        █······················· 63
stereo                     █······················· 55
event                      █······················· 50
4D-radar                   ························ 28
sonar                      ························ 12
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[Canonical Observation Pretraining for Visuomotor Control](https://arxiv.org/abs/2612.31736)** — `VLA` · 2026-12-23
  - _將視角變化顯式建模為 SO(3) 旋轉並把特徵 warp 到共享 canonical frame，把「視角」保留為可恢復潛變量而非靠渲染/等變架構/3D 輸入硬編碼，無需 pose 即可在未見視角上泛化（78% vs 50%），開了一條 view-canonicalization pretraining 的新方法軸。_
- **[Act by Drawing: Robot Actions as Pixels for World Action Models](https://arxiv.org/abs/2612.32223)** — `world-model-as-policy` · 2026-12-23
  - _把動作與本體狀態直接渲染成視頻畫布內的 canonical action panel 像素，使預訓練視頻生成器零改動即可充當策略（無獨立 action module/token、無非視覺損失、解析式解碼），首次在純視頻生成目標下統一單臂/雙臂/手持三類 embodiment——開的是「action-as-pixel」這條新表示軸。_
- **[ChangeJEPA: Learning and Planning in the Space of Changes](https://arxiv.org/abs/2612.32781)** — `world-model-as-policy` · 2026-12-23
  - _把 world model 的預測目標軸從「重建未來 embedding／像素」改成「只預測任務相關的幾何變化量（位置、角度、表觀尺度）」，並理論證明只預測變化即可保持相同的 plan ranking 與最優決策；用 2–6 個純量/horizon 就在四個任務達 90.61% 成功率，直接解掉 JEPA 把容量浪費在靜態場景特徵上的既有問題。_
- **[MirrorMan: Closing the Loop from Monocular Video to Real-Time Humanoid Imitation](https://arxiv.org/abs/2612.34555)** — `world-model-as-policy` · 2026-12-23
  - _以「機器人執行動作與真實人類一致」這一單一系統級目標，把 pose estimation→retargeting→tracking 的開環串聯整條鏈路改為端到端可微閉環：透過學習得到的可微 world model 反向傳遞解析梯度，並把前兩階段從硬目標降為引導先驗，使單目視頻驅動的人形模仿在因果流、掉幀與控制延遲下仍能實時穩定（跌倒減少 2.6–14×），這是既有開環 cascade 範式做不到的能力。_
- **[Retriever: Composing the Perception-Reasoning-Action Loop for Long-Horizon Manipulation](https://arxiv.org/abs/2607.17213)** — `VLA` · 2026-12-22
  - _提出 Flows（帶顯式時鐘與同步策略的有狀態因果流函數）這一新的時間組合抽象軸：把過去埋在 schedule-dependent glue 裡的異步感知—記憶—VLM 規劃—技能—控制迴路，形式化為具函數確定性的可執行計算圖，首次讓長時程閉環物理管線同時具備可重放、可調試與可微分，屬既有 robotics 無法做到的新能力。_
- **[Action-coordinate world models for precise control from offline data](https://arxiv.org/abs/2612.29612)** — `world-model-as-policy` · 2026-12-22
  - _提出 action-coordinates 潛在表示（動作線性作用、目標恆在原點），把規劃結構從 planner 搬進表示本身，並給出存在性/可學習性理論與封閉式最優策略——在 world model 的表示軸上開出一個此前沒有的方法軸，讓高維視覺觀測下的精確控制不再依賴 planner 走路徑。_
- **[C4RT: Complete 4D Reconstruction and Tracking, No Surface Left Behind](https://arxiv.org/abs/2612.29812)** — `generative` · 2026-12-22
  - _首個像素對齊的完整（amodal）4D 重建與追蹤：生成式編碼器抽樣相機空間 3D latent set，Ray 解碼器沿每條光線輸出多個表面交點（含被遮擋表面），Motion 解碼器可跨幀追蹤可見與隱藏點——把既有 depth/point-tracker 只能覆蓋可見表面的範式推上遮擋幾何這條新軸。_
- **[CoWM-Forecast: A Collaborative Occupancy World Model for Dynamic 4D Scene Forecasting](https://arxiv.org/abs/2612.29959)** — `generative` · 2026-12-22
  - _首次把 ego-only 的 occupancy world model 擴展為 V2V 協同預測：用共享 codebook 的離散 BEV token 在通訊受限下壓縮傳輸，並以跨智能體上下文編碼器融合鄰車觀測，解掉單車遮擋/超視距無法預測的既有瓶頸——新在「協同多智能體 + 帶寬受限 token 傳輸」這條方法軸，而非僅換場景。_

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._