"""Running one slow call off the interface thread, and getting its answer back.

For short jobs that need no stopping part-way - reading a folder's names,
renaming a file. `TaskRunner.run(function, onSuccess, onFailure)` calls
`function` on a thread of its own, then calls `onSuccess(result)` or
`onFailure(error)` back on the interface thread, where widgets may be touched.

The answer is delivered by the runner's own slots, which Qt queues onto the
interface thread; a lambda connected to the thread's signal directly would
run on the worker thread instead. A callback whose `owner` widget has been
deleted meanwhile (an editor closed before the answer came) is skipped.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

import shiboken6
from PySide6.QtCore import QObject, QThread, Signal

logger = logging.getLogger(__name__)


class BackgroundTask(QThread):
    succeeded = Signal(object)
    failed = Signal(object)  # the exception

    def __init__(self, function: Callable[[], Any], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.function = function

    def run(self) -> None:
        try:
            result = self.function()
        except Exception as error:  # a thread's error is otherwise lost; hand it back
            logger.info("Background task failed: %s", error)
            self.failed.emit(error)
        else:
            self.succeeded.emit(result)


class TaskRunner(QObject):
    """Starts BackgroundTasks, keeps them alive until done, and hands back their answers."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.callbacks: dict[BackgroundTask, tuple[Callable, Callable | None, QObject | None]] = {}

    def run(self, function: Callable[[], Any], onSuccess: Callable[[Any], None],
            onFailure: Callable[[Exception], None] | None = None,
            owner: QObject | None = None) -> BackgroundTask:
        task = BackgroundTask(function, parent=self)
        self.callbacks[task] = (onSuccess, onFailure, owner)
        task.succeeded.connect(self.onSucceeded)
        task.failed.connect(self.onFailed)
        task.finished.connect(self.onFinished)
        task.start()
        return task

    def callbackFor(self, which: int) -> Callable | None:
        entry = self.callbacks.get(self.sender())
        if entry is None:
            return None
        owner = entry[2]
        if owner is not None and not shiboken6.isValid(owner):
            return None  # its widget is gone; nobody is waiting for this any more
        return entry[which]

    def onSucceeded(self, result: object) -> None:
        callback = self.callbackFor(0)
        if callback is not None:
            callback(result)

    def onFailed(self, error: Exception) -> None:
        callback = self.callbackFor(1)
        if callback is not None:
            callback(error)

    def onFinished(self) -> None:
        task = self.sender()
        if isinstance(task, BackgroundTask):
            self.callbacks.pop(task, None)
            task.deleteLater()

    def isBusy(self) -> bool:
        return bool(self.callbacks)

    def shutDown(self, waitMilliseconds: int) -> None:
        """Wait for running tasks: a thread running into interpreter shutdown crashes it."""
        for task in list(self.callbacks):
            task.wait(waitMilliseconds)
