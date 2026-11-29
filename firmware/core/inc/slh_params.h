/* 标定参数持久化：固定 34 字节布局 + CRC-16/CCITT，存 Flash 最后一页。
 * core 只负责打包/解包与校验，读写由 bsp_flash 提供（见 docs/ops 第 4 节标定表）。 */
#ifndef SLH_PARAMS_H
#define SLH_PARAMS_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define SLH_PARAMS_MAGIC 0x5A17u
#define SLH_PARAMS_VERSION 1u
#define SLH_PARAMS_LEN 34u
#define SLH_PARAMS_ADDR 0x081E0000u /* H7 2 MB Flash 最后一页（128 KB 扇区 7） */

typedef struct {
    float torque_lsb_nm;
    float tension_zero_n;      /* 4 mA 零点修正 */
    float tension_span_n;      /* 满量程对应张力 */
    float temp_slope_c_per_v;
    float drum_radius_m;
    float payload_limit_kg;
    float slope_deg;
} slh_params_t;

void slh_params_defaults(slh_params_t *p);
int slh_params_pack(const slh_params_t *p, uint8_t out[SLH_PARAMS_LEN]);
int slh_params_unpack(const uint8_t *raw, size_t len, slh_params_t *p);
bool slh_params_valid(const slh_params_t *p);

#endif
