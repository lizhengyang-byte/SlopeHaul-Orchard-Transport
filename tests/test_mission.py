"""任务层、行为树与诊断测试：上站、围栏、低电返航、故障码聚合。"""

from __future__ import annotations

import pytest

from slopehaul.deploy.bt import Blackboard, Condition, Retry, Selector, Sequence, Status
from slopehaul.deploy.diagnostics import DeviceState, HealthMonitor, Level
from slopehaul.deploy.mission import MissionConfig, MissionRunner, Station, point_in_polygon


def run_mission(cfg: MissionConfig, steps: int = 400, battery: float = 80.0, payload: float = 300.0, y: float = 0.0):
    runner = MissionRunner(cfg)
    s = 0.0
    tel = {"s_m": s, "y_m": y, "battery_pct": battery, "payload_kg": payload}
    st = None
    for _ in range(steps):
        st = runner.step(tel, dt=1.0)
        target = runner.bb.target_s
        if runner.phase in ("HAUL", "RTL") and abs(s - target) > cfg.arrive_tol_m:
            s += 1.0 if target > s else -1.0
        tel["s_m"] = s
        if runner.phase in ("DONE", "ABORT", "RTL"):
            break
    return runner, st, s


def cfg_two_stations() -> MissionConfig:
    return MissionConfig(
        stations=[Station("A", 10.0, dwell_s=2.0), Station("B", 30.0, dwell_s=2.0)],
        fence=[(-5.0, -5.0), (5.0, -5.0), (5.0, 60.0), (-5.0, 60.0)],
    )


# ---------------------------------------------------------------- 行为树
def test_sequence_and_selector_status():
    bb = Blackboard()
    assert Sequence(Condition(lambda b: True), Condition(lambda b: True)).tick(bb) is Status.SUCCESS
    assert Sequence(Condition(lambda b: True), Condition(lambda b: False)).tick(bb) is Status.FAILURE
    assert Selector(Condition(lambda b: False), Condition(lambda b: True)).tick(bb) is Status.SUCCESS
    assert Selector(Condition(lambda b: False)).tick(bb) is Status.FAILURE


def test_retry_gives_up_after_attempts():
    calls = {"n": 0}

    def flaky(bb):
        calls["n"] += 1
        return False

    tree = Retry(Condition(flaky), attempts=3)
    states = [tree.tick(Blackboard()) for _ in range(3)]
    assert states[:2] == [Status.RUNNING, Status.RUNNING]
    assert states[2] is Status.FAILURE
    assert calls["n"] == 3


# ---------------------------------------------------------------- 围栏
def test_point_in_polygon():
    poly = [(0.0, 0.0), (10.0, 0.0), (10.0, 40.0), (0.0, 40.0)]
    assert point_in_polygon(5.0, 20.0, poly)
    assert not point_in_polygon(12.0, 20.0, poly)
    assert point_in_polygon(0.0, 0.0, [])  # 空多边形 = 不设围栏


def test_mission_visits_all_stations():
    runner, st, s = run_mission(cfg_two_stations())
    assert runner.phase == "DONE"
    assert runner.index == 2
    assert s == pytest.approx(30.0, abs=0.6)


def test_fence_violation_aborts():
    cfg = cfg_two_stations()
    cfg.fence = [(0.0, 5.0), (10.0, 5.0), (10.0, 40.0), (0.0, 40.0)]  # 起点 s=0 在图外
    runner, st, _ = run_mission(cfg)
    assert runner.phase == "ABORT"
    assert "FENCE" in runner.reason


def test_low_battery_returns_to_base():
    runner, st, s = run_mission(cfg_two_stations(), battery=15.0)
    assert runner.phase == "RTL"
    assert s == pytest.approx(0.0, abs=0.6)


def test_payload_over_limit_blocks_mission():
    runner, st, s = run_mission(cfg_two_stations(), payload=600.0)
    assert runner.index == 0
    assert s == pytest.approx(0.0, abs=0.1)
    assert st is Status.FAILURE


def test_mission_resume_after_reset():
    runner, _, _ = run_mission(cfg_two_stations())
    runner.reset()
    assert runner.phase == "IDLE" and runner.index == 0


# ---------------------------------------------------------------- 诊断
def test_health_clean_state():
    hm = HealthMonitor()
    hm.register("winch")
    hm.beat("winch")
    assert hm.aggregate()["ok"] is True


def test_health_critical_fault_escalates():
    hm = HealthMonitor()
    hm.register("winch")
    hm.raise_fault("winch", 1001)
    agg = hm.aggregate()
    assert agg["ok"] is False and agg["critical"] is True
    assert agg["faults"]["winch"][0]["text"] == "E-STOP pressed"
    assert Level.CRITICAL.value in agg["faults"]["winch"][0]["level"]


def test_watchdog_detects_silent_device():
    hm = HealthMonitor()
    hm.register("jetson", timeout_s=0.5)
    hm.set_state("jetson", DeviceState.ACTIVE)
    hm.beat("jetson")
    hm.tick(1.0)
    assert "jetson" in hm.watchdog_trips()
    assert hm.aggregate()["ok"] is False


def test_clear_fault_returns_to_ready():
    hm = HealthMonitor()
    hm.register("winch")
    hm.raise_fault("winch", 1102)
    hm.clear_fault("winch", 1102)
    dev = hm.devices["winch"]
    assert dev.state is DeviceState.READY and not dev.faults
