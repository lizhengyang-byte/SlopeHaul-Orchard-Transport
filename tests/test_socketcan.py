"""SocketCAN 实装测试：不需要真 can0，用假 socket 校验帧布局与过滤配置。"""

from __future__ import annotations

import socket
import struct

import pytest

from slopehaul.deploy.can_protocol import Command, make_feedback
from slopehaul.deploy.socketcan import (
    CAN_FRAME_LEN,
    SocketCanTransport,
    build_filters,
    decode_frame,
    encode_frame,
)


class FakeSock:
    def __init__(self, inbox: list[bytes] | None = None) -> None:
        self.opts: list[tuple[int, int, bytes]] = []
        self.bound: tuple | None = None
        self.timeout: float | None = None
        self.sent: list[bytes] = []
        self.inbox = list(inbox or [])
        self.closed = False

    def setsockopt(self, level, opt, value):
        self.opts.append((level, opt, value))

    def bind(self, addr):
        self.bound = addr

    def settimeout(self, t):
        self.timeout = t

    def send(self, payload):
        self.sent.append(payload)

    def recv(self, _n):
        if not self.inbox:
            raise socket.timeout
        return self.inbox.pop(0)

    def close(self):
        self.closed = True


def test_frame_layout():
    raw = encode_frame(0x182, bytes([1, 123, 0, 1, 7, 0, 0xAA, 0xBB]))
    assert len(raw) == CAN_FRAME_LEN == 16
    cid, dlc, data = decode_frame(raw)
    assert cid == 0x182 and dlc == 8 and data[1] == 123


def test_filters_exact_ids():
    ids = (0x201, 0x202, 0x203, 0x204)
    blob = build_filters(ids)
    assert len(blob) == 8 * len(ids)
    pairs = [struct.unpack("=II", blob[i : i + 8]) for i in range(0, len(blob), 8)]
    assert pairs == [(cid, 0x7FF) for cid in ids]


def test_transport_configures_and_binds():
    sock = FakeSock()
    tr = SocketCanTransport("can0", sock_factory=lambda *a: sock)
    assert sock.bound == ("can0",)
    assert sock.timeout == 1.0
    assert len(sock.opts) == 1
    level, opt, value = sock.opts[0]
    assert level == 101 and opt == 1
    assert [struct.unpack("=I", value[i : i + 4])[0] for i in range(0, len(value), 8)] == [0x201, 0x202, 0x203, 0x204]


def test_send_matches_protocol_bytes():
    sock = FakeSock()
    tr = SocketCanTransport("can0", sock_factory=lambda *a: sock)
    cmd = Command(node=2, torque_nm=12.3, counter=7)
    cid, body = cmd.encode()
    tr.send(cid, body)
    sent_id, dlc, sent = decode_frame(sock.sent[0])
    assert sent_id == cid and dlc == 8 and sent == body


def test_poll_decodes_feedback_and_detects_stale():
    fb = make_feedback(3, 250, 12.4, 47.0)
    cid, body = fb.encode()
    sock = FakeSock([encode_frame(cid, body)])
    tr = SocketCanTransport("can0", sock_factory=lambda *a: sock)
    frames = tr.poll()
    assert len(frames) == 1
    assert frames[0]["node"] == 3 and frames[0]["speed_mm_s"] == 250
    assert frames[0]["current_a"] == pytest.approx(12.4, abs=0.05)
    assert 3 not in tr.stats.stale_nodes(tr.stats.last_seen[3] + 0.01)
    assert set(tr.stats.stale_nodes(tr.stats.last_seen[3] + 0.5, timeout_s=0.6)) == {1, 2, 4}


def test_crc_error_counted_not_raised():
    fb = make_feedback(1, 100, 2.0, 30.0)
    cid, body = fb.encode()
    bad = bytearray(body)
    bad[6] ^= 0x01  # 改 CRC，节点号不变
    sock = FakeSock([encode_frame(cid, bytes(bad))])
    tr = SocketCanTransport("can0", sock_factory=lambda *a: sock)
    assert tr.poll() == []
    assert tr.stats.crc_errors == 1


def test_closed_transport_refuses_send():
    sock = FakeSock()
    tr = SocketCanTransport("can0", sock_factory=lambda *a: sock)
    tr.close()
    assert sock.closed
    with pytest.raises(RuntimeError):
        tr.send(0x181, b"\x00" * 8)
