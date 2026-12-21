"""A box for a picture's path that also takes a picture dropped from File Explorer."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QMimeData
from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent
from PySide6.QtWidgets import QLineEdit

from imageSearchWorkbench.services.droppedFiles import pictureAmong


def droppedPicture(mimeData: QMimeData) -> Path | None:
    """The one picture file a drag carries, or None."""
    if not mimeData.hasUrls():
        return None
    return pictureAmong([Path(url.toLocalFile()) for url in mimeData.urls() if url.isLocalFile()])


class ImagePathEdit(QLineEdit):
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if droppedPicture(event.mimeData()) is not None:
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        if droppedPicture(event.mimeData()) is not None:
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        picture = droppedPicture(event.mimeData())
        if picture is None:
            super().dropEvent(event)
            return
        self.setText(str(picture))  # the whole path, in place of what was there
        event.acceptProposedAction()
