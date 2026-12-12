# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 5582 papers · 2026-07-08 → 2026-12-11 · ⚡ 422 · 🔧 3721 · 📖 1439

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  ██████·················· 362
learned                    ██████████████████······ 1203
hybrid                     ████████████············ 793
generative                 ██████·················· 377
3R-SLAM-hybrid             ························ 16
VLA                        ████████████████████████ 1570
world-model-as-policy      █████████··············· 580
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W43 | W44 | W45 | W46 | W47 | W48 | W49 | W50 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 18 | 24 | 23 | 14 | 19 | 18 | 12 | 20 |
| learned | 84 | 76 | 67 | 43 | 54 | 51 | 58 | 74 |
| hybrid | 60 | 30 | 39 | 32 | 21 | 40 | 36 | 61 |
| generative | 24 | 8 | 14 | 20 | 24 | 20 | 27 | 23 |
| 3R-SLAM-hybrid | · | · | · | · | · | 1 | 1 | · |
| VLA | 111 | 82 | 75 | 54 | 84 | 76 | 90 | 114 |
| world-model-as-policy | 34 | 23 | 29 | 13 | 34 | 41 | 29 | 37 |
| **total** | **331** | **243** | **247** | **176** | **236** | **247** | **253** | **329** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 717
fixed-lag                  █······················· 40
incremental                ███████████············· 662
per-scene                  ███████████████········· 918
feed-forward               ████████████████████████ 1488
temporal-transformer-rolling ███████████············· 703
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 2031
navigation                 ██████████·············· 858
spatial-reasoning          █████··················· 458
reconstruction             ████···················· 346
pose                       ███····················· 260
tracking                   ██······················ 182
mapping                    █······················· 113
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
feature-grid               ████████████████████████ 1308
scene-graph                ████████················ 409
pointmap                   ██████·················· 331
sparse                     █████··················· 280
3DGS                       █████··················· 252
mesh                       ███····················· 175
BEV                        ██······················ 133
voxel                      ██······················ 115
implicit-sdf               █······················· 55
NeRF                       █······················· 30
HD-map                     ························ 26
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 1861
multi-modal                ███████████████████····· 1459
RGBD                       ██████·················· 488
LiDAR                      █······················· 109
IMU                        █······················· 56
event                      █······················· 50
stereo                     █······················· 49
4D-radar                   ························ 27
sonar                      ························ 12
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[Visual State-Attention Stagnation for Detecting and Escaping VLA Failures](https://arxiv.org/abs/2612.16143)** — `VLA` · 2026-12-11
  - _首個免訓練、單次前向的 VLA 失敗偵測與逃逸法：以策略內部『視覺狀態—注意力停滯』(VSAS) 作為全新失敗訊號，並用受停滯分數門控的視覺狀態放大 (AVS) 打破迴圈，取代以往需輔助模型、標註失敗資料或多次前向的範式，開了一條『策略內省式自我監控/復原』的新方法軸。_
- **[Learn, Then Edit: LLM-Agent Weight-Space Programming for Continual VLA Learning](https://arxiv.org/abs/2612.16706)** — `VLA` · 2026-12-11
  - _開創 weight-space programming 這條新方法軸：LLM agent 直接讀寫網路權重、用 gradient-free「先學後編輯」程序把低秩更新在新任務輸入上啟動、在舊任務上抑制，把 continual VLA 的災難性遺忘砍掉 88–94%，是 EWC/O-LoRA/InfLoRA 等訓練式方法達不到的。_
- **[DriveVerse: Agentic Driving World Modeling for Generation, Simulation and Evaluation](https://arxiv.org/abs/2612.17071)** — `generative` · 2026-12-11
  - _新軸在於把驅動世界模型從『外部 layout 條件生成』推向 VLM-subagent 自主構造安全關鍵場景並閉環評測：內迴路耦合事件編排、線上 actor 控制、狀態更新與多視角合成，外迴路用參考回放 solvability 驗證＋經驗記憶引導場景精煉，解了過去交通事件必須外部供給、無法自主演化與閉環評估的缺口。_
- **[What Can My Robot Do? Revealing Policy Modes through Guided Diffusion for Shared Autonomy](https://arxiv.org/abs/2612.17166)** — `generative` · 2026-12-11
  - _開了一條新軸：把 shared autonomy 的資訊流由人→機反轉為機→人，用對抗式去噪（令後續樣本排斥已找到模式、且不改動策略權重）枚舉擴散策略當下可達的行為模式供操作員選擇，解了既有 steering 易把機器人推出分布（OOD 8–34%→0–2%、互動 8–14→2–6）這個既有方法做不到的事。_
- **[Dataset as Policy: Generalizing Dexterity through Agentic Composition](https://arxiv.org/abs/2612.14378)** — `VLA` · 2026-12-10
  - _提出 Dataset as Policy：把 300 小時示範切成 contact snippets 並建成可組合圖，讓 coding agent 以立體視覺與觸覺擬合、規劃並補寫動作，首次實現零策略訓練、零新示範下跨未見物體與任務的靈巧操作泛化（新軸：agentic composition of contact motions）。_
- **[Large Language Models Can Edit Robot Policies in Weight Space](https://arxiv.org/abs/2612.14417)** — `VLA` · 2026-12-10
  - _開啟以 LLM 在權重空間即時改寫已部署控制策略（System 2 直接改 System 1 權重）的新能力軸，無需重訓或故障類型資訊即可在 32 個故障中恢復 30 個並產生訓練未學過的行為。_
- **[Loss Goes Down, the Robot Picks the Wrong Bowl: Embodied Priors Make Coding Agents Lifelong Robot Learners](https://arxiv.org/abs/2612.14682)** — `VLA` · 2026-12-10
  - _將 agentic embodied continual learning 形式化為序列決策問題，並提出以具身先驗（操作階段結構、反事實探針鏈、配對驗證）作為編碼代理的觀測介面，解決「loss 下降但機器人拿錯物件」的既有盲點，開闢持續 VLA 學習中『用什麼信號判斷遺忘』的新軸。_
- **[StateWAM: Persistent World State for World Action Models](https://arxiv.org/abs/2612.11841)** — `world-model-as-policy` · 2026-12-09
  - _首度為 world-action model 引入顯式持久 3D 世界狀態（voxel 融合＋可見性修正過期證據＋proprioception 條件化記憶），開出「跨決策狀態保持」這條新軸，使全視角遮蔽零樣本成功率 +24.3pp、長時程 +42.5pp——此前 WAM 完全做不到。_

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._