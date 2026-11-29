# SlopeHaul · 70° 陡坡 / 500 kg 载荷的山地果园运输系统

![SlopeHaul-P1 整机形态（渲染稿）](https://aka.doubaocdn.com/s/A9VVwTwUro)

> 上图为整机形态渲染稿（图像生成，非实拍）；尺寸、质量与能力以本文“整机样机 P1 / P2”两节及 `docs/` 下的核算为准。

课题指标是**坡度 ≤70°、载荷 500 kg**。这两条决定了不能用轮式/履带方案：轮式附着极限 \(\tan\theta=\mu-c_{rr}\) 在松软土只到 27.7°，要做到 70° 需要 μ=2.75——物理上不存在。因此本项目分两代交付：**P1 轮式（≤20°/200 kg，行间转运）+ P2 卷扬牵引抱轨系统（≤70°/500 kg，陡坡主线）**，两者的控制与安全代码共用一套。

面向山地果园"采收后运输"：坡度变化大、道路狭窄、地面松软、路面起伏；负重行驶容易打滑、溜坡、侧倾、停车困难。本项目给出**纯 Python、可一键复现**的地形感知 + 自适应控制闭环，并在五类典型工况下与"定速 + 均分扭矩"基线做同场景对比。

代码量约 3100 行，不依赖 Isaac Sim / ROS / GPU，`python scripts/run_benchmark.py` 即可跑完五个场景 × 两套策略。

除算法外，仓库还包含**整机样机 P1 的可制造方案**（尺寸、爬坡/侧倾/制动/续航核算、电气选型、BOM 3.35 万元、试验大纲）：[`docs/prototype/P1_整机样机方案.md`](docs/prototype/P1_整机样机方案.md)，装配 BOM 见 [`bom_slopehaul_p1.csv`](docs/prototype/bom_slopehaul_p1.csv)。

## 结论先看

| 指标 | 基线（定速+均分扭矩） | 本方案（地形感知+自适应） |
|---|---|---|
| 任务达成（5 场景） | 2/5 | 4/5（其余 1 个为物理不可通行，主动停在坡脚） |
| 平均滑移率 | 10.9% | 0.02% |
| 松软坡爬坡能耗 | 1.064 Wh/m | 0.505 Wh/m（−52.5%） |
| 18° 松软坡驻车 | 后溜 5.21 m | 零溜坡 |

## 它解决什么

| 失效现象 | 机理 | 本项目的做法 |
|---|---|---|
| 负重上坡打滑 | 需求牵引力超过静摩擦能力，轮子空转后 μ 反而下降 | 轮级滑移闭环，只削减扭矩；深空转时整机降扭 |
| 溜坡 | 没比较驻车能力就松刹车 | 驻车状态机先算 `min(制动能力, 静摩擦能力)` 与下滑分力 |
| 侧倾 | 横坡 + 弯道离心力叠加，载荷转移未计入 | 几何包络 `atan(track/2h)`，按裕度收缩限速 |
| 下行刹不住 | 下坡惯性 + 松软地面滚阻低 | 由 `μgcosθ − gsinθ − crrg` 反推允许初速，预瞄限速 |
| 不知道能不能走 | 无地形先验 | 高程平面拟合坡度/粗糙度/台阶 + 土壤分类 + 在线 μ → 可通行代价 |

## 架构

```
高程图(0.15m)  ─▶ 滑窗平面拟合 → 纵坡/横坡/粗糙度/台阶 ┐
地表纹理(32×32)─▶ 8维纹理特征 → MLP 土壤分类 → μ/crr 先验 ├─▶ 可通行性(v_limit/risk/blocked)
IMU/轮速/称重  ─▶ 互补滤波姿态 + 速度EKF + 附着RLS + 载荷┘           │
                                                                     ▼
               安全监督(急停/卡滞回退/降载) ◀─ 稳定包络(侧倾/俯仰) ◀─ 速度规划
                                    │
                                    ▼
              自适应控制：坡度前馈 + 速度PI + 滑移PI + 按载荷分扭矩 + 驻车状态机
                                    ▼
                        四轮扭矩 / 制动 / 驻车指令
```

详细设计见 [`docs/DESIGN.md`](docs/DESIGN.md)，逐场景指标与局限见 [`docs/RESULTS.md`](docs/RESULTS.md)，复刻来源见 [`docs/REFERENCES.md`](docs/REFERENCES.md)。

## 快速开始

```bash
python -m pip install -r requirements.txt
python scripts/run_benchmark.py        # 五场景 × 基线/本方案，写 results/
python scripts/make_figures.py         # 出图到 figures/*.svg
python scripts/run_planner_demo.py     # 代价层 + CoM 规划 + 失效安全 + 滑移模型演示
python scripts/make_prototype_layout.py # 整机布局图（俯视 + 侧视）
python tests/test_smoke.py              # 7 项冒烟测试
python tests/test_planner_failsafe.py   # 新增模块 5 项回归（也可 python -m pytest tests -q）
```

单场景复跑：`python scripts/run_benchmark.py --scenarios S3_hill_hold`；压力测试加 `--noise`（8% 深度点缺失）。

## 五场景（seed=1）

| 场景 | 工况 | 基线 | 本方案 |
|---|---|---|---|
| S1 松软土重载爬坡 | 8°→20°，180 kg，坡中 μ≈0.64 | 未通过，滑移 P95 50%，1.064 Wh/m | **通过** 24.2 s，滑移≈0，0.505 Wh/m |
| S2 横坡弯道 | 14° 横坡 + R≈6 m，200 kg | 通过 24.8 s，侧倾 14.2° | 通过 15.3 s，侧倾 14.8°（包络内） |
| S3 坡道停车再起步 | 18° 松软坡，驻车 8 s | 4.9 s 内失稳，后溜 5.21 m | **通过** 24.5 s，零溜坡 |
| S4 起伏长下坡 | −16°，粗糙度 5.5–7.5 cm | 通过 29.2 s，0.328 Wh/m | 通过 32.0 s，0.336 Wh/m（更保守） |
| S5 湿滑陡坡 | 26°，μ≈0.50，不可通行 | 硬闯后停在 3.2 m，后溜 1.52 m | **主动停在坡脚** 4.1 m，后溜 0.19 m |

图表（地形纵断面、S1 滑移与附着估计、S3 驻车速度、能耗对比）由 `scripts/make_figures.py` 从 `results/` 生成；仓库只提交文本与可复现脚本，不提交生成物与二进制权重。土壤分类权重 `models/soil_mlp.json` 由 `scripts/train_soil_classifier.py` 按固定种子训练得到，`run_benchmark.py` 首次运行会自动补齐。

## v2 增量（不改动上面五场景的任何数字）

| 模块 | 借鉴 | 文件 | 实测 |
|---|---|---|---|
| 2.5D 代价层 | Nav2-Traversability-Layer / terrain_aware_navigation | `perception/costmap.py` | 台阶 0.149 m，同高差在斜坡上仅 0.012 m |
| 重心约束横向规划 | AgRobPP-CA | `planning/lateral_planner.py` | 中线 56 行被台阶占住，规划全程不进禁行区，代价降 94% |
| 失效安全阶梯 | ArduPilot ArduRover | `control/failsafe.py` | 链路中断→HOLD、过温→DERATE、急停→STOP 并锁存 |
| 坡度/速度滑移模型 | Frontiers 2025 载货滑移模型 | `estimation/load_slip.py` | S1+S3 遥测标定 R² 0.59、MAE 0.059 |

演示地形为 14° 上坡窄道 + 右侧 0.18 m 台阶，数字见 `results/planner_demo.json`。为何滑移模型里没有“载荷项”（质量是比率量，会约掉）、哪些开源项目**没有**被采用（ROS/Gazebo 栈、METAVerse、TartanDrive 等），见 `docs/prototype/P1_整机样机方案.md` 第 6 节。

## 整机样机 P1（可制造级方案）

| 项 | 指标 |
|---|---|
| 尺寸 / 轴距·轮距 / 轮径 | 1620×1100×920 mm / 1250·1100 / 480 mm |
| 整备 + 额定载重 | 320 + 200 kg（最大 250 kg） |
| 行走 | 4×4 48 V 轮毂电机 + 前后两组被动摆动桥（±12°） |
| 爬坡 / 侧倾 / 续航 | 干硬 25°、松软 20°、湿滑 18° / 动态包络 31.9° / 3.8 km（满载坡） |
| 制动 | 前液压盘刹 + 后电磁失电制动，均 2×160 N·m，断电即驻 |
| BOM | 单台 3.35 万元（含 GNSS-RTK 选配 3.61 万元） |

与开源样机的取舍写得比较直：Agrofelis（MIT）只取指标基线，因其无悬挂且 992 mm 宽不适合窄行；AgriCruiser 为 GPL v3 不复制文件；AgriBot 无 LICENSE 不引用代码；Papaya 的摇臂原理取用但改四轮；ArduRover 只对齐失效安全语义。

## 整机 P2：70° / 500 kg 卷扬牵引系统（交付级）

70° 的牵引力必须从“地面附着”转到“绳索”，车辆只负责承载、导向与制动——这是缆车原理的小型化。P2 一套 = 抱轨小车 + 80×80×6 导轨 + 锚固 + 3 kW 卷扬 + 索具 + 安全件 + 电控。

| 项 | 值 | 依据 |
|---|---|---|
| 载荷 / 自重 / 总重 | 500 / 380 / 880 kg | 设计口径 |
| 沿坡分力 \(mg\sin70°\) | 8.11 kN | 880 kg |
| **所需牵引力** | **8.58 kN**（卷扬额定 9.0 kN） | 分力 + 0.02N 滚阻 + 绳自重 406 N |
| 卷筒扭矩 / 转速 | 1.37 kN·m / 14.9 rpm（φ320，0.25 m/s） | — |
| 电机功率 | 2.52 kW（η=0.85） | 选 3 kW，峰值 4.5 kW |
| 失效安全制动 | 2.6 kN·m（1.8×），断电夹紧 | 可驻 16.25 kN > 8.58 kN |
| 钢丝绳 | 6×19 IWRC φ12，MBL 88.6 kN，**SF 10.3** | 规范 ≥6 |
| 坡顶锚固 | **17.2 kN**（2.0×），1.0 m³ 混凝土 + 4×M16 | — |
| 单趟 70 m | 280 s，0.167 kWh | 48 V 100 Ah 可跑 8 趟以上 |
| 导轨校核 | σ 9.0 MPa，挠度 0.37 mm（跨距 2 m） | Q355 |

三个 70° 现场真问题与对策：绳弹性伸长 180 mm → 预张紧 1.5 kN + 1.5 s 软启动；下行失控 → 弹簧常闭制动 + 离心限速器（0.45 m/s）机械夹轨；锚固被拔起 → 3 kN/组设计 + 10% 拉拔抽检。

```bash
python -m scripts.calc_p2            # 全部数字重算，带断言
python -m cad.build_drawings_p2      # 4 张 A3 生产图：小车 / 导轨锚固 / 卷扬 / 70° 总布置
python -m pytest tests/test_winch.py # 10 项卷扬安全控制器测试
```

- 总方案：[`docs/design/P2_70deg_500kg_总方案.md`](docs/design/P2_70deg_500kg_总方案.md)
- 批量生产（年产 50 套、BOM 4.75 万元/套、工装 J-01…J-05、FAT 判据）：[`docs/manufacturing/P2_批量生产方案.md`](docs/manufacturing/P2_批量生产方案.md)
- 卷扬控制器：`slopehaul/deploy/winch.py`（张力闭环、松绳、超速锁存、心跳、限位、急停需人工复位）
- 图纸：`cad/out/SLH-P2-01…04`（DXF + PDF + PNG）

## 制造交付包（可直接下厂的 v1）

图纸与文档不是 PPT 里的示意图，是能直接发给工厂的图册 + 判据 + 排期。

| 交付物 | 位置 | 说明 |
|---|---|---|
| 机械图纸 4 张 | `cad/out/SLH-P1-01…04.dxf` | 车架 / 摆动桥 / 货箱 / 总装，A3，1:10 |
| 电气图纸 2 张 | `cad/out/SLH-P1-E01/E02.dxf` | 主回路（48V→4×轮毂 + DC-DC）、控制拓扑（Jetson↔H7↔传感器） |
| 线束表 | `cad/out/harness_slopehaul_p1.csv` | J1–J12，针脚/线径/长度 |
| 图纸清单与工艺 | `docs/manufacturing/01_*.md` | 公差表、工艺路线、外购件询价要点 |
| 检验与验收 | `docs/manufacturing/02_*.md` | IQC/IPQC/FAT 三档判据，16 项出厂试验 |
| 试制与交付清单 | `docs/manufacturing/03_*.md` | 27 人日、15 工作日排期、随机交付物、风险表 |
| 出图脚本 | `cad/build_drawings.py`、`cad/build_electrical.py` | 图纸唯一真源，改脚本重出，不手改 DXF |

```bash
pip install ezdxf matplotlib
python -m cad.build_drawings     # 机械 4 张：DXF + PDF + PNG
python -m cad.build_electrical   # 电气 2 张 + 线束表
```

部署侧代码 `slopehaul/deploy/` 已给出上车可用的最小闭环：CAN 应用层协议（0x180/0x200，CRC-16/CCITT）、H7 侧 200 Hz 监督器（心跳 200 ms 看门狗、扭矩斜率限制、急停锁存）、Jetson 侧 20 Hz 定频节点（含 deadline miss 统计）。

## 生产就绪层：任务 / 编排 / 诊断（对标 1.6 万星开源栈）

一句话：**只借架构，不搬依赖**。ROS 2 / ArduPilot 那套在单机单坡道场景里代价大于收益，所以把它们的判据抄成纯 Python 的四个文件。

| 层 | 文件 | 能力 | 对标 |
|---|---|---|---|
| 任务 | `deploy/mission.py` | 站点序列、停留、越界围栏、低电 RTL、重试、断点续跑 | ArduPilot AUTO/RTL/FENCE（16443★）、MissionPlanner（2426★） |
| 编排 | `deploy/bt.py` | 行为树：Sequence / Selector / Retry / Condition，RUNNING 透传，失败可重试 | Nav2（5121★）去插件版 |
| 执行 | `deploy/winch.py`、`supervisor.py` | 张力闭环、松绳、超速锁存、200 Hz 监督 | 自研（P2 核心） |
| 诊断 | `deploy/diagnostics.py` | 设备生命周期、19 条故障码（1001…9001 + 2001/2101/2002/2201）、看门狗、健康聚合 | ros2-control（1073★）、OpenMower（6771★） |

判定顺序写死为：急停/故障 → 围栏 → 低电 → 载荷超限 → 任务。故障优先级高于任务，是现场最容易写反的一条。

```bash
python -m pytest tests -q        # 全仓 64 passed（含 11 项任务/诊断、7 项网表/FAT、7 项 SocketCAN、4 项固件契约）
```

- 对标清单与“不采纳理由”：[`docs/benchmark/GITHUB_BENCHMARK.md`](docs/benchmark/GITHUB_BENCHMARK.md)
- 现场安装/点检/故障码/15 项 SAT：[`docs/ops/P2_现场安装与验收SOP.md`](docs/ops/P2_现场安装与验收SOP.md)

## 三维、FAT 与电控施工（把“核算”变成“可验证、可接线”）

三件事补齐了二维图给不出的东西：装配干涉与质量、70° 试验怎么做、柜子怎么接线。

| 交付 | 文件/命令 | 关键结论 |
|---|---|---|
| 三维装配 + 干涉 + 质量 | `python -m cad.build_step_p2` → `SLH-P2-03_CARRIAGE.STEP` / `SLH-P2-05_WINCH.STEP` | 49 + 12 实体，**未预期碰撞 0**（6 处为轴孔配合）；整备 **376.6 kg vs 380 kg（−0.9%）** |
| 70° 试验台 + FAT 规程 | `python -m cad.build_fat_tower` → `SLH-P2-06`；`docs/manufacturing/P2_FAT试验规程.md` | 11 项判据、仪表精度、记录表、停机规则 |
| 虚拟 FAT（先算再试） | `python -m scripts.virtual_fat` → `results/fat_report.json` | 11 项预计全过：281 s / 8.58 kN / 制动 80 mm / 伸长 68 mm |
| 电控施工图 + 端子网表 | `python -m cad.build_cabinet` → `SLH-P2-E03/E04` + `wiring_terminal_p2.csv` | 11 台器件、3×12 端子、**45 条线**，400V 与 24V 分组建模 |

- 三维复核报告（含与二维图的唯一尺寸冲突及处置）：[`docs/design/P2_三维装配复核.md`](docs/design/P2_三维装配复核.md)
- 电控柜制造与接线（含通电前 8 项检查、八步调试）：[`docs/manufacturing/P2_电控柜制造与接线.md`](docs/manufacturing/P2_电控柜制造与接线.md)

一句实话：**这是“可执行的试验包”，不是“已通过的试验”**——70° 台架与 500 kg 配重按规程跑完、数据回填后，才能说 FAT 通过。

两处必须提前知道的边界：图纸模型空间是**纸张坐标**（1:10），量图元要 ×10，标注写的是真实值；三维 STEP 已做到“名义几何 + 干涉 + 质量”，但焊缝、销轴螺纹、液压管路未建模，整机 FEA 与运动仿真也未做。

## 控制固件（H7）：让样机动起来，而不是只有图纸

前面交付的是"能造出来"，这一节补的是"通电以后谁在管安全"。控制走**两层**：

| 层 | 载体 | 周期 | 职责 | 代码 |
|---|---|---|---|---|
| 决策 | Jetson Orin Nano | 20 Hz / 100 Hz | 规划、任务序列、转矩分配 | `slopehaul/deploy/jetson_node.py` |
| 监督 | STM32H743（SLH-H7 板） | 200 Hz | 心跳看门狗、扭矩斜率、分级停机、急停锁存 | `firmware/core/*` |

安全判据全部在 H7 本地：Jetson 死机 → 200 ms 内 HOLD 且扭矩归零；断线 → 弹簧制动失电抱死（0.6 s）；急停 → 双通道硬件切 K1/K2（≤50 ms），且**松手不自动恢复**。

| 交付 | 文件 | 状态 |
|---|---|---|
| 纯 C 核心（CAN 编解码 / 故障码 / 监督器 / 卷扬状态机） | `firmware/core/` | **已实现，host gcc 49 项断言通过** |
| FreeRTOS 任务编排 | `firmware/app/` | 骨架，随 CubeMX 工程编译 |
| FDCAN / DI-DO / ADC 板级实现 | `firmware/bsp/` | 骨架，按引脚表核对 |
| 引脚表 + CubeMX 配置（时钟/位时序/滤波器/优先级） | `firmware/board/{pinmap.csv,cubemx_setup.md}` | 定稿，可照单点配 |
| Jetson 侧 SocketCAN 实装（不依赖 python-can） | `slopehaul/deploy/socketcan.py` | 已实现，7 项假 socket 测试 |
| 烧录 / 实时性 / 标定 / 六项台架否决试验 | `docs/ops/P2_固件烧录与台架标定.md` | 作业规程 |

```bash
cd firmware && make test                 # 49 checks, 0 failed（x86 上跑核心逻辑）
python -m slopehaul.deploy.socketcan can0 --listen   # Jetson 侧收反馈、报超时节点
```

- 契约保护：Python 与 C 的 CAN 常量、故障码（1001…9001 + 2001/2101/2002/2201）由 `tests/test_firmware_contract.py` 自动比对，改一边不改另一边直接红。
- 一句实话：**core 没有在真实 H7 上跑过**。上板必须过 B1–B6（心跳丢失 / 双通道急停 / 通道不一致 / 过速 / 松绳 / 断线抱闸），时序用示波器量 5 ms ±0.2 ms。

## 复刻来源（重要）

参考三个开源项目的思路做**可运行复刻**，不是搬代码：

1. [`PercyGeza/OrchardVLA-Mountain-Orchard-Robot`](https://github.com/PercyGeza/OrchardVLA-Mountain-Orchard-Robot) —— 复刻"分层仿真 + 感知→规划→控制→安全监督"的分层与安全监督设计。原仓库依赖 Isaac Sim / Isaac Lab，本机无法运行，故改用纯 Python 轻量仿真承载同样的分层。
2. [`rpl-cmu/rose`](https://github.com/rpl-cmu/rose) —— 复刻"轮速不可信时用 IMU 预测、按残差自适应门限更新"的思路，落成 `VelocityEKF` + `FrictionRLS`。
3. [`Vishnusathvik/Fast-Lio_traversibility_mapper`](https://github.com/Vishnusathvik/Fast-Lio_traversibility_mapper) —— 复刻"高程 → 坡度/粗糙度/台阶 + 足迹膨胀 → 可通行代价"的建图思路。

本仓库代码为独立实现（MIT），未复制上述仓库源码。相对它们的增量是**重载耦合**（轴荷转移、质心随载重升高、软土承载折减）、**驻车能力可计算**、**下行制动距离反推限速**、**能力边界显式化**。

## 目录

```
slopehaul/
  config.py            车辆/感知/控制/场景参数
  sim/                 地形、传感器、车辆动力学、闭环世界
  perception/          高程特征、土壤分类(MLP)、可通行性、2.5D 代价层
  estimation/          速度EKF、附着RLS、滑移率、载荷估计、坡度滑移代理模型
  planning/            代价层上的横向偏移规划（重心投影约束）
  control/             自适应控制、稳定性包络、驻车状态机、安全监督、失效安全阶梯
  agents/transporter.py感知-决策-控制串联，含 baseline/proposed 两套策略
  eval/                五场景、指标、批量评测
cad/                   图纸生成脚本（P1 机械/电气 + P2 4 张 + FAT 塔 + 电控柜 + STEP），产物在 cad/out
scripts/               跑批 / 训练 / 出图 / 规划演示 / 整机布局图 / P2 核算 / 虚拟 FAT
firmware/              H7 控制固件：core（纯 C 可测）/ app（FreeRTOS）/ bsp / board
models/                土壤分类权重（JSON，可由脚本复现）
docs/                  设计说明、结果解读、参考项目
  design/              P2 总方案、三维装配复核
  prototype/           整机样机 P1 方案与 BOM
  manufacturing/       图纸清单与工艺、检验与验收、FAT 规程、电控柜制造、P2 批量生产
  benchmark/           高分开源项目对标与拼装记录
  ops/                 现场安装/点检/故障码/验收 SOP、固件烧录与台架标定
tests/                 冒烟回归 + 新增模块回归 + SocketCAN + 固件契约
```

## 诚实的局限

- 物理模型是"纵向单轨 + 准静态侧倾/俯仰"的集总参数模型，没做多体动力学与轮胎-土壤离散元耦合；结论适用于**控制策略层面的相对比较**，不能替代实车标定。
- 土壤分类纹理是**合成代理数据**，验证集 100% 只说明四类在当前合成分布下可分，**不代表真实果园影像精度**。
- 静止或低滑移时附着系数几乎不可观测（S1 的 μ 估计 MAE 0.224 即由此而来），此时只给先验区间，不谎报精确值。
- 场景参数按山地果园常见工况设定，尚未用实测地形数据标定。
- 整机样机的 BOM 价格为 2026-11 询价口径，批量采购可降约 15%，但**未做样机实测**，所有能力值均来自核算与仿真。
- P2 的 8.58 kN 牵引力、17.2 kN 锚固、2.6 kN·m 制动全是核算值，**未做 70° 加载试验**；FAT 试验包已就绪（规程 + 试验塔 + 虚拟预测），但数据仍待实测回填。
- 导轨铺设依赖现场勘察（坡面连续性、岩石/土质、转弯半径 ≥8 m），一套系统覆盖一条坡道，不做跨坡道自动切换。
- 控制固件的 `core/` 只在 x86 上通过 49 项断言，**未上真实 H7**；`app/bsp` 依赖 CubeMX 生成物，本仓库不含 `.ioc`/`.hex`。EMC、高低温、Bootloader、参数持久化均未做。

## 许可

MIT，见 [LICENSE](LICENSE)。
