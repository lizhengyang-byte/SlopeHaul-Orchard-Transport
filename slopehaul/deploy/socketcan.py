"""Jetson 侧 SocketCAN 实装（只用 CPython 标准库，不依赖 python-can）。

用途：把 ``JetsonNode`` 的 20 Hz 规划结果真正发到 can0，并回收 4 路驱动器反馈。
设计约束：发送非阻塞、接收按超时批量取、任何 socket 错误都不静默吞掉（上抛给调用方，
由上层转成故障码 2002 / 停任务），避免"以为在跑其实总线已经掉了"。

用法（车上/台架）::

    python -m slopehaul.deploy.socketcan can0 --listen
"""

from __future__ import annotations

import argparse
import socket
import struct
import time
from dataclasses import dataclass, field

from slopehaul.deploy.can_protocol import FB_BASE_ID, NODES, decode_feedback

# Linux CAN 常量（避免依赖平台私有模块）
SOL_CAN_RAW = 101
CAN_RAW_FILTER = 1
CAN_FRAME_FMT = "=IB3x8s"   # struct can_frame: can_id, can_dlc, pad, data[8]
CAN_FRAME_LEN = struct.calcsize(CAN_FRAME_FMT)
DEFAULT_IDS = tuple(FB_BASE_ID + n for n in NODES)


def encode_frame(can_id: int, data: bytes) -> bytes:
    """打包 struct can_frame；data 不足 8 字节补零，超长截断。"""
    if not 0 <= can_id <= 0x7FF:
        raise ValueError(f"标准帧 ID 越界: 0x{can_id:X}")
    payload = bytes(data[:8]).ljust(8, b"\x00")
    return struct.pack(CAN_FRAME_FMT, can_id, len(data[:8]), payload)


def decode_frame(raw: bytes) -> tuple[int, int, bytes]:
    """解 struct can_frame → (can_id, dlc, data)。"""
    if len(raw) < CAN_FRAME_LEN:
        raise ValueError(f"帧长 {len(raw)} < {CAN_FRAME_LEN}")
    can_id, dlc, payload = struct.unpack(CAN_FRAME_FMT, raw[:CAN_FRAME_LEN])
    return can_id & 0x7FF, dlc, payload[:dlc]


def build_filters(ids: tuple[int, ...]) -> bytes:
    """精确 ID 过滤（mask=0x7FF），减少无效中断。"""
    return b"".join(struct.pack("=II", cid, 0x7FF) for cid in ids)


@dataclass
class FeedbackStats:
    frames: int = 0
    crc_errors: int = 0
    last_seen: dict[int, float] = field(default_factory=dict)
    last_speed_mm_s: dict[int, int] = field(default_factory=dict)

    def age_s(self, node: int, now_s: float) -> float:
        t = self.last_seen.get(node)
        return float("inf") if t is None else now_s - t

    def stale_nodes(self, now_s: float, timeout_s: float = 0.1) -> list[int]:
        return [n for n in NODES if self.age_s(n, now_s) > timeout_s]


class SocketCanTransport:
    """满足 ``jetson_node.Transport`` 协议（send(can_id, data)）。"""

    def __init__(self, channel: str = "can0", ids: tuple[int, ...] = DEFAULT_IDS,
                 sock_factory=socket.socket, recv_timeout_s: float = 1.0) -> None:
        self.channel = channel
        self.ids = ids
        self.sock = sock_factory(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW)
        self.sock.setsockopt(SOL_CAN_RAW, CAN_RAW_FILTER, build_filters(ids))
        self.sock.bind((channel,))
        self.sock.settimeout(recv_timeout_s)
        self.stats = FeedbackStats()
        self._closed = False

    def send(self, can_id: int, data: bytes) -> None:
        if self._closed:
            raise RuntimeError("transport 已关闭")
        self.sock.send(encode_frame(can_id, data))

    def poll(self, max_frames: int = 64) -> list[dict]:
        """把已到达的反馈帧全部收掉并解码；超时返回空列表（不算错误）。"""
        out: list[dict] = []
        for _ in range(max_frames):
            try:
                raw = self.sock.recv(CAN_FRAME_LEN)
            except (socket.timeout, BlockingIOError):
                break
            can_id, dlc, data = decode_frame(raw)
            if dlc != 8 or can_id != FB_BASE_ID + data[0]:
                continue
            try:
                fb = decode_feedback(can_id, data)
            except ValueError:
                self.stats.crc_errors += 1
                continue
            self.stats.frames += 1
            now = time.monotonic()
            self.stats.last_seen[fb.node] = now
            self.stats.last_speed_mm_s[fb.node] = fb.speed_mm_s
            out.append(fb.decode())
        return out

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            self.sock.close()


def _main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="SLH SocketCAN 监听/自检")
    ap.add_argument("channel", nargs="?", default="can0")
    ap.add_argument("--listen", action="store_true", help="持续打印反馈帧与超时节点")
    ap.add_argument("--seconds", type=float, default=20.0)
    args = ap.parse_args(argv)

    tr = SocketCanTransport(args.channel)
    deadline = time.monotonic() + args.seconds
    try:
        while time.monotonic() < deadline:
            for fb in tr.poll():
                print(f"[{fb['node']}] {fb['speed_mm_s']:>6} mm/s  {fb['current_a']:>5.1f} A  "
                      f"{fb['temp_c']:>5.1f} ℃  fault={fb['fault']}")
            stale = tr.stats.stale_nodes(time.monotonic())
            if stale and args.listen:
                print(f"!! 反馈超时节点: {stale}")
            if not args.listen:
                break
            time.sleep(0.02)
    finally:
        tr.close()
    print(f"frames={tr.stats.frames} crc_errors={tr.stats.crc_errors}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(_main())
