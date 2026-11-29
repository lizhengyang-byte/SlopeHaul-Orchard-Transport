"""设备健康与故障码（借鉴 ros2_control 生命周期 + OpenMower 的诊断日志习惯）。

生产要求：每个设备有明确状态、每条故障有唯一码与严重级别、上位机能一眼看出"能不能干活"。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Level(Enum):
    INFO = "INFO"
    WARN = "WARN"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class DeviceState(Enum):
    OFF = "OFF"
    INIT = "INIT"
    READY = "READY"
    ACTIVE = "ACTIVE"
    FAULT = "FAULT"


#: 故障码表（现场对照用，码段按子系统划分）
FAULT_CODES: dict[int, tuple[Level, str]] = {
    1001: (Level.CRITICAL, "E-STOP pressed"),
    1002: (Level.CRITICAL, "overspeed governor tripped"),
    1003: (Level.CRITICAL, "rope break / slack beyond limit"),
    1101: (Level.ERROR, "winch brake not released"),
    1102: (Level.ERROR, "winch overtemperature"),
    1103: (Level.ERROR, "tension cell out of range"),
    1201: (Level.ERROR, "drive motor overcurrent"),
    1202: (Level.WARN, "motor temperature high, derate"),
    1301: (Level.ERROR, "battery cell imbalance"),
    1302: (Level.WARN, "battery low, RTL"),
    1401: (Level.ERROR, "camera depth frame lost"),
    1402: (Level.WARN, "RTK fix degraded"),
    1501: (Level.WARN, "payload near limit"),
    1502: (Level.ERROR, "payload over limit"),
    2001: (Level.ERROR, "command heartbeat lost"),
    2101: (Level.ERROR, "attitude deviation over limit"),
    2002: (Level.ERROR, "CAN bus-off"),
    2201: (Level.ERROR, "cabinet overtemperature"),
    9001: (Level.CRITICAL, "unknown critical fault"),
}


@dataclass
class DeviceHealth:
    name: str
    state: DeviceState = DeviceState.OFF
    faults: list[int] = field(default_factory=list)
    last_beat: float = 0.0
    beat_timeout_s: float = 0.5

    @property
    def level(self) -> Level:
        if not self.faults:
            return Level.INFO
        return max((FAULT_CODES.get(c, (Level.CRITICAL, "?"))[0] for c in self.faults), key=lambda l: list(Level).index(l))


class HealthMonitor:
    def __init__(self) -> None:
        self.devices: dict[str, DeviceHealth] = {}
        self._t = 0.0

    def register(self, name: str, timeout_s: float = 0.5) -> DeviceHealth:
        dev = DeviceHealth(name=name, beat_timeout_s=timeout_s)
        self.devices[name] = dev
        return dev

    def set_state(self, name: str, state: DeviceState) -> None:
        self.devices[name].state = state

    def beat(self, name: str) -> None:
        self.devices[name].last_beat = self._t

    def raise_fault(self, name: str, code: int) -> None:
        dev = self.devices[name]
        if code not in dev.faults:
            dev.faults.append(code)
        dev.state = DeviceState.FAULT

    def clear_fault(self, name: str, code: int | None = None) -> None:
        dev = self.devices[name]
        if code is None:
            dev.faults.clear()
        elif code in dev.faults:
            dev.faults.remove(code)
        if not dev.faults and dev.state is DeviceState.FAULT:
            dev.state = DeviceState.READY

    def tick(self, dt: float) -> None:
        self._t += dt

    def watchdog_trips(self) -> list[str]:
        """心跳超时的设备（除 OFF）。"""
        return [
            name
            for name, dev in self.devices.items()
            if dev.state is not DeviceState.OFF and self._t - dev.last_beat > dev.beat_timeout_s
        ]

    def aggregate(self) -> dict:
        faults = {
            name: [{"code": c, "level": FAULT_CODES.get(c, (Level.CRITICAL, "unknown"))[0].value,
                    "text": FAULT_CODES.get(c, (Level.CRITICAL, "unknown"))[1]} for c in dev.faults]
            for name, dev in self.devices.items() if dev.faults
        }
        critical = any(f["level"] == Level.CRITICAL.value for fs in faults.values() for f in fs)
        ok = not faults and not self.watchdog_trips()
        return {"ok": ok, "critical": critical, "faults": faults, "watchdog": self.watchdog_trips()}
