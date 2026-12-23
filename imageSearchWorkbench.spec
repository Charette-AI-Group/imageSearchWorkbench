# PyInstaller build configuration for Image Search Workbench - Windows only.
#
#     python -m PyInstaller imageSearchWorkbench.spec --noconfirm
#         -> dist/ImageSearchWorkbench.exe (one file, the portable copy)
#
# With IMAGE_SEARCH_WORKBENCH_ONEDIR=1 in the environment it builds a folder bundle:
#
#         -> dist/ImageSearchWorkbench/ImageSearchWorkbench.exe
#
# That is what the Windows installer packages (tools/buildInstaller.py). A
# one-file build unpacks itself to a temp folder on every launch, which is a
# fair price for a download you hand somebody, and the wrong one for an
# application they installed.
#
# The AI model is not in either: the app downloads it when it is first needed.

import os
from pathlib import PurePath

appIcon = "src/imageSearchWorkbench/resources/imageSearchWorkbench.ico"

oneDir = os.environ.get("IMAGE_SEARCH_WORKBENCH_ONEDIR") == "1"

# Qt ships far more than this app uses.
excludedModules = [
    "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuick3D",
    "PySide6.QtQuickWidgets", "PySide6.Qt3DCore", "PySide6.Qt3DRender",
    "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets", "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets", "PySide6.QtWebChannel", "PySide6.QtSql",
    "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtPdf",
    "PySide6.QtPdfWidgets", "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets",
    "PySide6.QtSerialPort", "PySide6.QtBluetooth", "PySide6.QtPositioning",
    "PySide6.QtSensors", "PySide6.QtDesigner", "PySide6.QtHelp",
    "PySide6.QtUiTools", "PySide6.QtSvgWidgets",
    "PyQt5", "PyQt6", "PySide2",
    "tkinter", "unittest", "doctest",
]

a = Analysis(
    ["src/imageSearchWorkbench/main.py"],
    pathex=["src"],
    binaries=[],
    # Where appConfig looks for them: the resources beside the package's own
    # modules, the manual under the bundle's root.
    datas=[
        ("src/imageSearchWorkbench/resources", "imageSearchWorkbench/resources"),
        ("docs/manual", "docs/manual"),
    ],
    # Imported only when an AI model is started, inside a function.
    hiddenimports=["onnxruntime"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludedModules,
    noarchive=False,
)

# What PyInstaller brings along and this app never loads, a third of the whole.
# With QtGui: a software OpenGL renderer, the on-screen keyboard (which needs
# Qt Quick, QML and Qt Network), PDF pages as pictures, other ways to draw a
# window than the ordinary Windows one, and Qt's own messages in other languages.
# With onnxruntime: a second copy of it, for programs that are not in Python;
# the module Python loads, onnxruntime_pybind11_state.pyd, has it all built in.
unusedFiles = {
    "opengl32sw.dll", "qtvirtualkeyboardplugin.dll", "Qt6VirtualKeyboard.dll",
    "Qt6Quick.dll", "Qt6Qml.dll", "Qt6QmlMeta.dll", "Qt6QmlModels.dll",
    "Qt6QmlWorkerScript.dll", "Qt6OpenGL.dll", "Qt6Network.dll",
    "qpdf.dll", "Qt6Pdf.dll", "qdirect2d.dll", "qminimal.dll", "onnxruntime.dll",
}


def isUsed(entry):
    path = PurePath(entry[0])
    return path.name not in unusedFiles and "translations" not in path.parts


a.binaries = [entry for entry in a.binaries if isUsed(entry)]
a.datas = [entry for entry in a.datas if isUsed(entry)]

pyz = PYZ(a.pure)

exeArguments = {
    "name": "ImageSearchWorkbench",
    "debug": False,
    "bootloader_ignore_signals": False,
    "strip": False,
    "upx": False,
    "upx_exclude": [],
    "console": False,
    "icon": appIcon,
    "disable_windowed_traceback": False,
    "argv_emulation": False,
    "target_arch": None,
    "codesign_identity": None,
    "entitlements_file": None,
}

if oneDir:
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, **exeArguments)
    bundleTarget = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=False,
        upx_exclude=[],
        name="ImageSearchWorkbench",
    )
else:
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], runtime_tmpdir=None, **exeArguments)
    bundleTarget = exe
