# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 5008 papers · 2026-07-08 → 2026-11-26 · ⚡ 380 · 🔧 3292 · 📖 1336

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  ██████·················· 331
learned                    ███████████████████····· 1072
hybrid                     ████████████············ 696
generative                 ██████·················· 327
3R-SLAM-hybrid             ························ 16
VLA                        ████████████████████████ 1368
world-model-as-policy      █████████··············· 515
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W41 | W42 | W43 | W44 | W45 | W46 | W47 | W48 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 13 | 8 | 18 | 24 | 23 | 14 | 19 | 18 |
| learned | 50 | 26 | 84 | 76 | 67 | 43 | 54 | 51 |
| hybrid | 34 | 17 | 60 | 30 | 39 | 32 | 21 | 40 |
| generative | 11 | 13 | 24 | 8 | 14 | 20 | 24 | 20 |
| 3R-SLAM-hybrid | · | 1 | · | · | · | · | · | 1 |
| VLA | 87 | 65 | 111 | 82 | 75 | 54 | 84 | 76 |
| world-model-as-policy | 28 | 23 | 34 | 23 | 29 | 13 | 34 | 41 |
| **total** | **223** | **153** | **331** | **243** | **247** | **176** | **236** | **247** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 630
fixed-lag                  █······················· 38
incremental                ██████████·············· 560
per-scene                  ████████████████········ 856
feed-forward               ████████████████████████ 1302
temporal-transformer-rolling ███████████············· 619
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 1742
navigation                 ███████████············· 780
spatial-reasoning          ██████·················· 406
reconstruction             ████···················· 308
pose                       ███····················· 234
tracking                   ██······················ 157
mapping                    █······················· 101
VSLAM                      █······················· 83
depth                      █······················· 66
VIO                        █······················· 65
occupancy                  ························ 24
SfM                        ························ 15
VO                         ························ 15
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1141
scene-graph                ████████················ 373
pointmap                   ██████·················· 295
sparse                     █████··················· 249
3DGS                       █████··················· 227
mesh                       ███····················· 152
BEV                        ███····················· 121
voxel                      ██······················ 102
implicit-sdf               █······················· 51
NeRF                       █······················· 30
HD-map                     █······················· 24
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 1662
multi-modal                ██████████████████······ 1242
RGBD                       ██████·················· 444
LiDAR                      █······················· 101
IMU                        █······················· 51
event                      █······················· 47
stereo                     █······················· 45
4D-radar                   ························ 25
sonar                      ························ 11
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[SplatWAM: Splatting World Action Models for Real-Time 3D Imagination](https://arxiv.org/abs/2611.33467)** — `world-model-as-policy` · 2026-11-26
  - _⚡：把 world model 的內部狀態從 pixel/latent 改為顯式 3D Gaussian primitives，直接預測 action-conditioned Gaussian 狀態並可任意視角 rasterize，開闢「3DGS 作為 world-model 狀態表徵」的新軸，同時支撐即時 3D 想像與 policy。_
- **[Escapingthe instruction blackhole of vision-language-action policies via optimal-transport wormholes](https://arxiv.org/abs/2611.34280)** — `VLA` · 2026-11-26
  - _提出 instruction black hole 的形式化與 optimal-transport 狀態重定位，首度讓凍結的 VLA 策略能在執行中切換指令，開闢測試時狀態重定位這條新能力軸。_
- **[Beyond Natural-Language Instructions: Temporal Logic as a Task Language for VLA Models with Visual-Logical Fusion](https://arxiv.org/abs/2611.34352)** — `VLA` · 2026-11-26
  - _以時序邏輯取代自然語言作為 VLA 任務介面，並用型別圖編碼器與視覺-邏輯融合把長時序與邏輯依賴顯式注入策略，開闢「任務語言」這條新軸；LIBERO-Mem 無觀測歷史下 65.0% vs 45.0% 展示既有 NL-VLA 做不到的能力。_
- **[$\mu$MPC: Microsecond-Scale Nonlinear and World Model Control from Edge to GPU via Koopman-Linearized Precompilation](https://arxiv.org/abs/2611.34597)** — `world-model-as-policy` · 2026-11-26
  - _把 Koopman 世界模型的有限時域控制-輸出映射預編譯成只含動作變數的 KC-QP，使決策變數數目與 lifted 維度解耦——這是一條新的「預編譯動作空間 MPC」軸，讓高維學習世界模型的約束 MPC 從 GPU 實驗室規模降到 168 MHz MCU 上 24 ms、桌機 CPU 23 µs 的即時可部署能力（此前做不到），並用可微 KC-QP 把控制迴路接回動力學學習。_
- **[FoveaWAM: Role-Aware 4D World-Action Modeling for Dynamic Manipulation](https://arxiv.org/abs/2611.31705)** — `world-model-as-policy` · 2026-11-25
  - _把 world-action model 的預測精度按角色解耦（目標用 metric SE(3) 軌跡、周邊用 sparse 3D flow、靜態直接沿用當前幀），開出「非稠密視頻預測的 4D 世界表徵」這條新軸，讓 policy 在 15ms 內閉環決策，解掉既有 video world-action 模型因延遲而在移動物體操作上做不到的事。_
- **[Sparks of Weight-Space Programming for Robot Foundation Models](https://arxiv.org/abs/2611.31715)** — `VLA` · 2026-11-25
  - _提出一條新方法軸：讓語言模型代理直接讀寫已部署 VLA 策略的權重，靠改寫行動 expert 中近沉默神經元（約 0.0002% 參數）注入指定修正行為，做到無需收資料、示範或微調即可修復 RFM 反覆出現的失敗——這是先前只能靠重訓/補資料才能達成的新能力（僅限模擬 pi0.5 的概念驗證）。_
- **[RESET: One Demonstration, One Verified World, Self-Improved Skills Across Embodiments](https://arxiv.org/abs/2611.31894)** — `world-model-as-policy` · 2026-11-25
  - _首創「單次真實示範即世界模型＋凍結成功判準＋保真度驗證參照」三合一，令真機技能自演化不再依賴 GT scorer 或可重置環境，並可把驗證過的世界與判準零示範轉移到未見本體——開的是「示範即規格／可驗證世界」這條新軸，而非再把 LLM coding agent 套到某場景；另附重建誤差注入實驗量化「哪些重建缺陷會誤導練習、哪些可容忍」，給 sim-to-real 保真度一個可量化解。_
- **[ActiveBridge: Scaling Active Prior for Robots through Egocentric Perception-Interaction Modeling](https://arxiv.org/abs/2611.32098)** — `world-model-as-policy` · 2026-11-25
  - _把 head action（主動取景）提升為與手腕動作並列的可學習動作維度，並用人類 egocentric 影片的頭-腕同步軌跡做 world-action 監督，讓機器人在單一頭戴相機下能主動尋找被遮擋的資訊——這是既有被動 VLA 做不到的新能力軸。_

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._