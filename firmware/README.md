# SLH-H7 控制固件（STM32H743）

面向 P1 四轮样机与 P2 卷扬牵引系统的**安全监督控制器**。设计原则：安全判据全部在本地，
Jetson 只给意图；通信断了、上层死了，本板自己把力矩归零并抱闸。

## 目录

| 路径 | 内容 | 状态 |
|---|---|---|
| `core/` | 与平台无关的纯 C：CAN 编解码、故障码、200 Hz 监督器、卷扬状态机 | **已实现，host gcc 可测** |
| `app/` | FreeRTOS 任务编排（CMSIS-RTOS2）、上电安全态、状态帧 | 骨架，随 CubeMX 工程编译 |
| `bsp/` | FDCAN1 收发与环形队列、DI/DO、ADC 标定 | 骨架，随板级外设表核对 |
| `board/` | 引脚表、CubeMX 配置清单、时钟与位时序 | 已定稿，可照单点配 |
| `test/` | host 单元测试（`make test`） | 49 项断言，本机通过 |

## 构建

```bash
# 本机跑核心逻辑（无需硬件）
cd firmware && make test          # → 49 checks, 0 failed

# 交叉编译（需 arm-none-eabi-gcc，本仓库开发机未装）
make arm
# 或用 CubeMX 生成的 Makefile 工程，把 core/app/bsp 加进源码列表
```

烧录：ST-LINK V2 → SWD（PA13/PA14），`STM32_Programmer_CLI -c port=SWD -w build/slh_h7.hex -v`，
具体流程与台架标定见 `docs/ops/P2_固件烧录与台架标定.md`。

## 与上位机的契约

- 帧格式与 `slopehaul/deploy/can_protocol.py` **逐字节一致**（CRC-16/CCITT-FALSE，小端）。
  `tests/test_firmware_contract.py` 会自动比对 C 源里的常量、故障码表与 Python 实现，改一边不改另一边会红。
- 命令 0x181–0x184（每 5 ms 一帧，`counter` 兼作心跳序号）；反馈 0x201–0x204（500 Hz）；
  本板上报 0x300（100 Hz，级别/故障字/丢拍数）。

## 边界（必须讲清）

1. `core/` 已在 x86 上通过 49 项断言，但**没有在真实 H7 上跑过**——首次上板必须做
   `docs/ops/P2_固件烧录与台架标定.md` 里的 6 项否决试验（心跳丢失、双通道急停、过速、
   松绳、限位、断线抱闸）。
2. `app/`、`bsp/` 依赖 CubeMX 生成的 `main.h`、`hfdcan1`、`hiwdg`、`hadc1` 与外设句柄，
   仓库不含生成物；引脚/时钟/位时序按 `board/` 清单核对后编译。
3. 未包含：Bootloader、OTA、参数持久化（EEPROM 标定表）、CANopen 协议栈。样机阶段用
   ST-LINK 烧录 + 编译期常量即可；量产前需补参数区与产测工装。
