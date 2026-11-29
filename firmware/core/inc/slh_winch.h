/* 卷扬牵引状态机（SLH-P2，70° / 500 kg）。与 slopehaul/deploy/winch.py 等价。
 * 所有异常落到 BRAKE；过速/过载锁存，必须人工复位。 */
#ifndef SLH_WINCH_H
#define SLH_WINCH_H
#include <stdbool.h>
#include <stdint.h>

typedef enum {
    SLH_W_IDLE = 0,
    SLH_W_HAUL_UP = 1,
    SLH_W_HAUL_DOWN = 2,
    SLH_W_BRAKE = 3,
    SLH_W_FAULT = 4,
    SLH_W_ESTOP = 5
} slh_winch_state_t;

typedef struct {
    float m_total_kg;        /* 880 = 自重 380 + 载荷 500 */
    float slope_deg;         /* 70 */
    float rated_pull_n;      /* 9000 */
    float max_pull_n;        /* 11000 */
    float overspeed_m_s;     /* 0.45，与机械限速器同值 */
    float slack_ratio;       /* 0.15 */
    float hb_timeout_s;      /* 0.5 */
    float payload_limit_kg;  /* 550 */
    float brake_torque_nm;   /* 2600 */
    float drum_radius_m;     /* 0.16 */
    float tension_rate_n_s;  /* 6000 */
    float rope_kg_m;         /* 0.55 */
    float rope_len_m;        /* 80 */
} slh_winch_cfg_t;

typedef struct {
    slh_winch_cfg_t cfg;
    slh_winch_state_t state;
    float commanded_n;       /* 期望张力（N） */
    bool brake;              /* true = 制动器抱住 */
    bool latched;
    bool estop_latched;
    bool up_limit;
    bool down_limit;
    float hb_age_s;
    const char *reason;
} slh_winch_t;

typedef struct {
    float tension_n;
    bool brake;
    slh_winch_state_t state;
    const char *reason;
} slh_winch_out_t;

void slh_winch_init(slh_winch_t *w, const slh_winch_cfg_t *cfg);
float slh_winch_required_pull(const slh_winch_cfg_t *cfg);
float slh_winch_brake_capacity(const slh_winch_cfg_t *cfg);
void slh_winch_heartbeat(slh_winch_t *w);
void slh_winch_set_limits(slh_winch_t *w, bool up, bool down);
int slh_winch_start(slh_winch_t *w, bool up, float payload_kg, slh_winch_out_t *out);
void slh_winch_estop(slh_winch_t *w);
bool slh_winch_clear_estop(slh_winch_t *w, bool operator_ack);
bool slh_winch_reset_fault(slh_winch_t *w, bool operator_ack);
slh_winch_out_t slh_winch_tick(slh_winch_t *w, float dt_s, float tension_n, float rope_speed_m_s);

#endif
