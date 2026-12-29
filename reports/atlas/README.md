# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 6215 papers · 2026-07-08 → 2026-12-29 · ⚡ 480 · 🔧 4195 · 📖 1540

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  █████··················· 390
learned                    ██████████████████······ 1351
hybrid                     ████████████············ 893
generative                 ██████·················· 422
3R-SLAM-hybrid             ························ 17
VLA                        ████████████████████████ 1800
world-model-as-policy      █████████··············· 660
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W46 | W47 | W48 | W49 | W50 | W51 | W52 | W53 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 14 | 19 | 18 | 12 | 20 | 14 | 11 | 3 |
| learned | 43 | 54 | 51 | 58 | 74 | 63 | 72 | 15 |
| hybrid | 32 | 21 | 40 | 36 | 61 | 48 | 47 | 6 |
| generative | 20 | 24 | 20 | 27 | 23 | 15 | 22 | 8 |
| 3R-SLAM-hybrid | · | · | 1 | 1 | · | 1 | · | · |
| VLA | 54 | 84 | 76 | 90 | 114 | 95 | 120 | 22 |
| world-model-as-policy | 13 | 34 | 41 | 29 | 37 | 32 | 46 | 6 |
| **total** | **176** | **236** | **247** | **253** | **329** | **268** | **318** | **60** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 812
fixed-lag                  █······················· 42
incremental                ███████████············· 758
per-scene                  ███████████████········· 1032
feed-forward               ████████████████████████ 1680
temporal-transformer-rolling ███████████············· 758
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 2328
navigation                 ██████████·············· 932
spatial-reasoning          █████··················· 519
reconstruction             ████···················· 419
pose                       ███····················· 291
tracking                   ██······················ 202
mapping                    █······················· 130
VSLAM                      █······················· 99
depth                      █······················· 84
VIO                        █······················· 73
occupancy                  ························ 33
VO                         ························ 19
SfM                        ························ 17
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1458
scene-graph                ███████················· 442
pointmap                   ██████·················· 378
sparse                     █████··················· 307
3DGS                       █████··················· 288
mesh                       ████···················· 215
BEV                        ██······················ 147
voxel                      ██······················ 126
implicit-sdf               █······················· 60
NeRF                       █······················· 31
HD-map                     ························ 29
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 2116
multi-modal                ███████████████████····· 1651
RGBD                       ██████·················· 558
LiDAR                      █······················· 127
IMU                        █······················· 65
stereo                     █······················· 55
event                      █······················· 50
4D-radar                   ························ 30
sonar                      ························ 13
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[Gamma-Zero ($γ_0$): A Coarse-to-Fine World-Action Model for Humanoid Loco-Manipulation](https://arxiv.org/abs/2612.44265v1)** — `world-model-as-policy` · 2026-12-29
  - _提出「interaction-mediated asymmetric attention」把「手-物互動意圖」與「全身運動實現」解耦——同一互動可由多種全身動作實現，因而能直接用 11,000 小時以人為中心的 egocentric 人類示範（含不同程度動作標註）訓練三層（System2 世界預測→System1 全身動作→System0 高頻控制器）world-action model，開了一條繞開人形全身示範成本的全新學習軸線。_
- **[Mochi 2: Scaling Next-Frame Prediction for Generalist Robot Intelligence](https://arxiv.org/abs/2612.44398v1)** — `world-model-as-policy` · 2026-12-29
  - _把 causal next-frame 預測直接規模化為 45B sparse MoE generalist world model，並以輕量 inverse-dynamics head 從 backbone 特徵直接解碼動作（不渲染像素）+ DMSD 少步蒸餾實現閉環即時控制，開出「world-model-as-policy 跨 70+ embodiments 零樣本控制」這條先前不存在的軸（MolmoSpaces 零樣本 59.6% 端到端 policy）。_
- **[Inverse Forcing for World Action Modeling](https://arxiv.org/abs/2612.44619v1)** — `world-model-as-policy` · 2026-12-29
  - _提出「逆向強制」訓練原則：以模型自預測的未來觀測與動作回饋去噪當前觀測，開了一條新的訓練目標軸（未來→現在的雙向動力學自洽監督），直擊 WAM 只學示範統計模式而非物理過程的既有缺陷，且跨 5 種架構一致提升、零推論開銷。_
- **[WorldRUA: Zero-Shot Robot-Use Agents with a Built-in World Model](https://arxiv.org/abs/2612.38306)** — `world-model-as-policy` · 2026-12-25
  - _開了一條新軸：讓語言模型 agent 邊行動邊自增長一個持久、跨任務保留的場景世界模型，並以「plan sufficiency / foveated model」只建模決定下一步所需的精度、在不確定時主動移動相機求解，把世界模型當成真機執行前的安全認證器——解決了 robot-use agent 只能在機器人上試錯且每個任務重學的既有缺陷（90.6% vs 85.0%，省 37% 時間，同 agent model 下）。_
- **[Transductive Generative Modeling: Learning Robot Policies that can Extend to Unseen Conditions](https://arxiv.org/abs/2612.38386)** — `VLA` · 2026-12-25
  - _提出 transductive 重參數化：把分佈外（OOS）條件表示為 in-support 錨點加位移，並在擴散/flow matching 的去噪場上做學習式雙線性校正（含 expressivity 分析與 Taylor 解釋），開創了生成式策略 OOS 泛化的新方法軸，而非僅是把既有策略套用到新場景。_
- **[Fine-Tuning World Models Without Losing Their Sense of External Forces](https://arxiv.org/abs/2612.38820)** — `world-model-as-policy` · 2026-12-25
  - _開新的訓練方法軸：將原世界模型自身的力估計作為微調輔助輸入、使用時置零，在無力傳感器下保住外部力感知，解決微調後未記錄外力被吸收為「自身運動」而檢出率從98%崩到2%的既有失敗模式（恢復至100%），屬此前不存在的能力。_
- **[MemSeek: Learning Whole-Body Search and Spatial-Memory Recall for Humanoid VLAs](https://arxiv.org/abs/2612.36166)** — `VLA` · 2026-12-24
  - _在單一 VLA policy 中引入 map-anchored object memory 的 gated recall 分支並與主動視覺搜尋協調，讓 policy 能對當前視野外（不在影像中）的目標規劃全身動作——這是純反應式 VLA 此前做不到的能力軸。_
- **[4DTac: Imagining Touch from Visual Geometry for Contact-Rich Manipulation](https://arxiv.org/abs/2612.36281)** — `world-model-as-policy` · 2026-12-24
  - _把觸覺改寫成可從視覺幾何＋運動學渲染出的「偽觸覺」模態（4D tactile），讓世界動作模型在完全沒有觸覺硬體下獲得接觸感知能力——開了一條新的感測模態合成軸，並在 UniVTAC 上以無感測器超越讀真實觸覺的 TacDyn-WAM、真機零樣本 63.3%→73.3%。_

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._