/* SLH-CAN v1 应用层：命令帧 0x180+node，反馈帧 0x200+node，CRC-16/CCITT-FALSE。
 * 与 slopehaul/deploy/can_protocol.py 逐字节对齐（tests/test_firmware_contract.py 校验）。 */
#ifndef SLH_CAN_H
#define SLH_CAN_H
#include <stddef.h>
#include <stdint.h>

#define SLH_CAN_CMD_BASE 0x180u
#define SLH_CAN_FB_BASE 0x200u
#define SLH_CAN_DLC 8u
#define SLH_NODES 4u
#define SLH_TORQUE_LSB_NM 0.1f
#define SLH_MAX_TORQUE_NM 190.0f

typedef struct {
    uint8_t node;        /* 1..4 = FR-L / FR-R / RR-L / RR-R */
    float torque_nm;
    uint8_t enable;
    uint8_t mode;        /* 0 待机 / 1 扭矩 / 2 转速 */
    uint16_t counter;    /* 丢帧检测，逐帧自增 */
} slh_cmd_t;

typedef struct {
    uint8_t node;
    int16_t speed_mm_s;
    float current_a;     /* 0.1 A 分辨率 */
    float temp_c;
    int8_t fault;        /* 0 = 无故障 */
} slh_fb_t;

uint16_t slh_crc16(const uint8_t *data, size_t len);
int slh_cmd_encode(const slh_cmd_t *cmd, uint8_t out[SLH_CAN_DLC]);
int slh_cmd_decode(uint32_t can_id, const uint8_t *data, size_t len, slh_cmd_t *out);
int slh_fb_decode(uint32_t can_id, const uint8_t *data, size_t len, slh_fb_t *out);
int slh_fb_encode(const slh_fb_t *fb, uint8_t out[SLH_CAN_DLC]);

#endif
