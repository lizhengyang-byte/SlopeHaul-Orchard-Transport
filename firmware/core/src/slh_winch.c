#include "slh_winch.h"
#include <math.h>
#include <stddef.h>

#define SLH_G 9.81f
#define SLH_PI 3.14159265f

void slh_winch_init(slh_winch_t *w, const slh_winch_cfg_t *cfg) {
    if (!w) return;
    if (cfg) {
        w->cfg = *cfg;
    } else {
        w->cfg = (slh_winch_cfg_t){880.0f, 70.0f, 9000.0f, 11000.0f, 0.45f, 0.15f,
                                   0.5f, 550.0f, 2600.0f, 0.16f, 6000.0f, 0.55f, 80.0f};
    }
    w->state = SLH_W_IDLE;
    w->commanded_n = 0.0f;
    w->brake = true;
    w->latched = false;
    w->estop_latched = false;
    w->up_limit = false;
    w->down_limit = false;
    w->hb_age_s = 0.0f;
    w->reason = "";
}

float slh_winch_required_pull(const slh_winch_cfg_t *cfg) {
    if (!cfg) return 0.0f;
    float th = cfg->slope_deg * SLH_PI / 180.0f;
    float slope = cfg->m_total_kg * SLH_G * (sinf(th) + 0.02f * cosf(th));
    float rope = cfg->rope_kg_m * cfg->rope_len_m * sinf(th) * SLH_G;
    return slope + rope;
}

float slh_winch_brake_capacity(const slh_winch_cfg_t *cfg) {
    if (!cfg || cfg->drum_radius_m <= 0.0f) return 0.0f;
    return cfg->brake_torque_nm / cfg->drum_radius_m;
}

void slh_winch_heartbeat(slh_winch_t *w) {
    if (w) w->hb_age_s = 0.0f;
}

void slh_winch_set_limits(slh_winch_t *w, bool up, bool down) {
    if (!w) return;
    w->up_limit = up;
    w->down_limit = down;
}

static slh_winch_out_t make_out(slh_winch_t *w, float tension, bool brake) {
    slh_winch_out_t o;
    o.tension_n = tension;
    o.brake = brake;
    o.state = w->state;
    o.reason = w->reason;
    return o;
}

int slh_winch_start(slh_winch_t *w, bool up, float payload_kg, slh_winch_out_t *out) {
    if (!w || !out) return -1;
    if (w->estop_latched) {
        *out = make_out(w, 0.0f, true);
        return -1;
    }
    if (payload_kg > w->cfg.payload_limit_kg) {
        w->state = SLH_W_FAULT;
        w->reason = "OVERLOAD";
        w->latched = true;
        *out = make_out(w, 0.0f, true);
        return -2;
    }
    if ((up && w->up_limit) || (!up && w->down_limit)) {
        *out = make_out(w, 0.0f, true);
        w->reason = "LIMIT";
        return -3;
    }
    w->state = up ? SLH_W_HAUL_UP : SLH_W_HAUL_DOWN;
    w->reason = "SOFT START";
    w->commanded_n = 0.0f;
    *out = make_out(w, 0.0f, false);
    return 0;
}

void slh_winch_estop(slh_winch_t *w) {
    if (!w) return;
    w->estop_latched = true;
    w->state = SLH_W_ESTOP;
    w->reason = "E-STOP";
    w->commanded_n = 0.0f;
    w->brake = true;
}

bool slh_winch_clear_estop(slh_winch_t *w, bool operator_ack) {
    if (!w || !operator_ack || !w->estop_latched) return false;
    w->estop_latched = false;
    w->state = SLH_W_BRAKE;
    w->reason = "RESET";
    w->commanded_n = 0.0f;
    return true;
}

bool slh_winch_reset_fault(slh_winch_t *w, bool operator_ack) {
    if (!w || !operator_ack || w->estop_latched) return false;
    w->latched = false;
    w->state = SLH_W_IDLE;
    w->reason = "RESET";
    w->commanded_n = 0.0f;
    return true;
}

slh_winch_out_t slh_winch_tick(slh_winch_t *w, float dt_s, float tension_n, float rope_speed_m_s) {
    if (!w) return (slh_winch_out_t){0.0f, true, SLH_W_FAULT, "NULL"};
    const slh_winch_cfg_t *cfg = &w->cfg;
    w->hb_age_s += dt_s;

    if (w->state == SLH_W_ESTOP) return make_out(w, 0.0f, true);

    /* 1) 超速：与机械限速器同阈值，锁存 */
    if (fabsf(rope_speed_m_s) > cfg->overspeed_m_s) {
        w->latched = true;
        w->state = SLH_W_FAULT;
        w->reason = "OVERSPEED";
        w->commanded_n = 0.0f;
        return make_out(w, 0.0f, true);
    }

    /* 2) 心跳丢失：停车而不是继续跑 */
    if (w->hb_age_s > cfg->hb_timeout_s) {
        w->state = SLH_W_BRAKE;
        w->reason = "HEARTBEAT LOST";
        w->commanded_n = 0.0f;
        return make_out(w, 0.0f, true);
    }

    if (w->state == SLH_W_IDLE) return make_out(w, 0.0f, true);
    if (w->state == SLH_W_BRAKE) return make_out(w, 0.0f, true);
    if (w->state == SLH_W_FAULT) return make_out(w, 0.0f, true);

    /* 3) 期望张力 + 软启动斜率 */
    float expected = slh_winch_required_pull(cfg);
    float cmd = expected > cfg->rated_pull_n ? cfg->rated_pull_n : expected;
    w->commanded_n += cfg->tension_rate_n_s * dt_s;
    if (w->commanded_n > cmd) w->commanded_n = cmd;

    /* 4) 松绳 / 过张力 */
    if (tension_n < cfg->slack_ratio * expected && w->commanded_n > 0.2f * expected) {
        w->state = SLH_W_BRAKE;
        w->reason = "SLACK ROPE";
        w->commanded_n = 0.0f;
        return make_out(w, 0.0f, true);
    }
    if (tension_n > cfg->max_pull_n) {
        w->latched = true;
        w->state = SLH_W_FAULT;
        w->reason = "OVER TENSION";
        w->commanded_n = 0.0f;
        return make_out(w, 0.0f, true);
    }

    /* 5) 限位 */
    if ((w->state == SLH_W_HAUL_UP && w->up_limit) ||
        (w->state == SLH_W_HAUL_DOWN && w->down_limit)) {
        w->state = SLH_W_BRAKE;
        w->reason = "LIMIT";
        w->commanded_n = 0.0f;
        return make_out(w, 0.0f, true);
    }

    w->reason = "HAUL";
    return make_out(w, w->commanded_n, false);
}
