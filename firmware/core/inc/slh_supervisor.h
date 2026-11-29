/* H7 侧 200 Hz 监督器：心跳看门狗 + 扭矩斜率 + 姿态/温度分级 + 急停锁存。
 * 行为与 slopehaul/deploy/supervisor.py 等价；安全判据只依赖本地信号。 */
#ifndef SLH_SUPERVISOR_H
#define SLH_SUPERVISOR_H
#include <stdbool.h>
#include <stdint.h>

#include "slh_can.h"
#include "slh_fault.h"

typedef enum {
    SLH_LVL_OK = 0,
    SLH_LVL_DERATE = 1,
    SLH_LVL_HOLD = 2,
    SLH_LVL_STOP = 3
} slh_level_t;

typedef struct {
    float loop_hz;            /* 200 */
    float hb_timeout_ms;      /* 200 */
    float slew_nm_per_s;      /* 2000，抑制冲击 */
    float max_torque_nm;      /* 190 */
    float roll_err_limit_deg; /* 10，相对轨道法向的偏差 */
    float pitch_err_limit_deg;/* 6 */
    float temp_derate_c;      /* 65 */
    float temp_stop_c;        /* 80 */
    float derate_scale;       /* 0.6 */
} slh_sup_cfg_t;

typedef struct {
    uint32_t ticks;
    uint32_t holds;
    uint32_t stops;
    uint32_t derates;
    float max_gap_ms;
    slh_level_t last_level;
} slh_sup_stats_t;

typedef struct {
    slh_sup_cfg_t cfg;
    slh_sup_stats_t stats;
    slh_fault_reg_t flt;
    float cmd_nm[SLH_NODES];
    uint32_t hb_ms;
    uint16_t hb_seq;
    bool hb_seen;
    uint32_t last_tick_ms;
    bool ticked;
    bool estop_latched;
} slh_sup_t;

void slh_sup_init(slh_sup_t *s, const slh_sup_cfg_t *cfg);
bool slh_sup_heartbeat(slh_sup_t *s, uint32_t now_ms, uint16_t seq);
void slh_sup_trip_estop(slh_sup_t *s);
bool slh_sup_clear_estop(slh_sup_t *s, uint32_t now_ms, bool operator_ack);
float slh_sup_hb_age_ms(const slh_sup_t *s, uint32_t now_ms);
slh_level_t slh_sup_step(slh_sup_t *s, uint32_t now_ms, const float req_nm[SLH_NODES],
                         float roll_err_deg, float pitch_err_deg, float motor_temp_c,
                         bool estop_in, slh_cmd_t out[SLH_NODES]);
const char *slh_level_name(slh_level_t lvl);

#endif
