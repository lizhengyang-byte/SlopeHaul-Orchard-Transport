"""卷扬牵引控制器测试：数值核算、软启动、三类保护与锁存语义。"""

from __future__ import annotations

import math

import pytest

from slopehaul.deploy.winch import (
    WinchConfig,
    WinchState,
    WinchSupervisor,
    brake_capacity,
    required_pull,
    slope_component,
)

CFG = WinchConfig()
DT = 0.02


def expected_pull() -> float:
    return required_pull(CFG.slope_deg, CFG.m_total, CFG.rope_kg_m, CFG.rope_len)


def run(sup: WinchSupervisor, seconds: float, tension: float | None = None, speed: float = 0.0):
    cmd = None
    for _ in range(int(seconds / DT)):
        sup.heartbeat()
        cmd = sup.tick(DT, expected_pull() if tension is None else tension, speed)
    return cmd


def test_pull_matches_design_calc():
    assert slope_component(70, 880) == pytest.approx(8.109e3, rel=0.01)
    assert expected_pull() == pytest.approx(8.58e3, rel=0.02)


def test_brake_holds_full_load_on_70deg():
    # 制动 2.6 kN.m / 0.16 m = 16.25 kN，需 >= 1.8 倍牵引力
    assert brake_capacity(CFG) >= 1.8 * expected_pull()


def test_soft_start_is_ramped_not_step():
    sup = WinchSupervisor()
    sup.start("up")
    sup.heartbeat()
    first = sup.tick(DT, 0.0, 0.0)
    assert first.tension < 0.05 * expected_pull()
    cmd = run(sup, 2.0)
    assert cmd.tension == pytest.approx(min(expected_pull(), CFG.rated_pull), rel=0.02)
    assert cmd.brake is False


def test_overspeed_trips_and_latches():
    sup = WinchSupervisor()
    sup.start("up")
    run(sup, 1.0)
    sup.heartbeat()
    cmd = sup.tick(DT, expected_pull(), 0.50)
    assert cmd.brake and cmd.state is WinchState.FAULT
    assert "OVERSPEED" in cmd.reason
    # 锁存：即使速度回落也不自动恢复
    sup.heartbeat()
    assert sup.tick(DT, expected_pull(), 0.10).state is WinchState.FAULT
    assert sup.reset_fault(operator_ack=True) is True
    assert sup.state is WinchState.IDLE


def test_slack_rope_brakes():
    sup = WinchSupervisor()
    sup.start("up")
    run(sup, 2.0)
    sup.heartbeat()
    cmd = sup.tick(DT, 500.0, 0.0)   # 期望 8.58 kN，实测 0.5 kN
    assert cmd.brake and cmd.state is WinchState.BRAKE
    assert "SLACK" in cmd.reason


def test_heartbeat_loss_brakes():
    sup = WinchSupervisor()
    sup.start("up")
    sup.heartbeat()
    sup.tick(DT, expected_pull(), 0.0)
    for _ in range(int(0.6 / DT)):
        sup.tick(DT, expected_pull(), 0.0)   # 不再喂心跳
    cmd = sup.tick(DT, expected_pull(), 0.0)
    assert cmd.brake and "HEARTBEAT" in cmd.reason


def test_estop_requires_operator_ack():
    sup = WinchSupervisor()
    sup.start("up")
    sup.estop()
    assert sup.tick(DT, 0.0, 0.0).state is WinchState.ESTOP
    assert sup.clear_estop() is False
    assert sup.clear_estop(operator_ack=True) is True
    assert sup.state is WinchState.BRAKE


def test_overload_refuses_start():
    sup = WinchSupervisor()
    cmd = sup.start("up", payload_kg=600.0)
    assert cmd.brake and cmd.state is WinchState.FAULT
    assert sup.reason == "OVERLOAD"


def test_limit_switch_stops_haul():
    sup = WinchSupervisor()
    sup.start("up")
    run(sup, 1.0)
    sup.set_limits(up=True)
    sup.heartbeat()
    cmd = sup.tick(DT, expected_pull(), 0.0)
    assert cmd.brake and cmd.state is WinchState.BRAKE and cmd.reason == "LIMIT"


def test_energy_and_trip_time_consistent():
    pull = expected_pull()
    energy_kwh = pull * 70 / 3.6e6
    assert energy_kwh == pytest.approx(0.167, abs=0.005)
    assert 70 / CFG.haul_v == pytest.approx(280, abs=1)
    assert math.isclose(CFG.rated_pull, 9.0e3)
