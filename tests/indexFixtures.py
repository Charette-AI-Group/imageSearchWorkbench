"""A stand-in for the AI model, and pictures to describe, for the image index tests."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtGui import QColor, QImage

from imageSearchWorkbench.services.imageIndex.embeddingModel import unitRows


class ColourEmbedder:
    """Describes each prepared square by its average colour: alike colours, alike vectors."""

    def __init__(self) -> None:
        self.batches = 0

    def embed(self, batch: np.ndarray) -> np.ndarray:
        self.batches += 1
        means = batch.mean(axis=(2, 3))  # n x 3
        return unitRows(np.concatenate([means, np.ones((len(batch), 1))], axis=1))


def makePicture(path: Path, colour: str, size: tuple[int, int] = (64, 48)) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    image = QImage(*size, QImage.Format.Format_RGB32)
    image.fill(QColor(colour))
    assert image.save(str(path)), path
    return path
