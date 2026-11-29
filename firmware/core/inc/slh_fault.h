/* 故障码表：与 slopehaul/deploy/diagnostics.py 的 FAULT_CODES 一一对应。
 * 码段：1000 安全链 / 1100 卷扬 / 1200 驱动 / 1300 电池 / 1400 感知 / 1500 载荷 / 2000 通讯与控制 / 9000 兜底。 */
#ifndef SLH_FAULT_H
#define SLH_FAULT_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define SLH_FAULT_MAX 24u

typedef enum {
    SLH_SEV_INFO = 0,
    SLH_SEV_WARN = 1,
    SLH_SEV_ERROR = 2,
    SLH_SEV_CRITICAL = 3
} slh_sev_t;

typedef struct {
    uint16_t code;
    slh_sev_t sev;
    uint8_t latch;          /* 1 = 必须人工确认才能清 */
    const char *text;
} slh_fault_def_t;

typedef struct {
    uint32_t bits;          /* 位序 = 表内下标 */
} slh_fault_reg_t;

typedef enum {
    SLH_F_ESTOP = 0x0001u,
    SLH_F_OVERSPEED = 0x0002u,
    SLH_F_ROPE = 0x0004u,
    SLH_F_BRAKE = 0x0008u,
    SLH_F_WINCH_TEMP = 0x0010u,
    SLH_F_TENSION = 0x0020u,
    SLH_F_OVERCURRENT = 0x0040u,
    SLH_F_MOTOR_TEMP = 0x0080u,
    SLH_F_CELL = 0x0100u,
    SLH_F_BATT_LOW = 0x0200u,
    SLH_F_CAMERA = 0x0400u,
    SLH_F_RTK = 0x0800u,
    SLH_F_PAYLOAD_NEAR = 0x1000u,
    SLH_F_PAYLOAD_OVER = 0x2000u,
    SLH_F_HB_LOST = 0x4000u,
    SLH_F_TILT = 0x8000u,
    SLH_F_CAN_BUSOFF = 0x10000u,
    SLH_F_CAB_TEMP = 0x20000u,
    SLH_F_UNKNOWN = 0x40000u
} slh_fault_bit_t;

uint32_t slh_fault_code_mask(uint16_t code);
void slh_fault_raise(slh_fault_reg_t *reg, uint16_t code);
bool slh_fault_clear(slh_fault_reg_t *reg, uint16_t code, bool operator_ack);
int slh_fault_highest(const slh_fault_reg_t *reg);
bool slh_fault_any_critical(const slh_fault_reg_t *reg);
const slh_fault_def_t *slh_fault_table(size_t *count);
const slh_fault_def_t *slh_fault_find(uint16_t code);

#endif
