#include "slh_can.h"
#include <math.h>
#include <string.h>

uint16_t slh_crc16(const uint8_t *data, size_t len) {
    uint16_t crc = 0xFFFFu;
    for (size_t i = 0; i < len; ++i) {
        crc ^= (uint16_t)((uint16_t)data[i] << 8);
        for (int b = 0; b < 8; ++b) {
            if (crc & 0x8000u) {
                crc = (uint16_t)((crc << 1) ^ 0x1021u);
            } else {
                crc = (uint16_t)(crc << 1);
            }
        }
    }
    return crc;
}

static int node_of(uint32_t id, uint32_t base) {
    if (id < base + 1u || id > base + SLH_NODES) return -1;
    return (int)(id - base);
}

int slh_cmd_encode(const slh_cmd_t *cmd, uint8_t out[SLH_CAN_DLC]) {
    if (!cmd || !out || cmd->node < 1u || cmd->node > SLH_NODES) return -1;
    float t = cmd->torque_nm;
    if (t > SLH_MAX_TORQUE_NM) t = SLH_MAX_TORQUE_NM;
    if (t < -SLH_MAX_TORQUE_NM) t = -SLH_MAX_TORQUE_NM;
    int16_t raw = (int16_t)lroundf(t / SLH_TORQUE_LSB_NM);
    out[0] = cmd->mode;
    out[1] = (uint8_t)(raw & 0xFF);
    out[2] = (uint8_t)((raw >> 8) & 0xFF);
    out[3] = cmd->enable ? 1u : 0u;
    out[4] = (uint8_t)(cmd->counter & 0xFFu);
    out[5] = (uint8_t)((cmd->counter >> 8) & 0xFFu);
    uint16_t crc = slh_crc16(out, 6);
    out[6] = (uint8_t)(crc & 0xFFu);
    out[7] = (uint8_t)((crc >> 8) & 0xFFu);
    return (int)(SLH_CAN_CMD_BASE + cmd->node);
}

int slh_cmd_decode(uint32_t can_id, const uint8_t *data, size_t len, slh_cmd_t *out) {
    if (!data || !out || len != SLH_CAN_DLC) return -1;
    int node = node_of(can_id, SLH_CAN_CMD_BASE);
    if (node < 0) return -1;
    uint16_t crc = (uint16_t)((uint16_t)data[6] | ((uint16_t)data[7] << 8));
    if (slh_crc16(data, 6) != crc) return -1;
    int16_t raw = (int16_t)((int16_t)data[1] | ((int16_t)data[2] << 8));
    out->node = (uint8_t)node;
    out->mode = data[0];
    out->torque_nm = (float)raw * SLH_TORQUE_LSB_NM;
    out->enable = data[3] ? 1u : 0u;
    out->counter = (uint16_t)((uint16_t)data[4] | ((uint16_t)data[5] << 8));
    return 0;
}

int slh_fb_encode(const slh_fb_t *fb, uint8_t out[SLH_CAN_DLC]) {
    if (!fb || !out || fb->node < 1u || fb->node > SLH_NODES) return -1;
    int cur = (int)lroundf(fb->current_a * 10.0f);
    if (cur < 0) cur = 0;
    if (cur > 255) cur = 255;
    int temp = (int)lroundf(fb->temp_c);
    if (temp < 0) temp = 0;
    if (temp > 255) temp = 255;
    out[0] = fb->node;
    out[1] = (uint8_t)(fb->speed_mm_s & 0xFF);
    out[2] = (uint8_t)((fb->speed_mm_s >> 8) & 0xFF);
    out[3] = (uint8_t)cur;
    out[4] = (uint8_t)temp;
    out[5] = (uint8_t)(fb->fault & 0xFF);
    uint16_t crc = slh_crc16(out, 6);
    out[6] = (uint8_t)(crc & 0xFFu);
    out[7] = (uint8_t)((crc >> 8) & 0xFFu);
    return (int)(SLH_CAN_FB_BASE + fb->node);
}

int slh_fb_decode(uint32_t can_id, const uint8_t *data, size_t len, slh_fb_t *out) {
    if (!data || !out || len != SLH_CAN_DLC) return -1;
    int node = node_of(can_id, SLH_CAN_FB_BASE);
    if (node < 0) return -1;
    uint16_t crc = (uint16_t)((uint16_t)data[6] | ((uint16_t)data[7] << 8));
    if (slh_crc16(data, 6) != crc) return -1;
    out->node = data[0];
    if (out->node < 1u || out->node > SLH_NODES || out->node != (uint8_t)node) return -1;
    out->speed_mm_s = (int16_t)((int16_t)data[1] | ((int16_t)data[2] << 8));
    out->current_a = (float)data[3] / 10.0f;
    out->temp_c = (float)data[4];
    out->fault = (int8_t)data[5];
    return 0;
}
