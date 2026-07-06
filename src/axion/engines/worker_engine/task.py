from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Callable, Generic, TypeVar

T = TypeVar("T")


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


@dataclass(slots=True)
class WorkerTask(Generic[T]):
    name: str
    action: Callable[[], T]
    status: TaskStatus = TaskStatus.PENDING
    result: T | None = None
    error: Exception | None = None

    def run(self) -> T:
        self.status = TaskStatus.RUNNING
        try:
            self.result = self.action()
            self.status = TaskStatus.DONE
            return self.result
        except Exception as exc:
            self.error = exc
            self.status = TaskStatus.FAILED
            raise
