# 高分开源项目对标与“拼装组合”记录

> 数据来源：GitHub MCP `search_repositories`，2026-11-29 实测星数。原则：**只取架构与工程判据，不搬代码**（本项目 MIT，独立实现）。

## 1. 对标清单

| 仓库 | 星 | 语言 | 它做得好的地方 | 我们采纳什么 | 落到本项目 |
|---|---|---|---|---|---|
| [ArduPilot/ardupilot](https://github.com/ArduPilot/ardupilot) | 16443 | C++ | AUTO 任务、RTL 返航、围栏（FENCE）、失效安全分级，十余年野外验证 | 任务/返航/围栏三件套的状态语义；“故障优先级高于任务”的判定顺序 | `deploy/mission.py` |
| [ClemensElflein/OpenMower](https://github.com/ClemensElflein/OpenMower) | 6771 | C++/Python | 低成本 RTK 改造、硬件 BOM 可复购、现场调试流程 | 现场勘测→安装→标定的 SOP 结构；BOM 按“可买到”组织 | `docs/ops/P2_现场安装与验收SOP.md` |
| [ros-navigation/navigation2](https://github.com/ros-navigation/navigation2) | 5121 | C++ | 行为树（BT）编排任务、生命周期管理、代价地图分层 | 用 BT 表达“到站→卸货→下一站”，节点可重试、可中断；不用 ROS | `deploy/bt.py` |
| [ArduPilot/MissionPlanner](https://github.com/ArduPilot/MissionPlanner) | 2426 | C# | 地面站：航点表、遥测、日志回放 | 航点表字段（位置/停留/重试）与遥测字段命名 | `deploy/mission.py` 的 `Station` |
| [FarmBot/farmbot_os](https://github.com/FarmBot/farmbot_os) | 1181 | Elixir | 农业设备的序列（sequence）抽象、离线队列、设备状态机 | 序列=站点列表+停留，掉线可续跑（本项目的 `resume`） | `deploy/mission.py` |
| [ros-controls/ros2_control](https://github.com/ros-controls/ros2_control) | 1073 | C++ | 硬件生命周期（unconfigured→inactive→active→finalized）、每设备状态可查 | 设备状态机 + 每设备心跳 + 聚合健康 | `deploy/diagnostics.py` |
| [PercyGeza/OrchardVLA-Mountain-Orchard-Robot](https://github.com/PercyGeza/OrchardVLA-Mountain-Orchard-Robot) | 4 | Python | 分层仿真、感知→规划→控制→安全监督（仅仿真，`real_robot_deployment=false`） | 分层与安全监督骨架（已在主线一复刻） | `sim/ agents/ control/` |

## 2. 明确不采纳的部分（以及理由）

| 候选 | 不采纳理由 |
|---|---|
| 引入 ROS 2（Nav2/ros2_control 原样） | 现场是单机、单坡道、无多机协同；Jetson 上多一层 DDS 增加 30–60 ms 抖动与部署复杂度。只借语义，不上依赖。 |
| 直接移植 ArduPilot 姿态/导航栈 | 本项目是**绳索牵引**不是轮式差速，姿态控制回路完全不同；且 ArduPilot 的 EKF 需要 IMU 标定与大量行驶日志，样机阶段没有。 |
| 采用 MAVLink 作为主链路 | 现有 CAN 应用层（0x180/0x200 + CRC16）已够用且有 12 项测试；MAVLink 适合多厂商地面站互操作，本项目暂不需要。保留为 v1.2 可选桥。 |
| 照搬 OpenMower 的 RTK 方案（双天线 + 基站） | 坡地果园树冠遮挡严重，RTK 固定率无法保证；本项目的定位以“导轨 + 编码器 + 限位”为主，RTK 只做宏观校验。 |
| FarmBot 的 Elixir 运行时 | 现场维护人员不熟；Python 栈与现有 deploy 层一致。 |

## 3. “拼装组合”后的分层

```
任务层  mission.py     站点序列 / 围栏 / 低电 RTL / 重试 / 断点续跑   ← ArduPilot + MissionPlanner + FarmBot
编排层  bt.py          Sequence/Selector/Retry/Condition 叶子         ← Nav2 行为树（去插件）
执行层  winch.py       张力闭环 / 松绳 / 超速锁存 / 制动              ← 自研（P2 核心）
        supervisor.py  200 Hz 监督、心跳、急停锁存                    ← 自研
诊断层  diagnostics.py 设备生命周期 / 故障码表 / 看门狗 / 健康聚合     ← ros2-control + OpenMower
```

判定顺序固定为：**急停/故障 → 围栏 → 低电 → 载荷超限 → 任务**。故障优先级高于任务，是 ArduPilot 的硬规则，也是现场最容易被写反的一条。

## 4. 本轮新增的验证

`tests/test_mission.py` 11 项，覆盖：BT 的 Sequence/Selector/Retry 语义、射线法围栏、站点全走完、越界即 ABORT、低电返航回 0 m、超载不出发、复位后可续跑、故障码 CRITICAL 升级、看门狗抓失联、清障回 READY。

全仓 `pytest tests -q`：**46 passed**（此前 34 项 + 本轮 1 项行为树 + 11 项任务/诊断）。
