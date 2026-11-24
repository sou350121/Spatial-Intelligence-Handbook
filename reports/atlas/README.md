# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 4877 papers · 2026-07-08 → 2026-11-24 · ⚡ 368 · 🔧 3203 · 📖 1306

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  ██████·················· 325
learned                    ███████████████████····· 1046
hybrid                     ████████████············ 671
generative                 ██████·················· 316
3R-SLAM-hybrid             ························ 15
VLA                        ████████████████████████ 1329
world-model-as-policy      █████████··············· 493
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W41 | W42 | W43 | W44 | W45 | W46 | W47 | W48 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 13 | 8 | 18 | 24 | 23 | 14 | 19 | 12 |
| learned | 50 | 26 | 84 | 76 | 67 | 43 | 54 | 25 |
| hybrid | 34 | 17 | 60 | 30 | 39 | 32 | 21 | 15 |
| generative | 11 | 13 | 24 | 8 | 14 | 20 | 24 | 9 |
| 3R-SLAM-hybrid | · | 1 | · | · | · | · | · | · |
| VLA | 87 | 65 | 111 | 82 | 75 | 54 | 84 | 36 |
| world-model-as-policy | 28 | 23 | 34 | 23 | 29 | 13 | 34 | 19 |
| **total** | **223** | **153** | **331** | **243** | **247** | **176** | **236** | **116** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 612
fixed-lag                  █······················· 36
incremental                ██████████·············· 544
per-scene                  ████████████████········ 837
feed-forward               ████████████████████████ 1253
temporal-transformer-rolling ████████████············ 603
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 1678
navigation                 ███████████············· 758
spatial-reasoning          ██████·················· 388
reconstruction             ████···················· 301
pose                       ███····················· 232
tracking                   ██······················ 153
mapping                    █······················· 96
VSLAM                      █······················· 83
depth                      █······················· 65
VIO                        █······················· 64
occupancy                  ························ 24
SfM                        ························ 15
VO                         ························ 13
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1100
scene-graph                ████████················ 365
pointmap                   ██████·················· 288
sparse                     █████··················· 243
3DGS                       █████··················· 218
mesh                       ███····················· 147
BEV                        ███····················· 120
voxel                      ██······················ 98
implicit-sdf               █······················· 51
NeRF                       █······················· 30
HD-map                     █······················· 24
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 1603
multi-modal                ██████████████████······ 1204
RGBD                       ██████·················· 432
LiDAR                      █······················· 99
IMU                        █······················· 51
event                      █······················· 46
stereo                     █······················· 45
4D-radar                   ························ 25
sonar                      ························ 11
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[DeRail: Escaping Trajectory Priors via Counterfactual Action Steering for Mid-Execution Instruction Switching](https://arxiv.org/abs/2611.28803)** — `VLA` · 2026-11-24
  - _開了一條新的方法軸：以同一策略的「反事實指令」動作差分作為 test-time 對照基線來移除軌跡先驗（training-free、model-agnostic），首次讓固定指令訓練的 VLA/WAM 具備執行中換指令的閉環重定向能力（CALVIN 上 5.8%→54.6%，跨 5 種策略與真機）。_
- **[DexLatentWorld: 3D Cross-Embodiment Latent Action World Models for Zero-Shot Robotic Manipulation](https://arxiv.org/abs/2611.30907)** — `world-model-as-policy` · 2026-11-24
  - _把動作空間定義在 3D 點雲幾何運動上、以對比學習對齊跨 embodiment 的 latent action，並直接從預測幾何運動反解可執行指令（免 embodiment-specific action decoder），使 latent action space 本身成為跨形態可轉移的介面，實現未見夾爪幾何的 zero-shot 操控——這是跨 embodiment 動作對齊這條既有難軸上的新解法。_
- **[Going with the Flow: Koopman Behavioral Models as Pseudo Planners for Visuo-Motor Dexterity](https://arxiv.org/abs/2602.07413)** — `world-model-as-policy` · 2026-11-23
  - _提出 Unified Behavioral Models，把靈巧操作策略從反應式固定 horizon action chunking 改寫為視覺流—動作流耦合的行為動力系統，並以 Koopman 潛在線性模型作 pseudo planner，開了一條以結構化動力學換取時序一致性與反應性的新策略軸。_
- **[Skill-JEPA: Learning Planner-Aligned Action Spaces for World Models](https://arxiv.org/abs/2611.26825)** — `world-model-as-policy` · 2026-11-23
  - _Skill-JEPA 點名並修補了 world-model 規劃中長期被忽略的軸：planner 從高斯分佈取樣的候選與模型訓練時看到的結構化 state-dependent action 分佈錯配；它用 state-conditioned VAE 把短動作序列壓成 latent skill，並令其 prior 與 planner 的取樣分佈同為高斯，使 planner 的候選落在模型可信區間內。這不是換場景套用，而是重新設計 world model 的 action interface（planner-aligned action space），並在 3 個 JEPA 模型、4 個 planner 上讓成功率隨目標距離增加而穩定提升（42%→62%）。_
- **[Coherent Moment Propagation: Epistemic Uncertainty for Pre-trained Robot Policies](https://arxiv.org/abs/2611.26855)** — `generative` · 2026-11-23
  - _在 flow-matching policy 的 epistemic uncertainty 這條軸上，先證明 BayesDiff 的總變異隨 Euler 步數以 O(1/T) 衰減，再用 state–weight cross-covariance 的 CoMP 遞迴修正既有 test-time estimator 嚴重低估的問題，屬於新的不確定度傳播方法軸。_
- **[FlowScope: 3D Scene Flow Pretraining Improves Surgical Robot Policies](https://arxiv.org/abs/2611.26865)** — `world-model-as-policy` · 2026-11-23
  - _首創以 metric 3D scene flow 預測作為策略主幹的自監督預訓練軸，讓無標註臨床立體視頻可直接轉化為操作能力（針夾取 54%→90%），並以消融定量證明「尺度化 3D 運動」才是可遷移的空間信號（kinematics／2D tracks／單獨 depth／scale-free flow 皆顯著較弱），為「策略該用何種空間監督預訓練」這一既有爭議給出可量化答案。_
- **[Tripwire: Robot Agents that Program Their Own Interrupts under Human Disturbance](https://arxiv.org/abs/2611.27182)** — `VLA` · 2026-11-23
  - _在 agent↔policy 的耦合軸上開新徑：把 turn-based/固定頻率呼叫改為 agent 每次自行生成 event-driven tripwire 監控程式，policy 執行期間持續以輕量 VLM 查詢判斷是否中斷，解了既有 harness 在呼叫返回前無法重新決策的盲區（人機接觸率減半）。_
- **[Ego2Ego: Generative Visual Perspective Taking Across Collaborators](https://arxiv.org/abs/2611.27459)** — `generative` · 2026-11-23
  - _把 visual perspective taking 從離散 VQA／幾何重建推進到「生成協作者視角的連續第一人稱影片」這條新能力軸，且不需外部觀察相機，僅以共享 3D 幾何（scene coordinate map 渲染 + 3D ray-space 跨視角 token 對齊 + ego 視覺記憶補足視野外區域）作為跨視角生成的空間錨，屬此前做不到的任務級能力。_

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._