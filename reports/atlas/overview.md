# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 5647 papers · 2026-07-08 → 2026-12-14 · ⚡ 426 · 🔧 3773 · 📖 1448

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  ██████·················· 367
learned                    ██████████████████······ 1216
hybrid                     ████████████············ 806
generative                 ██████·················· 379
3R-SLAM-hybrid             ························ 16
VLA                        ████████████████████████ 1595
world-model-as-policy      █████████··············· 587
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W44 | W45 | W46 | W47 | W48 | W49 | W50 | W51 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 24 | 23 | 14 | 19 | 18 | 12 | 20 | 5 |
| learned | 76 | 67 | 43 | 54 | 51 | 58 | 74 | 13 |
| hybrid | 30 | 39 | 32 | 21 | 40 | 36 | 61 | 13 |
| generative | 8 | 14 | 20 | 24 | 20 | 27 | 23 | 2 |
| 3R-SLAM-hybrid | · | · | · | · | 1 | 1 | · | · |
| VLA | 82 | 75 | 54 | 84 | 76 | 90 | 114 | 27 |
| world-model-as-policy | 23 | 29 | 13 | 34 | 41 | 29 | 37 | 8 |
| **total** | **243** | **247** | **176** | **236** | **247** | **253** | **329** | **68** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 726
fixed-lag                  █······················· 40
incremental                ███████████············· 674
per-scene                  ███████████████········· 925
feed-forward               ████████████████████████ 1515
temporal-transformer-rolling ███████████············· 709
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 2062
navigation                 ██████████·············· 866
spatial-reasoning          █████··················· 461
reconstruction             ████···················· 350
pose                       ███····················· 267
tracking                   ██······················ 185
mapping                    █······················· 116
VSLAM                      █······················· 93
depth                      █······················· 73
VIO                        █······················· 68
occupancy                  ························ 29
VO                         ························ 16
SfM                        ························ 15
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1319
scene-graph                ████████················ 413
pointmap                   ██████·················· 333
sparse                     █████··················· 285
3DGS                       █████··················· 256
mesh                       ███····················· 178
BEV                        ██······················ 135
voxel                      ██······················ 116
implicit-sdf               █······················· 55
NeRF                       █······················· 30
HD-map                     ························ 26
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 1876
multi-modal                ███████████████████····· 1484
RGBD                       ██████·················· 491
LiDAR                      █······················· 112
IMU                        █······················· 58
stereo                     █······················· 51
event                      █······················· 50
4D-radar                   ························ 27
sonar                      ························ 12
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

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
- **[DriveVerse: Agentic Driving World Modeling for Generation, Simulation and Evaluation](https://arxiv.org/abs/2612.17071)** — `generative` · 2026-12-11
  - _新軸在於把驅動世界模型從『外部 layout 條件生成』推向 VLM-subagent 自主構造安全關鍵場景並閉環評測：內迴路耦合事件編排、線上 actor 控制、狀態更新與多視角合成，外迴路用參考回放 solvability 驗證＋經驗記憶引導場景精煉，解了過去交通事件必須外部供給、無法自主演化與閉環評估的缺口。_
- **[What Can My Robot Do? Revealing Policy Modes through Guided Diffusion for Shared Autonomy](https://arxiv.org/abs/2612.17166)** — `generative` · 2026-12-11
  - _開了一條新軸：把 shared autonomy 的資訊流由人→機反轉為機→人，用對抗式去噪（令後續樣本排斥已找到模式、且不改動策略權重）枚舉擴散策略當下可達的行為模式供操作員選擇，解了既有 steering 易把機器人推出分布（OOD 8–34%→0–2%、互動 8–14→2–6）這個既有方法做不到的事。_

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._