# 🌌 Spatial Atlas — Ontology Coordinate Map

> Every paper the Pulsar pipeline rates drops a 5-axis ontology coordinate here.
> The point is not the list — it is the **drift**: watch where mass accumulates on the
> paradigm axis (geometric → … → world-model-as-policy) as the field moves.

**Coverage:** 5257 papers · 2026-07-08 → 2026-12-03 · ⚡ 394 · 🔧 3478 · 📖 1385

> Seed corpus — grows every weekday as the daily pipeline runs. Machine-readable source: [`atlas.jsonl`](./atlas.jsonl).

---

## Paradigm axis — where the field sits

_The money axis. Ordered classical → frontier; read the mass migrating rightward over time._

```
axis value                 count
geometric                  ██████·················· 343
learned                    ███████████████████····· 1129
hybrid                     ████████████············ 732
generative                 ██████·················· 354
3R-SLAM-hybrid             ························ 17
VLA                        ████████████████████████ 1456
world-model-as-policy      █████████··············· 544
```

### Paradigm drift by week

_Rows ordered classical → frontier. The field moving toward world models reads as
the lower rows getting heavier week over week. (`·` = 0; **total** = weekly sample.)_

> Historical recovery: 317 late-imported records count toward total coverage and axis distributions, but are excluded from weekly drift and recent frontier picks. `date` is the handbook ingestion date; original submission dates are in `published_at`.

| paradigm \ week | W42 | W43 | W44 | W45 | W46 | W47 | W48 | W49 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| geometric | 8 | 18 | 24 | 23 | 14 | 19 | 18 | 12 |
| learned | 26 | 84 | 76 | 67 | 43 | 54 | 51 | 58 |
| hybrid | 17 | 60 | 30 | 39 | 32 | 21 | 40 | 36 |
| generative | 13 | 24 | 8 | 14 | 20 | 24 | 20 | 27 |
| 3R-SLAM-hybrid | 1 | · | · | · | · | · | 1 | 1 |
| VLA | 65 | 111 | 82 | 75 | 54 | 84 | 76 | 90 |
| world-model-as-policy | 23 | 34 | 23 | 29 | 13 | 34 | 41 | 29 |
| **total** | **153** | **331** | **243** | **247** | **176** | **236** | **247** | **253** |

## Time axis — batch → streaming frontier

```
axis value                 count
filter-streaming           ████████████············ 668
fixed-lag                  █······················· 40
incremental                ██████████·············· 602
per-scene                  ███████████████········· 880
feed-forward               ████████████████████████ 1381
temporal-transformer-rolling ████████████············ 663
```

## Problem axis — what is being solved

```
axis value                 count
VLA                        ████████████████████████ 1868
navigation                 ██████████·············· 815
spatial-reasoning          ██████·················· 430
reconstruction             ████···················· 328
pose                       ███····················· 242
tracking                   ██······················ 164
mapping                    █······················· 104
VSLAM                      █······················· 91
depth                      █······················· 68
VIO                        █······················· 67
occupancy                  ························ 27
SfM                        ························ 15
VO                         ························ 15
```

## Representation axis

```
axis value                 count
feature-grid               ████████████████████████ 1217
scene-graph                ████████················ 387
pointmap                   ██████·················· 314
sparse                     █████··················· 259
3DGS                       █████··················· 242
mesh                       ███····················· 163
BEV                        ██······················ 125
voxel                      ██······················ 106
implicit-sdf               █······················· 53
NeRF                       █······················· 30
HD-map                     ························ 25
```

## Sensor axis

```
axis value                 count
mono                       ████████████████████████ 1754
multi-modal                ██████████████████······ 1337
RGBD                       ██████·················· 460
LiDAR                      █······················· 104
IMU                        █······················· 51
event                      █······················· 48
stereo                     █······················· 47
4D-radar                   ························ 26
sonar                      ························ 11
```

---

## ⚡ Leading edge (recent frontier-paradigm breakthroughs)

- **[RobotZero: Learning Embodiment-Agnostic Action-Contact World Modeling from Human Videos](https://arxiv.org/abs/2612.03019)** — `world-model-as-policy` · 2026-12-03
  - _開了一條『embodiment-agnostic 稠密 action–contact 表徵』新軸：以相機座標系的稠密表面法向(VGA)+無關節索引的接觸場(VCF)為共享 action 介面，僅用人類 egocentric 影片後訓練即可零機器人參數更新地遷移到夾爪/靈巧手/人形——解了過去必須靠 embodiment-specific action interface + 機器人互動資料才能建模的跨具身遷移問題。_
- **[MetricBridge: Metric State Readout from a Frozen Embodied Model for Multi-Embodiment Manipulation](https://arxiv.org/abs/2612.03290)** — `VLA` · 2026-12-03
  - _提出「凍結 VLA 特徵 → 顯式度量狀態」的讀取介面：以僅 0.4% 可訓練參數從凍結 4B backbone 讀出物件/末端位姿與動力學狀態，並以之作為跨三種具身的共享策略介面，還用逐組件消融把 WidowX 失敗歸因到抓取物件位姿——開了一條「顯式度量狀態讀出 + 凍結模型跨具身共享策略」的新軸，而非又一個端到端 VLA 微調刷榜。_
- **[Beyond Text Coordinates: A Dorsal Pathway for Vision-Language-Action Models](https://arxiv.org/abs/2612.03325)** — `VLA` · 2026-12-03
  - _它在凍結的 VLM 隱狀態上加入「背側通路」typed 幾何介面（正規化點、OFG 熱圖、VTG waypoints），令語言只能經可檢視的幾何瓶頸到達控制；從而不只是換用 text-coordinate 或 opaque action tokens，還提供可量化的消融（移除 typed tokens 掉 25.0–44.1 點、LIBERO-Goal 80.8%→9.0%），顯示 VLA 空間 grounding 有了新軸線，即顯式且可檢視的幾何讀出。_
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

---

_Auto-generated from `atlas.jsonl` by `scripts/pulsar/atlas.py`. Ratings here use the calibrated prompt and may differ from the archived daily reports._