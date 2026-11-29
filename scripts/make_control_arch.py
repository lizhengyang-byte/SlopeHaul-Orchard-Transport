"""生成控制架构图（A3 横向，PDF + PNG）：感知/决策 → CAN → 安全监督 → 执行，安全链旁路。
对应代码：slopehaul/deploy/jetson_node.py、can_protocol.py、firmware/core/*、firmware/app/*。
"""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import patches
from matplotlib.font_manager import FontProperties

OUT = Path(__file__).resolve().parents[1] / "cad" / "out"
FONT = FontProperties(family="Noto Sans CJK SC")

W, H = 420.0, 297.0  # mm
FIG_W, FIG_H = W / 25.4, H / 25.4


def box(ax, x, y, w, h, title, lines, color="#F2F2F2", edge="#333333", lw=1.2, title_size=10):
    ax.add_patch(patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.6,rounding_size=2",
                                        linewidth=lw, edgecolor=edge, facecolor=color))
    ax.text(x + w / 2, y + h - 4, title, ha="center", va="top", fontsize=title_size,
            fontproperties=FONT, weight="bold")
    for i, line in enumerate(lines):
        ax.text(x + 2, y + h - 11 - i * 5.2, line, ha="left", va="top", fontsize=7,
                fontproperties=FONT, color="#222222")


def arrow(ax, xy1, xy2, text="", color="#333333", ls="-", lw=1.2, rad=0.0, text_dy=2.0):
    ax.annotate("", xy=xy2, xytext=xy1,
                arrowprops=dict(arrowstyle="-|>", color=color, lw=lw, linestyle=ls,
                                connectionstyle=f"arc3,rad={rad}", shrinkA=2, shrinkB=2))


def main():
    fig = plt.figure(figsize=(FIG_W, FIG_H))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")

    ax.text(W / 2, H - 8, "SlopeHaul P2 控制架构（Jetson 决策 / H7 监督 / 驱动器执行）",
            ha="center", va="top", fontsize=16, fontproperties=FONT, weight="bold")
    ax.text(W / 2, H - 16, "安全判据全部下沉到 H7：上层死机、总线断开、急停按下，都在本地落到“力矩归零 + 抱闸”",
            ha="center", va="top", fontsize=8.5, fontproperties=FONT, color="#444444")

    box(ax, 12, 190, 78, 62, "感知与定位（P1 选配）",
        ["IMU：横滚/俯仰（200 Hz）", "轮速编码器 ×4：滑移估计", "深度相机：台阶/障碍", "RTK-GNSS：站点定位", "称重：载荷 0–550 kg"],
        color="#EAF2FB")

    box(ax, 112, 175, 100, 77, "Jetson Orin Nano（决策）",
        ["规划 20 Hz：站点序列 / 围栏 / 低电 RTL", "转矩分配 100 Hz：坡度前馈 + 滑移 PI", "任务层：行为树 + 断点续跑", "诊断：19 条故障码聚合", "输出：4 轮扭矩意图 + 心跳序号"],
        color="#EAF2FB")

    box(ax, 112, 138, 100, 26, "CAN 500 kbps（SLH-CAN v1）",
        ["0x181–0x184 命令（5 ms，counter=心跳）", "0x201–0x204 反馈（2 ms）   0x300 状态（10 ms）", "CRC-16/CCITT，DLC 8，120 Ω 终端"],
        color="#FFF6E5")

    box(ax, 232, 130, 100, 100, "SLH-H7（STM32H743，200 Hz）",
        ["心跳看门狗：>200 ms → HOLD，扭矩立即归零", "扭矩斜率 2000 N·m/s；超 190 N·m 限幅", "分级：OK / DERATE(65 ℃) / HOLD / STOP(80 ℃)", "姿态偏差 >10°/6° → HOLD", "急停锁存：松手不自动恢复", "卷扬模式：张力 11 kN / 绳速 0.45 m/s → BRAKE", "参数区：34 B + CRC，Flash 末页"],
        color="#FDEBEC")

    box(ax, 350, 178, 58, 72, "执行",
        ["4× 轮毂驱动器", "  48 V / 190 N·m", "卷扬变频器 3 kW", "弹簧制动 2.6 kN·m", "接触器 K1/K2"],
        color="#EAF7EC")

    box(ax, 232, 92, 176, 30, "硬件安全链（不经软件）",
        ["双通道急停 → 切 K1/K2（≤50 ms）", "48 V 松闸失电 → 弹簧制动抱死（≤600 ms）", "离心限速器 0.45 m/s 机械夹轨"],
        color="#F3E8FF")

    arrow(ax, (90, 221), (112, 214))
    arrow(ax, (162, 175), (162, 164))
    arrow(ax, (212, 151), (232, 160))
    arrow(ax, (332, 180), (350, 200))
    arrow(ax, (350, 190), (332, 150), rad=0.25)
    arrow(ax, (405, 123), (405, 177), color="#C0392B", lw=1.6, ls="--")

    ax.text(14, 264, "传感器数据（20 / 100 Hz）", fontsize=6.8, fontproperties=FONT, color="#333333")
    ax.text(118, 166, "命令 0x181-184", fontsize=6.6, fontproperties=FONT, color="#333333")
    ax.text(216, 168, "解码 + 心跳", fontsize=6.6, fontproperties=FONT, color="#333333")
    ax.text(334, 206, "扭矩 / 使能", fontsize=6.8, fontproperties=FONT, color="#333333")
    ax.text(300, 126, "反馈 0x201-204", fontsize=6.8, fontproperties=FONT, color="#333333")
    ax.text(410, 150, "硬件旁路", fontsize=7, fontproperties=FONT, color="#C0392B", rotation=90, va="center")

    ax.text(12, 78, "时序契约", fontsize=10, fontproperties=FONT, weight="bold")
    rows = [
        ("Jetson 规划", "20 Hz（50 ms）", "超时即标记 deadline miss，不阻塞下一拍；每拍必发心跳"),
        ("CAN 命令", "200 Hz（5 ms）", "counter 逐帧自增；序号回退判 2001"),
        ("H7 监督", "200 Hz（5 ms）", "控制拍周期实测 5.000 ± 0.200 ms；丢拍计数上报 0x300"),
        ("驱动器反馈", "500 Hz（2 ms）", "4 节点超 100 ms 无反馈 → 判总线/节点异常"),
        ("状态帧", "100 Hz（10 ms）", "0x300：级别 + 故障字 + 丢拍数，供上位机与黑匣子"),
    ]
    y = 72
    for name, rate, note in rows:
        ax.text(14, y, name, fontsize=7.5, fontproperties=FONT, weight="bold")
        ax.text(58, y, rate, fontsize=7.5, fontproperties=FONT)
        ax.text(100, y, note, fontsize=7.2, fontproperties=FONT, color="#333333")
        y -= 8

    ax.text(12, 18, "边界：本图为设计态，core 逻辑已在 x86 通过 58 项断言，未上真实 H7；"
                    "B1-B6 台架否决试验通过前不得载人/载货运行。",
            fontsize=7.2, fontproperties=FONT, color="#7A2E2E")

    ax.add_patch(patches.Rectangle((6, 6), W - 12, H - 12, fill=False, lw=0.8, edgecolor="#888888"))
    ax.text(W - 12, 9, "SLH-P2-CA-01  REV A1  2026-11-29  A3", ha="right", fontsize=7,
            fontproperties=FONT, color="#555555")

    OUT.mkdir(parents=True, exist_ok=True)
    pdf = OUT / "SLH-P2-CA01_CONTROL ARCH.pdf"
    png = OUT / "SLH-P2-CA01_CONTROL ARCH.png"
    fig.savefig(pdf, dpi=200)
    fig.savefig(png, dpi=150)
    print("wrote", pdf)
    print("wrote", png)


if __name__ == "__main__":
    main()
