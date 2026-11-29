#include "slh_params.h"
#include "slh_can.h"

#include <math.h>
#include <string.h>

/* 布局（小端）：0 magic | 2 version | 4..31 七个 float | 32 crc16 */
static void put_f32(uint8_t *b, float v) {
    memcpy(b, &v, 4);
}

static float get_f32(const uint8_t *b) {
    float v;
    memcpy(&v, b, 4);
    return v;
}

void slh_params_defaults(slh_params_t *p) {
    if (!p) return;
    p->torque_lsb_nm = 0.1f;
    p->tension_zero_n = 0.0f;
    p->tension_span_n = 20000.0f;
    p->temp_slope_c_per_v = 100.0f / 3.0f;
    p->drum_radius_m = 0.16f;
    p->payload_limit_kg = 550.0f;
    p->slope_deg = 70.0f;
}

bool slh_params_valid(const slh_params_t *p) {
    if (!p) return false;
    if (!(p->torque_lsb_nm > 0.01f && p->torque_lsb_nm < 1.0f)) return false;
    if (!(p->tension_span_n > 5000.0f && p->tension_span_n <= 50000.0f)) return false;
    if (!(p->drum_radius_m > 0.05f && p->drum_radius_m < 0.5f)) return false;
    if (!(p->payload_limit_kg > 100.0f && p->payload_limit_kg < 2000.0f)) return false;
    if (!(p->slope_deg >= 0.0f && p->slope_deg <= 75.0f)) return false;
    return true;
}

int slh_params_pack(const slh_params_t *p, uint8_t out[SLH_PARAMS_LEN]) {
    if (!p || !out || !slh_params_valid(p)) return -1;
    out[0] = (uint8_t)(SLH_PARAMS_MAGIC & 0xFFu);
    out[1] = (uint8_t)((SLH_PARAMS_MAGIC >> 8) & 0xFFu);
    out[2] = (uint8_t)(SLH_PARAMS_VERSION & 0xFFu);
    out[3] = 0u;
    put_f32(out + 4, p->torque_lsb_nm);
    put_f32(out + 8, p->tension_zero_n);
    put_f32(out + 12, p->tension_span_n);
    put_f32(out + 16, p->temp_slope_c_per_v);
    put_f32(out + 20, p->drum_radius_m);
    put_f32(out + 24, p->payload_limit_kg);
    put_f32(out + 28, p->slope_deg);
    uint16_t crc = slh_crc16(out, SLH_PARAMS_LEN - 2u);
    out[32] = (uint8_t)(crc & 0xFFu);
    out[33] = (uint8_t)((crc >> 8) & 0xFFu);
    return 0;
}

int slh_params_unpack(const uint8_t *raw, size_t len, slh_params_t *p) {
    if (!raw || !p || len != SLH_PARAMS_LEN) return -1;
    if (((uint16_t)raw[0] | ((uint16_t)raw[1] << 8)) != SLH_PARAMS_MAGIC) return -2;
    if (raw[2] != (uint8_t)(SLH_PARAMS_VERSION & 0xFFu)) return -3;
    uint16_t crc = (uint16_t)((uint16_t)raw[32] | ((uint16_t)raw[33] << 8));
    if (slh_crc16(raw, SLH_PARAMS_LEN - 2u) != crc) return -4;
    p->torque_lsb_nm = get_f32(raw + 4);
    p->tension_zero_n = get_f32(raw + 8);
    p->tension_span_n = get_f32(raw + 12);
    p->temp_slope_c_per_v = get_f32(raw + 16);
    p->drum_radius_m = get_f32(raw + 20);
    p->payload_limit_kg = get_f32(raw + 24);
    p->slope_deg = get_f32(raw + 28);
    return slh_params_valid(p) ? 0 : -5;
}
