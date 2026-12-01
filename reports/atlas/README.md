# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 5117 papers · 2026-07-08 → 2026-12-01 · ⚡ 388 · 🔧 3363 · 📖 1366

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  ██████·················· 334
learned                    ███████████████████····· 1101
hybrid                     ████████████············ 710
generative                 ██████·················· 337
3R-SLAM-hybrid             ························ 16
VLA                        ████████████████████████ 1409
world-model-as-policy      █████████··············· 528
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W42 | W43 | W44 | W45 | W46 | W47 | W48 | W49 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 8 | 18 | 24 | 23 | 14 | 19 | 18 | 3 |
| learned | 26 | 84 | 76 | 67 | 43 | 54 | 51 | 29 |
| hybrid | 17 | 60 | 30 | 39 | 32 | 21 | 40 | 14 |
| generative | 13 | 24 | 8 | 14 | 20 | 24 | 20 | 10 |
| 3R-SLAM-hybrid | 1 | · | · | · | · | · | 1 | · |
| VLA | 65 | 111 | 82 | 75 | 54 | 84 | 76 | 41 |
| world-model-as-policy | 23 | 34 | 23 | 29 | 13 | 34 | 41 | 13 |
| **total** | **153** | **331** | **243** | **247** | **176** | **236** | **247** | **110** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 648
fixed-lag                  █······················· 38
incremental                ██████████·············· 580
per-scene                  ████████████████········ 868
feed-forward               ████████████████████████ 1333
temporal-transformer-rolling ████████████············ 640
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 1792
navigation                 ███████████············· 797
spatial-reasoning          ██████·················· 419
reconstruction             ████···················· 320
pose                       ███····················· 237
tracking                   ██······················ 159
mapping                    █······················· 101
VSLAM                      █······················· 87
depth                      █······················· 68
VIO                        █······················· 65
occupancy                  ························ 26
SfM                        ························ 15
VO                         ························ 15
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1173
scene-graph                ████████················ 379
pointmap                   ██████·················· 306
sparse                     █████··················· 254
3DGS                       █████··················· 234
mesh                       ███····················· 155
BEV                        ███····················· 124
voxel                      ██······················ 103
implicit-sdf               █······················· 52
NeRF                       █······················· 30
HD-map                     █······················· 25
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 1709
multi-modal                ██████████████████······ 1279
RGBD                       ██████·················· 452
LiDAR                      █······················· 103
IMU                        █······················· 51
event                      █······················· 47
stereo                     █······················· 46
4D-radar                   ························ 25
sonar                      ························ 11
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[Deploying Embodied Model with Online Residual Imitation](https://arxiv.org/abs/2611.40852)** — `VLA` · 2026-12-01
  - _在 deployment-time online residual imitation 這條新軸上，提出「不把 base model 的 action 餵給 residual head」來解 causal confusion，使黑盒、不可微的 VLA/WAM 能在操作員線上修正中增量適應，而不需重訓、reward 或存取模型內部。_
- **[What Transfers from Judging Grasps? Graded Action Assessment as Pre-Training for Vision-Language-Action Models](https://arxiv.org/abs/2611.35161)** — `VLA` · 2026-11-30
  - _開了一條新的 VLA 預訓練軸：以「評分式動作評估」（對毫米/度數級 near-miss 候選 grasp 給 graded viability + 接觸幾何推理 trace）取代描述式目標，並用 correspondence-breaking 對照證明是 graded 評估信號本身（而非預測碰撞/穩定性或排序獎勵）在遷移——對「何種預訓練信號能遷移到 VLA」這個既有未解問題給出可量化的解。_
- **[Benchmarking Without Teaching: Unlearnable Robotic Demonstrations for Vision-Language-Action Models](https://arxiv.org/abs/2611.35392)** — `VLA` · 2026-11-30
  - _首次把「不可學習示範」推到動作序列層級：利用「對學習器是捷徑、對凍結策略幾乎無擾動」的訓練/評測不對稱，將連續動作窗編碼為共享噪聲圖案的權重並置於最不敏感影像區塊，開出「公開機器人示範可作 benchmark 而不被未授權訓練」這條先前不存在的能力軸，且跨 LIBERO/Meta-World/RoboTwin/SO-100 與真機 π0 驗證遷移。_
- **[Boundary Fragility in Chunked Robot Manipulation and Post-Training](https://arxiv.org/abs/2611.35684)** — `VLA` · 2026-11-30
  - _指出 chunked manipulation 的誤差並非隨時間均勻累積，而是集中在物理接觸邊界與決策分支邊界（平滑區間本身局部收縮），據此提出邊界局部化的介入（觸前延遲增益限幅＋閉合回抽探測、在反饋邊界截斷監督並做接觸重規劃），做到全域縮短 horizon／平均重疊預測這類既有補救無法達成的能力（卡滯恢復 35%→88.3%、峰值回頂力 452.9N→183.6N），開了一條以邊界為條件的新方法軸。_
- **[Mem-TTT: Plug-in Memory for Pretrained VLAs via Recall-Supervised Test-Time Training](https://arxiv.org/abs/2611.35793)** — `VLA` · 2026-11-30
  - _開了一條新軸：把 VLA 的 episode memory 學習與 policy control 解耦，改用 timestamped recall 的自監督重建來訓練記憶，並以 log-depth hierarchical merge tree 做有界短窗折疊，換來 exact offline causal caching 與 7.1× 加速——解決了既有 end-to-end TTT 會覆寫早期線索、retention 無監督、必須慢速序列優化這三個做不到的事。_
- **[EgoMirror: Generating Multi-View Robot Demonstrations from Egocentric Data](https://arxiv.org/abs/2611.35934)** — `generative` · 2026-11-30
  - _開了一條「生成式跨具身示範合成」新軸：以共享 4D 場景幾何 + 機器人渲染為條件聯合生成頭部/腕部多視角影片，並用 reverse synthesis（機器人夾爪動作→人手姿態、重建 4D 場景）憑空造出成對監督，首次在像素層面而非僅動作 retarget 上消除 human-egocentric→robot multi-view 的 observation gap，讓 50 條人類影片轉換示範逼近真機示範（57% vs 52%）並支援空間/紋理編輯擴增。_
- **[SplatWAM: Splatting World Action Models for Real-Time 3D Imagination](https://arxiv.org/abs/2611.33467)** — `world-model-as-policy` · 2026-11-26
  - _⚡：把 world model 的內部狀態從 pixel/latent 改為顯式 3D Gaussian primitives，直接預測 action-conditioned Gaussian 狀態並可任意視角 rasterize，開闢「3DGS 作為 world-model 狀態表徵」的新軸，同時支撐即時 3D 想像與 policy。_
- **[Escapingthe instruction blackhole of vision-language-action policies via optimal-transport wormholes](https://arxiv.org/abs/2611.34280)** — `VLA` · 2026-11-26
  - _提出 instruction black hole 的形式化與 optimal-transport 狀態重定位，首度讓凍結的 VLA 策略能在執行中切換指令，開闢測試時狀態重定位這條新能力軸。_

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._