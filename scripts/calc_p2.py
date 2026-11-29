"""SLH-P2（70° / 500 kg）总体与卷扬牵引核算，所有论文/图纸用的数字都从这里出。

运行：python -m scripts.calc_p2
"""

from __future__ import annotations

import math

G = 9.81
M_VEH, M_PAY = 380.0, 500.0
M_TOT = M_VEH + M_PAY
THETA_DEG = 70.0
THETA = math.radians(THETA_DEG)

# 导轨与小车
RAIL_W, RAIL_T = 0.080, 0.006
RAIL_KG_M = 13.9
ROLLER_D = 0.14
ROLLER_MU = 0.02          # 滚轮/导轨当量滚动系数
ROPE_D = 12.0             # 6x19 IWRC, mm
ROPE_MBL = 88.6e3         # N，1770 MPa 级
ROPE_KG_M = 0.55
ROPE_LEN = 80.0
DRUM_D = 0.32
HAUL_V = 0.25             # m/s
ETA = 0.85


def main():
    f_slope = M_TOT * G * math.sin(THETA)
    f_norm = M_TOT * G * math.cos(THETA)
    f_roll = ROLLER_MU * f_norm
    f_rope = ROPE_KG_M * ROPE_LEN * math.sin(THETA) * G
    tension = f_slope + f_roll + f_rope

    torque = tension * DRUM_D / 2
    n_rpm = HAUL_V / (math.pi * DRUM_D) * 60
    p_shaft = tension * HAUL_V
    p_motor = p_shaft / ETA
    brake = 1.8 * torque
    anchor = 2.0 * tension
    sf_rope = ROPE_MBL / tension

    e_trip = tension * 70.0 / 3.6e6      # kWh，70 m 提升
    t_trip = 70.0 / HAUL_V

    # 导轨校核：轮压按 4 只均分法向力，跨距 2 m，简支
    p_wheel = f_norm / 4
    rail_i = (RAIL_W ** 4 - (RAIL_W - 2 * RAIL_T) ** 4) / 12
    rail_w = rail_i / (RAIL_W / 2)
    span = 2.0
    m_bend = p_wheel * span / 4
    sigma = m_bend / rail_w
    delta = p_wheel * span ** 3 / (48 * 2.06e11 * rail_i) * 1e3

    # 倾覆：抱轨式，夹轨轮抗倾覆；给出允许质心偏置
    track = 1.10
    h_com = 0.55
    yaw_limit = math.degrees(math.atan(track / 2 / h_com))

    rows = [
        ("满载总质量 m", f"{M_TOT:.0f} kg"),
        ("坡道沿坡分力 F=mgsin(theta)", f"{f_slope/1e3:.2f} kN"),
        ("法向力 N=mgcos(theta)", f"{f_norm/1e3:.2f} kN"),
        ("滚轮阻力", f"{f_roll:.0f} N"),
        ("绳自重分量", f"{f_rope:.0f} N"),
        ("所需牵引力 T", f"{tension/1e3:.2f} kN"),
        ("卷筒扭矩", f"{torque/1e3:.2f} kN.m"),
        ("卷筒转速", f"{n_rpm:.1f} rpm"),
        ("卷筒功率/电机功率", f"{p_shaft/1e3:.2f} / {p_motor/1e3:.2f} kW"),
        ("失效安全制动扭矩(1.8x)", f"{brake/1e3:.2f} kN.m"),
        ("锚固设计载荷(2.0x)", f"{anchor/1e3:.1f} kN"),
        ("钢丝绳安全系数", f"{sf_rope:.1f}"),
        ("单趟能耗/时间", f"{e_trip:.3f} kWh / {t_trip:.0f} s"),
        ("导轨弯曲应力", f"{sigma/1e6:.1f} MPa"),
        ("导轨挠度(跨距2m)", f"{delta:.2f} mm"),
        ("允许质心偏置", f"{track/2*1e3:.0f} mm / 偏航容限 {yaw_limit:.1f} deg"),
    ]
    for k, v in rows:
        print(f"{k:32s} {v}")

    assert sf_rope > 6.0, "绳安全系数不足"
    assert sigma < 235e6 * 0.5, "导轨应力偏高"
    assert delta < 5.0, "导轨挠度超限"
    assert brake / torque >= 1.5


if __name__ == "__main__":
    main()
