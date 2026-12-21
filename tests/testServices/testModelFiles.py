"""Tests for fetching the AI model's files."""

from __future__ import annotations

import dataclasses
import hashlib

import pytest

from imageSearchWorkbench.models.imageIndex import ImageModel, ModelFile, TextModelFiles
from imageSearchWorkbench.services.imageIndex import modelFiles
from imageSearchWorkbench.services.imageIndex.modelFiles import ModelDownloadError, downloadFile


def published(tmp_path, content: bytes = b"model bytes " * 1000) -> ModelFile:
    source = tmp_path / "published" / "model.onnx"
    source.parent.mkdir()
    source.write_bytes(content)
    return ModelFile(source.as_uri(), "model.onnx", hashlib.sha256(content).hexdigest(),
                     len(content))


def testADownloadIsCheckedAndPutInPlace(tmp_path) -> None:
    file = published(tmp_path)
    target = tmp_path / "models" / "model.onnx"
    reported: list[tuple[int, int]] = []

    assert downloadFile(file, target, lambda done, total: reported.append((done, total)))

    assert target.read_bytes() == (tmp_path / "published" / "model.onnx").read_bytes()
    assert reported[-1] == (file.size, file.size)
    assert not target.with_name("model.onnx.part").exists()


def testAFileNotTheOneExpectedIsNotKept(tmp_path) -> None:
    file = published(tmp_path)
    tampered = ModelFile(file.url, file.fileName, "0" * 64, file.size)
    target = tmp_path / "models" / "model.onnx"

    with pytest.raises(ModelDownloadError, match="not the one expected"):
        downloadFile(tampered, target)

    assert not target.exists() and not target.with_name("model.onnx.part").exists()


def testAStoppedDownloadLeavesNothingBehind(tmp_path) -> None:
    file = published(tmp_path)
    target = tmp_path / "models" / "model.onnx"
    assert not downloadFile(file, target, shouldStop=lambda: True)
    assert not target.exists() and not target.with_name("model.onnx.part").exists()


def testAnAddressThatCannotBeReachedSaysSo(tmp_path) -> None:
    missing = ModelFile((tmp_path / "nowhere.onnx").as_uri(), "m.onnx", "0" * 64, 1)
    with pytest.raises(ModelDownloadError, match="could not be downloaded"):
        downloadFile(missing, tmp_path / "models" / "m.onnx")


def testTheModelIsInstalledOnlyAtItsFullSize() -> None:
    model = modelFiles.clipVitB32
    path = modelFiles.modelFilePath(model)
    assert not modelFiles.isInstalled(model)
    path.parent.mkdir(parents=True)
    path.write_bytes(b"short")
    assert not modelFiles.isInstalled(model)


def testTheModelIsPinnedToOneRevision() -> None:
    url = modelFiles.clipVitB32.imageFile.url
    assert modelFiles.clipRevision in url and "/main/" not in url


def testTheTextHalfIsPinnedToTheSameRevision() -> None:
    files = modelFiles.clipVitB32.text.files()
    assert [file.fileName for file in files] == ["text_model.onnx", "vocab.json", "merges.txt"]
    for file in files:
        assert modelFiles.clipRevision in file.url and "/main/" not in file.url
        assert len(file.sha256) == 64 and file.size > 0


def smallModel() -> ImageModel:
    """The model, with files small enough to put in place in a test."""
    def small(name: str) -> ModelFile:
        return ModelFile(f"https://example.invalid/{name}", name, "0" * 64, 5)
    return dataclasses.replace(
        modelFiles.clipVitB32, imageFile=small("vision.onnx"),
        text=TextModelFiles(small("text.onnx"), small("vocab.json"), small("merges.txt")))


def putInPlace(model: ImageModel, file: ModelFile, size: int | None = None) -> None:
    path = modelFiles.filePath(model, file)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * (file.size if size is None else size))


def testTheTextHalfIsInstalledOnlyWithAllItsFilesAtFullSize() -> None:
    model = smallModel()
    putInPlace(model, model.text.model)
    putInPlace(model, model.text.vocabulary)
    putInPlace(model, model.text.merges, size=2)
    assert not modelFiles.isTextInstalled(model)

    putInPlace(model, model.text.merges)
    assert modelFiles.isTextInstalled(model)
    assert not modelFiles.isInstalled(model)  # the image half is apart


def testOnlyTheFilesNotHereYetAreFetched() -> None:
    model = smallModel()
    assert modelFiles.missingFiles(model, withText=False) == [model.imageFile]
    assert modelFiles.missingFiles(model, withText=True) == [model.imageFile,
                                                             *model.text.files()]
    putInPlace(model, model.imageFile)
    putInPlace(model, model.text.vocabulary)
    assert modelFiles.missingFiles(model, withText=False) == []
    assert modelFiles.missingFiles(model, withText=True) == [model.text.model,
                                                             model.text.merges]
