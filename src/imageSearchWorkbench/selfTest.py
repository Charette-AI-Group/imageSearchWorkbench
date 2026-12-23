"""The packaged app checking itself: `ImageSearchWorkbench.exe --selftest report.txt`.

What packaging leaves out fails quietly, and late: a missing manual is an error
message on Help > User Manual, a missing format plugin is pictures that never
show, a missing AI library is a failure after a 352 MB download. So a build is
asked before anyone gets it, by the build scripts and by the GitHub workflow.

Each check does the thing rather than looking for the file: pictures are written
and read back, and the AI library runs a model, one small enough to be kept here.

The report goes to a file since a windowed program has nowhere to print, and
nothing is left to raise: an unhandled error opens a message box, and an
automatic build would wait on it for ever.
"""

from __future__ import annotations

import ssl
import sys
import tempfile
import traceback
from collections.abc import Callable
from pathlib import Path

import numpy as np
from PySide6.QtCore import QBuffer, QByteArray
from PySide6.QtGui import QColor, QImage, QImageReader
from PySide6.QtWidgets import QApplication

from imageSearchWorkbench import appConfig

# An ONNX model that adds its input, two numbers, to itself.
doublingModel = bytes.fromhex(
    "08083a3a0a0e0a01780a017812017922034164641206646f75626c65"
    "5a0f0a0178120a0a08080112040a020802620f0a0179120a0a080801"
    "12040a02080242040a00100d"
)
writtenFormats = ("jpg", "png", "tiff", "bmp", "webp")
readFormats = (*writtenFormats, "gif")


def checkIcon() -> str:
    if not appConfig.iconFile.is_file():
        raise FileNotFoundError(appConfig.iconFile)
    return str(appConfig.iconFile)


def checkManual() -> str:
    text = appConfig.manualPath.read_text(encoding="utf-8")
    return f"{appConfig.manualPath}, {len(text)} characters"


def checkPictures() -> str:
    readable = {bytes(name.data()).decode() for name in QImageReader.supportedImageFormats()}
    missing = [name for name in readFormats if name not in readable]
    if missing:
        raise RuntimeError(f"cannot read {', '.join(missing)}")
    picture = QImage(16, 16, QImage.Format.Format_RGB32)
    picture.fill(QColor("red"))
    for name in writtenFormats:
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QBuffer.OpenModeFlag.WriteOnly)
        if not picture.save(buffer, name.upper()) or QImage.fromData(data).size() != picture.size():
            raise RuntimeError(f"a {name} picture did not survive being saved and read")
    return ", ".join(readFormats)


def checkAiLibrary() -> str:
    from imageSearchWorkbench.services.imageIndex.embeddingModel import startSession

    with tempfile.TemporaryDirectory() as folder:
        modelPath = Path(folder) / "doubling.onnx"
        modelPath.write_bytes(doublingModel)
        answer = startSession(modelPath, 1).run(None, {"x": np.array([1, 2], np.float32)})[0]
    if answer.tolist() != [2.0, 4.0]:
        raise RuntimeError(f"the model answered {answer.tolist()}")
    import onnxruntime

    return f"onnxruntime {onnxruntime.__version__}"


def checkSecureDownloads() -> str:
    """The AI model comes over https, which needs the certificates Windows trusts."""
    trusted = ssl.create_default_context().cert_store_stats()["x509_ca"]
    if not trusted:
        raise RuntimeError("no trusted certificates")
    return f"{ssl.OPENSSL_VERSION}, {trusted} certificates"


def checkWindow() -> str:
    """Every part of the interface can be imported. None is built: that reads the settings."""
    from imageSearchWorkbench.ui.mainWindow import MainWindow

    return MainWindow.__name__


checks: dict[str, Callable[[], str]] = {
    "icon": checkIcon,
    "manual": checkManual,
    "pictures": checkPictures,
    "aiLibrary": checkAiLibrary,
    "secureDownloads": checkSecureDownloads,
    "window": checkWindow,
}


def runSelfTest(reportPath: str | None) -> int:
    """Run every check, write one line for each, and return 0 only if all passed."""
    lines = [
        f"version={appConfig.appVersion}",
        f"platform={sys.platform}",
        f"frozen={getattr(sys, 'frozen', False)}",
    ]
    failed: list[str] = []
    # Held: Qt finds its plugins through the application, and drops them with it.
    application = QApplication.instance() or QApplication(sys.argv[:1])  # noqa: F841
    for name, check in checks.items():
        try:
            lines.append(f"{name}=OK ({check()})")
        except Exception:  # whatever it was, it goes in the report
            failed.append(name)
            lines.append(f"{name}=FAILED\n{traceback.format_exc()}")
    lines.append(f"result={'FAILED: ' + ', '.join(failed) if failed else 'OK'}")
    if reportPath:
        try:
            Path(reportPath).write_text("\n".join(lines) + "\n", encoding="utf-8")
        except OSError:
            return 1
    return 1 if failed else 0
