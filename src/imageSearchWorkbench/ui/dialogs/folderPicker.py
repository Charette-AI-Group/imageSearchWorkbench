"""Pick one folder or several: Ctrl-click picks several, Shift-click a run of them.

On Windows this is the system's own folder dialog, asked to allow several
folders. Qt's native dialog only ever returns one folder, so the system dialog
is opened directly through COM. Elsewhere, or if the system dialog cannot be
made, Qt's own dialog stands in with the same Ctrl and Shift selection.
"""

from __future__ import annotations

import ctypes
import logging
import sys
import uuid
from pathlib import Path

from PySide6.QtWidgets import QAbstractItemView, QDialog, QFileDialog, QWidget

logger = logging.getLogger(__name__)

# IFileDialog options (shobjidl.h).
fosPickFolders = 0x20
fosForceFileSystem = 0x40
fosAllowMultiSelect = 0x200
fosPathMustExist = 0x800
sigdnFileSysPath = 0x80058000
errorCancelled = 0x800704C7  # HRESULT_FROM_WIN32(ERROR_CANCELLED): the user closed it
clsctxInprocServer = 1
coinitApartmentThreaded = 2

# Places in the COM method tables (IUnknown, IModalWindow, IFileDialog, IFileOpenDialog,
# IShellItemArray, IShellItem): the order they are declared in shobjidl.h.
release, show = 2, 3
setOptions, getOptions, setFolder, setTitle, getResults = 9, 10, 12, 17, 27
arrayCount, arrayItemAt = 7, 8
itemDisplayName = 5


class Guid(ctypes.Structure):
    _fields_ = [("data1", ctypes.c_uint32), ("data2", ctypes.c_uint16),
                ("data3", ctypes.c_uint16), ("data4", ctypes.c_ubyte * 8)]

    @classmethod
    def parse(cls, text: str) -> Guid:
        guid = cls()
        ctypes.memmove(ctypes.byref(guid), uuid.UUID(text).bytes_le, ctypes.sizeof(guid))
        return guid


def chooseFolders(parent: QWidget | None, title: str, start: Path | None) -> list[Path]:
    """Ask for one or more folders, opening at `start`; empty when cancelled."""
    if sys.platform == "win32":
        try:
            return chooseWithWindows(windowHandle(parent), title, start)
        except OSError as error:
            logger.warning("The Windows folder dialog failed, using Qt's: %s", error)
    return chooseWithQt(parent, title, start)


def windowHandle(parent: QWidget | None) -> int:
    return int(parent.window().winId()) if parent is not None else 0


# ------------------------------------------------------------------ Qt --


def makeQtFolderDialog(parent: QWidget | None, title: str, start: Path | None) -> QFileDialog:
    """Qt's own folder dialog, with Ctrl and Shift picking several folders."""
    dialog = QFileDialog(parent, title, str(start or ""))
    dialog.setFileMode(QFileDialog.FileMode.Directory)
    dialog.setOption(QFileDialog.Option.ShowDirsOnly, True)
    dialog.setOption(QFileDialog.Option.DontUseNativeDialog, True)
    for name in ("listView", "treeView"):  # the folder's contents, in either view mode
        view = dialog.findChild(QAbstractItemView, name)
        if view is not None:
            view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
    return dialog


def chooseWithQt(parent: QWidget | None, title: str, start: Path | None) -> list[Path]:
    dialog = makeQtFolderDialog(parent, title, start)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return []
    return [Path(chosen) for chosen in dialog.selectedFiles()]


# ------------------------------------------------------------- Windows --


def method(pointer: ctypes.c_void_p, index: int, *argtypes, restype=ctypes.HRESULT):
    """The COM method at `index` of the object's method table, bound to the object.

    A failing HRESULT raises OSError, carrying the code in `winerror`.
    """
    table = ctypes.cast(pointer, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    function = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)(table[index])
    return lambda *args: function(pointer, *args)


def releaseObject(pointer: ctypes.c_void_p) -> None:
    if pointer:
        method(pointer, release, restype=ctypes.c_ulong)()


def chooseWithWindows(owner: int, title: str, start: Path | None) -> list[Path]:
    ole32 = ctypes.WinDLL("ole32")
    ole32.CoInitializeEx.restype = ctypes.c_long
    ole32.CoCreateInstance.restype = ctypes.HRESULT
    # The GUI thread already has COM from Qt; this only balances the count.
    initialized = ole32.CoInitializeEx(None, coinitApartmentThreaded) >= 0
    dialog = ctypes.c_void_p()
    try:
        ole32.CoCreateInstance(
            ctypes.byref(Guid.parse("DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7")), None,
            clsctxInprocServer,
            ctypes.byref(Guid.parse("D57C7288-D4AD-4768-BE02-9D969532D960")),
            ctypes.byref(dialog))
        prepare(dialog, title, start)
        try:
            method(dialog, show, ctypes.c_void_p)(owner or None)
        except OSError as error:
            if (error.winerror or 0) & 0xFFFFFFFF == errorCancelled:
                return []
            raise
        return chosenFolders(dialog)
    finally:
        releaseObject(dialog)
        if initialized:
            ole32.CoUninitialize()


def prepare(dialog: ctypes.c_void_p, title: str, start: Path | None) -> None:
    options = ctypes.c_uint32()
    method(dialog, getOptions, ctypes.POINTER(ctypes.c_uint32))(ctypes.byref(options))
    method(dialog, setOptions, ctypes.c_uint32)(
        options.value | fosPickFolders | fosAllowMultiSelect | fosForceFileSystem
        | fosPathMustExist)
    method(dialog, setTitle, ctypes.c_wchar_p)(title)
    if start is not None:
        try:
            folder = shellItem(start)
        except OSError:
            return  # gone since: the dialog opens where it last was
        try:
            method(dialog, setFolder, ctypes.c_void_p)(folder)
        finally:
            releaseObject(folder)


def shellItem(path: Path) -> ctypes.c_void_p:
    shell32 = ctypes.WinDLL("shell32")
    shell32.SHCreateItemFromParsingName.restype = ctypes.HRESULT
    item = ctypes.c_void_p()
    shell32.SHCreateItemFromParsingName(
        ctypes.c_wchar_p(str(path)), None,
        ctypes.byref(Guid.parse("43826D1E-E718-42EE-BC55-A1E261C37BFE")), ctypes.byref(item))
    return item


def chosenFolders(dialog: ctypes.c_void_p) -> list[Path]:
    results = ctypes.c_void_p()
    method(dialog, getResults, ctypes.POINTER(ctypes.c_void_p))(ctypes.byref(results))
    try:
        count = ctypes.c_uint32()
        method(results, arrayCount, ctypes.POINTER(ctypes.c_uint32))(ctypes.byref(count))
        folders = []
        for index in range(count.value):
            item = ctypes.c_void_p()
            method(results, arrayItemAt, ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p))(
                index, ctypes.byref(item))
            try:
                folders.append(Path(displayPath(item)))
            finally:
                releaseObject(item)
        return folders
    finally:
        releaseObject(results)


def displayPath(item: ctypes.c_void_p) -> str:
    name = ctypes.c_void_p()
    method(item, itemDisplayName, ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p))(
        sigdnFileSysPath, ctypes.byref(name))
    try:
        return ctypes.wstring_at(name.value)
    finally:
        ctypes.windll.ole32.CoTaskMemFree(name)
