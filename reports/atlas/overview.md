# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 5683 papers · 2026-07-08 → 2026-12-15 · ⚡ 429 · 🔧 3804 · 📖 1450

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  ██████·················· 367
learned                    ██████████████████······ 1230
hybrid                     ████████████············ 817
generative                 ██████·················· 384
3R-SLAM-hybrid             ························ 16
VLA                        ████████████████████████ 1598
world-model-as-policy      █████████··············· 590
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W44 | W45 | W46 | W47 | W48 | W49 | W50 | W51 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 24 | 23 | 14 | 19 | 18 | 12 | 20 | 5 |
| learned | 76 | 67 | 43 | 54 | 51 | 58 | 74 | 27 |
| hybrid | 30 | 39 | 32 | 21 | 40 | 36 | 61 | 24 |
| generative | 8 | 14 | 20 | 24 | 20 | 27 | 23 | 7 |
| 3R-SLAM-hybrid | · | · | · | · | 1 | 1 | · | · |
| VLA | 82 | 75 | 54 | 84 | 76 | 90 | 114 | 30 |
| world-model-as-policy | 23 | 29 | 13 | 34 | 41 | 29 | 37 | 11 |
| **total** | **243** | **247** | **176** | **236** | **247** | **253** | **329** | **104** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ███████████············· 729
fixed-lag                  █······················· 40
incremental                ███████████············· 678
per-scene                  ███████████████········· 934
feed-forward               ████████████████████████ 1526
temporal-transformer-rolling ███████████············· 716
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 2066
navigation                 ██████████·············· 866
spatial-reasoning          █████··················· 468
reconstruction             ████···················· 362
pose                       ███····················· 272
tracking                   ██······················ 187
mapping                    █······················· 117
VSLAM                      █······················· 93
depth                      █······················· 74
VIO                        █······················· 68
occupancy                  ························ 30
VO                         ························ 17
SfM                        ························ 15
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1332
scene-graph                ███████················· 413
pointmap                   ██████·················· 337
sparse                     █████··················· 288
3DGS                       █████··················· 261
mesh                       ███····················· 181
BEV                        ██······················ 136
voxel                      ██······················ 117
implicit-sdf               █······················· 56
NeRF                       █······················· 31
HD-map                     ························ 26
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 1894
multi-modal                ███████████████████····· 1495
RGBD                       ██████·················· 494
LiDAR                      █······················· 113
IMU                        █······················· 58
event                      █······················· 51
stereo                     █······················· 51
4D-radar                   ························ 27
sonar                      ························ 12
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[EdiTok: Learning to Edit 3D Scenes in Token Space](https://arxiv.org/abs/2612.17889)** — `generative` · 2026-12-15
  - _將 3D 場景編輯從 per-instance 優化 / 2D 逐幀編輯轉為「在緊湊 token 空間中學習生成式場景更新」：以單張編輯後視角為條件，用 Diffusion Transformer 直接變換場景 token，做到跨未見編輯類型泛化與多輪編輯，是此前 3D 場景更新做不到的新能力軸。_
- **[Topology Governs Steerability: Geometry and Causal Control of Physical Variables in V-JEPA 2](https://arxiv.org/abs/2612.18975)** — `world-model-as-policy` · 2026-12-15
  - _它把表徵流形拓撲（方向成閉環、速度/加速度為開曲線）當成世界模型可控性的判準：線性編輯產生 off-manifold「幽靈狀態」且下游注意力衰減 75%，而 on-manifold 週期 spline 編輯保留 76%（3.6x）——開了一條拓撲感知潛空間干預的新方法軸（雖僅在玩具合成 testbed 驗證）。_
- **[Support-Constrained RL Enables Real-World Policy Improvement without Real-World Experience](https://arxiv.org/abs/2606.27475)** — `generative` · 2026-12-14
  - _提出 support-constrained RL（SCORE），以 flow steering 把模擬中的 RL 探索限制在生成式基礎策略的 support（modes）內，在不蒸餾、不改動基礎策略、不需真機 RL 訓練的前提下把真機靈巧操作成功率 38.6%→89.3%，開了一條「以生成式策略支援集作為 RL 探索約束」的新軸，同時解掉 sim 動力學被利用與正則化過度約束兩個既有痛點。_
- **[ODE Policy: Robot Learning via Action Dynamics, Not Actions](https://arxiv.org/abs/2611.01729)** — `VLA` · 2026-12-14
  - _把策略輸出從「離散動作序列／action chunk」改為以 neural ODE 學動作微分場，令連續性成為 policy 的內建歸納偏置而非從數據硬學，並證明可跨 visuomotor、VLA、world action model、RL 與五種真實形體，同時帶來數倍加速與更平滑軌跡——開的是「policy 輸出參數化」這條新軸。_
- **[LAXE: Learning a Unified Latent Action Space across Embodiments](https://arxiv.org/abs/2612.17745)** — `VLA` · 2026-12-14
  - _在跨本體機器人學習上開出「統一 latent action space + 通用 world-action-model decoder」的新軸：單一 latent head 取代 per-embodiment action head，並能從無動作人類影片遷移到機器人，解了既有方法必須為每個本體訓練專屬 decoder/head 的限制。_
- **[One More Look and It'll Explode: LLM-Controlled Robots Lose Reachable Goals Before They Look Again](https://arxiv.org/abs/2612.18240)** — `VLA` · 2026-12-14
  - _把「可恢復性 / 可達性」立為昂貴推理下機器人控制的一級稀缺資源：提出 covering law 量化延遲觀測消耗的可達性、並把命令選擇損耗轉成『保留最多可達世界直到下次讀取』的 preservation 控制原理（iKUN），在 GPT/Gemini/Claude 上實測並修正既有做不到的可恢復性失效——這是新軸而非既有範式刷分。_
- **[Visual State-Attention Stagnation for Detecting and Escaping VLA Failures](https://arxiv.org/abs/2612.16143)** — `VLA` · 2026-12-11
  - _首個免訓練、單次前向的 VLA 失敗偵測與逃逸法：以策略內部『視覺狀態—注意力停滯』(VSAS) 作為全新失敗訊號，並用受停滯分數門控的視覺狀態放大 (AVS) 打破迴圈，取代以往需輔助模型、標註失敗資料或多次前向的範式，開了一條『策略內省式自我監控/復原』的新方法軸。_
- **[Learn, Then Edit: LLM-Agent Weight-Space Programming for Continual VLA Learning](https://arxiv.org/abs/2612.16706)** — `VLA` · 2026-12-11
  - _開創 weight-space programming 這條新方法軸：LLM agent 直接讀寫網路權重、用 gradient-free「先學後編輯」程序把低秩更新在新任務輸入上啟動、在舊任務上抑制，把 continual VLA 的災難性遺忘砍掉 88–94%，是 EWC/O-LoRA/InfLoRA 等訓練式方法達不到的。_

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._