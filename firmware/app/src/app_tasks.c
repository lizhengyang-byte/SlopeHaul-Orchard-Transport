#include "app_tasks.h"

#include "bsp_fdcan.h"
#include "bsp_io.h"
#include "cmsis_os2.h"
#include "main.h"
#include "slh_can.h"
#include "slh_fault.h"

#include <math.h>
#include <string.h>

slh_sup_t g_sup;
slh_winch_t g_winch;
volatile float g_req_nm[4] = {0.0f, 0.0f, 0.0f, 0.0f};
volatile bool g_winch_mode = false;
volatile bool g_estop_in = false;
volatile uint32_t g_loop_jitter_us = 0u;
volatile uint32_t g_loop_miss = 0u;

static osThreadId_t s_ctrl = NULL;
static osThreadId_t s_rx = NULL;
static osThreadId_t s_mon = NULL;

static uint16_t s_tx_counter = 0u;
static uint16_t s_rx_last_counter = 0u;
static uint32_t s_last_busoff = 0u;

/* 200 Hz 控制拍：先判安全，再出命令；幂等，丢拍不补。 */
static void ctrl_task(void *arg) {
    (void)arg;
    uint32_t next = osKernelGetTickCount();
    const uint32_t period = 5u; /* ms */

    for (;;) {
        bsp_di_t di = BspIoReadDi();
        g_estop_in = (!di.estop_a) || (!di.estop_b); /* 常闭回路，断开即急停 */

        if (g_winch_mode) {
            float tension = BspIoReadTensionN();
            float rope_v = 0.0f; /* 由卷筒编码器差分，见 bsp_io 扩展 */
            slh_winch_out_t o = slh_winch_tick(&g_winch, 0.005f, tension, rope_v);
            BspIoSetBrakeRelease(!o.brake);
            BspIoSetContactor(!o.brake && o.tension_n > 0.0f, !o.brake && o.tension_n > 0.0f);
        } else {
            slh_cmd_t out[4];
            slh_level_t lvl = slh_sup_step(&g_sup, osKernelGetTickCount(), (const float *)g_req_nm,
                                           0.0f, 0.0f, BspIoReadMotorTempC(), g_estop_in, out);
            BspIoSetContactor(lvl != SLH_LVL_STOP, lvl != SLH_LVL_STOP);
            BspIoSetBeacon(lvl >= SLH_LVL_HOLD);
            for (uint32_t i = 0; i < 4u; ++i) {
                out[i].counter = s_tx_counter;
                uint8_t buf[SLH_CAN_DLC];
                if (slh_cmd_encode(&out[i], buf) > 0) BspCanSend(SLH_CAN_CMD_BASE + out[i].node, buf);
            }
            s_tx_counter++;
        }

        uint32_t busoff = BspCanBusOffCount();
        if (busoff != s_last_busoff) {
            slh_fault_raise(&g_sup.flt, 2002u);
            s_last_busoff = busoff;
        }

        HAL_IWDG_Refresh(&hiwdg);
        osDelayUntil(next);
        next += period;
        uint32_t now = osKernelGetTickCount();
        if ((int32_t)(now - next) > 1) g_loop_miss++;
    }
}

/* CAN 接收：解析命令帧→请求扭矩 + 心跳；任何解析失败只影响本帧。 */
static void can_rx_task(void *arg) {
    (void)arg;
    for (;;) {
        uint32_t id = 0u;
        uint8_t buf[SLH_CAN_DLC];
        int got = 0;
        for (int i = 0; i < 8; ++i) { /* 一拍最多出 8 帧，避免饿死控制任务 */
            if (BspCanPop(&id, buf) != 0) break;
            got++;
            slh_cmd_t c;
            if (slh_cmd_decode(id, buf, SLH_CAN_DLC, &c) == 0) {
                if (c.enable && c.mode == 1u) g_req_nm[c.node - 1u] = c.torque_nm;
                slh_sup_heartbeat(&g_sup, osKernelGetTickCount(), c.counter);
                s_rx_last_counter = c.counter;
            }
        }
        if (got == 0) osDelay(2u);
    }
}

/* 100 Hz：状态帧 0x300（级别/故障字/丢拍），心跳灯。 */
static void mon_task(void *arg) {
    (void)arg;
    for (;;) {
        uint8_t buf[SLH_CAN_DLC] = {0};
        buf[0] = (uint8_t)g_sup.stats.last_level;
        buf[1] = (uint8_t)(g_sup.flt.bits & 0xFFu);
        buf[2] = (uint8_t)((g_sup.flt.bits >> 8) & 0xFFu);
        buf[3] = (uint8_t)((g_sup.flt.bits >> 16) & 0xFFu);
        buf[4] = (uint8_t)(s_rx_last_counter & 0xFFu);
        buf[5] = (uint8_t)(g_loop_miss > 255u ? 255u : g_loop_miss);
        uint16_t crc = slh_crc16(buf, 6);
        buf[6] = (uint8_t)(crc & 0xFFu);
        buf[7] = (uint8_t)((crc >> 8) & 0xFFu);
        BspCanSend(0x300u, buf);
        HAL_GPIO_TogglePin(LED_RUN_GPIO_Port, LED_RUN_Pin);
        osDelay(10u);
    }
}

void AppInit(void) {
    BspIoInit();
    BspCanInit();
    slh_sup_init(&g_sup, NULL);
    slh_winch_init(&g_winch, NULL);
    g_estop_in = true; /* 上电先按急停处理，等操作员确认 */
}

int AppStart(void) {
    const osThreadAttr_t attr_ctrl = {"ctrl", osThreadPriorityHigh, NULL, 0, 1024, osStackAllocStatic};
    const osThreadAttr_t attr_rx = {"canrx", osThreadPriorityAboveNormal, NULL, 0, 768, osStackAllocStatic};
    const osThreadAttr_t attr_mon = {"mon", osThreadPriorityNormal, NULL, 0, 512, osStackAllocStatic};

    s_ctrl = osThreadNew(ctrl_task, NULL, &attr_ctrl);
    s_rx = osThreadNew(can_rx_task, NULL, &attr_rx);
    s_mon = osThreadNew(mon_task, NULL, &attr_mon);
    if (!s_ctrl || !s_rx || !s_mon) return -1;
    osKernelStart();
    return 0;
}
