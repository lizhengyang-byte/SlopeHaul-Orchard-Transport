"""SLH-P2（70°/500 kg 卷扬牵引运输系统）生产图纸 4 张。

01 承载小车总装 / 02 导轨与锚固 / 03 卷扬机 / 04 70 度工况总布置
运行：python -m cad.build_drawings_p2
"""

from __future__ import annotations

import math
from pathlib import Path

from cad.dwg_common import ascii_only, dim_h, dim_v, export, new_sheet, notes, rect, txt

OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)

S = 0.1    # 1:10
S5 = 0.2   # 1:5
S2 = 0.5   # 1:2
S20 = 0.05 # 1:20

CAR_L, CAR_W, CAR_H = 1900, 1100, 780
DECK_H, DECK_L = 620, 1600
ROLLER_D, ROLLER_PITCH = 140, 1500
RAIL = 80


def circle(msp, cx, cy, r, layer="OUTLINE"):
    msp.add_circle((cx, cy), r, dxfattribs={"layer": layer})


# ------------------------------------------------------------------ 01 小车
def draw_carriage(msp):
    # 导轨（展开画法：坡道拉直）
    rect(msp, 25, 142, 215, 8 * S, layer="OUTLINE")
    msp.add_line((25, 146), (240, 146), dxfattribs={"layer": "CENTER"})

    # 车架与货台
    rect(msp, 35, 164, 190, 36)
    for xx in (65, 95, 125, 155, 185):
        msp.add_line((xx, 164), (xx, 200), dxfattribs={"layer": "OUTLINE"})
    rect(msp, 38, 206, 174, 6)                      # 货台面 620
    for xx in (40, 100, 160, 210):                  # 护栏立柱
        msp.add_line((xx, 212), (xx, 228), dxfattribs={"layer": "OUTLINE"})
    msp.add_line((38, 228), (212, 228), dxfattribs={"layer": "OUTLINE"})

    # 抱轨滚轮：上 2 只压轨面，下 2 只勾轨底
    for cx in (48, 198):
        circle(msp, cx, 157, ROLLER_D * S / 2)
        circle(msp, cx, 157, 2.0, "HOLES")
        circle(msp, cx, 135, ROLLER_D * S / 2)
        circle(msp, cx, 135, 2.0, "HOLES")
        msp.add_line((cx, 143), (cx, 164), dxfattribs={"layer": "OUTLINE"})
        msp.add_line((cx, 135), (cx, 149), dxfattribs={"layer": "OUTLINE"})

    # 牵引耳板 + 绳
    rect(msp, 225, 196, 8, 16)
    circle(msp, 229, 204, 2.0, "HOLES")
    msp.add_line((233, 204), (246, 204), dxfattribs={"layer": "CENTER"})
    txt(msp, "ROPE 6x19 DIA12", 244, 197, 2.5, "CENTER")
    txt(msp, "PULL EYE", 222, 218, 2.5)

    dim_h(msp, 35, 225, 238, CAR_L)
    dim_h(msp, 48, 198, 246, ROLLER_PITCH)
    dim_v(msp, 150, 228, 236, CAR_H)
    dim_v(msp, 150, 212, 24, DECK_H)
    txt(msp, "SIDE VIEW (RAIL UNROLLED)  1:10", 25, 120, 3.5)

    # 剖面 A-A：抱轨夹紧
    bx, by = 60, 62
    rect(msp, bx, by, RAIL * S5, RAIL * S5)
    rect(msp, bx + 1.2, by + 1.2, (RAIL - 12) * S5, (RAIL - 12) * S5)
    circle(msp, bx + 8, by + 16 + 14, 14)
    circle(msp, bx + 8, by + 16 + 14, 4, "HOLES")
    circle(msp, bx + 8, by - 14, 14)
    circle(msp, bx + 8, by - 14, 4, "HOLES")
    msp.add_line((bx + 8, by), (bx + 8, by - 14), dxfattribs={"layer": "OUTLINE"})
    txt(msp, "SECTION A-A  CLAMP ROLLER 1:5", bx - 4, by - 34, 3.5)
    txt(msp, "RAIL 80x80x6  Q355  HOT-DIP GALV.", bx - 4, by - 40, 2.5)

    # 明细表
    txt(msp, "BILL OF ITEMS (per carriage)", 130, 118, 3.5)
    items = [
        "1  FRAME WELDMENT 60x60x4 / Q355        1",
        "2  DECK 1600x1100 3mm CHECKER PLATE     1",
        "3  CLAMP ROLLER DIA140  BEARING 6206    4",
        "4  PULL EYE 16mm PLATE  Q355            1",
        "5  GUARD RAIL 40x40x2 + 4 POSTS         1",
        "6  ANTI-LIFT ROLLER BRACKET             2",
    ]
    for i, s in enumerate(items):
        txt(msp, s, 130, 111 - i * 6.5, 2.5)

    notes(msp, [
        "1. TARE 380 kg, PAYLOAD 500 kg, TOTAL 880 kg.",
        "2. CLAMP ROLLERS PREVENT DERAILMENT AND SIDE SLIP;",
        "   ALL TRACTIVE FORCE COMES FROM THE ROPE.",
        "3. WELDS: FILLET 6 mm, FULL PENETRATION AT PULL EYE.",
        "4. SURFACE: SHOT BLAST Sa2.5 + EPOXY 80 um.",
        "5. COG <= 450 mm ABOVE RAIL SEAT, LATERAL <= 100 mm.",
    ], x=240, y=272)


# ------------------------------------------------------------------ 02 导轨
def draw_rail(msp):
    # 导轨段 1:20
    y = 190
    rect(msp, 30, y, 2500 * S20, RAIL * S20, layer="OUTLINE")
    for i in range(6):
        x = 30 + i * 25
        msp.add_line((x, y), (x, y - 10), dxfattribs={"layer": "OUTLINE"})
        msp.add_line((x - 3, y - 10), (x + 3, y - 10), dxfattribs={"layer": "OUTLINE"})
        msp.add_line((x, y - 10), (x - 2, y - 16), dxfattribs={"layer": "HIDDEN"})
        msp.add_line((x, y - 10), (x + 2, y - 16), dxfattribs={"layer": "HIDDEN"})
    dim_h(msp, 30, 155, y + 8, 2500)
    dim_h(msp, 30, 55, y + 16, 500)
    txt(msp, "RAIL SEGMENT  L=2500  ANCHOR @ 500", 30, y - 26, 3.5)
    txt(msp, "VIEW 1:20", 30, y - 32, 2.5)

    # 截面 1:2
    bx, by = 55, 95
    rect(msp, bx, by, RAIL * S2, RAIL * S2)
    rect(msp, bx + 3, by + 3, (RAIL - 12) * S2, (RAIL - 12) * S2)
    dim_h(msp, bx, bx + RAIL * S2, by + 44, "80")
    txt(msp, "SECTION 1:2", bx - 2, by - 8, 3.5)

    # 锚固节点 1:5
    ax, ay = 150, 80
    rect(msp, ax, ay, 60, 60)
    for dy in (6, 42):
        for dx in (6, 21, 36, 51):
            circle(msp, ax + dx, ay + dy, 2.0, "HOLES")
    for dx in (21, 36):
        msp.add_line((ax + dx, ay + 6), (ax + dx, ay - 4), dxfattribs={"layer": "HIDDEN"})
        msp.add_line((ax + dx, ay + 42), (ax + dx, ay + 52), dxfattribs={"layer": "HIDDEN"})
    txt(msp, "ANCHOR PLATE 300x300x12  1:5", ax - 2, ay - 8, 3.5)
    txt(msp, "4 x DIA25 PINS @ 75, 45 deg, DEPTH 800", ax, ay - 14, 2.5)

    notes(msp, [
        "1. RAIL 80x80x6 Q355 SEAMLESS, HOT-DIP GALV 80 um.",
        "2. STRAIGHTNESS 1/1000, JOINT GAP <= 2 mm, NO STEP.",
        "3. ANCHOR EVERY 500 mm ALONG RAIL (2 PINS PER PLATE).",
        "4. DESIGN LOAD PER ANCHOR 3.0 kN (LATERAL + UPLIFT).",
        "5. RAIL ENDS: MECHANICAL STOP + LIMIT SWITCH.",
        "6. SLOPE RANGE 0-70 deg; ABOVE 45 deg ADD SECOND PIN ROW.",
    ], x=240, y=272)


# ------------------------------------------------------------------ 03 卷扬
def draw_winch(msp):
    # 侧视 1:10
    ox, oy = 40, 150
    rect(msp, ox, oy, 120, 70)
    circle(msp, ox + 45, oy + 35, 16)
    circle(msp, ox + 45, oy + 35, 6, "HIDDEN")
    rect(msp, ox + 29, oy + 19, 32, 32, layer="HIDDEN")
    rect(msp, ox + 70, oy + 18, 26, 20)          # 减速机
    rect(msp, ox + 96, oy + 16, 24, 24)          # 电机
    rect(msp, ox + 70, oy + 44, 18, 10)          # 制动器
    txt(msp, "BRAKE", ox + 66, oy + 56, 2.5)
    txt(msp, "GEARBOX i=40", ox + 62, oy + 3, 2.5)
    txt(msp, "MOTOR 3 kW", ox + 100, oy + 3, 2.5)
    txt(msp, "DRUM DIA320 x 400", ox + 20, oy - 8, 3.0)
    dim_h(msp, ox, ox + 120, oy + 78, 1200)
    dim_v(msp, oy, oy + 70, ox - 6, 700)
    msp.add_line((ox - 8, oy + 35), (ox + 29, oy + 35), dxfattribs={"layer": "CENTER"})
    txt(msp, "ROPE", ox - 16, oy + 45, 2.5)
    txt(msp, "SIDE VIEW 1:10", ox, oy + 88, 3.5)

    # 端视 1:10
    fx, fy = 190, 100
    rect(msp, fx, fy, 40, 40)
    circle(msp, fx + 20, fy + 20, 16)
    circle(msp, fx + 20, fy + 20, 8, "HIDDEN")
    rect(msp, fx - 12, fy - 6, 64, 4, layer="HIDDEN")   # 滑橢底板 640 宽
    dim_h(msp, fx, fx + 40, fy + 48, 400)
    dim_h(msp, fx - 12, fx + 52, fy - 12, 640)          # 与三维一致的滑橢宽
    dim_v(msp, fy, fy + 40, fx - 8, 400)
    txt(msp, "FRONT VIEW 1:10  DRUM 320x400 / SKID 640 WIDE", fx - 12, fy - 20, 3.0)

    # 绳路与制动说明
    txt(msp, "ROPE ROUTE", 190, 190, 3.5)
    for i, s in enumerate([
        "DRUM -> IDLER DIA200 -> FAIRLEAD -> RAIL",
        "SLACK ARM WITH PROXIMITY SENSOR (2 mm GAP)",
        "TENSION CELL 0-20 kN AT FAIRLEAD",
        "SPRING-APPLIED BRAKE 2.6 kN.m, RELEASE 48 V",
    ]):
        txt(msp, s, 190, 183 - i * 6.5, 2.5)

    notes(msp, [
        "1. RATED PULL 9.0 kN @ 0.25 m/s, PEAK 11 kN.",
        "2. ROPE 6x19 IWRC DIA12, MBL 88.6 kN, SF 10.3.",
        "3. BRAKE 2.6 kN.m SPRING-APPLIED, POWER-OFF SET.",
        "4. DRUM GROOVE PITCH 13 mm, 2 LAYERS MAX (80 m).",
        "5. WINCH BASE 4 x M16 TO CONCRETE 1.0 m3, 17.2 kN.",
        "6. ENCODER ON DRUM + ROPE SPEED FOR SLACK / BREAK.",
        "7. SKID BASE 1200 x 640 (3D ASSY BBOX 1200 x 640 x 700).",
    ], x=240, y=272)


# ------------------------------------------------------------------ 04 总布置
def draw_general(msp):
    # 70 度坡道
    x0, y0 = 40, 55
    L = 185
    th = math.radians(70)
    x1, y1 = x0 + L * math.cos(th), y0 + L * math.sin(th)
    msp.add_line((x0, y0), (x1, y1), dxfattribs={"layer": "OUTLINE"})
    nx, ny = -math.sin(th), math.cos(th)
    msp.add_line((x0 + nx * 3, y0 + ny * 3), (x1 + nx * 3, y1 + ny * 3), dxfattribs={"layer": "OUTLINE"})
    msp.add_line((x0, y0 - 6), (x0 + 40, y0 - 6), dxfattribs={"layer": "CENTER"})
    txt(msp, "70 deg", x0 + 22, y0 + 4, 3.5)

    # 小车（简化为贴轨的斜置矩形）
    def quad(cx, cy, l, w):
        ux, uy = math.cos(th), math.sin(th)
        vx, vy = -math.sin(th), math.cos(th)
        pts = []
        for a, b in ((-l / 2, -w / 2), (l / 2, -w / 2), (l / 2, w / 2), (-l / 2, w / 2)):
            pts.append((cx + ux * a + vx * b, cy + uy * a + vy * b))
        pts.append(pts[0])
        msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": "OUTLINE"})

    t = 0.35
    cx, cy = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
    quad(cx, cy, 60, 22)
    txt(msp, "CARRIAGE 880 kg", cx + 10, cy + 10, 2.5)

    # 卷扬机（坡顶）
    rect(msp, x1 - 6, y1 + 4, 30, 16)
    txt(msp, "WINCH 3 kW", x1 + 26, y1 + 8, 2.5)
    # 绳
    msp.add_line((cx + 30 * math.cos(th), cy + 30 * math.sin(th)), (x1 - 4, y1 + 10), dxfattribs={"layer": "DASHED"})
    txt(msp, "T = 8.58 kN", cx + 52, cy + 28, 3.5, "DIM")

    # 载荷工况表
    tx, ty = 240, 168
    txt(msp, "REQUIRED PULL vs SLOPE (880 kg)", tx, ty + 6, 3.5)
    for i in range(6):
        msp.add_line((tx, ty - i * 8), (tx + 150, ty - i * 8), dxfattribs={"layer": "TITLE"})
    for xx in (tx + 40, tx + 100):
        msp.add_line((xx, ty), (xx, ty - 32), dxfattribs={"layer": "TITLE"})
    rows = [
        ("SLOPE (deg)", "PULL (kN)", "NOTE"),
        ("0", "0.17", "ROLL ONLY"),
        ("20", "3.11", "SELF-PROPEL OK"),
        ("45", "6.51", "WINCH ASSIST"),
        ("70", "8.58", "MAX DESIGN"),
    ]
    for i, (a, b, c) in enumerate(rows):
        txt(msp, a, tx + 3, ty - 6 - i * 8, 2.5)
        txt(msp, b, tx + 44, ty - 6 - i * 8, 2.5)
        txt(msp, c, tx + 104, ty - 6 - i * 8, 2.5)

    # 锚固
    for k in (0.0, 0.25, 0.5, 0.75, 1.0):
        ax, ay = x0 + (x1 - x0) * k, y0 + (y1 - y0) * k
        msp.add_line((ax, ay), (ax + nx * -8, ay + ny * -8), dxfattribs={"layer": "HIDDEN"})

    # 力三角
    bx, by = 120, 40
    msp.add_line((bx, by), (bx + 36, by), dxfattribs={"layer": "DIM"})
    msp.add_line((bx + 36, by), (bx + 36, by + 12), dxfattribs={"layer": "DIM"})
    msp.add_line((bx + 36, by + 12), (bx, by), dxfattribs={"layer": "DIM"})
    txt(msp, "8.11 kN", bx + 8, by - 5, 2.5, "DIM")
    txt(msp, "2.95 kN", bx + 39, by + 4, 2.5, "DIM")
    txt(msp, "NORMAL / SLOPE COMPONENT AT 70 deg", bx, by - 12, 2.5)

    notes(msp, [
        "1. DESIGN LOAD: 500 kg PAYLOAD + 380 kg TARE.",
        "2. REQUIRED PULL 8.58 kN; WINCH RATED 9.0 kN.",
        "3. BRAKE 2.47 kN.m (1.8x) HOLDS 880 kg ON 70 deg.",
        "4. ANCHOR 17.2 kN AT TOP STATION (2.0x SAFETY).",
        "5. SPEED 0.25 m/s; 70 m LIFT = 280 s, 0.167 kWh.",
        "6. OVERSPEED GOVERNOR TRIPS AT 0.45 m/s -> RAIL CLAMP.",
        "7. ALL STATIONS HAVE E-STOP + LIMIT + MECH STOP.",
    ], x=240, y=272)


def build():
    sheets = [
        ("CARRIAGE ASSY", "SLH-P2-01", "Q355 / GALV", "1:10", draw_carriage),
        ("GUIDE RAIL & ANCHOR", "SLH-P2-02", "Q355 RAIL", "1:20 (DET 1:2/1:5)", draw_rail),
        ("WINCH UNIT", "SLH-P2-03", "ASSY", "1:10", draw_winch),
        ("70 DEG SITE LAYOUT", "SLH-P2-04", "SITE ASSY", "1:20", draw_general),
    ]
    for title, code, info, scale, fn in sheets:
        doc, msp = new_sheet(title, code, info, scale=scale, org="SlopeHaul-P2")
        fn(msp)
        ascii_only(msp)
        p = export(doc, OUT / f"{code}_{title}", preview=True)
        print("wrote", p)


if __name__ == "__main__":
    build()
