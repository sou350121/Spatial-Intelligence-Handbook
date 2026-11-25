# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 4941 papers · 2026-07-08 → 2026-11-25 · ⚡ 376 · 🔧 3244 · 📖 1321

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  ██████·················· 329
learned                    ███████████████████····· 1054
hybrid                     ████████████············ 689
generative                 ██████·················· 321
3R-SLAM-hybrid             ························ 16
VLA                        ████████████████████████ 1345
world-model-as-policy      █████████··············· 504
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W41 | W42 | W43 | W44 | W45 | W46 | W47 | W48 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 13 | 8 | 18 | 24 | 23 | 14 | 19 | 16 |
| learned | 50 | 26 | 84 | 76 | 67 | 43 | 54 | 33 |
| hybrid | 34 | 17 | 60 | 30 | 39 | 32 | 21 | 33 |
| generative | 11 | 13 | 24 | 8 | 14 | 20 | 24 | 14 |
| 3R-SLAM-hybrid | · | 1 | · | · | · | · | · | 1 |
| VLA | 87 | 65 | 111 | 82 | 75 | 54 | 84 | 53 |
| world-model-as-policy | 28 | 23 | 34 | 23 | 29 | 13 | 34 | 30 |
| **total** | **223** | **153** | **331** | **243** | **247** | **176** | **236** | **180** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 619
fixed-lag                  █······················· 37
incremental                ██████████·············· 555
per-scene                  ████████████████········ 847
feed-forward               ████████████████████████ 1272
temporal-transformer-rolling ████████████············ 611
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 1709
navigation                 ███████████············· 768
spatial-reasoning          ██████·················· 397
reconstruction             ████···················· 304
pose                       ███····················· 234
tracking                   ██······················ 154
mapping                    █······················· 98
VSLAM                      █······················· 83
depth                      █······················· 66
VIO                        █······················· 65
occupancy                  ························ 24
SfM                        ························ 15
VO                         ························ 14
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1117
scene-graph                ████████················ 370
pointmap                   ██████·················· 292
sparse                     █████··················· 246
3DGS                       █████··················· 223
mesh                       ███····················· 150
BEV                        ███····················· 121
voxel                      ██······················ 102
implicit-sdf               █······················· 51
NeRF                       █······················· 30
HD-map                     █······················· 24
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 1629
multi-modal                ██████████████████······ 1224
RGBD                       ██████·················· 440
LiDAR                      █······················· 100
IMU                        █······················· 51
event                      █······················· 46
stereo                     █······················· 45
4D-radar                   ························ 25
sonar                      ························ 11
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[FoveaWAM: Role-Aware 4D World-Action Modeling for Dynamic Manipulation](https://arxiv.org/abs/2611.31705)** — `world-model-as-policy` · 2026-11-25
  - _把 world-action model 的預測精度按角色解耦（目標用 metric SE(3) 軌跡、周邊用 sparse 3D flow、靜態直接沿用當前幀），開出「非稠密視頻預測的 4D 世界表徵」這條新軸，讓 policy 在 15ms 內閉環決策，解掉既有 video world-action 模型因延遲而在移動物體操作上做不到的事。_
- **[Sparks of Weight-Space Programming for Robot Foundation Models](https://arxiv.org/abs/2611.31715)** — `VLA` · 2026-11-25
  - _提出一條新方法軸：讓語言模型代理直接讀寫已部署 VLA 策略的權重，靠改寫行動 expert 中近沉默神經元（約 0.0002% 參數）注入指定修正行為，做到無需收資料、示範或微調即可修復 RFM 反覆出現的失敗——這是先前只能靠重訓/補資料才能達成的新能力（僅限模擬 pi0.5 的概念驗證）。_
- **[RESET: One Demonstration, One Verified World, Self-Improved Skills Across Embodiments](https://arxiv.org/abs/2611.31894)** — `world-model-as-policy` · 2026-11-25
  - _首創「單次真實示範即世界模型＋凍結成功判準＋保真度驗證參照」三合一，令真機技能自演化不再依賴 GT scorer 或可重置環境，並可把驗證過的世界與判準零示範轉移到未見本體——開的是「示範即規格／可驗證世界」這條新軸，而非再把 LLM coding agent 套到某場景；另附重建誤差注入實驗量化「哪些重建缺陷會誤導練習、哪些可容忍」，給 sim-to-real 保真度一個可量化解。_
- **[ActiveBridge: Scaling Active Prior for Robots through Egocentric Perception-Interaction Modeling](https://arxiv.org/abs/2611.32098)** — `world-model-as-policy` · 2026-11-25
  - _把 head action（主動取景）提升為與手腕動作並列的可學習動作維度，並用人類 egocentric 影片的頭-腕同步軌跡做 world-action 監督，讓機器人在單一頭戴相機下能主動尋找被遮擋的資訊——這是既有被動 VLA 做不到的新能力軸。_
- **[CodeWAM: A Code World Action Model for End-to-End Autonomous Driving](https://arxiv.org/abs/2611.32483)** — `world-model-as-policy` · 2026-11-25
  - _把 ego dynamics 以可執行程式顯式表示、與學習式場景世界模型解耦，開出 program-as-dynamics 這條新表徵軸，讓 planner 能同時查詢「會到哪」與「怎麼過去」，且無需重訓即可遷移到 Hydra-MDP/DrivoR 等既有 planner。_
- **[DeRail: Escaping Trajectory Priors via Counterfactual Action Steering for Mid-Execution Instruction Switching](https://arxiv.org/abs/2611.28803)** — `VLA` · 2026-11-24
  - _開了一條新的方法軸：以同一策略的「反事實指令」動作差分作為 test-time 對照基線來移除軌跡先驗（training-free、model-agnostic），首次讓固定指令訓練的 VLA/WAM 具備執行中換指令的閉環重定向能力（CALVIN 上 5.8%→54.6%，跨 5 種策略與真機）。_
- **[DexLatentWorld: 3D Cross-Embodiment Latent Action World Models for Zero-Shot Robotic Manipulation](https://arxiv.org/abs/2611.30907)** — `world-model-as-policy` · 2026-11-24
  - _把動作空間定義在 3D 點雲幾何運動上、以對比學習對齊跨 embodiment 的 latent action，並直接從預測幾何運動反解可執行指令（免 embodiment-specific action decoder），使 latent action space 本身成為跨形態可轉移的介面，實現未見夾爪幾何的 zero-shot 操控——這是跨 embodiment 動作對齊這條既有難軸上的新解法。_
- **[Going with the Flow: Koopman Behavioral Models as Pseudo Planners for Visuo-Motor Dexterity](https://arxiv.org/abs/2602.07413)** — `world-model-as-policy` · 2026-11-23
  - _提出 Unified Behavioral Models，把靈巧操作策略從反應式固定 horizon action chunking 改寫為視覺流—動作流耦合的行為動力系統，並以 Koopman 潛在線性模型作 pseudo planner，開了一條以結構化動力學換取時序一致性與反應性的新策略軸。_

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._