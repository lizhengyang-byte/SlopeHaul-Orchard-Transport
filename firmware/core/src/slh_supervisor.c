#include "slh_supervisor.h"
#include <math.h>
#include <stddef.h>

static float clampf(float v, float lo, float hi) {
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}

void slh_sup_init(slh_sup_t *s, const slh_sup_cfg_t *cfg) {
    if (!s) return;
    s->cfg = (cfg != NULL) ? *cfg : (slh_sup_cfg_t){
        200.0f, 200.0f, 2000.0f, SLH_MAX_TORQUE_NM, 10.0f, 6.0f, 65.0f, 80.0f, 0.6f};
    s->stats = (slh_sup_stats_t){0u, 0u, 0u, 0u, 0.0f, SLH_LVL_OK};
    s->flt.bits = 0u;
    for (uint32_t i = 0; i < SLH_NODES; ++i) s->cmd_nm[i] = 0.0f;
    s->hb_ms = 0u;
    s->hb_seq = 0u;
    s->hb_seen = false;
    s->last_tick_ms = 0u;
    s->ticked = false;
    s->estop_latched = false;
    if (s->cfg.loop_hz <= 1.0f) s->cfg.loop_hz = 200.0f;
}

bool slh_sup_heartbeat(slh_sup_t *s, uint32_t now_ms, uint16_t seq) {
    if (!s) return false;
    /* 序号回退（含 65535->0 回绕）视为异常，刷新时间戳但保留告警能力 */
    bool ok = (!s->hb_seen) || (((uint16_t)(seq - s->hb_seq)) < 0x8000u);
    s->hb_ms = now_ms;
    s->hb_seq = seq;
    s->hb_seen = true;
    if (!ok) slh_fault_raise(&s->flt, 2001u);
    return ok;
}

float slh_sup_hb_age_ms(const slh_sup_t *s, uint32_t now_ms) {
    if (!s || !s->hb_seen) return 1e9f;
    return (float)(now_ms - s->hb_ms);
}

void slh_sup_trip_estop(slh_sup_t *s) {
    if (!s) return;
    s->estop_latched = true;
    for (uint32_t i = 0; i < SLH_NODES; ++i) s->cmd_nm[i] = 0.0f;
}

bool slh_sup_clear_estop(slh_sup_t *s, uint32_t now_ms, bool operator_ack) {
    if (!s || !s->estop_latched) return false;
    if (!operator_ack) return false;
    if (slh_sup_hb_age_ms(s, now_ms) > s->cfg.hb_timeout_ms) return false;
    s->estop_latched = false;
    slh_fault_clear(&s->flt, 1001u, true);
    return true;
}

slh_level_t slh_sup_step(slh_sup_t *s, uint32_t now_ms, const float req_nm[SLH_NODES],
                         float roll_err_deg, float pitch_err_deg, float motor_temp_c,
                         bool estop_in, slh_cmd_t out[SLH_NODES]) {
    if (!s || !out) return SLH_LVL_STOP;
    s->stats.ticks++;

    if (s->ticked) {
        float gap = (float)(now_ms - s->last_tick_ms);
        if (gap > s->stats.max_gap_ms) s->stats.max_gap_ms = gap;
    }
    s->last_tick_ms = now_ms;
    s->ticked = true;

    if (estop_in) slh_sup_trip_estop(s);

    slh_level_t lvl = SLH_LVL_OK;
    float scale = 1.0f;

    if (s->estop_latched) {
        slh_fault_raise(&s->flt, 1001u);
        lvl = SLH_LVL_STOP;
    } else if (slh_sup_hb_age_ms(s, now_ms) > s->cfg.hb_timeout_ms) {
        slh_fault_raise(&s->flt, 2001u);
        lvl = SLH_LVL_HOLD;
    } else if (motor_temp_c >= s->cfg.temp_stop_c) {
        slh_fault_raise(&s->flt, 1102u);
        lvl = SLH_LVL_STOP;
    } else {
        if (motor_temp_c >= s->cfg.temp_derate_c) {
            slh_fault_raise(&s->flt, 1202u);
            lvl = SLH_LVL_DERATE;
            scale = s->cfg.derate_scale;
        }
        if (fabsf(roll_err_deg) > s->cfg.roll_err_limit_deg ||
            fabsf(pitch_err_deg) > s->cfg.pitch_err_limit_deg) {
            slh_fault_raise(&s->flt, 2101u);
            lvl = SLH_LVL_HOLD;
        }
    }

    switch (lvl) {
        case SLH_LVL_HOLD: s->stats.holds++; break;
        case SLH_LVL_STOP: s->stats.stops++; break;
        case SLH_LVL_DERATE: s->stats.derates++; break;
        default: break;
    }
    s->stats.last_level = lvl;

    float dt = 1.0f / s->cfg.loop_hz;
    float max_step = s->cfg.slew_nm_per_s * dt;

    for (uint32_t i = 0; i < SLH_NODES; ++i) {
        float cur;
        uint32_t node = i + 1u;
        if (lvl == SLH_LVL_HOLD || lvl == SLH_LVL_STOP) {
            cur = 0.0f; /* 停机/保持不走斜率：看门狗与急停必须立即归零 */
        } else {
            float want = (req_nm != NULL) ? req_nm[i] * scale : 0.0f;
            want = clampf(want, -s->cfg.max_torque_nm, s->cfg.max_torque_nm);
            float prev = s->cmd_nm[i];
            float delta = clampf(want - prev, -max_step, max_step);
            cur = prev + delta;
        }
        s->cmd_nm[i] = cur;
        out[i].node = (uint8_t)node;
        out[i].torque_nm = cur;
        out[i].enable = (lvl != SLH_LVL_STOP) ? 1u : 0u;
        out[i].mode = 1u;
        out[i].counter = (uint16_t)(s->stats.ticks & 0xFFFFu);
    }
    return lvl;
}

const char *slh_level_name(slh_level_t lvl) {
    switch (lvl) {
        case SLH_LVL_OK: return "OK";
        case SLH_LVL_DERATE: return "DERATE";
        case SLH_LVL_HOLD: return "HOLD";
        case SLH_LVL_STOP: return "STOP";
        default: return "?";
    }
}
