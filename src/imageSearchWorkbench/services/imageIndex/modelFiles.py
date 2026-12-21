"""The AI model's files: which, where they are kept, and fetching them once.

The model is not shipped with the app; it is downloaded the first time it is
needed, after the user agrees, and used offline from then on. The address
names one fixed revision of the files, and the download is checked against
that revision's size and SHA-256, so what runs is exactly what was published.
A download is written beside its final name and only renamed into place once
checked, so a stopped or failed one never looks installed.
"""

from __future__ import annotations

import hashlib
import logging
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.imageIndex import ImageModel, ModelFile, TextModelFiles

logger = logging.getLogger(__name__)

clipRepository = "Xenova/clip-vit-base-patch32"
clipRevision = "6b7c523703ae26e39be4b03774966f8571c7f523"


def clipFile(name: str) -> str:
    return f"https://huggingface.co/{clipRepository}/resolve/{clipRevision}/{name}"


# OpenAI's CLIP ViT-B/32 (MIT licence), as exported to ONNX: the image half, and
# the text half Describe It adds. The text half is the full-precision one: the
# quantized one, a quarter of the size, agreed with it on the best of 1,190
# family photos for only half of 20 descriptions.
clipVitB32 = ImageModel(
    id="clip-vit-b32",
    name="CLIP ViT-B/32",
    source="huggingface.co",
    imageFile=ModelFile(
        url=clipFile("onnx/vision_model.onnx"),
        fileName="vision_model.onnx",
        sha256="fd6e1402a588279d1723c7534d4bcba5bc0b14b47dfab0e46f8c47b8270d7d40",
        size=351_685_709,
    ),
    inputSize=224,
    mean=(0.48145466, 0.4578275, 0.40821073),
    std=(0.26862954, 0.26130258, 0.27577711),
    text=TextModelFiles(
        model=ModelFile(
            url=clipFile("onnx/text_model.onnx"),
            fileName="text_model.onnx",
            sha256="3f6571f5bad13a97c469c1622e1cfc4d9aef78b79fdbfcff804ca357bfada8cc",
            size=254_058_553,
        ),
        vocabulary=ModelFile(
            url=clipFile("vocab.json"),
            fileName="vocab.json",
            sha256="5047b556ce86ccaf6aa22b3ffccfc52d391ea4accdab9c2f2407da5b742d4363",
            size=862_328,
        ),
        merges=ModelFile(
            url=clipFile("merges.txt"),
            fileName="merges.txt",
            sha256="9fd691f7c8039210e0fced15865466c65820d09b63988b0174bfe25de299051a",
            size=524_619,
        ),
    ),
)
defaultImageModel = clipVitB32

chunkBytes = 1 << 20
userAgent = "ImageSearchWorkbench"  # a generic client name, nothing about the user


class ModelDownloadError(Exception):
    """The model could not be fetched; the message says why, in words."""


def filePath(model: ImageModel, file: ModelFile) -> Path:
    return appConfig.modelsDir / model.id / file.fileName


def modelFilePath(model: ImageModel) -> Path:
    return filePath(model, model.imageFile)


def isFileInstalled(model: ImageModel, file: ModelFile) -> bool:
    """Whether the file is in place, at its full size (it was checked on download)."""
    try:
        return filePath(model, file).stat().st_size == file.size
    except OSError:
        return False


def isInstalled(model: ImageModel) -> bool:
    """Whether the image half is in place: indexing needs nothing more."""
    return isFileInstalled(model, model.imageFile)


def isTextInstalled(model: ImageModel) -> bool:
    """Whether the text half is in place, for Describe It."""
    return model.text is not None and all(
        isFileInstalled(model, file) for file in model.text.files())


def missingFiles(model: ImageModel, withText: bool) -> list[ModelFile]:
    """The files still to fetch: the image half's, and the text half's if `withText`."""
    missing = [] if isInstalled(model) else [model.imageFile]
    if withText and model.text is not None:
        missing.extend(file for file in model.text.files() if not isFileInstalled(model, file))
    return missing


def megabytes(size: int) -> str:
    return f"{size / 1_000_000:,.0f} MB"


def downloadFile(file: ModelFile, target: Path,
                 onProgress: Callable[[int, int], None] = lambda done, total: None,
                 shouldStop: Callable[[], bool] = lambda: False) -> bool:
    """Fetch `file` to `target`, checked; False if stopped. Raises ModelDownloadError."""
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    digest = hashlib.sha256()
    done = 0
    request = urllib.request.Request(file.url, headers={"User-Agent": userAgent})
    try:
        with urllib.request.urlopen(
                request, timeout=appConfig.modelDownloadTimeoutSeconds) as response, \
                partial.open("wb") as written:
            while chunk := response.read(chunkBytes):
                if shouldStop():
                    break
                written.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                onProgress(done, file.size)
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        partial.unlink(missing_ok=True)
        raise ModelDownloadError(describeDownloadError(error)) from error
    if shouldStop():
        partial.unlink(missing_ok=True)
        return False
    if done != file.size or digest.hexdigest() != file.sha256:
        partial.unlink(missing_ok=True)
        raise ModelDownloadError(
            f"The file downloaded is not the one expected ({megabytes(done)} received, "
            f"{megabytes(file.size)} expected), so it was not kept. Try again later; if it "
            "happens again, the file may have been changed where it is published.")
    partial.replace(target)
    return True


def describeDownloadError(error: Exception) -> str:
    reason = getattr(error, "reason", None) or error
    if isinstance(error, urllib.error.HTTPError):
        return (f"The server answered {error.code} ({error.reason}). "
                "Try again later.")
    return (f"The model could not be downloaded: {reason}. Check the internet connection, "
            "then try again.")
