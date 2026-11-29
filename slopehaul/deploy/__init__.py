"""deploy 层：CAN 协议、H7 监督器与 Jetson 定频节点（台架/实车共用）。"""

from slopehaul.deploy.bt import Blackboard, Condition, Retry, Selector, Sequence, Status, tick_tree
from slopehaul.deploy.can_protocol import (
    CMD_BASE_ID,
    FB_BASE_ID,
    Command,
    Feedback,
    ProtocolError,
    crc16_ccitt,
    decode_command,
    decode_feedback,
    make_feedback,
)
from slopehaul.deploy.jetson_node import JetsonNode, NodeConfig, NodeStats, RecordTransport, skid_steer_mix
from slopehaul.deploy.diagnostics import FAULT_CODES, DeviceHealth, DeviceState, HealthMonitor, Level
from slopehaul.deploy.mission import MissionConfig, MissionRunner, Station, point_in_polygon
from slopehaul.deploy.socketcan import SocketCanTransport, build_filters, decode_frame, encode_frame
from slopehaul.deploy.supervisor import Supervisor, SupervisorConfig, SupervisorStats
from slopehaul.deploy.winch import (
    WinchCommand,
    WinchConfig,
    WinchState,
    WinchSupervisor,
    brake_capacity,
    required_pull,
    slope_component,
)

__all__ = [
    "Status",
    "Blackboard",
    "Sequence",
    "Selector",
    "Retry",
    "Condition",
    "tick_tree",
    "MissionConfig",
    "MissionRunner",
    "Station",
    "point_in_polygon",
    "HealthMonitor",
    "DeviceState",
    "DeviceHealth",
    "FAULT_CODES",
    "Level",
    "CMD_BASE_ID",
    "FB_BASE_ID",
    "Command",
    "Feedback",
    "ProtocolError",
    "crc16_ccitt",
    "decode_command",
    "decode_feedback",
    "make_feedback",
    "JetsonNode",
    "NodeConfig",
    "NodeStats",
    "RecordTransport",
    "skid_steer_mix",
    "SocketCanTransport",
    "encode_frame",
    "decode_frame",
    "build_filters",
    "Supervisor",
    "SupervisorConfig",
    "SupervisorStats",
    "WinchCommand",
    "WinchConfig",
    "WinchState",
    "WinchSupervisor",
    "brake_capacity",
    "required_pull",
    "slope_component",
]
