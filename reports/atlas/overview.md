# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 5910 papers · 2026-07-08 → 2026-12-21 · ⚡ 449 · 🔧 3970 · 📖 1491

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  █████··················· 376
learned                    ██████████████████······ 1280
hybrid                     ████████████············ 852
generative                 ██████·················· 396
3R-SLAM-hybrid             ························ 17
VLA                        ████████████████████████ 1689
world-model-as-policy      █████████··············· 619
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W45 | W46 | W47 | W48 | W49 | W50 | W51 | W52 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 23 | 14 | 19 | 18 | 12 | 20 | 14 | · |
| learned | 67 | 43 | 54 | 51 | 58 | 74 | 63 | 15 |
| hybrid | 39 | 32 | 21 | 40 | 36 | 61 | 48 | 12 |
| generative | 14 | 20 | 24 | 20 | 27 | 23 | 15 | 4 |
| 3R-SLAM-hybrid | · | · | · | 1 | 1 | · | 1 | · |
| VLA | 75 | 54 | 84 | 76 | 90 | 114 | 95 | 27 |
| world-model-as-policy | 29 | 13 | 34 | 41 | 29 | 37 | 32 | 10 |
| **total** | **247** | **176** | **236** | **247** | **253** | **329** | **268** | **68** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 772
fixed-lag                  █······················· 41
incremental                ███████████············· 719
per-scene                  ███████████████········· 970
feed-forward               ████████████████████████ 1587
temporal-transformer-rolling ███████████············· 730
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 2198
navigation                 ██████████·············· 898
spatial-reasoning          █████··················· 480
reconstruction             ████···················· 378
pose                       ███····················· 279
tracking                   ██······················ 195
mapping                    █······················· 123
VSLAM                      █······················· 97
depth                      █······················· 77
VIO                        █······················· 70
occupancy                  ························ 30
VO                         ························ 17
SfM                        ························ 15
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1387
scene-graph                ███████················· 423
pointmap                   ██████·················· 349
sparse                     █████··················· 295
3DGS                       █████··················· 267
mesh                       ███····················· 193
BEV                        ██······················ 141
voxel                      ██······················ 123
implicit-sdf               █······················· 59
NeRF                       █······················· 30
HD-map                     ························ 27
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 1986
multi-modal                ███████████████████····· 1555
RGBD                       ██████·················· 521
LiDAR                      █······················· 117
IMU                        █······················· 63
stereo                     █······················· 54
event                      █······················· 51
4D-radar                   ························ 27
sonar                      ························ 12
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[Hyper-Dynamic Robot Manipulation](https://arxiv.org/abs/2612.29536)** — `world-model-as-policy` · 2026-12-21
  - _首次把「旁觀式場景動力學（exo-dynamics，看物體飛行）與本體動作動力學（ego-dynamics，RL in sim）」兩段解耦，開出超動態操作（數 m/s、亞秒反應）這條新學習軸：完全不需要人類遙操作示範（遙操作本身跟不上、示範會漏掉技能），在接球/擋劍/行走交接上達到勝過遙操作品質的成功率，並量化指出 VLA 與手調物理參數 RL 在此 regime 全面失效——這是對「示範 imitation 為唯一路徑」的範式替代，而非既有方法換場景。_
- **[ShadowMimic: Frozen Proprioceptive Dynamics for Humanoid Motion Tracking and Structured Hardware Adaptation](https://arxiv.org/abs/2612.29589)** — `world-model-as-policy` · 2026-12-21
  - _把 world-model 從依賴特權模擬器狀態推進到純本體感知的凍結動力學預測器，並讓它在兩個時間尺度上復用——在線延遲補償與無動捕/無力矩傳感器的盲式執行器識別，再用結構化物理代理做閉環策略自適應（胸口負載下 G1 即可完成動作而無需安全停機），開啟了「機上自我診斷＋硬件自適應」這條新方法軸，並給出哪類動力學誤差對閉環真正重要的可量化結論。_
- **[UniHand2Rob: Contact-Guided Cross-Morphology Latent Space for Unified Hand-to-Robot Dexterous Manipulation](https://arxiv.org/abs/2612.30212)** — `generative` · 2026-12-21
  - _以「物件運動 + 接觸演變」為錨的跨形態共享潛空間取代 pose-centric retargeting，讓同一 interaction 結構可映射到六種手型並 zero-shot 適配未見第七種手型，開出 morphology-agnostic 操作遷移的新方法軸。_
- **[Learning from Last-Mile Failures in Fine-Grained Robotic Manipulation](https://arxiv.org/abs/2612.30370)** — `world-model-as-policy` · 2026-12-21
  - _它把「軌跡級成敗標籤」變成可用的逐步糾偏信號：證明所有雙權重引導規則都只沿同一對比方向（差別僅在增益），並給出 scaffold ratio < 1 這個可量化成立條件，從而在無 step-level 標註下用對比式去噪引導（吸引成功/排斥失敗）修正最後一哩失敗——這是既有 attraction/repulsion/preference 類引導做不到的能力。_
- **[ReCo: Reactivating and Consolidating Skill Engrams for Continual Vision-Language-Action Learning](https://arxiv.org/abs/2612.30528)** — `VLA` · 2026-12-21
  - _把 continual VLA 的知識重用從「凍結整個 adapter」下推到「隱藏單元級的稀疏 engram 選取＋折疊進標準 adapter＋蒸餾鞏固」，在無回放資料下同時做到固定模型預算、近零遺忘，且舊技能庫反過來提升新技能學習（AUC 84.5 vs 回放法 ≤71.4）——是 continual VLA 的新方法軸而非應用套殼。_
- **[Solis: Streaming Unified World Models for Robotic Interaction](https://arxiv.org/abs/2612.30630)** — `world-model-as-policy` · 2026-12-21
  - _以 block-causal 分塊注意力＋獨立採樣噪聲級預訓練，配合 rolling diffusion schedule 讓未來 video/action/value chunk 維持遞增噪聲級，實現固定算力下任意頻率的閉環回饋——在 world-model-as-policy 的時間軸上開出新的串流推論能力，而非又一個 VLA 應用。_
- **[Coop3rSLAM: Infrastructure-less Cooperative SLAM with Feed-forward 3D Reconstruction Priors](https://arxiv.org/abs/2612.25705)** — `3R-SLAM-hybrid` · 2026-12-18
  - _以 feed-forward 3D 重建先驗取代 C-SLAM 的稀疏特徵交換與耦合 joint PGO，把跨機對齊降級為「直接 relocalize 進本地圖」的 correspondence 問題，開出 decoupled local-optim / inter-agent-alignment 的新方法軸，具體解掉雜訊跨機約束累積變形地圖的既有失敗模式（32–65% 精度提升、通訊量降 2.7–43 倍）。_
- **[WAIM: Scaling Cross-Embodiment Manipulation with World Action Image Models](https://arxiv.org/abs/2612.26898)** — `world-model-as-policy` · 2026-12-18
  - _新在動作表徵軸：把 end-effector 位姿與夾爪狀態渲染成跨 embodiment 一致的 action-image 序列，讓異構動作空間落入同一視覺域，從而能直接承接通用的預訓練 video diffusion 動態先驗——解了過去跨機器人動作表徵無法共享、亦無法對齊視頻先驗的問題。_

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._