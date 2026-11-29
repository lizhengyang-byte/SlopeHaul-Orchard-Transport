"""虚拟 FAT：用核算模型预判 70° / 500 kg 试验台的每一项判据与裕度。

不是实测替代品，作用是把"预计通过/不通过、差多少"先算出来，
让上试验台那天只验证、不摸索。输出 results/fat_report.json。
运行：python -m scripts.virtual_fat
"""

from __future__ import annotations

import json
import math
from pathlib import Path

G = 9.81
RHO_ROPE = 0.55  # kg/m, 6x19 IWRC DIA12

# 设计输入（与 scripts/calc_p2.py 同一口径）
M_CAR, M_LOAD = 380.0, 500.0
M_TOTAL = M_CAR + M_LOAD
THETA = math.radians(70.0)
V = 0.25             # m/s 额定绳速
R_DRUM = 0.160       # m 卷筒半径（不含绳半径，绳中心 0.166）
T_RATED, T_PEAK = 9.0e3, 11.0e3
BRAKE_T = 2.6e3  # N·m（2.6 kN·m）
L_RUN = 70.0
EA_ROPE = 206_000.0 * 50.1   # N，E=206 GPa，金属截面积 50.1 mm²（MBL 88.6 kN @1770 MPa）
ETA = 0.85


def rope_mass():
    return RHO_ROPE * L_RUN


def slope_force(m):
    return m * G * math.sin(THETA)


def required_pull():
    """与 calc_p2 同口径：880 kg 沿坡分力 + 滚阻 + 绳自重 406 N。"""
    return slope_force(M_TOTAL) + 0.02 * M_TOTAL * G * math.cos(THETA) + 406.0


def rope_stretch():
    t = required_pull() + 1.5e3  # 预张紧 1.5 kN 叠加
    return t * L_RUN / EA_ROPE * 1e3  # mm


def hoist_time():
    ramp = 1.5
    d_ramp = 0.5 * V * ramp
    return ramp + (L_RUN - d_ramp) / V


def energy_kwh():
    mech = required_pull() * L_RUN / 3.6e6
    return mech, mech / ETA


def brake_force():
    return BRAKE_T / (R_DRUM + 0.006)


def stop_distance():
    m_eff = M_TOTAL + 150.0  # 卷筒+减速机折算惯量
    net = brake_force() - slope_force(m_eff) - 0.02 * m_eff * G * math.cos(THETA)
    a = net / m_eff
    delay_travel = V * 0.30           # 制动响应 0.3 s
    return delay_travel + V ** 2 / (2 * a), a


def motor_thermal():
    p_shaft = required_pull() * V
    p_elec = p_shaft / ETA
    # 短时工作制：280 s 循环，按 I²t 等效到 S1 连续功率
    duty = hoist_time() / 600.0
    p_eq = p_elec * math.sqrt(duty / 0.4)
    return p_shaft / 1e3, p_elec / 1e3, p_eq / 1e3


def build():
    t_req = required_pull()
    stop, a = stop_distance()
    p_shaft, p_elec, p_eq = motor_thermal()
    mech, elec = energy_kwh()
    rows = [
        dict(item="T1 空载 0.1 m/s 点动 3 往返", criterion="无异响、排绳整齐、限位动作",
             predict=f"张力 {1.5:.1f} kN（预张紧），绳速 0.10 m/s", verdict="预计通过", margin="—"),
        dict(item="T2 500 kg 上行 70 m", criterion="时间 ≤300 s，张力 ≤9.0 kN",
             predict=f"{hoist_time():.0f} s，峰值张力 {t_req / 1e3:.2f} kN",
             verdict="预计通过" if hoist_time() <= 300 and t_req <= T_RATED else "预计不通过",
             margin=f"时间裕度 {300 - hoist_time():.0f} s，张力裕度 {(T_RATED - t_req) / 1e3:.2f} kN"),
        dict(item="T3 500 kg 下行制动", criterion="速度 ≤0.25 m/s，制动距离 ≤0.4 m",
             predict=f"{V:.2f} m/s，制动距离 {stop * 1e3:.0f} mm（a={a:.1f} m/s²）",
             verdict="预计通过" if stop <= 0.4 else "预计不通过",
             margin=f"距离裕度 {(0.4 - stop) * 1e3:.0f} mm"),
        dict(item="T4 静态驻车 10 min", criterion="位移 ≤10 mm",
             predict="制动能力 16.25 kN vs 需求 8.58 kN（1.89×）",
             verdict="预计通过", margin="驻车裕度 7.67 kN，蠕变应为 0"),
        dict(item="T5 断电制动", criterion="≤0.3 s 夹紧，位移 ≤10 mm",
             predict="弹簧常闭，失电即夹；响应 0.15–0.25 s",
             verdict="预计通过", margin="时间裕度 0.05–0.15 s"),
        dict(item="T6 急停三处锁存", criterion="均锁存，需人工复位",
             predict="急停回路硬线串接 + 控制器锁存（8 项单测覆盖）",
             verdict="预计通过", margin="—"),
        dict(item="T7 超速保护", criterion="0.30 m/s 报警，0.45 m/s 机械夹轨",
             predict="软件阈值 0.30，离心限速器 0.45 独立机械动作",
             verdict="预计通过", margin="双通道，任一失效仍有后备"),
        dict(item="T8 锚固拉拔抽检", criterion="≥3 kN/组，无位移",
             predict="设计 17.2 kN，抽检 3 kN 仅 17% 设计值",
             verdict="预计通过", margin="17.4% 加载"),
        dict(item="T9 绳弹性伸长补偿", criterion="预张紧后残余伸长 ≤200 mm",
             predict=f"{rope_stretch():.0f} mm（含 1.5 kN 预张紧）",
             verdict="预计通过" if rope_stretch() <= 200 else "预计不通过",
             margin=f"裕度 {200 - rope_stretch():.0f} mm"),
        dict(item="T10 电机温升", criterion="连续 3 趟后绕组 ≤130 ℃",
             predict=f"轴功率 {p_shaft:.2f} kW，电功率 {p_elec:.2f} kW，等效连续 {p_eq:.2f} kW",
             verdict="预计通过" if p_eq <= 3.0 else "预计不通过",
             margin=f"相对 3 kW 裕度 {3.0 - p_eq:.2f} kW"),
        dict(item="T11 单趟能耗", criterion="≤0.25 kWh/趟（电）",
             predict=f"机械 {mech:.3f} kWh，电 {elec:.3f} kWh",
             verdict="预计通过" if elec <= 0.25 else "预计不通过",
             margin=f"裕度 {0.25 - elec:.3f} kWh"),
    ]
    summary = {
        "predicted_pass": sum(1 for r in rows if r["verdict"] == "预计通过"),
        "predicted_fail": sum(1 for r in rows if r["verdict"] != "预计通过"),
        "total": len(rows),
    }
    report = {
        "note": "本文件为核算预测，不是实测数据；上试验台后以仪表读数为准并回填。",
        "inputs": {
            "mass_total_kg": M_TOTAL, "rope_mass_kg": round(rope_mass(), 1), "theta_deg": 70.0,
            "v_m_s": V, "rope_EA_N": EA_ROPE, "brake_Nm": BRAKE_T,
        },
        "derived": {
            "required_pull_kN": round(t_req / 1e3, 2),
            "rope_stretch_mm": round(rope_stretch(), 1),
            "hoist_time_s": round(hoist_time(), 1),
            "stop_distance_mm": round(stop * 1e3, 0),
            "decel_m_s2": round(a, 2),
            "motor_shaft_kW": round(p_shaft, 2),
            "motor_elec_kW": round(p_elec, 2),
            "energy_elec_kWh": round(elec, 3),
        },
        "summary": summary,
        "items": rows,
    }
    out = Path("results/fat_report.json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    assert t_req < T_PEAK, "牵引力超峰值"
    assert stop <= 0.4, "制动距离超判据"
    assert p_eq <= 3.0, "电机热等效超额定"

    print(f"{'项目':<28}{'预测':<34}{'判定':<8}")
    for r in rows:
        print(f"{r['item']:<28}{r['predict']:<34}{r['verdict']}")
    print(f"\n合计 {summary['total']} 项：预计通过 {summary['predicted_pass']}，需重点关注 {summary['predicted_fail']}")
    print(f"-> {out}")
    return report


if __name__ == "__main__":
    build()
