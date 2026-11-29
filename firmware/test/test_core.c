#include "slh_can.h"
#include "slh_fault.h"
#include "slh_params.h"
#include "slh_supervisor.h"
#include "slh_winch.h"

#include <math.h>
#include <stdio.h>
#include <string.h>

static int g_fail = 0;
static int g_checks = 0;

#define CHECK(cond, msg)                                                     \
    do {                                                                     \
        g_checks++;                                                          \
        if (!(cond)) {                                                       \
            g_fail++;                                                        \
            printf("FAIL %s:%d  %s\n", __FILE__, __LINE__, msg);             \
        }                                                                    \
    } while (0)

#define NEAR(a, b, tol) (fabsf((a) - (b)) <= (tol))

static void test_crc(void) {
    const uint8_t v[] = "123456789";
    CHECK(slh_crc16(v, 9) == 0x29B1u, "CRC-16/CCITT-FALSE 校验值应为 0x29B1");
}

static void test_can_roundtrip(void) {
    slh_cmd_t c = {2u, 12.3f, 1u, 1u, 7u};
    uint8_t buf[SLH_CAN_DLC];
    int id = slh_cmd_encode(&c, buf);
    CHECK(id == 0x182, "命令帧 ID 应为 0x182");
    CHECK(buf[0] == 1u && buf[1] == 123u && buf[2] == 0u, "扭矩 12.3 N·m 应编码为 123 LSB");
    CHECK(buf[3] == 1u && buf[4] == 7u, "使能与计数位置错误");

    slh_cmd_t d;
    CHECK(slh_cmd_decode((uint32_t)id, buf, 8, &d) == 0, "命令帧应可解");
    CHECK(d.node == 2u && NEAR(d.torque_nm, 12.3f, 0.05f) && d.counter == 7u, "命令帧往返不一致");

    buf[1] ^= 0x01u;
    CHECK(slh_cmd_decode((uint32_t)id, buf, 8, &d) != 0, "CRC 应拒绝被改动的帧");

    slh_fb_t fb = {3u, -450, 12.4f, 47.0f, 0};
    uint8_t fbuf[SLH_CAN_DLC];
    int fid = slh_fb_encode(&fb, fbuf);
    CHECK(fid == 0x203, "反馈帧 ID 应为 0x203");
    slh_fb_t fd;
    CHECK(slh_fb_decode((uint32_t)fid, fbuf, 8, &fd) == 0, "反馈帧应可解");
    CHECK(fd.speed_mm_s == -450 && NEAR(fd.current_a, 12.4f, 0.05f) && fd.temp_c == 47.0f, "反馈帧往返不一致");
}

static void test_supervisor(void) {
    slh_sup_t s;
    slh_sup_init(&s, NULL);
    float req[SLH_NODES] = {50.0f, 50.0f, 50.0f, 50.0f};
    slh_cmd_t out[SLH_NODES];

    slh_sup_heartbeat(&s, 1000u, 1u);
    slh_level_t l = slh_sup_step(&s, 1005u, req, 0.0f, 0.0f, 30.0f, false, out);
    CHECK(l == SLH_LVL_OK, "心跳正常应 OK");
    CHECK(NEAR(out[0].torque_nm, 10.0f, 0.01f), "首拍应按 2000 N·m/s × 5 ms 限到 10 N·m");
    CHECK(out[0].enable == 1u, "OK 应使能");

    for (int i = 0; i < 40; ++i) {
        slh_sup_heartbeat(&s, (uint32_t)(1010 + i * 5), (uint16_t)(2 + i));
        slh_sup_step(&s, (uint32_t)(1010 + i * 5), req, 0.0f, 0.0f, 30.0f, false, out);
    }
    CHECK(NEAR(out[0].torque_nm, 50.0f, 0.01f), "斜坡应最终到 50 N·m");

    /* 断心跳 205 ms（最后一次心跳在 t=1210） */
    uint32_t t = 1415u;
    l = slh_sup_step(&s, t, req, 0.0f, 0.0f, 30.0f, false, out);
    CHECK(l == SLH_LVL_HOLD, "心跳超 200 ms 应 HOLD");
    CHECK(out[0].torque_nm == 0.0f, "HOLD 必须立即归零，不走斜率");
    CHECK(out[0].enable == 1u, "HOLD 保留使能以便恢复");

    /* 恢复心跳 */
    slh_sup_heartbeat(&s, 1420u, 300u);
    l = slh_sup_step(&s, 1425u, req, 0.0f, 0.0f, 30.0f, false, out);
    CHECK(l == SLH_LVL_OK, "心跳恢复应回 OK");

    /* 温度分级 */
    l = slh_sup_step(&s, 1430u, req, 0.0f, 0.0f, 70.0f, false, out);
    CHECK(l == SLH_LVL_DERATE, "70 ℃ 应 DERATE");
    CHECK(out[0].torque_nm <= 31.0f, "DERATE 后扭矩不应超过 0.6 倍");
    l = slh_sup_step(&s, 1435u, req, 0.0f, 0.0f, 85.0f, false, out);
    CHECK(l == SLH_LVL_STOP, "85 ℃ 应 STOP");
    CHECK(out[0].enable == 0u, "STOP 必须断使能");

    /* 姿态 */
    slh_sup_init(&s, NULL);
    slh_sup_heartbeat(&s, 0u, 1u);
    l = slh_sup_step(&s, 5u, req, 12.0f, 0.0f, 30.0f, false, out);
    CHECK(l == SLH_LVL_HOLD, "横滚偏差 12° 应 HOLD");

    /* 急停锁存与复位 */
    slh_sup_init(&s, NULL);
    slh_sup_heartbeat(&s, 0u, 1u);
    l = slh_sup_step(&s, 5u, req, 0.0f, 0.0f, 30.0f, true, out);
    CHECK(l == SLH_LVL_STOP && out[0].enable == 0u, "急停应 STOP");
    l = slh_sup_step(&s, 10u, req, 0.0f, 0.0f, 30.0f, false, out);
    CHECK(l == SLH_LVL_STOP, "急停应锁存，松手不自动恢复");
    CHECK(!slh_sup_clear_estop(&s, 10u, false), "无操作员确认不得复位");
    slh_sup_heartbeat(&s, 15u, 2u);
    CHECK(slh_sup_clear_estop(&s, 20u, true), "有确认且心跳新鲜应可复位");
    l = slh_sup_step(&s, 25u, req, 0.0f, 0.0f, 30.0f, false, out);
    CHECK(l == SLH_LVL_OK, "复位后应回 OK");

    /* 序号回退 */
    slh_sup_init(&s, NULL);
    slh_sup_heartbeat(&s, 0u, 500u);
    CHECK(!slh_sup_heartbeat(&s, 5u, 100u), "序号回退应判异常");
    CHECK((s.flt.bits & slh_fault_code_mask(2001u)) != 0u, "序号回退应置 2001");
}

static void test_winch(void) {
    slh_winch_t w;
    slh_winch_init(&w, NULL);
    float req = slh_winch_required_pull(&w.cfg);
    CHECK(NEAR(req, 8580.0f, 60.0f), "70°/880 kg 所需牵引力应约 8.58 kN");
    CHECK(NEAR(slh_winch_brake_capacity(&w.cfg), 16250.0f, 50.0f), "制动力折算应约 16.25 kN");

    slh_winch_out_t o;
    CHECK(slh_winch_start(&w, true, 500.0f, &o) == 0, "500 kg 应允许启动");
    CHECK(w.state == SLH_W_HAUL_UP && !o.brake, "启动后应为上行且松闸");

    for (int i = 0; i < 200; ++i) {
        slh_winch_heartbeat(&w);
        o = slh_winch_tick(&w, 0.02f, req, 0.25f);
    }
    CHECK(o.state == SLH_W_HAUL_UP && NEAR(o.tension_n, req > 9000.0f ? 9000.0f : req, 5.0f),
          "稳态应跟随期望张力");
    CHECK(!o.brake, "正常牵引不应抱闸");

    /* 超速 */
    slh_winch_heartbeat(&w);
    o = slh_winch_tick(&w, 0.02f, req, 0.6f);
    CHECK(o.state == SLH_W_FAULT && o.brake && o.tension_n == 0.0f, "绳速 0.6 m/s 应过速抱闸");

    /* 松绳 */
    slh_winch_init(&w, NULL);
    slh_winch_start(&w, true, 500.0f, &o);
    for (int i = 0; i < 50; ++i) {
        slh_winch_heartbeat(&w);
        slh_winch_tick(&w, 0.02f, req, 0.25f);
    }
    o = slh_winch_tick(&w, 0.02f, 200.0f, 0.25f);
    CHECK(o.state == SLH_W_BRAKE && o.brake, "张力跌到期望 15% 以下应判松绳");

    /* 限位 */
    slh_winch_init(&w, NULL);
    slh_winch_start(&w, true, 500.0f, &o);
    slh_winch_set_limits(&w, true, false);
    slh_winch_heartbeat(&w);
    o = slh_winch_tick(&w, 0.02f, req, 0.25f);
    CHECK(o.state == SLH_W_BRAKE && o.tension_n == 0.0f, "上限位应停车");

    /* 心跳丢失 */
    slh_winch_init(&w, NULL);
    slh_winch_start(&w, true, 500.0f, &o);
    for (int i = 0; i < 40; ++i) o = slh_winch_tick(&w, 0.02f, req, 0.25f);
    CHECK(o.state == SLH_W_BRAKE && o.brake, "0.5 s 无心跳应抱闸");

    /* 超载启动拒绝 */
    slh_winch_init(&w, NULL);
    CHECK(slh_winch_start(&w, true, 600.0f, &o) != 0 && w.state == SLH_W_FAULT, "600 kg 应拒绝启动");

    /* 急停锁存 */
    slh_winch_init(&w, NULL);
    slh_winch_estop(&w);
    CHECK(!slh_winch_clear_estop(&w, false) && w.state == SLH_W_ESTOP, "急停需人工确认");
    CHECK(slh_winch_clear_estop(&w, true) && w.state == SLH_W_BRAKE, "确认后应回 BRAKE");
}

static void test_faults(void) {
    size_t n = 0;
    const slh_fault_def_t *tbl = slh_fault_table(&n);
    CHECK(n >= 19u, "故障码表至少 19 条");
    const slh_fault_def_t *d = slh_fault_find(1001u);
    CHECK(d && d->sev == SLH_SEV_CRITICAL && d->latch == 1, "1001 应为可锁存严重故障");
    slh_fault_reg_t r = {0u};
    slh_fault_raise(&r, 1001u);
    CHECK(slh_fault_any_critical(&r), "1001 应计入 critical");
    CHECK(!slh_fault_clear(&r, 1001u, false), "锁存故障无确认不得清");
    CHECK(slh_fault_clear(&r, 1001u, true) && r.bits == 0u, "确认后可清");
    CHECK(tbl[0].code == 1001u, "表首应为 1001");
}

static void test_params(void) {
    slh_params_t p, q;
    uint8_t raw[SLH_PARAMS_LEN];
    slh_params_defaults(&p);
    CHECK(slh_params_valid(&p), "默认参数应合法");
    CHECK(slh_params_pack(&p, raw) == 0, "默认参数应可打包");
    CHECK(raw[32] != 0u || raw[33] != 0u, "CRC 不应为 0");
    CHECK(slh_params_unpack(raw, SLH_PARAMS_LEN, &q) == 0, "应可解包");
    CHECK(NEAR(q.tension_span_n, 20000.0f, 0.1f) && NEAR(q.drum_radius_m, 0.16f, 0.001f), "解包数值不一致");

    uint8_t bad[SLH_PARAMS_LEN];
    memcpy(bad, raw, SLH_PARAMS_LEN);
    bad[32] ^= 0x01u;
    CHECK(slh_params_unpack(bad, SLH_PARAMS_LEN, &q) == -4, "CRC 错应拒绝（-4）");
    memcpy(bad, raw, SLH_PARAMS_LEN);
    bad[0] ^= 0xFFu;
    CHECK(slh_params_unpack(bad, SLH_PARAMS_LEN, &q) == -2, "magic 错应拒绝（-2）");
    CHECK(slh_params_unpack(raw, SLH_PARAMS_LEN - 1u, &q) != 0, "长度不对应拒绝");

    slh_params_t r = p;
    r.payload_limit_kg = 5000.0f;
    CHECK(!slh_params_valid(&r) && slh_params_pack(&r, raw) == -1, "越界参数不得落盘");
}

int main(void) {
    test_crc();
    test_can_roundtrip();
    test_supervisor();
    test_winch();
    test_faults();
    test_params();
    printf("%d checks, %d failed\n", g_checks, g_fail);
    return g_fail == 0 ? 0 : 1;
}
