"""Tests for fetching the AI model's files."""

from __future__ import annotations

import hashlib

import pytest

from imageSearchWorkbench.models.imageIndex import ModelFile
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
