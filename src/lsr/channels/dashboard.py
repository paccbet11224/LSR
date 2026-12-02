"""Read-only task views and an input-aware terminal surface. No planning decisions."""

import json
import logging
import os
import shutil
import sys
import unicodedata
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import TextIO

from lsr.models import TERMINAL, Run, RunStatus, Session, SessionStatus
from lsr.storage import Store


def safe_text(value: str, *, multiline: bool = False) -> str:
    """Model metadata must never become terminal control sequences."""
    return "".join(
        ch if (ch == "\n" and multiline) or unicodedata.category(ch)[0] != "C" else " "
        for ch in value
    )


def cell_width(value: str) -> int:
    return sum(
        0 if unicodedata.combining(ch) else 2 if unicodedata.east_asian_width(ch) in "WF" else 1
        for ch in value
    )


def clip(value: str, width: int) -> str:
    value = safe_text(value)
    if cell_width(value) <= width:
        return value
    result = []
    used = 0
    for character in value:
        used += cell_width(character)
        if used > max(0, width - 1):
            break
        result.append(character)
    return "".join(result) + ("…" if width > 0 else "")


def input_tail(value: str, width: int) -> str:
    result = []
    used = 0
    for character in reversed(safe_text(value)):
        used += cell_width(character)
        if used > max(0, width):
            break
        result.append(character)
    return "".join(reversed(result))


@dataclass
class TaskView:
    session: Session
    run: Run | None
    queued: int = 0
    llm_active: bool = False
    tool_name: str | None = None
    waiting_for: list[str] = field(default_factory=list)

    @property
    def busy(self) -> bool:
        return self.run is not None and self.run.status not in TERMINAL

    @property
    def state(self) -> str:
        if self.run is None:
            result = "未启动"
        else:
            result = {
                RunStatus.QUEUED: "排队",
                RunStatus.RUNNING: "运行中",
                RunStatus.WAITING: "等待任务",
                RunStatus.SUSPENDED: "已暂停",
                RunStatus.INTERRUPTED: "已中断",
                RunStatus.SUCCEEDED: "已完成",
                RunStatus.FAILED: "失败",
                RunStatus.CANCELLED: "已取消",
            }[self.run.status]
            if self.run.status == RunStatus.RUNNING:
                if self.llm_active:
                    result += " · 模型请求"
                elif self.tool_name:
                    result += " · 工具 " + self.tool_name + "（含工具排队）"
            if self.run.error:
                result += " · " + str(self.run.error.get("code", "error"))
        if self.session.status != SessionStatus.ACTIVE:
            result += " · Session " + self.session.status
        return result


@dataclass
class DashboardSnapshot:
    tasks: list[TaskView]

    @classmethod
    async def load(cls, store: Store, agent_id: str, *, include_archived: bool = False):
        # One SQLite snapshot: do not combine statuses from different points in time.
        # Prefer the Session's current owner over a newer queued/finished Run.
        rows = await store.query(
            "SELECT s.data AS session_data,r.data AS run_data,"
            "(SELECT COUNT(*) FROM runs q WHERE q.session_id=s.id AND q.status='QUEUED') AS queued,"
            "EXISTS(SELECT 1 FROM llm_reservations l WHERE l.run_id=r.id) AS llm_active,"
            "(SELECT t.name FROM tool_calls t WHERE t.run_id=r.id AND t.status='RUNNING' "
            "ORDER BY t.rowid DESC LIMIT 1) AS tool_name,w.data AS wait_data "
            "FROM sessions s LEFT JOIN runs r ON r.id=("
            "SELECT id FROM runs h WHERE h.session_id=s.id ORDER BY "
            "CASE WHEN h.status IN ('RUNNING','WAITING','SUSPENDED','INTERRUPTED') THEN 0 "
            "WHEN h.status='QUEUED' THEN 1 ELSE 2 END,"
            "CASE WHEN h.status IN ('SUCCEEDED','FAILED','CANCELLED') THEN -h.rowid ELSE h.rowid END "
            "LIMIT 1) LEFT JOIN wait_conditions w ON w.run_id=r.id "
            "WHERE s.agent_id=? AND (? OR s.status!='ARCHIVED') ORDER BY s.rowid",
            (agent_id, include_archived),
        )
        return cls(
            [
                TaskView(
                    session=Session.model_validate_json(row["session_data"]),
                    run=Run.model_validate_json(row["run_data"]) if row["run_data"] else None,
                    queued=row["queued"],
                    llm_active=bool(row["llm_active"]),
                    tool_name=row["tool_name"],
                    waiting_for=json.loads(row["wait_data"])["run_ids"] if row["wait_data"] else [],
                )
                for row in rows
            ]
        )

    def render(self, width: int = 100, height: int | None = None) -> list[str]:
        running = sum(t.run is not None and t.run.status == RunStatus.RUNNING for t in self.tasks)
        requesting = sum(
            t.llm_active and t.run is not None and t.run.status == RunStatus.RUNNING
            for t in self.tasks
        )
        waiting = sum(t.run is not None and t.run.status == RunStatus.WAITING for t in self.tasks)
        lines = [
            f"实时任务 | 运行中 {running} | 模型请求 {requesting} | 等待 {waiting} | 排队 {sum(t.queued for t in self.tasks)}",
            "缩进=父子 Session；模型请求≥2 表示模型并行；职责来自 Session 目标。",
        ]
        if height is not None and height < 3:
            return [clip(line, width) for line in lines[:height]]
        by_id = {task.session.id: task for task in self.tasks}
        children: dict[str | None, list[TaskView]] = {}
        for task in self.tasks:
            parent = task.session.parent_session_id
            children.setdefault(parent if parent in by_id else None, []).append(task)

        # Show working branches first, retaining ancestors and recently finished siblings.
        branch_busy = {task.session.id for task in self.tasks if task.busy}
        for session_id in tuple(branch_busy):
            visited = set()
            while session_id in by_id and session_id not in visited:
                visited.add(session_id)
                branch_busy.add(session_id)
                session_id = by_id[session_id].session.parent_session_id

        ordered: list[tuple[TaskView, int]] = []
        visited: set[str] = set()

        def visit(parent: str | None, depth: int):
            siblings = sorted(
                children.get(parent, []),
                key=lambda task: (
                    task.session.id not in branch_busy,
                    -(task.run.created_at if task.run else task.session.created_at),
                ),
            )
            for task in siblings:
                if task.session.id in visited:
                    continue
                visited.add(task.session.id)
                ordered.append((task, depth))
                visit(task.session.id, depth + 1)

        visit(None, 0)
        # Keep the display usable even if a legacy/corrupt hierarchy contains a cycle.
        ordered.extend((task, 0) for task in self.tasks if task.session.id not in visited)
        capacity = len(ordered) if height is None else max(0, (height - 3) // 2)
        selected: set[str] = set()
        # A completed grandchild must not push a running sibling off screen.
        for task, _depth in sorted(ordered, key=lambda entry: not entry[0].busy):
            path = {task.session.id}
            parent = task.session.parent_session_id
            while parent in by_id and parent not in path:
                path.add(parent)
                parent = by_id[parent].session.parent_session_id
            if len(selected | path) <= capacity:
                selected.update(path)
        for task, depth in ordered:
            if task.session.id not in selected:
                continue
            session = task.session
            identity = session.id if height is None else session.id[:8]
            indent = "  " * min(depth, 6) + ("└─ " if depth else "")
            run_id = task.run.id if height is None and task.run else None
            extra_queue = task.queued - int(
                task.run is not None and task.run.status == RunStatus.QUEUED
            )
            state = task.state + (f" · 后续排队 {extra_queue}" if extra_queue else "")
            lines.append(
                f"{indent}[{state}] {session.title} · {identity}"
                + (f" · Run {run_id}" if run_id else "")
            )
            detail = session.objective
            if task.waiting_for:
                detail += " | 等待 Run: " + ", ".join(
                    r if height is None else r[:8] for r in task.waiting_for
                )
            lines.append("  " * min(depth, 6) + "  职责：" + detail)
        hidden = len(ordered) - len(selected)
        lines.append(
            f"另有 {hidden} 个 Session 未展开；/tasks 查看完整任务树。"
            if hidden > 0
            else "任务与状态自动刷新；/tasks 查看完整职责和 ID；/exit 退出。"
        )
        return [safe_text(line) if height is None else clip(line, width) for line in lines]


def enable_live_terminal(stream: TextIO) -> bool:
    # Windows input is read key-by-key by CLIChannel, so we can safely restore it.
    if os.name != "nt" or not stream.isatty() or not sys.stdin.isatty():
        return False
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetStdHandle.argtypes = [wintypes.DWORD]
    kernel.GetStdHandle.restype = wintypes.HANDLE
    kernel.GetConsoleMode.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel.SetConsoleMode.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    handle = kernel.GetStdHandle(-11 & 0xFFFFFFFF)
    mode = wintypes.DWORD()
    return bool(
        kernel.GetConsoleMode(handle, ctypes.byref(mode))
        and kernel.SetConsoleMode(handle, mode.value | 4)
    )


class TerminalSurface:
    """Append durable answers above a transient panel, retaining unfinished input."""

    def __init__(self, stream: TextIO | None = None, *, live: bool | None = None):
        self.stream = stream if stream is not None else sys.stdout
        self.live = enable_live_terminal(self.stream) if live is None else live
        self.snapshot: DashboardSnapshot | None = None
        self.prompt: str | None = None
        self.painted_lines = 0
        self.last_frame: list[str] = []

    def size(self):
        size = shutil.get_terminal_size((100, 30))
        return max(3, size.columns - 1), max(1, size.lines - 3)

    def erase(self):
        if self.live and self.painted_lines:
            self.stream.write("\r")
            if self.painted_lines > 1:
                self.stream.write(f"\x1b[{self.painted_lines - 1}A")
            self.stream.write("\x1b[J")
        self.painted_lines = 0

    def paint(self):
        width, height = self.size()
        lines = self.snapshot.render(width, height) if self.snapshot else []
        if self.prompt is not None:
            # Show a tail of long input; the complete Unicode text stays in the reader.
            value = input_tail(self.prompt, width - 2)
            lines.append("> " + value)
        if lines:
            self.stream.write("\n".join(lines))
            if not self.live:
                self.stream.write("" if self.prompt is not None else "\n")
        self.painted_lines = len(lines) if self.live else 0
        self.stream.flush()

    def show(self, snapshot: DashboardSnapshot):
        width, height = self.size()
        frame = snapshot.render(width, height)
        self.snapshot = snapshot
        if frame == self.last_frame:
            return
        self.last_frame = frame
        self.erase()
        if not self.live and self.prompt is not None:
            self.stream.write("\n")
        self.paint()

    def write(self, value: str):
        self.erase()
        if not self.live and self.prompt is not None:
            self.stream.write("\n")
        self.stream.write(safe_text(value, multiline=True) + "\n")
        if self.live:
            self.paint()
        else:
            self.stream.flush()
        if not self.live and self.prompt is not None:
            self.stream.write("> " + safe_text(self.prompt))
            self.stream.flush()

    def begin_input(self):
        self.erase()
        self.prompt = ""
        if self.live:
            self.paint()
        else:
            self.stream.write("> ")
            self.stream.flush()

    def update_input(self, value: str):
        previous = self.prompt or ""
        self.prompt = value
        if self.live:
            width, _ = self.size()
            tail = input_tail(value, width - 2)
            self.stream.write("\r\x1b[2K> " + tail)
        else:
            self.stream.write("\b \b" * cell_width(previous) + safe_text(value))
        self.stream.flush()

    def end_input(self, value: str):
        self.erase()
        self.prompt = None
        if self.live:
            self.stream.write("> " + safe_text(value) + "\n")
            self.paint()
        else:
            self.stream.write("\n")
            self.stream.flush()

    def close(self):
        self.erase()
        self.prompt = None
        if self.live and self.snapshot:
            width, height = self.size()
            self.stream.write("\n".join(self.snapshot.render(width, height)) + "\n")
            self.stream.flush()


@contextmanager
def console_logs(surface: TerminalSurface):
    """Keep standard console log handlers from overwriting the live panel."""

    class PanelStream:
        def write(self, value):
            if value:
                surface.write(value.rstrip("\n"))

        def flush(self):
            surface.stream.flush()

    changed = []
    for handler in logging.getLogger().handlers:
        if type(handler) is logging.StreamHandler and (
            handler.stream is sys.stdout or handler.stream is sys.stderr
        ):
            changed.append((handler, handler.setStream(PanelStream())))
    try:
        yield
    finally:
        for handler, stream in changed:
            handler.setStream(stream)
