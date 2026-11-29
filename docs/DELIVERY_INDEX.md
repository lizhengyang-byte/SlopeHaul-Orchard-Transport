# 交付索引

- GitHub 仓库：https://github.com/lizhengyang-byte/SlopeHaul-Orchard-Transport （public，MIT）
- 飞书文件夹：https://my.feishu.cn/drive/folder/UwWXf0kmHlwbkidTKtHcVIAfnlg
- 参赛人：李尚儒（成都锦城学院，工程管理）

## 本地复现三步

```bash
pip install -r requirements.txt
python scripts/run_benchmark.py   # 五场景 × 基线/本方案，约 40 s，输出 results/
python tests/test_smoke.py        # 7 项冒烟测试
```

权重文件 `models/soil_mlp.json` 缺失时，`run_benchmark.py` 会按固定种子自动训练一份，保证他人复现同一结果。

## 文档对应关系

| 飞书文档 | 仓库文件 |
|---|---|
| 00_项目总览（README） | README.md |
| 01_设计说明 | docs/DESIGN.md |
| 02_结果与解读 | docs/RESULTS.md |
| 03_参考项目与复刻边界 | docs/REFERENCES.md |

## 五场景结论速览（seed=1）

| 场景 | 基线 | 本方案 |
|---|---|---|
| S1 松软土重载爬坡 | 失败，40 s 只到 2.8 m | 到达 24.2 s，滑移近零 |
| S2 横坡弯道 | 到达 24.8 s | 到达 15.3 s |
| S3 18° 松软坡驻车 | 失败，4.9 s 失控 | 到达 24.5 s，零后溜 |
| S4 起伏下坡 | 到达 29.2 s | 到达 32.0 s（限速更保守） |
| S5 26° 湿滑坡 | 被动滑停 3.2 m | 主动拦停 4.1 m，P95 滑移 0 |

平均滑移率 10.85% → 0.02%，到达率 2/5 → 4/5，倾翻 0 次。

## 生产交付包（P2 / 70° / 500 kg）

| 类别 | 交付物 | 位置 |
|---|---|---|
| 总方案 | P2 70°/500 kg 卷扬牵引系统 | `docs/design/P2_70deg_500kg_总方案.md` |
| 批量生产 | 年产 50 套、BOM 4.75 万元/套、工装 J-01…J-05、FAT 判据 | `docs/manufacturing/P2_批量生产方案.md` |
| 生产图纸 | 4 张 A3（DXF/PDF/PNG）：小车 / 导轨锚固 / 卷扬 / 70° 总布置 | `cad/out/SLH-P2-01…04` |
| 现场 SOP | 勘察→安装→调试→日检→故障码→15 项 SAT→备件→培训 | `docs/ops/P2_现场安装与验收SOP.md` |
| 对标记录 | 5 个高星仓库的采纳/不采纳理由 | `docs/benchmark/GITHUB_BENCHMARK.md` |
| 控制代码（上位） | 卷扬安全控制器、任务层、行为树、诊断、SocketCAN 实装 | `slopehaul/deploy/{winch,mission,bt,diagnostics,socketcan}.py` |
| 控制固件（H7） | 纯 C 核心（CAN/故障码/200 Hz 监督/卷扬/参数区）、FreeRTOS 任务、BSP、引脚与 CubeMX 清单 | `firmware/` |
| 烧录与标定 | 编译烧录 8 步、实时性 5 项判据、标定表、B1–B6 台架否决试验 | `docs/ops/P2_固件烧录与台架标定.md` |
| 回归 | `pytest tests -q` → 64 passed；`cd firmware && make test` → 58 checks | `tests/`、`firmware/test/` |

交付边界（必须向客户讲清）：所有能力值为核算 + 仿真，未做 70° 加载实测；三维 STEP 已做到名义几何 + 干涉 + 质量，但未做整机 FEA；控制固件 core 已 host 测试但**未上板**（B1–B6 待台架）；BOM 价为 2026-11 询价口径。

## 交付级补齐（三维 / FAT / 电控施工）

| 类别 | 交付物 | 位置 | 关键数 |
|---|---|---|---|
| 三维装配 | 承载小车 + 导轨 STEP、卷扬 STEP（AP214） | `cad/out/SLH-P2-03/05_*.STEP`（脚本 `cad/build_step_p2.py`） | 碰撞 0，整备 376.6 vs 380 kg |
| 三维复核报告 | 质量表、干涉分类、与二维图差异处置 | `docs/design/P2_三维装配复核.md` | 3 处干涉已修 |
| FAT 试验台 | 70°/500 kg 试验塔图纸 | `cad/out/SLH-P2-06_FAT TEST TOWER` | 1:50 |
| FAT 规程 | 11 项判据、仪表、记录表、停机规则 | `docs/manufacturing/P2_FAT试验规程.md` | 11 项 |
| 虚拟 FAT | 判据预测与裕度 | `python -m scripts.virtual_fat` → `results/fat_report.json` | 281 s / 80 mm |
| 电控施工 | 柜内布置 E03、端子排 E04、端子网表 | `cad/out/SLH-P2-E03/E04`、`wiring_terminal_p2.csv` | 11 器件 / 45 线 |
| 电控制造文档 | 柜体、器件、端子分配、通电检查与调试 | `docs/manufacturing/P2_电控柜制造与接线.md` | 8 + 8 步 |
| 控制架构图 | 感知/决策/CAN/监督/执行 + 安全旁路、时序契约 | `cad/out/SLH-P2-CA01_CONTROL ARCH`（`scripts/make_control_arch.py`） | A3 |
| 现场记录表 | 台架验收 B1–B6 三次记录、FAT T1–T11 数据表 | `cad/out/SLH-P2-F01/F02_*.pdf`（`scripts/make_bench_forms.py`） | A4 横向 |

测试：`pytest tests -q` → **64 passed**（含固件契约 4 项：宏值/故障码表/锁存级别/`make test`；SocketCAN 7 项）；`cd firmware && make test` → **58 checks, 0 failed**。
