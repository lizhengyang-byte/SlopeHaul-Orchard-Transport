# CubeMX 配置清单（SLH-H7 安全监督板）

> 不在仓库里放伪造的 `.ioc`（CubeMX 对键值极敏感，手写文件打不开反而误导）。
> 按下面清单在 CubeMX 里点出来，生成的 `main.c` 只保留 `MX_*_Init()`，业务代码走 `AppInit()/AppStart()`。

## 1. MCU 与时钟

- 型号：**STM32H743VIT6**（LQFP100，2 MB Flash / 1 MB RAM，FDCAN×2）
- 时钟源：HSE 25 MHz 晶振（板上 X1），PLL1：M=5 → 5 MHz，N=160 → 400 MHz，P=2 → **SYSCLK 400 MHz**
- AHB / APB1 / APB2 / APB4：200 / 100 / 100 / 100 MHz
- FDCAN 内核时钟：PLL1Q 分频后 **80 MHz**（见第 3 节位时序）
- Flash latency：4 WS，Voltage scale 0（VOS0，400 MHz 必需）

## 2. FreeRTOS

- 接口：**CMSIS-RTOS2**（`osThreadNew` / `osDelayUntil` / `osKernelStart`）
- `configTICK_RATE_HZ = 1000`（1 ms tick，5 ms 控制拍不依赖 tick 精度）
- `configUSE_PREEMPTION = 1`，`configMAX_PRIORITIES = 7`
- 堆：`configTOTAL_HEAP_SIZE = 32 KB`（heap_4）
- 任务（`AppStart()` 里创建，优先级用 CMSIS 枚举）：
  | 任务 | 优先级 | 栈 | 周期 |
  |---|---|---|---|
  | ctrl | High | 1024 B | 5 ms（200 Hz） |
  | canrx | AboveNormal | 768 B | 中断唤醒，空转 2 ms |
  | mon | Normal | 512 B | 10 ms（100 Hz 状态帧 + 心跳灯） |
- 不开 `configUSE_TIME_SLICING` 之外的时间片轮转，避免控制拍被同优先级任务挤占。

## 3. FDCAN1（经典 CAN，500 kbps）

- 引脚：PA11 = RX，PA12 = TX；外部 120 Ω 终端由柜内 SW1 投切
- 帧格式：Classic CAN，DLC 8，**不用 CAN FD / BRS**
- 位时序（内核时钟 80 MHz）：`Prescaler = 10` → tq = 125 ns；`NominalTimeSeg1 = 13 tq`、`NominalTimeSeg2 = 2 tq`、`SyncJumpWidth = 1 tq`
  → 16 tq/bit，500 kbps，采样点 **87.5 %**
- 滤波器（全局掩码模式，全部进 FIFO0）：
  | 序号 | ID | 掩码 | 收什么 |
  |---|---|---|---|
  | 0 | 0x180 | 0x7F0 | 命令帧 0x181–0x184 |
  | 1 | 0x200 | 0x7F0 | 驱动反馈 0x201–0x204 |
  | 2 | 0x300 | 0x7FF | 状态/心跳 |
- RX FIFO0 深度 8（64 元素 RAM 够），TX FIFO 深度 8
- 中断：`FDCAN1_IT0` 优先级 5（高于 FreeRTOS 最大 syscall 优先级需配 `NVIC priority 5`，`configMAX_SYSCALL_INTERRUPT_PRIORITY = 5`）
- 打开 `FDCAN_IT_RX_FIFO0_NEW_MESSAGE` 与 `FDCAN_IT_BUS_OFF`

## 4. IWDG

- 时钟 LSI 32 kHz，`Prescaler = 32`，`Reload = 500` → **500 ms**
- 只在 ctrl 任务里喂狗；ctrl 卡死 >500 ms 直接复位，复位后 `g_estop_in` 初值为 true（上电即安全态）

## 5. ADC1

- 模式：单次转换、软件触发（每拍读两路，共 <20 µs）
- 通道：INP1 = PA1（张力 4-20 mA），INP2 = PA2（PT100 变送）
- 分辨率 16 bit，采样时间 387.5 cycles，VREF 3.3 V

## 6. USART3（调试）

- PD8 / PD9，115200 8N1，只打故障码与拍间隔，不上业务协议

## 7. 生成选项

- Toolchain：**Makefile**（与仓库 `firmware/Makefile` 的 `arm` 目标一致），或 STM32CubeIDE
- 勾选 "Generate peripheral initialization as a pair of .c/.h files"
- 生成后把 `app/`、`bsp/`、`core/` 加进 include path，`main.c` 按 `app/src/app_main.c` 改写
