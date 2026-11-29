/* 应用层：FreeRTOS 任务编排（CMSIS-RTOS2）。
 * 任务分工：canRx 中断驱动解析 / ctrl 200 Hz 安全决策 / telemetry 100 Hz 状态与心跳灯。
 * 目标平台：STM32H743VIT6 + FDCAN1 + FreeRTOS(CMSIS-RTOS2)，见 board/cubemx_setup.md */
#ifndef APP_TASKS_H
#define APP_TASKS_H
#include "slh_supervisor.h"
#include "slh_winch.h"

void AppInit(void);
int AppStart(void);

extern slh_sup_t g_sup;
extern slh_winch_t g_winch;
extern volatile float g_req_nm[4];
extern volatile bool g_winch_mode;   /* false = 四轮驱动（P1），true = 卷扬（P2） */
extern volatile bool g_estop_in;
extern volatile uint32_t g_loop_jitter_us;
extern volatile uint32_t g_loop_miss;

#endif
