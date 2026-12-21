"""Running the model: prepared pictures in, one vector of length 1 per picture out.

onnxruntime runs the model on the CPU, on `indexThreads` of its cores, so a
core is left for the interface. It is imported only when a model is started,
so the app opens as fast without it.

The text half does the same for words (Describe It): a description in, one
vector of length 1 out, pointing the way the vectors of pictures showing it
point.

Anything with an `embed` method of these shapes can stand in for the model,
which is how the tests run the indexing job and the searches without
downloading it.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol

import numpy as np

from imageSearchWorkbench.services.imageIndex.clipTokenizer import ClipTokenizer

if TYPE_CHECKING:
    import onnxruntime


class ImageEmbedder(Protocol):
    def embed(self, batch: np.ndarray) -> np.ndarray:
        """n x 3 x size x size float32 in; n x dimensions out, each row of length 1."""
        ...


class TextEmbedder(Protocol):
    def embed(self, text: str) -> np.ndarray:
        """A description in; its vector out, of the pictures' dimensions and of length 1."""
        ...


def unitRows(vectors: np.ndarray) -> np.ndarray:
    """Each row scaled to length 1, so comparing two is a dot product."""
    lengths = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.maximum(lengths, 1e-12)


def startSession(modelPath: Path, threads: int) -> onnxruntime.InferenceSession:
    import onnxruntime

    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = threads
    options.inter_op_num_threads = 1
    return onnxruntime.InferenceSession(str(modelPath), options,
                                        providers=["CPUExecutionProvider"])


class OnnxImageEmbedder:
    def __init__(self, modelPath: Path, threads: int) -> None:
        self.session = startSession(modelPath, threads)
        self.inputName = self.session.get_inputs()[0].name
        outputs = [output.name for output in self.session.get_outputs()]
        # The vision model with its projection gives image_embeds, the vector
        # shared with the text model; other exports name their only output.
        self.outputName = "image_embeds" if "image_embeds" in outputs else outputs[0]

    def embed(self, batch: np.ndarray) -> np.ndarray:
        vectors = self.session.run([self.outputName], {self.inputName: batch})[0]
        return unitRows(np.asarray(vectors, dtype=np.float32))


class OnnxTextEmbedder:
    def __init__(self, modelPath: Path, tokenizer: ClipTokenizer, threads: int) -> None:
        self.session = startSession(modelPath, threads)
        self.tokenizer = tokenizer
        self.inputName = self.session.get_inputs()[0].name
        outputs = [output.name for output in self.session.get_outputs()]
        # The text model with its projection gives text_embeds, in the pictures' space.
        self.outputName = "text_embeds" if "text_embeds" in outputs else outputs[0]

    def embed(self, text: str) -> np.ndarray:
        # One description, unpadded: the model reads up to its end marker.
        ids = np.array([self.tokenizer.encode(text)], dtype=np.int64)
        vector = self.session.run([self.outputName], {self.inputName: ids})[0]
        return unitRows(np.asarray(vector, dtype=np.float32))[0]
