"""施工图与虚拟 FAT 的数据一致性测试：网表自洽、端子容量、FAT 判据裕度。"""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from cad.build_cabinet import DEVICES, WIRES, terminal_rows
from scripts.virtual_fat import (
    brake_force,
    energy_kwh,
    hoist_time,
    required_pull,
    rope_stretch,
    stop_distance,
)


def test_wire_numbers_unique_and_ordered():
    nos = [w[0] for w in WIRES]
    assert len(nos) == len(set(nos)) == 45
    assert nos == sorted(nos)


def test_every_wire_endpoint_known():
    tags = {d[0] for d in DEVICES} | {r[0] for r in terminal_rows()} | {"PE BAR"}
    for w in WIRES:
        assert w[1] in tags and w[3] in tags, f"{w[0]} endpoint unknown"


def test_terminal_capacity_not_exceeded():
    cap = {row: n for row, _, n, _ in terminal_rows()}
    used: dict[str, set] = {row: set() for row in cap}
    for w in WIRES:
        for tag, term in ((w[1], w[2]), (w[3], w[4])):
            if tag in cap and str(term).isdigit():
                used[tag].add(int(term))
    for row, terms in used.items():
        assert max(terms, default=0) <= cap[row], f"{row} 端子超容量"


def test_no_self_loop_and_lengths_positive():
    for w in WIRES:
        assert not (w[1] == w[3] and str(w[2]) == str(w[4]))
        assert w[7] > 0


def test_400v_group_segregated():
    """400V 线只允许出现在动力回路，不得跨到信号端子 X3。"""
    for w in WIRES:
        if "400V" in w[5]:
            assert "X3" not in (w[1], w[3]), f"{w[0]} 电压组串组"


def test_csv_matches_source():
    p = Path("cad/out/wiring_terminal_p2.csv")
    if not p.exists():
        pytest.skip("CSV 尚未生成")
    rows = list(csv.reader(p.open(encoding="utf-8-sig")))
    assert len(rows) - 1 == len(WIRES)


def test_fat_numbers_match_design():
    assert required_pull() == pytest.approx(8580, abs=40)       # 8.58 kN
    assert hoist_time() <= 300
    assert rope_stretch() <= 200
    stop, _ = stop_distance()
    assert stop <= 0.4
    mech, elec = energy_kwh()
    assert elec <= 0.25
    assert brake_force() >= 15_000
