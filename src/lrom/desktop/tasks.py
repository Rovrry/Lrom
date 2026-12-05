"""桌面端异步长任务管理器（线程执行 + 实时日志队列 + 互斥保护）。"""

from __future__ import annotations

import queue
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class TaskRecord:
    id: str
    kind: str
    title: str
    status: str = "running"  # running | ok | error | cancelled
    progress: float = 0.0
    stage: str = ""
    started_at: float = field(default_factory=time.time)
    finished_at: float | None = None
    error: str = ""
    logs: list[dict[str, Any]] = field(default_factory=list)
    result: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        elapsed = (self.finished_at or time.time()) - self.started_at
        return {
            "id": self.id,
            "kind": self.kind,
            "title": self.title,
            "status": self.status,
            "progress": round(self.progress, 3),
            "stage": self.stage,
            "elapsed": round(max(0.0, elapsed), 2),
            "error": self.error,
            "result": self.result,
            "log_count": len(self.logs),
        }


class TaskContext:
    """传递给后台任务函数的上下文（上报日志、进度与检查取消信号）。"""

    def __init__(self, mgr: "TaskManager", rec: TaskRecord) -> None:
        self._mgr = mgr
        self._rec = rec
        self._cancel = threading.Event()

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def request_cancel(self) -> None:
        self._cancel.set()

    def log(self, text: str, level: str = "info") -> None:
        self._mgr._append_log(self._rec, text, level)

    def set_progress(self, ratio: float, stage: str = "") -> None:
        self._mgr._update_progress(self._rec, ratio, stage)


class TaskManager:
    """单活动任务互斥队列（刷机/解包/备份不可并发，避免争抢 USB 与磁盘）。"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._tasks: dict[str, TaskRecord] = {}
        self._order: list[str] = []
        self._active_id: str | None = None
        self._active_ctx: TaskContext | None = None
        self._subscribers: list[queue.Queue[dict[str, Any]]] = []

    def subscribe(self) -> queue.Queue[dict[str, Any]]:
        q: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=256)
        with self._lock:
            self._subscribers.append(q)
        return q

    def unsubscribe(self, q: queue.Queue[dict[str, Any]]) -> None:
        with self._lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def _broadcast(self, event: dict[str, Any]) -> None:
        with self._lock:
            subs = list(self._subscribers)
        for q in subs:
            try:
                q.put_nowait(event)
            except queue.Full:
                pass

    def _append_log(self, rec: TaskRecord, text: str, level: str) -> None:
        entry = {
            "ts": round(time.time(), 3),
            "level": level,
            "text": text,
        }
        with self._lock:
            rec.logs.append(entry)
            if len(rec.logs) > 2000:
                rec.logs = rec.logs[-1500:]
        self._broadcast({"type": "log", "task_id": rec.id, "entry": entry})

    def _update_progress(self, rec: TaskRecord, ratio: float, stage: str) -> None:
        with self._lock:
            rec.progress = max(0.0, min(1.0, ratio))
            if stage:
                rec.stage = stage
            snap = rec.to_dict()
        self._broadcast({"type": "task", "task": snap})

    def start(
        self,
        kind: str,
        title: str,
        fn: Callable[[TaskContext], dict[str, Any] | None],
    ) -> TaskRecord:
        with self._lock:
            if self._active_id and self._tasks[self._active_id].status == "running":
                raise RuntimeError("已有任务正在执行，请等待当前任务结束或先取消。")
            tid = uuid.uuid4().hex[:12]
            rec = TaskRecord(id=tid, kind=kind, title=title)
            ctx = TaskContext(self, rec)
            self._tasks[tid] = rec
            self._order.append(tid)
            if len(self._order) > 30:
                old = self._order.pop(0)
                self._tasks.pop(old, None)
            self._active_id = tid
            self._active_ctx = ctx

        self._broadcast({"type": "task", "task": rec.to_dict()})

        def _runner() -> None:
            try:
                res = fn(ctx)
                with self._lock:
                    if ctx.cancelled and rec.status == "running":
                        rec.status = "cancelled"
                    else:
                        rec.status = "ok"
                        rec.progress = 1.0
                        rec.result = res
                    rec.finished_at = time.time()
                    snap = rec.to_dict()
            except Exception as exc:  # noqa: BLE001
                self._append_log(rec, f"执行失败：{exc}", "error")
                with self._lock:
                    rec.status = "cancelled" if ctx.cancelled else "error"
                    rec.error = str(exc)
                    rec.finished_at = time.time()
                    snap = rec.to_dict()
            finally:
                with self._lock:
                    if self._active_id == tid:
                        self._active_id = None
                        self._active_ctx = None
                self._broadcast({"type": "task", "task": snap})

        threading.Thread(target=_runner, name=f"lrom-task-{kind}", daemon=True).start()
        return rec

    def cancel_active(self) -> bool:
        with self._lock:
            ctx = self._active_ctx
            rec = self._tasks.get(self._active_id) if self._active_id else None
        if ctx is None or rec is None:
            return False
        ctx.request_cancel()
        self._append_log(rec, "收到取消请求，将在当前安全边界中止任务...", "warn")
        return True

    def list_tasks(self) -> list[dict[str, Any]]:
        with self._lock:
            return [self._tasks[tid].to_dict() for tid in reversed(self._order) if tid in self._tasks]

    def get_task(self, tid: str) -> dict[str, Any] | None:
        with self._lock:
            rec = self._tasks.get(tid)
            if not rec:
                return None
            data = rec.to_dict()
            data["logs"] = list(rec.logs)
            return data

    def active_task(self) -> dict[str, Any] | None:
        with self._lock:
            if not self._active_id:
                return None
            rec = self._tasks.get(self._active_id)
            if not rec:
                return None
            data = rec.to_dict()
            data["logs"] = list(rec.logs[-200:])
            return data
