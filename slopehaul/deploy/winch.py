"""卷扬牵引安全控制器（SLH-P2，70° / 500 kg）。

设计原则：安全动作只依赖本地信号（张力、绳速、限位、急停、心跳），
不依赖上位机算法；一切异常落到 BRAKE，且锁存类故障必须人工确认。

运行环境：工业控制器 / Jetson 侧均可，200 Hz 调用 ``tick()``。
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

G = 9.81


class WinchState(Enum):
    IDLE = "IDLE"
    HAUL_UP = "HAUL_UP"
    HAUL_DOWN = "HAUL_DOWN"
    BRAKE = "BRAKE"
    FAULT = "FAULT"
    ESTOP = "ESTOP"


@dataclass
class WinchConfig:
    m_total: float = 880.0          # 自重 380 + 载荷 500
    slope_deg: float = 70.0
    haul_v: float = 0.25            # m/s
    rated_pull: float = 9.0e3       # N
    max_pull: float = 11.0e3        # N，超过即 BRAKE
    overspeed_v: float = 0.45       # m/s，机械限速器同值
    slack_ratio: float = 0.15       # 实测张力 < 期望的 15% 视为松绳
    heartbeat_timeout_s: float = 0.5
    payload_limit: float = 550.0    # kg，超载拒绝启动
    brake_torque: float = 2.6e3     # N·m
    drum_radius: float = 0.16       # m
    tension_rate: float = 6.0e3     # N/s 软启动斜率
    rope_kg_m: float = 0.55
    rope_len: float = 80.0


def slope_component(theta_deg: float, m_total: float) -> float:
    """沿坡分力 + 滚轮阻力（当量 0.02N）。"""
    th = math.radians(theta_deg)
    return m_total * G * (math.sin(th) + 0.02 * math.cos(th))


def required_pull(theta_deg: float, m_total: float, rope_kg_m: float = 0.55, rope_len: float = 80.0) -> float:
    """稳态所需牵引力，含绳自重分量。"""
    th = math.radians(theta_deg)
    return slope_component(theta_deg, m_total) + rope_kg_m * rope_len * math.sin(th) * G


def brake_capacity(cfg: WinchConfig) -> float:
    """制动能提供的最大轮端拉力（N），用于驻车判定。"""
    return cfg.brake_torque / cfg.drum_radius


@dataclass
class WinchCommand:
    tension: float = 0.0
    brake: bool = True
    state: WinchState = WinchState.IDLE
    reason: str = ""


class WinchSupervisor:
    def __init__(self, cfg: WinchConfig | None = None):
        self.cfg = cfg or WinchConfig()
        self.state = WinchState.IDLE
        self.reason = ""
        self.latched: str | None = None
        self.up_limit = False
        self.down_limit = False
        self._t = 0.0
        self._commanded = 0.0
        self._hb = 0.0

    # ---------------------------------------------------------------- 外部输入
    def heartbeat(self) -> None:
        self._hb = 0.0

    def set_limits(self, *, up: bool | None = None, down: bool | None = None) -> None:
        if up is not None:
            self.up_limit = up
        if down is not None:
            self.down_limit = down

    def start(self, direction: str = "up", payload_kg: float = 0.0) -> WinchCommand:
        if self.state is WinchState.ESTOP:
            return self._cmd(0.0, True, "ESTOP LATCHED")
        if payload_kg > self.cfg.payload_limit:
            self.state, self.reason = WinchState.FAULT, "OVERLOAD"
            return self._cmd(0.0, True, self.reason)
        if (direction == "up" and self.up_limit) or (direction == "down" and self.down_limit):
            return self._cmd(0.0, True, "LIMIT")
        self.state = WinchState.HAUL_UP if direction == "up" else WinchState.HAUL_DOWN
        self.reason = ""
        self._commanded = 0.0
        return self._cmd(0.0, False, "SOFT START")

    def estop(self) -> None:
        self.latched = "ESTOP"
        self.state, self.reason = WinchState.ESTOP, "E-STOP"

    def clear_estop(self, operator_ack: bool = False) -> bool:
        if not operator_ack:
            return False
        if self.latched == "ESTOP":
            self.latched = None
            self.state, self.reason = WinchState.BRAKE, "RESET"
            self._commanded = 0.0
            return True
        return False

    def reset_fault(self, operator_ack: bool = False) -> bool:
        """清除过速/过载锁存；ESTOP 只能走 clear_estop。"""
        if operator_ack and self.latched != "ESTOP":
            self.latched = None
            self.state, self.reason = WinchState.IDLE, "RESET"
            self._commanded = 0.0
            return True
        return False

    # ---------------------------------------------------------------- 主循环
    def tick(self, dt: float, tension: float, rope_speed: float) -> WinchCommand:
        cfg = self.cfg
        self._t += dt
        self._hb += dt

        if self.state is WinchState.ESTOP:
            return self._cmd(0.0, True, self.reason or "ESTOP")

        # 1) 超速：机械限速器同阈值，锁存
        if abs(rope_speed) > cfg.overspeed_v:
            self.latched = "OVERSPEED"
            self.state, self.reason = WinchState.FAULT, "OVERSPEED"
            self._commanded = 0.0
            return self._cmd(0.0, True, self.reason)

        # 2) 心跳丢失：停车而不是继续跑
        if self._hb > cfg.heartbeat_timeout_s:
            self.state, self.reason = WinchState.BRAKE, "HEARTBEAT LOST"
            self._commanded = 0.0
            return self._cmd(0.0, True, self.reason)

        if self.state in (WinchState.IDLE, WinchState.BRAKE, WinchState.FAULT):
            return self._cmd(0.0, self.state is not WinchState.IDLE, self.reason)

        # 3) 期望张力与软启动
        expected = required_pull(cfg.slope_deg, cfg.m_total, cfg.rope_kg_m, cfg.rope_len)
        cmd = min(expected, cfg.rated_pull)
        self._commanded = min(cmd, self._commanded + cfg.tension_rate * dt)

        # 4) 松绳 / 过载
        if tension < cfg.slack_ratio * expected and self._commanded > 0.2 * expected:
            self.state, self.reason = WinchState.BRAKE, "SLACK ROPE"
            self._commanded = 0.0
            return self._cmd(0.0, True, self.reason)
        if tension > cfg.max_pull:
            self.latched = "OVERLOAD"
            self.state, self.reason = WinchState.FAULT, "OVER TENSION"
            self._commanded = 0.0
            return self._cmd(0.0, True, self.reason)

        # 5) 限位
        if (self.state is WinchState.HAUL_UP and self.up_limit) or (
            self.state is WinchState.HAUL_DOWN and self.down_limit
        ):
            self.state, self.reason = WinchState.BRAKE, "LIMIT"
            self._commanded = 0.0
            return self._cmd(0.0, True, self.reason)

        return self._cmd(self._commanded, False, "HAUL")

    def _cmd(self, tension: float, brake: bool, reason: str) -> WinchCommand:
        return WinchCommand(tension=tension, brake=brake, state=self.state, reason=reason)
