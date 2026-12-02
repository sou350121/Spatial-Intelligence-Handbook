# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 5184 papers · 2026-07-08 → 2026-12-02 · ⚡ 392 · 🔧 3416 · 📖 1376

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  ██████·················· 339
learned                    ███████████████████····· 1116
hybrid                     ████████████············ 720
generative                 ██████·················· 347
3R-SLAM-hybrid             ························ 16
VLA                        ████████████████████████ 1425
world-model-as-policy      █████████··············· 539
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W42 | W43 | W44 | W45 | W46 | W47 | W48 | W49 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 8 | 18 | 24 | 23 | 14 | 19 | 18 | 8 |
| learned | 26 | 84 | 76 | 67 | 43 | 54 | 51 | 45 |
| hybrid | 17 | 60 | 30 | 39 | 32 | 21 | 40 | 24 |
| generative | 13 | 24 | 8 | 14 | 20 | 24 | 20 | 20 |
| 3R-SLAM-hybrid | 1 | · | · | · | · | · | 1 | · |
| VLA | 65 | 111 | 82 | 75 | 54 | 84 | 76 | 58 |
| world-model-as-policy | 23 | 34 | 23 | 29 | 13 | 34 | 41 | 24 |
| **total** | **153** | **331** | **243** | **247** | **176** | **236** | **247** | **179** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 660
fixed-lag                  █······················· 39
incremental                ██████████·············· 592
per-scene                  ███████████████········· 875
feed-forward               ████████████████████████ 1358
temporal-transformer-rolling ███████████············· 645
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 1824
navigation                 ███████████············· 807
spatial-reasoning          ██████·················· 427
reconstruction             ████···················· 323
pose                       ███····················· 239
tracking                   ██······················ 162
mapping                    █······················· 104
VSLAM                      █······················· 88
depth                      █······················· 68
VIO                        █······················· 65
occupancy                  ························ 27
SfM                        ························ 15
VO                         ························ 15
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1193
scene-graph                ████████················ 384
pointmap                   ██████·················· 309
sparse                     █████··················· 257
3DGS                       █████··················· 238
mesh                       ███····················· 161
BEV                        ███····················· 125
voxel                      ██······················ 105
implicit-sdf               █······················· 53
NeRF                       █······················· 30
HD-map                     █······················· 25
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 1729
multi-modal                ██████████████████······ 1304
RGBD                       ██████·················· 457
LiDAR                      █······················· 103
IMU                        █······················· 51
event                      █······················· 48
stereo                     █······················· 47
4D-radar                   ························ 26
sonar                      ························ 11
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[Proxy2Policy: From a Single Image to Robot Policies via a Proxy Scene](https://arxiv.org/abs/2612.00289)** — `generative` · 2026-12-02
  - _提出把單圖示範合成的物理互動（簡化 3D proxy 場景）與視覺觀測（視頻生成）解耦的新方法軸——指出單視角無法同時忠實還原物理與外觀，解了過往單場景方法重播成功率僅≤64.5% 的既有做不到之事，達 99.0%，並使生成觀測上訓練的策略大幅領先。_
- **[AdjointMimic: Hybrid Physics-Neural Adjoints for Generalizable Musculoskeletal Motion Imitation](https://arxiv.org/abs/2612.00517)** — `world-model-as-policy` · 2026-12-02
  - _開了一條新方法軸：把位置 Jacobian 拆成可算的物理項 + 學習殘差，僅用神經網近似主導反向計算的殘差，並以 adjoint-weighted 目標直接懲罰該殘差對反向信號貢獻的誤差，解了「前向預測訓練不約束導數、可微模擬反向昂貴」這個既有做不到的事，使高維欠定肌骨擬人控制能泛化到未見動作。_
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

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._