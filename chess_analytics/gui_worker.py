"""The following module runs one expensive request outside the GUI thread."""

from collections.abc import Callable
from PySide6.QtCore import QObject, Signal, Slot


class OperationWorker(QObject):
    """Execute a callable and return either its result or a readable failure."""

    succeeded = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(self, operation: Callable):
        """Store the request without accessing any GUI widgets.

        :param operation: Zero-argument operation to run in the worker thread.
        """
        super().__init__()
        self.operation = operation

    @Slot()
    def run(self) -> None:
        """Execute the operation and always signal that the worker has finished."""
        try:
            self.succeeded.emit(self.operation())
        except Exception as exc:
            # The following boundary prevents a worker failure from terminating the GUI.
            self.failed.emit(f'{type(exc).__name__}: {exc}')
        finally:
            self.finished.emit()
