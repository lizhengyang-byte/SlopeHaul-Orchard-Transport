"""SLH-P2-06：70° / 500 kg FAT 试验台（试验塔 + 配重 + 测点布置）A3 图。

运行：python -m cad.build_fat_tower
"""

from __future__ import annotations

import math
from pathlib import Path

from cad.dwg_common import ascii_only, dim_h, dim_v, export, new_sheet, notes, rect, txt

OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)

SC = 1 / 50          # 1:50
TH = math.radians(70)
L_RAIL_MM = 7450
GY = 48.0
P0 = (34.0, GY)      # 轨底起点（纸面）
LP = L_RAIL_MM * SC  # 149 mm
UX, UY = math.cos(TH), math.sin(TH)
NX, NY = -math.sin(TH), math.cos(TH)


def p(t: float, n: float = 0.0) -> tuple[float, float]:
    """轨上参数点：t 沿轨（0..1），n 法向偏移（纸面 mm）。"""
    return (P0[0] + t * LP * UX + n * NX, P0[1] + t * LP * UY + n * NY)


def line(msp, a, b, layer="OUTLINE"):
    msp.add_line(a, b, dxfattribs={"layer": layer})


def quad(msp, pts, layer="OUTLINE"):
    msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": layer})


def build():
    doc, msp = new_sheet(
        "FAT TEST TOWER 70 DEG / 500 KG",
        "SLH-P2-06",
        "Q355 + C30 CONCRETE",
        scale="1:50",
        org="SlopeHaul-P2",
    )

    # ---- 地面与坡道
    line(msp, (24, GY), (196, GY), "CENTER")
    for i in range(0, 165, 6):                      # 地面剖面线
        line(msp, (26 + i, GY), (30 + i, GY - 4), "HIDDEN")
    line(msp, P0, p(1.0))
    line(msp, p(0.0, -3.2), p(1.0, -3.2))            # 导轨下翼缘

    # ---- 试验塔（两根立柱 + 斜撑 + 顶部平台）
    top = p(1.0)
    line(msp, (top[0] + 2, GY), (top[0] + 2, top[1] + 4))      # 主立柱
    line(msp, (top[0] + 16, GY), (top[0] + 16, top[1] + 4))     # 副立柱
    for k in range(1, 6):
        y = GY + k * (top[1] - GY + 2) / 6
        line(msp, (top[0] + 2, y), (top[0] + 16, y), "HIDDEN")
        line(msp, (top[0] + 2, y), (top[0] + 16, y - 12), "HIDDEN")
    rect(msp, top[0] - 2, top[1], 22, 3)                        # 顶部平台

    # ---- 卷扬机（塔顶平台）
    rect(msp, top[0] + 2, top[1] + 3, 12, 7)
    msp.add_circle((top[0] + 5, top[1] + 8), 2.2, dxfattribs={"layer": "OUTLINE"})
    txt(msp, "WINCH 3 kW", top[0] - 22, top[1] + 6, 2.2)

    # ---- 锚固块（塔顶右侧）
    rect(msp, top[0] + 18, top[1] - 2, 16, 9, layer="HIDDEN")
    for i in range(3):
        line(msp, (top[0] + 19, top[1] - 1 + i * 3), (top[0] + 33, top[1] - 1 + i * 3), "HIDDEN")
    txt(msp, "ANCHOR 1.0 m3 + 4xM16  17.2 kN", top[0] + 17, top[1] - 6, 2.2)

    # ---- 承载小车（含 500 kg 配重块）
    t1 = 0.38
    t2 = t1 + 1900 * SC / LP
    quad(msp, [p(t1, 1.5), p(t2, 1.5), p(t2, 15.5), p(t1, 15.5)])
    for k in range(5):                              # 10 块 50 kg 配重，画 5 层
        n0 = 2.0 + k * 2.6
        quad(msp, [p(t1 + 0.012, n0), p(t2 - 0.012, n0), p(t2 - 0.012, n0 + 2.2), p(t1 + 0.012, n0 + 2.2)])
    txt(msp, "500 kg BALLAST (10 x 50 kg)", *p(t1, 17.0), 2.2)
    # 抱轨轮
    for tt in (t1 + 0.004, t2 - 0.004):
        for nn in (0.8, -0.8):
            msp.add_circle(p(tt, nn), 1.6, dxfattribs={"layer": "OUTLINE"})

    # ---- 钢丝绳
    line(msp, (top[0] + 4, top[1] + 8), p(t2 + 0.002, 11.0), "CENTER")
    txt(msp, "ROPE 6x19 DIA12  SF 10.3", *p(t2 - 0.06, 18.4), 2.2)

    # ---- 测点
    marks = [
        (p(t2 - 0.005, 12.0), "T1", "tension cell 0-20 kN at fairlead"),
        (p(t1 + 0.02, 17.5), "D1", "draw-wire 0-7.5 m, 0.1 mm"),
        ((top[0] + 26, top[1] + 2), "A1", "anchor LVDT, 0-20 mm"),
        (p(t1 + 0.03, 9.0), "I1", "inclinometer +/-5 deg, 0.01"),
        ((top[0] + 8, top[1] + 11), "E1", "power meter 0-5 kW"),
        ((top[0] + 6, top[1] + 5), "V1", "drum encoder + rope speed"),
    ]
    for (mx, my), tag, desc in marks:
        msp.add_circle((mx, my), 2.8, dxfattribs={"layer": "HOLES"})
        txt(msp, tag, mx - 1.5, my - 1.0, 2.4, "TEXT")

    # ---- 角度与尺寸
    msp.add_arc(P0, 22, 0, 70, dxfattribs={"layer": "DIM"})
    txt(msp, "70 DEG", P0[0] + 20, P0[1] + 6, 4.0, "DIM")
    dim_h(msp, P0[0], P0[0] + LP * UX, P0[1] - 8, "2548")
    dim_v(msp, P0[1], P0[1] + LP * UY, P0[0] - 10, "7000")
    txt(msp, "RAIL LENGTH 7450  1:50", 30, 28, 3.0)
    txt(msp, "SIDE VIEW  1:50", 26, 21, 3.5)

    # ---- 仪表表
    txt(msp, "INSTRUMENT LIST", 120, 128, 3.5)
    table = [
        ("TAG", "RANGE", "ACCURACY", "PURPOSE"),
        ("T1", "0-20 kN", "+/-0.5% FS", "rope tension"),
        ("D1", "0-7.5 m", "0.1 mm", "carriage travel"),
        ("A1", "0-20 mm", "0.01 mm", "anchor displacement"),
        ("I1", "+/-5 deg", "0.01 deg", "rail inclination"),
        ("E1", "0-5 kW", "+/-0.5%", "input power"),
        ("V1", "0-0.5 m/s", "+/-1%", "rope speed"),
        ("W1", "-", "0.1 kg", "ballast weighing"),
    ]
    for i, row in enumerate(table):
        y = 120 - i * 6.0
        for j, cell in enumerate(row):
            txt(msp, cell, 120 + (0, 22, 46, 70)[j], y, 2.3 if i else 2.6, "TEXT")

    # ---- 试验顺序表
    txt(msp, "TEST SEQUENCE (see P2_FAT PROTOCOL)", 120, 172, 3.5)
    seq = [
        "1. T1 EMPTY JOG 0.1 m/s x 3 ROUNDS",
        "2. T2 500 kg UP 70 m, RECORD T1/D1/E1",
        "3. T3 500 kg DOWN, BRAKE DISTANCE",
        "4. T4 STATIC HOLD 10 min, A1/D1",
        "5. T5 POWER CUT BRAKE",
        "6. T6 E-STOP x 3, LATCH + RESET",
    ]
    for i, s in enumerate(seq):
        txt(msp, s, 120, 164 - i * 5.6, 2.3)

    notes(msp, [
        "1. TOWER: Q355, COLUMNS 200x200x8, PLATFORM 2.0x2.0 m,",
        "   SAFETY FACTOR 2.0 ON 8.58 kN + 500 kg.",
        "2. BALLAST 10 x 50 kg STACKED, CG <= 450 mm ABOVE DECK.",
        "3. EXCLUSION ZONE 15 m RADIUS BELOW CARRIAGE, FENCE 1.8 m.",
        "4. WIND <= 4 BEAUFORT, NO PERSONNEL ON RAIL DURING RUN.",
        "5. ALL CRITERIA PER docs/manufacturing/P2_FAT PROTOCOL.",
    ], x=226, y=180)

    ascii_only(msp)
    export(doc, OUT / "SLH-P2-06_FAT TEST TOWER")
    print("->", OUT / "SLH-P2-06_FAT TEST TOWER.dxf")


if __name__ == "__main__":
    build()
