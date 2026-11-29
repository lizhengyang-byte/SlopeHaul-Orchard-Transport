"""固件与上位机的契约测试：C 侧常量/故障码必须与 Python 实现一致，且核心逻辑能编译跑通。

这一层防止"改了 Python 忘了改固件"——两边数值漂了，现场就是停机或者发错扭矩。
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from slopehaul.deploy import can_protocol, diagnostics

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "firmware"


def _define(header: Path, name: str) -> float:
    text = header.read_text(encoding="utf-8")
    m = re.search(rf"#define\s+{name}\s+((?:0x[0-9a-fA-F]+)|(?:[0-9]+\.[0-9]+)|(?:[0-9]+))[uUlLfF]*", text)
    assert m, f"{header.name} 缺宏 {name}"
    tok = m.group(1)
    return int(tok, 16) if tok.lower().startswith("0x") else float(tok)


def test_can_constants_match():
    h = FW / "core/inc/slh_can.h"
    assert _define(h, "SLH_CAN_CMD_BASE") == can_protocol.CMD_BASE_ID
    assert _define(h, "SLH_CAN_FB_BASE") == can_protocol.FB_BASE_ID
    assert _define(h, "SLH_CAN_DLC") == can_protocol.DLC
    assert _define(h, "SLH_TORQUE_LSB_NM") == pytest.approx(can_protocol.TORQUE_LSB_NM)
    assert _define(h, "SLH_MAX_TORQUE_NM") == pytest.approx(can_protocol.MAX_TORQUE_NM)
    assert _define(h, "SLH_NODES") == len(can_protocol.NODES)


SEV_MAP = {"INFO": "INFO", "WARN": "WARN", "ERROR": "ERROR", "CRITICAL": "CRITICAL"}


def test_fault_table_matches():
    text = (FW / "core/src/slh_fault.c").read_text(encoding="utf-8")
    rows = re.findall(r'\{(\d{4})u,\s*SLH_SEV_(\w+),\s*(\d)u,\s*"([^"]+)"\}', text)
    assert rows, "未解析到故障码表"
    c_table = {int(code): (SEV_MAP[sev], txt) for code, sev, _latch, txt in rows}
    py_table = {code: (lvl.value, txt) for code, (lvl, txt) in diagnostics.FAULT_CODES.items()}
    assert c_table.keys() == py_table.keys(), (
        f"故障码集合不一致：仅 C {sorted(set(c_table) - set(py_table))}，"
        f"仅 Python {sorted(set(py_table) - set(c_table))}"
    )
    for code in c_table:
        assert c_table[code] == py_table[code], f"{code} 的级别或文案不一致: {c_table[code]} vs {py_table[code]}"


def test_latching_codes_are_critical_or_error():
    text = (FW / "core/src/slh_fault.c").read_text(encoding="utf-8")
    rows = re.findall(r'\{(\d{4})u,\s*SLH_SEV_(\w+),\s*(\d)u,', text)
    latched = [(int(c), sev) for c, sev, latch in rows if latch == "1"]
    assert 1001 in [c for c, _ in latched] and 9001 in [c for c, _ in latched]
    assert all(sev in ("ERROR", "CRITICAL") for _, sev in latched), "锁存故障必须来自 ERROR/CRITICAL"


@pytest.mark.skipif(shutil.which("gcc") is None or shutil.which("make") is None,
                    reason="无 gcc/make，跳过 C 核心编译测试")
def test_core_builds_and_passes():
    proc = subprocess.run(["make", "-C", str(FW), "test"], capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "0 failed" in proc.stdout
    checks = re.search(r"(\d+) checks", proc.stdout)
    assert checks and int(checks.group(1)) >= 40
