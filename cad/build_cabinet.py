"""SLH-P2 电控柜施工图：E03 柜内布置 / E04 端子排与接线表 + 端子级网表 CSV。

网表是本文件的 Python 数据，图纸与 CSV 都由它生成——改一处，图纸与表同步。
运行：python -m cad.build_cabinet
"""

from __future__ import annotations

import csv
from pathlib import Path

from cad.dwg_common import ascii_only, dim_h, dim_v, export, new_sheet, notes, rect, rrect, txt

OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)

# 柜体外形 800 W x 600 D x 1800 H（mm）
CAB_W, CAB_D, CAB_H = 800, 600, 1800

# tag, 名称, 规格（可采购口径）, 柜内位置 (x0,y0,w,h) 单位 mm
DEVICES = [
    ("QF1", "MAIN BREAKER 3P", "iC65N 3P C32A 400V", (60, 1600, 80, 120)),
    ("QF2", "CONTROL BREAKER 1P", "iC65N 1P C10A", (160, 1620, 50, 80)),
    ("PS1", "PSU 24VDC 5A", "NDR-120-24 / 24V 5A", (240, 1580, 140, 120)),
    ("PS2", "PSU 48VDC 3A (BRAKE)", "NDR-150-48 / 48V 3A", (400, 1580, 140, 120)),
    ("VFD", "WINCH DRIVE 3 kW", "380V 3PH 3.0kW vector, STO", (60, 1250, 200, 300)),
    ("BR1", "BRAKE MODULE", "48V release + flyback, DIN", (400, 1300, 120, 150)),
    ("KA1", "RELAY RUN", "24VDC coil, 2NO 6A", (560, 1380, 60, 90)),
    ("KA2", "RELAY BRAKE RELEASE", "24VDC coil, 2NO 6A", (640, 1380, 60, 90)),
    ("H7", "SAFETY SUPERVISOR", "STM32H743 board + I/O, 200Hz", (60, 950, 240, 250)),
    ("SC1", "TENSION AMPLIFIER", "0-20kN -> 0-10V, 24V", (340, 1000, 140, 150)),
    ("EI1", "ENCODER INTERFACE", "HTL/TTL A/B, 24V", (520, 1000, 140, 120)),
]


def terminal_rows():
    """三排端子：X1 动力/380V，X2 24V 控制，X3 信号。"""
    return [
        ("X1", "POWER 400V / PE", 12, (60, 760, 300, 60)),
        ("X2", "CONTROL 24VDC", 12, (400, 760, 300, 60)),
        ("X3", "SIGNAL / ANALOG", 12, (60, 640, 300, 60)),
    ]


# wire_no, from_tag, from_term, to_tag, to_term, signal, spec, length_mm
WIRES = [
    ("W01", "X1", "1", "QF1", "1L1", "L1 400V", "H05VV-F 4G2.5", 350),
    ("W02", "X1", "2", "QF1", "3L2", "L2 400V", "H05VV-F 4G2.5", 350),
    ("W03", "X1", "3", "QF1", "5L3", "L3 400V", "H05VV-F 4G2.5", 350),
    ("W04", "QF1", "2T1", "VFD", "L1", "U 400V", "H07V-K 4", 300),
    ("W05", "QF1", "4T2", "VFD", "L2", "V 400V", "H07V-K 4", 300),
    ("W06", "QF1", "6T3", "VFD", "L3", "W 400V", "H07V-K 4", 300),
    ("W07", "VFD", "U", "X1", "4", "MOTOR U", "H07V-K 2.5 shielded", 420),
    ("W08", "VFD", "V", "X1", "5", "MOTOR V", "H07V-K 2.5 shielded", 420),
    ("W09", "VFD", "W", "X1", "6", "MOTOR W", "H07V-K 2.5 shielded", 420),
    ("W10", "X1", "7", "PE BAR", "PE", "PE motor", "H07V-K 4 green/yellow", 500),
    ("W11", "QF2", "1", "X1", "8", "230V control", "H07V-K 1.5", 400),
    ("W12", "X1", "9", "PS1", "L", "230V PS1", "H07V-K 1.5", 300),
    ("W13", "X1", "10", "PS2", "L", "230V PS2", "H07V-K 1.5", 320),
    ("W14", "PS1", "+V", "X2", "1", "24V+", "H07V-K 1.0", 260),
    ("W15", "PS1", "-V", "X2", "2", "24V-", "H07V-K 1.0", 260),
    ("W16", "PS2", "+V", "BR1", "+", "48V brake", "H07V-K 1.0", 200),
    ("W17", "PS2", "-V", "BR1", "-", "48V brake ret", "H07V-K 1.0", 200),
    ("W18", "BR1", "OUT+", "X2", "3", "BRAKE+", "H07V-K 1.0", 260),
    ("W19", "BR1", "OUT-", "X2", "4", "BRAKE-", "H07V-K 1.0", 260),
    ("W20", "X2", "5", "KA1", "A1", "RUN cmd", "H07V-K 1.0", 180),
    ("W21", "KA1", "A2", "X2", "2", "0V", "H07V-K 1.0", 180),
    ("W22", "KA1", "11", "VFD", "DI1", "RUN contact", "H07V-K 1.0", 220),
    ("W23", "KA1", "12", "X2", "1", "24V+", "H07V-K 1.0", 210),
    ("W24", "X2", "7", "KA2", "A1", "BRAKE release", "H07V-K 1.0", 180),
    ("W25", "KA2", "A2", "X2", "2", "0V", "H07V-K 1.0", 180),
    ("W26", "KA2", "11", "X2", "3", "-> BRAKE+", "H07V-K 1.0", 160),
    ("W27", "H7", "DI1", "X2", "8", "E-STOP loop", "H07V-K 0.75", 240),
    ("W28", "H7", "DI2", "X2", "9", "LIMIT UP", "H07V-K 0.75", 240),
    ("W29", "H7", "DI3", "X2", "10", "LIMIT DOWN", "H07V-K 0.75", 240),
    ("W30", "H7", "DI4", "X2", "11", "SLACK PROX", "H07V-K 0.75", 240),
    ("W31", "H7", "DO1", "X2", "5", "RUN out", "H07V-K 0.75", 240),
    ("W32", "H7", "DO2", "X2", "7", "BRAKE out", "H07V-K 0.75", 240),
    ("W33", "SC1", "OUT+", "X3", "1", "T1 0-10V", "shielded 2x0.5", 260),
    ("W34", "SC1", "OUT-", "X3", "2", "T1 COM", "shielded 2x0.5", 260),
    ("W35", "SC1", "IN+", "X3", "3", "T1 cell +", "shielded 2x0.5", 400),
    ("W36", "SC1", "IN-", "X3", "4", "T1 cell -", "shielded 2x0.5", 400),
    ("W37", "EI1", "A", "X3", "5", "ENC A", "shielded 2x0.5", 420),
    ("W38", "EI1", "B", "X3", "6", "ENC B", "shielded 2x0.5", 420),
    ("W39", "EI1", "0V", "X3", "7", "ENC 0V", "shielded 2x0.5", 420),
    ("W40", "EI1", "24V", "X3", "8", "ENC 24V", "shielded 2x0.5", 420),
    ("W41", "X3", "9", "H7", "AI1", "TENSION 0-10V", "shielded 0.5", 200),
    ("W42", "X3", "10", "H7", "AI2", "INCLINO 0-10V", "shielded 0.5", 200),
    ("W43", "X3", "11", "H7", "CAN_H", "CAN H", "shielded 0.5", 200),
    ("W44", "X3", "12", "H7", "CAN_L", "CAN L", "shielded 0.5", 200),
    ("W45", "X1", "11", "PE BAR", "PE", "PE cabinet", "H07V-K 6", 300),
]


def sheet_layout():
    doc, msp = new_sheet(
        "P2 CONTROL CABINET LAYOUT",
        "SLH-P2-E03",
        "CRS 1.5 mm / RAL7035",
        scale="1:10",
        org="SlopeHaul-P2",
    )
    ox, oy, s = 30, 60, 0.1                      # 1:10 -> 0.1
    rect(msp, ox, oy, CAB_W * s, CAB_H * s)
    rect(msp, ox + 10 * s, oy + 10 * s, (CAB_W - 20) * s, (CAB_H - 20) * s, "HIDDEN")
    line = lambda a, b: msp.add_line(a, b, dxfattribs={"layer": "OUTLINE"})
    for name, pos in (("TOP DIN", (60, 1580, 660, 20)), ("MID DIN", (60, 1240, 660, 20)),
                      ("LOW DIN", (60, 940, 660, 20)), ("TERM DIN", (60, 630, 660, 20))):
        x0, y0, w, h = pos
        rect(msp, ox + x0 * s, oy + y0 * s, w * s, h * s, "CENTER")

    for tag, _, _, (x0, y0, w, h) in DEVICES:
        rect(msp, ox + x0 * s, oy + y0 * s, w * s, h * s)
        txt(msp, tag, ox + (x0 + 4) * s, oy + (y0 + h - 10) * s, 2.2)
    for row, label, n, (x0, y0, w, h) in terminal_rows():
        rect(msp, ox + x0 * s, oy + y0 * s, w * s, h * s, "HIDDEN")
        txt(msp, f"{row} ({n} TERM)", ox + (x0 + 4) * s, oy + (y0 + 30) * s, 3.0)

    # 风扇 / 加热器 / 电缆入口 / PE 排
    rect(msp, ox + 700 * s, oy + 1450 * s, 40 * s, 40 * s, "HIDDEN")
    txt(msp, "FAN", ox + 700 * s, oy + 1500 * s, 2.5)
    rect(msp, ox + 700 * s, oy + 350 * s, 40 * s, 120 * s, "HIDDEN")
    txt(msp, "HEATER", ox + 690 * s, oy + 480 * s, 2.5)
    txt(msp, "CABLE ENTRY 4xM32 BOTTOM", ox + 60 * s, oy + 20 * s, 2.5)
    rect(msp, ox + 60 * s, oy + 480 * s, 660 * s, 10 * s, "HIDDEN")
    txt(msp, "PE BAR", ox + 62 * s, oy + 492 * s, 2.5)

    dim_h(msp, ox, ox + CAB_W * s, oy - 8, "800")
    dim_v(msp, oy, oy + CAB_H * s, ox - 8, "1800")
    dim_h(msp, ox, ox + CAB_D * s, oy + CAB_H * s + 8, "600 D")
    txt(msp, "FRONT VIEW  1:10  (DOOR REMOVED)", ox, oy + CAB_H * s + 16, 3.5)

    # 器件表
    txt(msp, "BILL OF DEVICES", 120, 250, 3.5)
    header = ("TAG", "DESCRIPTION", "SPEC")
    for j, cell in enumerate(header):
        txt(msp, cell, 120 + (0, 18, 62)[j], 242, 2.6)
    for i, (tag, name, spec, _) in enumerate(DEVICES):
        y = 234 - i * 7.0
        txt(msp, tag, 120, y, 2.4)
        txt(msp, name, 138, y, 2.4)
        txt(msp, spec, 182, y, 2.2)

    notes(msp, [
        "1. CABINET 800x600x1800 IP54, RAL7035, 2.0 mm CRS.",
        "2. VFD 3.0 kW VECTOR; STO INPUT WIRED TO X2-8 E-STOP LOOP.",
        "3. 400V AND 24V SEGREGATED: MIN 100 mm, SEPARATE DIN.",
        "4. SHIELDED CABLES: SHIELD TO PE AT CABINET SIDE ONLY.",
        "5. TERMINAL X1 400V, X2 24V, X3 SIGNAL; 6 mm2 PE BOND.",
        "6. INTERNAL TEMP <=55 C, FAN + HEATER 400W THERMOSTAT.",
    ], x=226, y=272)

    ascii_only(msp)
    export(doc, OUT / "SLH-P2-E03_CABINET LAYOUT")


def sheet_terminals():
    doc, msp = new_sheet(
        "P2 TERMINAL PLAN & WIRE SCHEDULE",
        "SLH-P2-E04",
        "1.5 mm2 / 24VDC",
        scale="1:1",
        org="SlopeHaul-P2",
    )
    # 端子排示意：三排，每排 12 位
    for k, (row, label, n, _) in enumerate(terminal_rows()):
        y = 230 - k * 34
        txt(msp, f"{row}  {label}", 24, y + 16, 3.2)
        for i in range(n):
            x = 24 + i * 14
            rect(msp, x, y, 12, 12)
            txt(msp, str(i + 1), x + 4.5, y + 4, 2.6)

    # 接线表（前 18 条，完整 45 条见 CSV）
    txt(msp, "WIRE SCHEDULE (FULL LIST IN wiring_terminal_p2.csv)", 24, 130, 3.5)
    cols = (0, 12, 26, 44, 58, 74, 96)
    head = ("NO", "FROM", "TERM", "TO", "TERM", "SIGNAL", "SPEC")
    for j, cell in enumerate(head):
        txt(msp, cell, 24 + cols[j], 122, 2.6)
    for i, (wno, ft, fterm, tt, tterm, sig, spec, _) in enumerate(WIRES[:18]):
        y = 114 - i * 4.9
        vals = (wno, ft, fterm, tt, tterm, sig, spec)
        for j, cell in enumerate(vals):
            txt(msp, str(cell), 24 + cols[j], y, 2.1)

    notes(msp, [
        "1. WIRE NO RULE: Wnn, ODD = +24V/PHASE, EVEN = 0V/NEUTRAL.",
        "2. 400V: 2.5-4 mm2; 24V: 0.75-1.0 mm2; SIGNAL: 0.5 shielded.",
        "3. FERRULE BOTH ENDS, SAME TEXT AS THIS TABLE.",
        "4. X1 1-3 INCOMING, 4-6 MOTOR, 7 PE, 8-10 CONTROL FEED.",
        "5. TORQUE: 400V 2.5 N.m, 24V 1.2 N.m, SIGNAL 0.8 N.m.",
        "6. HI-POT 500V 1 min BETWEEN 400V AND 24V GROUPS.",
    ], x=226, y=200)

    ascii_only(msp)
    export(doc, OUT / "SLH-P2-E04_TERMINAL PLAN")


def write_csv():
    path = OUT / "wiring_terminal_p2.csv"
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["wire_no", "from_tag", "from_term", "to_tag", "to_term", "signal", "wire_spec", "length_mm"])
        for row in WIRES:
            w.writerow(row)
    return path


def build():
    sheet_layout()
    sheet_terminals()
    p = write_csv()
    print("wires:", len(WIRES), "->", p)


if __name__ == "__main__":
    build()
