"""生成两份可打印的现场表格（A4 横向）：
  SLH-P2-F01_BENCH ACCEPTANCE.pdf   控制台架验收（B1-B6，三次）
  SLH-P2-F02_FAT DATA SHEET.pdf     FAT 数据表（T1-T11）
表格字段与 docs/ops/P2_固件烧录与台架标定.md、docs/manufacturing/P2_FAT试验规程.md 一一对应。
"""
from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = Path(__file__).resolve().parents[1] / "cad" / "out"
pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))

TITLE = ParagraphStyle("t", fontName="STSong-Light", fontSize=15, leading=20, alignment=1)
BODY = ParagraphStyle("b", fontName="STSong-Light", fontSize=8.2, leading=10.5)
CELL = ParagraphStyle("c", fontName="STSong-Light", fontSize=7.4, leading=9.2)
HEAD = ParagraphStyle("h", fontName="STSong-Light", fontSize=8, leading=10, alignment=1)


def p(text: str, style=CELL) -> Paragraph:
    return Paragraph(text, style)


def head_row(labels, widths):
    return [p(x, HEAD) for x in labels]


def build(path: Path, title: str, subtitle: str, header_fields, cols, widths, rows, notes):
    doc = SimpleDocTemplate(str(path), pagesize=landscape(A4),
                            leftMargin=12 * mm, rightMargin=12 * mm,
                            topMargin=12 * mm, bottomMargin=10 * mm)
    flow = [p(title, TITLE), Spacer(1, 3),
            p(subtitle, ParagraphStyle("s", fontName="STSong-Light", fontSize=9, alignment=1)), Spacer(1, 6)]

    # 表头信息：两列，每行一组
    info = []
    for i in range(0, len(header_fields), 2):
        left = p(f"<b>{header_fields[i][0]}</b>：{header_fields[i][1]}")
        right = p(f"<b>{header_fields[i + 1][0]}</b>：{header_fields[i + 1][1]}") if i + 1 < len(header_fields) else p("")
        info.append([left, right])
    t = Table(info, colWidths=[widths[0] * 2 + 18 * mm, None])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("TOPPADDING", (0, 0), (-1, -1), 2),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    flow += [t, Spacer(1, 6)]

    data = [head_row(cols, widths)] + [[p(str(c)) for c in r] for r in rows]
    tb = Table(data, colWidths=widths, repeatRows=1)
    tb.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8E8E8")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    flow += [tb, Spacer(1, 6)]
    for line in notes:
        flow.append(p(line, BODY))
        flow.append(Spacer(1, 1))
    doc.build(flow)
    print("wrote", path)


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    # ---- F01 台架验收（B1-B6）----
    cols = ["编号", "试验", "操作步骤", "判据", "第 1 次\n动作/结果", "第 2 次\n动作/结果", "第 3 次\n动作/结果", "结论\nOK/NG"]
    widths = [13 * mm, 28 * mm, 62 * mm, 72 * mm, 26 * mm, 26 * mm, 26 * mm, 20 * mm]
    rows = [
        ["B1", "心跳丢失", "Jetson 侧 kill -9 发帧进程并计时", "≤200 ms 进 HOLD，四轮扭矩归零；恢复发帧后 1 拍回 OK，不需复位", "", "", "", ""],
        ["B2", "双通道急停", "按硬件急停，松开后再按复位", "K1/K2 ≤50 ms 释放；弹簧制动 ≤600 ms 抱死；松开不得自动恢复", "", "", "", ""],
        ["B3", "急停通道不一致", "拔 A 通道线，B 保持闭合", "≤20 ms 判 1001 并 STOP，单通道失效不得继续运行", "", "", "", ""],
        ["B4", "过速", "卷扬空载下行，变频器给到 0.5 m/s", "0.45 m/s 触发 FAULT + 抱闸并锁存；复位需人工确认", "", "", "", ""],
        ["B5", "松绳", "牵引中人为卸张到 <15% 期望张力", "判 SLACK ROPE → BRAKE，卷筒不反转", "", "", "", ""],
        ["B6", "断线抱闸", "拔 48 V 松闸线", "制动器失电即抱死（失电安全），H7 报 1101", "", "", "", ""],
    ]
    build(OUT / "SLH-P2-F01_BENCH ACCEPTANCE.pdf",
          "SLH-P2 控制台架验收记录（B1-B6）",
          "依据 docs/ops/P2_固件烧录与台架标定.md 第 5 节，每项做 3 次，任一不过整板退回",
          [("台架编号", ""), ("固件版本", ""), ("板号/SN", ""), ("编译 commit", ""),
           ("操作员", ""), ("日期", ""), ("CAN 分析仪", ""), ("示波器", "")],
          cols, widths, rows,
          ["判定补充：B1 同时读 0x300 第 5 字节 loop_miss；B2/B3 用示波器同时量 K1 线圈与制动释放电压。",
           "原始记录：candump -l can0 日志文件编号 ________；动作时间单位 ms，保留 1 位小数。",
           "结论：□ 全部通过，可进 FAT    □ 有 NG，项号 ________，退回整改后重做全部 6 项。",
           "签字：操作员 ________    见证人 ________    日期 ________"])

    # ---- F02 FAT 数据表（T1-T11）----
    cols2 = ["项", "内容", "载荷 kg", "关键读数（实测）", "判据", "第 1 趟", "第 2 趟", "第 3 趟", "结论"]
    widths2 = [11 * mm, 46 * mm, 15 * mm, 58 * mm, 55 * mm, 22 * mm, 22 * mm, 22 * mm, 16 * mm]
    rows2 = [
        ["T1", "空载点动（预热排绳）", "0", "限位/急停全动作；排绳无叠压", "全动作、无异响", "", "", "", ""],
        ["T2", "500 kg 上行 70 m", "500", "t=___ s，T=___ kN", "≤300 s，≤9.0 kN", "", "", "", ""],
        ["T3", "500 kg 下行制动", "500", "s=___ mm，v=___ m/s", "≤0.4 m，≤0.25 m/s", "", "", "", ""],
        ["T4", "静态驻车 10 min", "500", "Δ=___ mm（小车），锚固 ___ mm", "≤10 mm，锚固 ≤2 mm", "", "", "", ""],
        ["T5", "断电制动", "500", "t=___ s，Δ=___ mm", "≤0.3 s，≤10 mm", "", "", "", ""],
        ["T6", "急停与锁存", "0/500", "3 处急停位置", "均锁存 + 人工复位", "", "", "", ""],
        ["T7", "超速保护", "500", "报警 0.30 / 机械 0.45 m/s", "报警 + 机械动作", "", "", "", ""],
        ["T8", "锚固拉拔抽检", "–", "3 kN ×10 min", "位移 ≤0.5 mm", "", "", "", ""],
        ["T9", "绳弹性伸长与预张紧", "500", "伸长 ___ mm", "≤200 mm", "", "", "", ""],
        ["T10", "电机温升（连续 3 趟）", "500", "绕组 ___ ℃ / 轴承 ___ ℃", "≤130 / ≤80 ℃，无降额", "", "", "", ""],
        ["T11", "单趟能耗", "500", "E=___ kWh", "≤0.25 kWh，与预测偏差 ≤15%", "", "", "", ""],
    ]
    build(OUT / "SLH-P2-F02_FAT DATA SHEET.pdf",
          "SLH-P2 FAT 数据表（T1-T11）",
          "70° 试验塔，500 kg 配重，依据 docs/manufacturing/P2_FAT试验规程.md",
          [("试验日期", ""), ("环境温度 ℃", ""), ("试验场", ""), ("风速 m/s", ""),
           ("仪表编号", ""), ("配重块数", "10 × 50 kg"), ("记录人", ""), ("见证人", "")],
          cols2, widths2, rows2,
          ["一票否决：T3（下行制动）、T4（静态驻车）、T5（断电制动）任一不过，整套退回，不得以“降载使用”放行。",
           "原始数据：每趟保存 CAN 日志、变频器电流曲线、张力曲线（CSV 编号 ________）。",
           "结论：□ 11 项全通过，可签 FAT    □ 不通过项 ________；偏差超 15% 的项须写明原因。",
           "签字：试验员 ________    见证人 ________    项目负责人 ________"])


if __name__ == "__main__":
    main()
