"""作业任务层：站点序列 + 围栏 + 低电返航（借鉴 ArduPilot AUTO/RTL/FENCE 语义）。

与 winch.py 的关系：mission 只做“去哪、卸不卸、什么时候返航”，
具体张力/制动仍由 WinchSupervisor 负责；两者通过回调与遥测解耦。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from slopehaul.deploy.bt import Blackboard, Condition, Retry, Selector, Sequence, Status


@dataclass
class Station:
    name: str
    s_m: float             # 沿坡位置（m），0 = 坡脚
    dwell_s: float = 60.0  # 装卸停留时间


@dataclass
class MissionConfig:
    stations: list[Station] = field(default_factory=list)
    fence: list[tuple[float, float]] = field(default_factory=list)  # (y, s) 多边形
    battery_rtl_pct: float = 20.0
    arrive_tol_m: float = 0.5
    max_retries: int = 3
    payload_limit_kg: float = 550.0


def point_in_polygon(y: float, s: float, poly: list[tuple[float, float]]) -> bool:
    """射线法；空多边形视为不设围栏。"""
    if not poly:
        return True
    inside = False
    n = len(poly)
    for i in range(n):
        y1, s1 = poly[i]
        y2, s2 = poly[(i + 1) % n]
        if (s1 > s) != (s2 > s):
            y_cross = y1 + (s - s1) * (y2 - y1) / (s2 - s1)
            if y < y_cross:
                inside = not inside
    return inside


class MissionRunner:
    def __init__(self, cfg: MissionConfig):
        self.cfg = cfg
        self.index = 0
        self.phase = "IDLE"   # IDLE / HAUL / DWELL / DONE / RTL / ABORT
        self.reason = ""
        self.timer = 0.0
        self.bb = Blackboard(telemetry={}, target_s=0.0, dt=1.0)
        self.tree = self._build()

    # ---------------------------------------------------------------- 叶子动作
    def _haul(self, bb: Blackboard) -> Status:
        tel = bb.telemetry
        self.phase = "HAUL"
        if abs(tel.get("s_m", 0.0) - bb.target_s) <= self.cfg.arrive_tol_m:
            return Status.SUCCESS
        return Status.RUNNING

    def _unload(self, bb: Blackboard) -> Status:
        self.phase = "DWELL"
        self.timer += bb.dt
        need = self.cfg.stations[min(self.index, len(self.cfg.stations) - 1)].dwell_s
        if self.timer >= need:
            self.timer = 0.0
            return Status.SUCCESS
        return Status.RUNNING

    def _advance(self, bb: Blackboard) -> bool:
        self.index += 1
        return True

    def _select_target(self, bb: Blackboard) -> bool:
        if self.index < len(self.cfg.stations):
            bb.target_s = self.cfg.stations[self.index].s_m
        return True

    def _rtl(self, bb: Blackboard) -> Status:
        self.phase, self.reason = "RTL", "LOW BATTERY"
        bb.target_s = 0.0
        if abs(bb.telemetry.get("s_m", 0.0)) <= self.cfg.arrive_tol_m:
            return Status.SUCCESS
        return Status.RUNNING

    def _abort(self, bb: Blackboard) -> Status:
        self.phase, self.reason = "ABORT", "FENCE OR FAULT"
        return Status.SUCCESS

    # ---------------------------------------------------------------- 树
    def _build(self):
        safe = lambda bb: not bb.telemetry.get("active_fault", False) and point_in_polygon(
            bb.telemetry.get("y_m", 0.0), bb.telemetry.get("s_m", 0.0), self.cfg.fence
        )
        low_battery = lambda bb: bb.telemetry.get("battery_pct", 100.0) <= self.cfg.battery_rtl_pct
        payload_ok = lambda bb: bb.telemetry.get("payload_kg", 0.0) <= self.cfg.payload_limit_kg
        all_done = lambda bb: self.index >= len(self.cfg.stations)

        trip = Sequence(
            Condition(payload_ok, "payload_ok"),
            Retry(
                Sequence(
                    Condition(self._haul, "haul"),
                    Condition(self._unload, "unload"),
                    Condition(self._advance, "advance"),
                ),
                attempts=self.cfg.max_retries,
            ),
        )
        return Sequence(
            Condition(self._select_target, "select_target"),
            Selector(
                Condition(all_done, "all_done"),
                Sequence(Condition(low_battery, "low_batt"), Condition(self._rtl, "rtl")),
                Sequence(Condition(lambda bb: not safe(bb), "unsafe"), Condition(self._abort, "abort")),
                trip,
            ),
        )

    # ---------------------------------------------------------------- 外部步进
    def step(self, telemetry: dict, dt: float = 1.0) -> Status:
        if self.phase in ("DONE", "ABORT", "RTL") and not telemetry.get("resume", False):
            return Status.SUCCESS if self.phase == "DONE" else Status.FAILURE
        self.bb.telemetry = telemetry
        self.bb.dt = dt
        st = self.tree.tick(self.bb)
        if self.index >= len(self.cfg.stations) and self.phase not in ("ABORT", "RTL"):
            self.phase = "DONE"
        return st

    def reset(self) -> None:
        self.index, self.phase, self.reason, self.timer = 0, "IDLE", "", 0.0
