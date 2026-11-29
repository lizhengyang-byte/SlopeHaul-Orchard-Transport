"""极简行为树（借鉴 ROS 2 Nav2 的 BT 编排思路，去掉插件与 XML 依赖）。

只保留生产任务最常用的节点：Sequence / Selector / Retry / Inverter 与条件、动作叶子。
所有节点 tick 返回 SUCCESS / FAILURE / RUNNING，状态存于 Blackboard（普通 dict）。
"""

from __future__ import annotations

from enum import Enum
from typing import Callable


class Status(Enum):
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"
    RUNNING = "RUNNING"


class Blackboard(dict):
    def __getattr__(self, item):
        try:
            return self[item]
        except KeyError as exc:
            raise AttributeError(item) from exc

    def __setattr__(self, key, value):
        self[key] = value


class Node:
    def tick(self, bb: Blackboard) -> Status:
        raise NotImplementedError


class Action(Node):
    """叶子：调用 blackboard 上的函数，返回 Status 或 bool。"""

    def __init__(self, fn: Callable[[Blackboard], Status | bool], name: str = ""):
        self.fn = fn
        self.name = name or getattr(fn, "__name__", "action")

    def tick(self, bb: Blackboard) -> Status:
        out = self.fn(bb)
        if isinstance(out, Status):
            return out
        return Status.SUCCESS if out else Status.FAILURE

    def __repr__(self):
        return f"Action({self.name})"


class Condition(Action):
    def __init__(self, fn: Callable[[Blackboard], bool], name: str = ""):
        super().__init__(fn, name or getattr(fn, "__name__", "condition"))


class Sequence(Node):
    def __init__(self, *children: Node):
        self.children = children

    def tick(self, bb: Blackboard) -> Status:
        for child in self.children:
            st = child.tick(bb)
            if st is not Status.SUCCESS:
                return st
        return Status.SUCCESS


class Selector(Node):
    def __init__(self, *children: Node):
        self.children = children

    def tick(self, bb: Blackboard) -> Status:
        for child in self.children:
            st = child.tick(bb)
            if st is not Status.FAILURE:
                return st
        return Status.FAILURE


class Inverter(Node):
    def __init__(self, child: Node):
        self.child = child

    def tick(self, bb: Blackboard) -> Status:
        st = self.child.tick(bb)
        if st is Status.SUCCESS:
            return Status.FAILURE
        if st is Status.FAILURE:
            return Status.SUCCESS
        return st


class Retry(Node):
    """失败后重试 n 次；RUNNING 直接透传，避免打断进行中的动作。"""

    def __init__(self, child: Node, attempts: int = 3):
        self.child = child
        self.attempts = max(1, attempts)
        self._used = 0

    def tick(self, bb: Blackboard) -> Status:
        st = self.child.tick(bb)
        if st is Status.FAILURE and self._used < self.attempts - 1:
            self._used += 1
            return Status.RUNNING
        if st is Status.SUCCESS:
            self._used = 0
        return st

    def reset(self) -> None:
        self._used = 0


class AlwaysRunning(Node):
    """用于“到站后持续作业直到条件满足”的叶子包装。"""

    def __init__(self):
        pass

    def tick(self, bb: Blackboard) -> Status:
        return Status.RUNNING


def tick_tree(tree: Node, bb: Blackboard | None = None) -> tuple[Status, Blackboard]:
    board = bb if bb is not None else Blackboard()
    return tree.tick(board), board
