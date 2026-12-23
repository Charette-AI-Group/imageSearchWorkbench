r"""Take the website's screenshots: docs\img\.

    .venv\Scripts\python.exe tools\makeSiteImages.py

They are photographs of the real app, so they cannot drift from it: run this
again when what they show has changed. The app searches pictures drawn by
samplePictures.py, never anyone's own, with throwaway settings and a throwaway
image index. Describe It is run for real, so the AI model must be on this
computer (Index Images downloads it, in the app); it is only read.

The sample folders get a drive letter of their own while this runs, so the
screenshots show P:\Pictures rather than a temporary folder with a user's name
in it.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication, QWidget

projectRoot = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(projectRoot / "src"))

import samplePictures  # noqa: E402

from imageSearchWorkbench import appConfig  # noqa: E402
from imageSearchWorkbench.models.searchParameters import SearchKind  # noqa: E402
from imageSearchWorkbench.services import searchSummaryService, themeService  # noqa: E402
from imageSearchWorkbench.services.imageIndex import modelFiles  # noqa: E402
from imageSearchWorkbench.ui.mainWindow import MainWindow  # noqa: E402

imageDir = projectRoot / "docs" / "img"
description = "a red canoe on a lake at sunset"
waitSeconds = 60

# Folder, first number, and the scenes in it, each with the seed that draws it.
albums = (
    ("Holidays", 2041, ("mountain 1", "sailboat 1", "balloons 1", "canoe 1", "desert 1",
                        "lighthouse 1", "forest 1", "mountain 6", "canoe 5", "sailboat 4",
                        "balloons 3", "desert 2")),
    ("Family", 3107, ("cake 1", "city 1", "forest 4", "balloons 5")),
)
# Smaller copies of some of them, as a phone's backup keeps.
copied = ("Holidays/IMG_2044.jpg", "Holidays/IMG_2046.jpg", "Holidays/IMG_2042.jpg",
          "Family/IMG_3107.jpg", "Family/IMG_3108.jpg")


def drawAlbums(root: Path) -> None:
    for folder, number, pictures in albums:
        for offset, picture in enumerate(pictures):
            scene, seed = picture.split()
            samplePictures.save(samplePictures.draw(scene, int(seed)),
                                root / "Pictures" / folder / f"IMG_{number + offset}.jpg", 93)
    for name in copied:
        small = QImage(str(root / "Pictures" / name)).scaledToWidth(
            1024, Qt.TransformationMode.SmoothTransformation)
        samplePictures.save(small, root / "Pictures" / "Phone Backup" / Path(name).name, 78)
    original = QImage(str(root / "Pictures" / "Holidays" / "IMG_2046.jpg"))
    samplePictures.save(samplePictures.scannedPrint(original),
                        root / "Scans" / "Old print.jpg", 92)


class DriveLetter:
    """A free drive letter standing for a folder, given back afterwards."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.name = next(f"{letter}:" for letter in "PQRSTUVXYZ"
                         if not Path(f"{letter}:/").exists())

    def __enter__(self) -> Path:
        subprocess.run(["subst", self.name, str(self.folder)], check=True)
        return Path(f"{self.name}/")

    def __exit__(self, *_error: object) -> None:
        subprocess.run(["subst", self.name, "/D"], check=True)


def pump(seconds: float) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        QApplication.processEvents()
        time.sleep(0.01)


def waitFor(what: str, done: Callable[[], bool]) -> None:
    deadline = time.monotonic() + waitSeconds
    while not done():
        if time.monotonic() > deadline:
            raise TimeoutError(f"waited {waitSeconds} s for {what}")
        pump(0.05)
    pump(0.8)  # the pictures on screen, and the last of the messages


def saveShot(widget: QWidget, name: str) -> None:
    shot = widget.grab()
    # The number is WebP's quality; PNG, which loses nothing, takes its default.
    if not shot.save(str(imageDir / name), None, 92 if name.endswith(".webp") else -1):
        raise OSError(f"could not write {name}")
    print(f"docs/img/{name}: {shot.width()} x {shot.height()}")


class Photographer:
    def __init__(self, root: Path) -> None:
        self.pictures = root / "Pictures"
        self.scans = root / "Scans"
        self.window = MainWindow()
        self.form = self.window.searchParametersView
        self.results = self.window.searchResultsView
        self.lookFor = self.form.lookForSection
        self.window.show()
        self.window.move(-6000, 0)  # off the screen: nothing flashes on the desktop

    def choose(self, kind: SearchKind) -> None:
        self.window.tabWidget.setCurrentWidget(self.form)
        self.lookFor.byContentCheck.setChecked(True)
        self.lookFor.cards[kind].click()
        pump(0.5)

    def search(self) -> None:
        self.form.startSearchButton.click()
        waitFor("the search", lambda: not self.results.isSearching())
        print("  ", self.window.statusBar().currentMessage(), [
            f"{image.parent.name}/{image.name}" for image in self.results.found[:12]])

    def describeIt(self) -> None:
        self.window.resize(1000, 930)
        self.form.folderSection.addFolders([self.pictures / "Holidays", self.pictures / "Family"])
        self.lookFor.nameBox.nameEdit.setText("IMG_")
        self.choose(SearchKind.description)
        self.lookFor.descriptionPanel.queryEdit.setText(description)
        bar = self.lookFor.indexBar
        waitFor("the index's count", lambda: "16" in bar.coverageLabel.text())
        bar.indexButton.click()
        waitFor("the index", lambda: not bar.indexer.isBusy()
                and "All 16" in bar.coverageLabel.text())
        self.window.statusBar().showMessage(
            searchSummaryService.summarize(self.form.parameters(), 16))
        saveShot(self.window, "searchParametersTab.webp")
        self.window.resize(1000, 860)
        self.search()
        saveShot(self.window, "describeItResults.webp")
        strip = self.results.filmStrip
        menu = self.results.imageActions.menuAt(strip.visualItemRect(strip.item(0)).center())
        menu.popup(self.window.mapToGlobal(self.window.rect().center()))
        pump(0.4)
        saveShot(menu, "rightClickMenu.png")
        menu.close()

    def duplicates(self) -> None:
        self.form.folderSection.addFolders([self.pictures / "Phone Backup"])
        self.choose(SearchKind.duplicates)
        self.window.resize(820, 980)
        self.search()
        saveShot(self.window, "duplicatesResults.webp")

    def likeAnImage(self) -> None:
        self.choose(SearchKind.similarTo)
        self.lookFor.similarityPanel.setPicture(self.scans / "Old print.jpg")
        self.window.resize(1000, 930)
        pump(0.5)
        saveShot(self.lookFor, "likeAnImage.webp")
        self.window.resize(1000, 860)
        self.search()
        saveShot(self.window, "originalFound.webp")
        QImage(str(self.scans / "Old print.jpg")).scaledToWidth(
            720, Qt.TransformationMode.SmoothTransformation).save(
            str(imageDir / "oldPrint.jpg"), "JPG", 88)


def main() -> int:
    if not (modelFiles.isInstalled(modelFiles.defaultImageModel)
            and modelFiles.isTextInstalled(modelFiles.defaultImageModel)):
        print("The AI model is not on this computer. In the app, choose Describe It and press "
              "Index Images once to download it.")
        return 1
    application = QApplication(sys.argv)  # noqa: F841 - kept alive
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        folder = Path(temporary)
        appConfig.settingsFile = folder / "settings.ini"
        appConfig.legacySettingsFiles = []
        appConfig.imageIndexDir = folder / "imageIndex"
        themeService.applyTheme(themeService.lightTheme)
        imageDir.mkdir(parents=True, exist_ok=True)
        QImage(str(appConfig.resourcesDir / "imageSearchWorkbench.png")).scaledToWidth(
            256, Qt.TransformationMode.SmoothTransformation).save(str(imageDir / "icon.png"))
        samples = folder / "samples"
        drawAlbums(samples)
        with DriveLetter(samples) as root:
            photographer = Photographer(root)
            photographer.describeIt()
            photographer.duplicates()
            photographer.likeAnImage()
            photographer.window.close()
            pump(0.5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
