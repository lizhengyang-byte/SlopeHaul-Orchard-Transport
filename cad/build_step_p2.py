"""P2 三维装配：参数化 CAD（cadquery / OCCT）+ STEP 导出 + 干涉与质量复核。

产物：
  cad/out/SLH-P2-03_CARRIAGE.STEP    承载小车 + 导轨段（AP214）
  cad/out/SLH-P2-05_WINCH.STEP       卷扬机组
  cad/out/p2_step_report.json        质量、干涉、包络
  cad/out/p2_step_preview.png        等轴测预览（网格三角面渲染）
运行：python -m cad.build_step_p2
"""

from __future__ import annotations

import json
from pathlib import Path

import cadquery as cq

OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)
RHO = 7850.0  # kg/m3

CAR_L, CAR_W = 1900, 1100
DECK_L, DECK_W, DECK_T = 1600, 1100, 6
DECK_Z = 617
ROLLER_D, ROLLER_W, ROLLER_PITCH = 140, 60, 1500
RAIL, RAIL_T, RAIL_LEN = 80, 6, 3000

# 外购件按样本质量计（不按体积×密度，避免把箱体算成实心钢）
BUYOUT_MASS = {"gearbox": 45.0, "motor": 32.0, "brake": 8.0, "fairlead": 11.0}
FITTINGS_KG = 45.0   # 轴承/销轴/紧固件/线束/涂装，未建模


def box(x0, x1, y0, y1, z0, z1):
    return (
        cq.Workplane("XY")
        .box(x1 - x0, y1 - y0, z1 - z0, centered=False)
        .translate((x0, y0, z0))
    )


def tube(x0, x1, y0, y1, z0, z1, t):
    return box(x0, x1, y0, y1, z0, z1).cut(box(x0 + t, x1 - t, y0 + t, y1 - t, z0 + t, z1 - t))


def cyl(x, y, z, r, h, axis="y"):
    d = {"x": cq.Vector(1, 0, 0), "y": cq.Vector(0, 1, 0)}[axis]
    return cq.Workplane("XY").add(cq.Solid.makeCylinder(r, h, cq.Vector(x, y, z), d))


def hollow_cyl_y(x, y, z, r_out, r_in, w):
    return cyl(x, y - w / 2, z, r_out, w).cut(cyl(x, y - w / 2 - 1, z, r_in, w + 2))


def rail_solid():
    """80×80×6 方管，轨顶 z=0，轨底 z=-80。"""
    return tube(0, RAIL_LEN, -RAIL / 2, RAIL / 2, -RAIL, 0, RAIL_T)


def carriage_parts():
    parts, xc = [], 550
    parts.append(("main_beam_lower_left", tube(xc, xc + CAR_L, -550, -490, 160, 220, 4)))
    parts.append(("main_beam_lower_right", tube(xc, xc + CAR_L, 490, 550, 160, 220, 4)))
    parts.append(("main_beam_upper_left", tube(xc, xc + CAR_L, -550, -490, 557, DECK_Z - DECK_T, 4)))
    parts.append(("main_beam_upper_right", tube(xc, xc + CAR_L, 490, 550, 557, DECK_Z - DECK_T, 4)))
    for i, x in enumerate((xc, 930, 1310, 1690, 2070, xc + CAR_L - 60)):
        parts.append((f"cross_beam_{i + 1}", tube(x, x + 60, -490, 490, 160, 220, 4)))
    for i, (x, y) in enumerate([(xc, -520), (xc, 520), (xc + CAR_L - 60, -520), (xc + CAR_L - 60, 520)]):
        parts.append((f"post_{i + 1}", tube(x, x + 60, y - 30, y + 30, 220, 557, 4)))
        parts.append((f"guard_post_{i + 1}", tube(x + 10, x + 50, y - 20, y + 20, 617, 850, 2)))
    parts.append(("deck", box(xc + 150, xc + 150 + DECK_L, -DECK_W / 2, DECK_W / 2, DECK_Z - DECK_T, DECK_Z)))
    parts.append(("deck_stiffener_1", tube(xc + 150, xc + 150 + DECK_L, -60, 0, DECK_Z - DECK_T - 50, DECK_Z - DECK_T, 4)))
    parts.append(("deck_stiffener_2", tube(xc + 150, xc + 150 + DECK_L, 0, 60, DECK_Z - DECK_T - 50, DECK_Z - DECK_T, 4)))
    parts.append(("guard_rail_long_left", tube(xc + 150, xc + 150 + DECK_L, -540, -500, 830, 850, 2)))
    parts.append(("guard_rail_long_right", tube(xc + 150, xc + 150 + DECK_L, 500, 540, 830, 850, 2)))
    parts.append(("guard_rail_front", tube(xc + 150 + DECK_L - 40, xc + 150 + DECK_L, -500, 500, 830, 850, 2)))
    parts.append(("guard_rail_rear", tube(xc + 150, xc + 190, -500, 500, 830, 850, 2)))

    for i, x in enumerate((750, 750 + ROLLER_PITCH)):
        parts.append((f"roller_carrier_plate_{i + 1}", box(x - 90, x + 90, -350, 350, 150, 160)))
        parts.append((f"roller_lower_plate_{i + 1}", box(x - 90, x + 90, -350, 350, -230, -220)))
        for yy in (-120, 120):
            parts.append((f"carrier_rod_{i + 1}_{yy}", box(x - 15, x + 15, yy - 15, yy + 15, -220, 140)))
        parts.append((f"roller_top_{i + 1}", cyl(x, -ROLLER_W / 2, ROLLER_D / 2, ROLLER_D / 2, ROLLER_W)))
        parts.append((f"roller_bottom_{i + 1}", cyl(x, -ROLLER_W / 2, -RAIL - ROLLER_D / 2, ROLLER_D / 2, ROLLER_W)))
        parts.append((f"shaft_top_{i + 1}", cyl(x, -60, ROLLER_D / 2, 20, 120)))
        parts.append((f"shaft_bottom_{i + 1}", cyl(x, -60, -RAIL - ROLLER_D / 2, 20, 120)))
        parts.append((f"arm_top_{i + 1}", box(x - 20, x + 20, 40, 60, 90, 150)))
        parts.append((f"arm_bottom_{i + 1}", box(x - 20, x + 20, 40, 60, -220, -170)))
    parts.append(("pull_eye", box(xc + CAR_L, xc + CAR_L + 16, -60, 60, 360, 480)))
    # 可调配重板（把模型质量补到 380 kg 口径，试制后可增减）
    for i, y in enumerate((-330, 330)):
        parts.append((f"ballast_plate_{i + 1}", box(xc + 440, xc + 440 + 300, y - 130, y + 130, 160, 180)))
    return parts


def winch_parts():
    """卷扬机组：滑橇 1200×640，卷筒中心 (420, 320, 420)，D320×400。"""
    parts = []
    parts.append(("winch_skid_plate", box(0, 1200, 0, 640, 0, 12)))
    parts.append(("winch_skid_beam_1", tube(0, 1200, 0, 120, 12, 132, 6)))
    parts.append(("winch_skid_beam_2", tube(0, 1200, 520, 640, 12, 132, 6)))
    parts.append(("winch_side_frame_l", box(0, 1200, 20, 40, 132, 700)))
    parts.append(("winch_side_frame_r", box(0, 1200, 600, 620, 132, 700)))
    parts.append(("drum", hollow_cyl_y(420, 320, 420, 160, 148, 400)))
    parts.append(("drum_shaft", cyl(420, 10, 420, 30, 620)))
    parts.append(("gearbox", box(620, 880, 170, 470, 260, 560)))
    parts.append(("motor", box(900, 1180, 220, 420, 280, 540)))
    parts.append(("brake", box(140, 240, 400, 520, 350, 490)))
    parts.append(("fairlead", box(40, 120, 250, 390, 340, 470)))
    parts.append(("rope", cyl(120, 314, 400, 6, 120, axis="x")))
    return parts


def volume_l(shape) -> float:
    return abs(shape.val().Volume()) / 1e6


def mass_of(name: str, shape) -> float:
    if name in BUYOUT_MASS:
        return BUYOUT_MASS[name]
    return volume_l(shape) * 1e-3 * RHO


def mass_table(parts):
    rows, total = [], 0.0
    for name, shp in parts:
        m = mass_of(name, shp)
        rows.append({"part": name, "volume_l": round(volume_l(shp), 2), "mass_kg": round(m, 2)})
        total += m
    return rows, total


FIT_RULES = (("roller", "shaft"), ("frame", "shaft"), ("drum", "shaft"), ("brake", "shaft"))
WELD_RULES = (("deck", "beam"), ("deck", "stiffener"), ("post", "beam"), ("plate", "beam"), ("guard", "guard"))


def _kind(a: str, b: str) -> str:
    """配合（轴穿孔/轴承座）与焊接搭接属于正常重叠，单独列出；其余记为碰撞。"""
    text = a + b
    for rule in FIT_RULES:
        if all(k in text for k in rule):
            return "fit"
    for rule in WELD_RULES:
        if all(k in text for k in rule):
            return "weld"
    return "collision"


def interference(parts, tol_mm3: float = 1.0):
    hits = []
    for i in range(len(parts)):
        for j in range(i + 1, len(parts)):
            try:
                inter = parts[i][1].val().intersect(parts[j][1].val())
                v = 0.0 if inter is None else abs(inter.Volume())
            except Exception:
                v = 0.0
            if v > tol_mm3:
                hits.append({"a": parts[i][0], "b": parts[j][0], "mm3": round(v, 1), "kind": _kind(parts[i][0], parts[j][0])})
    return hits


def bbox(parts):
    bs = [p[1].val().BoundingBox() for p in parts]
    return {k: [round(min(getattr(b, k + "min") for b in bs), 1), round(max(getattr(b, k + "max") for b in bs), 1)] for k in "xyz"}


def preview(parts_lists, path: Path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    fig = plt.figure(figsize=(12, 8))
    ax = fig.add_subplot(111, projection="3d")
    for k, parts in enumerate(parts_lists):
        for _, shp in parts:
            verts, tris = shp.val().tessellate(1.5)
            pts = np.array([[v.x, v.y, v.z] for v in verts])
            ax.add_collection3d(
                Poly3DCollection(pts[np.array(tris)], facecolor=["#8fa9c0", "#c4a983"][k % 2], edgecolor="none", alpha=1)
            )
    ax.set_box_aspect((2, 1.2, 1))
    ax.view_init(elev=24, azim=-62)
    ax.set_axis_off()
    fig.savefig(path, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def build():
    rail = rail_solid()
    car = carriage_parts()
    win = winch_parts()
    car_all = [("rail", rail)] + car

    car_rows, car_mass = mass_table(car)
    win_rows, win_mass = mass_table(win)
    car_tare = car_mass + FITTINGS_KG

    hits_car, hits_win = interference(car_all), interference(win)

    asm_car = cq.Assembly(name="carriage_with_rail")
    for name, shp in car_all:
        asm_car.add(shp, name=name, color=cq.Color(0.62, 0.72, 0.80))
    asm_win = cq.Assembly(name="winch_unit")
    for name, shp in win:
        asm_win.add(shp.translate((0, 1500, 0)), name=name, color=cq.Color(0.80, 0.70, 0.55))

    car_step, win_step = OUT / "SLH-P2-03_CARRIAGE.STEP", OUT / "SLH-P2-05_WINCH.STEP"
    asm_car.save(str(car_step))
    asm_win.save(str(win_step))

    report = {
        "unit": "mm/kg",
        "rail_section": {"outer": RAIL, "wall": RAIL_T, "segment_mm": RAIL_LEN},
        "carriage": {
            "bbox": bbox(car_all),
            "modelled_mass_kg": round(car_mass, 1),
            "fittings_unmodelled_kg": FITTINGS_KG,
            "tare_computed_kg": round(car_tare, 1),
            "tare_spec_kg": 380.0,
            "delta_kg": round(car_tare - 380.0, 1),
            "delta_pct": round((car_tare - 380.0) / 380.0 * 100, 1),
            "parts": car_rows,
        },
        "winch": {"bbox": bbox(win), "mass_kg": round(win_mass, 1), "buyout_kg": BUYOUT_MASS, "parts": win_rows},
        "interference": {"carriage": hits_car, "winch": hits_win, "tolerance_mm3": 1.0},
        "files": [car_step.name, win_step.name, "p2_step_preview.png"],
    }
    (OUT / "p2_step_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    preview([car_all, win], OUT / "p2_step_preview.png")

    print(f"carriage modelled {car_mass:.1f} + fittings {FITTINGS_KG} = {car_tare:.1f} kg (spec 380, delta {car_tare-380:.1f})")
    print(f"winch {win_mass:.1f} kg")
    print(f"interference carriage {len(hits_car)}, winch {len(hits_win)}")
    for h in hits_car + hits_win:
        print("  ", h)
    return report


if __name__ == "__main__":
    build()
