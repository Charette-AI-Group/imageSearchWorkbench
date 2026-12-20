"""Running the model: prepared pictures in, one vector of length 1 per picture out.

onnxruntime runs the model on the CPU, on `indexThreads` of its cores, so a
core is left for the interface. It is imported only when a model is started,
so the app opens as fast without it.

Anything with an `embed` method of this shape can stand in for the model,
which is how the tests run the indexing job without downloading it.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

import numpy as np


class ImageEmbedder(Protocol):
    def embed(self, batch: np.ndarray) -> np.ndarray:
        """n x 3 x size x size float32 in; n x dimensions out, each row of length 1."""
        ...


def unitRows(vectors: np.ndarray) -> np.ndarray:
    """Each row scaled to length 1, so comparing two is a dot product."""
    lengths = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.maximum(lengths, 1e-12)


class OnnxImageEmbedder:
    def __init__(self, modelPath: Path, threads: int) -> None:
        import onnxruntime

        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        self.session = onnxruntime.InferenceSession(
            str(modelPath), options, providers=["CPUExecutionProvider"])
        self.inputName = self.session.get_inputs()[0].name
        outputs = [output.name for output in self.session.get_outputs()]
        # The vision model with its projection gives image_embeds, the vector
        # shared with the text model; other exports name their only output.
        self.outputName = "image_embeds" if "image_embeds" in outputs else outputs[0]

    def embed(self, batch: np.ndarray) -> np.ndarray:
        vectors = self.session.run([self.outputName], {self.inputName: batch})[0]
        return unitRows(np.asarray(vectors, dtype=np.float32))
