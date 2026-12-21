"""The image index in plain data: the model that describes images, and how far it got.

An image's description is a list of vectors - one for the whole picture and
one for each tile of it - that an AI model gives for what the picture shows.
Pictures showing alike things get vectors pointing alike ways, so comparing
vectors compares pictures without reading them again.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


@dataclass(frozen=True)
class ModelFile:
    """A file of a model, fetched once and checked against its known size and hash."""

    url: str
    fileName: str
    sha256: str
    size: int  # bytes


@dataclass(frozen=True)
class TextModelFiles:
    """The model's text half, for Describe It: words in, a vector in the pictures' space."""

    model: ModelFile
    vocabulary: ModelFile  # the tokenizer's pieces and their ids
    merges: ModelFile  # the tokenizer's merges, in order

    def files(self) -> tuple[ModelFile, ...]:
        return (self.model, self.vocabulary, self.merges)


@dataclass(frozen=True)
class ImageModel:
    """A model that turns a picture into a vector, and how pictures are prepared for it."""

    id: str  # names its folder of files and its index; change it and the index starts over
    name: str
    source: str  # where it comes from, in words for the download question
    imageFile: ModelFile
    inputSize: int  # px, the square it takes
    mean: tuple[float, float, float]  # per RGB channel, after scaling to 0..1
    std: tuple[float, float, float]
    text: TextModelFiles | None = None  # fetched only once Describe It needs it


@dataclass(frozen=True)
class FileStamp:
    """An image file as found: a changed time or size means it must be described again."""

    path: Path
    modified: float  # seconds since the epoch
    size: int  # bytes


@dataclass(frozen=True)
class IndexCoverage:
    """How many of the images in some folders are described."""

    total: int
    described: int
    unreadable: int  # could not be read as pictures, and are not tried again until changed


class IndexPhase(StrEnum):
    downloading = "downloading"  # fetching the model; done and total are bytes
    listing = "listing"  # finding the images in the folders
    loading = "loading"  # starting the model
    describing = "describing"
    finished = "finished"  # every image there was is described, or unreadable
    stopped = "stopped"


@dataclass(frozen=True)
class IndexProgress:
    phase: IndexPhase
    total: int = 0
    done: int = 0  # described, this run or before, or unreadable
    describedNow: int = 0  # described by this run
    unreadable: int = 0
    perSecond: float | None = None  # images described per second, once known
    secondsLeft: float | None = None
    seconds: float = 0.0  # since the run started
