"""The splash screen, shown while the main window is imported and built.

Qt is ready quickly; most of the wait at start is importing the main window
(the views, and numpy for the image index) and building it, which reads the
saved search and starts counting the folders - longer from a cold disk. So the
splash goes up first and the window is imported afterwards: importing it at
module scope would spend the whole wait before `main` runs, and leave nothing
to show it with.

The splash is a frameless window of our own rather than Qt's QSplashScreen,
as in the NetScope and activeControlBeam&Plate apps, where it was chosen
because QSplashScreen was slow to appear.

Set the environment variable named by `appConfig.noSplashEnvVar` to 1 to
skip it, for screenshot tooling or anyone who finds it irritating.
"""

from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QIcon,
    QLinearGradient,
    QPainter,
    QPaintEvent,
    QPixmap,
)
from PySide6.QtWidgets import QApplication, QWidget

from imageSearchWorkbench import appConfig

# The icon's tile (tools/makeIcons.py), a shade darker, so white text reads on it.
backgroundTop = QColor("#D9692E")
backgroundBottom = QColor("#8F2F12")
titleColour = QColor("#FFFFFF")
subtleColour = QColor("#FFE4D2")

splashWidth, splashHeight = 680, 240
artworkSize = 112
artworkLeft = 28
cornerRadius = 16
textLeft = artworkLeft + artworkSize + 24
messageRoom = 40  # along the bottom, for the progress line
subtitleGap, versionGap, lineGap = 30, 32, 18  # baseline to baseline


def splashDisabled() -> bool:
    return os.environ.get(appConfig.noSplashEnvVar, "") == "1"


def titleFont() -> QFont:
    font = QFont()
    font.setPointSize(20)
    font.setWeight(QFont.Weight.Bold)
    return font


def subtitleFont() -> QFont:
    font = QFont()
    font.setPointSize(13)
    font.setWeight(QFont.Weight.DemiBold)
    return font


def smallFont() -> QFont:
    font = QFont()
    font.setPointSize(9)
    return font


def textBaselines() -> tuple[list[int], float]:
    """Where the four lines of text sit, and the middle of them all.

    The text and the icon are centred on one line, in the room above the
    progress message, measured in the fonts they are drawn in.
    """
    titleAscent = QFontMetrics(titleFont()).ascent()
    blockHeight = (titleAscent + subtitleGap + versionGap + lineGap
                   + QFontMetrics(smallFont()).descent())
    top = (splashHeight - messageRoom - blockHeight) / 2
    title = round(top + titleAscent)
    baselines = [title, title + subtitleGap, title + subtitleGap + versionGap,
                 title + subtitleGap + versionGap + lineGap]
    return baselines, top + blockHeight / 2


def artwork() -> QPixmap:
    """Drawn rather than loaded, so it needs no file beyond the icon."""
    pixmap = QPixmap(splashWidth, splashHeight)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    background = QLinearGradient(0, 0, 0, splashHeight)
    background.setColorAt(0.0, backgroundTop)
    background.setColorAt(1.0, backgroundBottom)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(background)
    painter.drawRoundedRect(0, 0, splashWidth, splashHeight, cornerRadius, cornerRadius)

    baselines, middle = textBaselines()
    if appConfig.iconFile.is_file():
        # QIcon, not QPixmap: a .ico holds several sizes and QPixmap picks a
        # small one, which then has to be scaled *up*. Placed by artworkSize,
        # not the pixmap's height: on a scaled display that counts device
        # pixels (168 at 150 %), which put the icon high.
        icon = QIcon(str(appConfig.iconFile)).pixmap(artworkSize, artworkSize)
        if not icon.isNull():
            painter.drawPixmap(artworkLeft, round(middle - artworkSize / 2), icon)

    painter.setPen(titleColour)
    painter.setFont(titleFont())
    painter.drawText(textLeft, baselines[0], appConfig.appName)
    painter.setFont(subtitleFont())
    painter.drawText(textLeft, baselines[1], appConfig.appTagline)

    painter.setPen(subtleColour)
    painter.setFont(smallFont())
    painter.drawText(textLeft, baselines[2], f"Version {appConfig.appVersion}")
    painter.drawText(textLeft, baselines[3], appConfig.copyrightHolder)
    painter.end()
    return pixmap


class SplashWindow(QWidget):
    """The artwork, centred on screen, with a line of progress along the bottom."""

    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            # Not decoration alone: this flag is also what makes the window
            # cheap to put up, and keeps it off the taskbar.
            | Qt.WindowType.SplashScreen,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setObjectName("splashWindow")
        self.pixmap = artwork()
        self.message = ""
        self.resize(splashWidth, splashHeight)
        self.centreOnScreen()

    def centreOnScreen(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is not None:
            self.move(screen.availableGeometry().center() - self.rect().center())

    def showMessage(self, message: str) -> None:
        self.message = message
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self.pixmap)
        if self.message:
            painter.setPen(subtleColour)
            painter.setFont(smallFont())
            painter.drawText(artworkLeft, splashHeight - 22, self.message)
        painter.end()


def makeSplash() -> SplashWindow | None:
    """The splash, already shown, or None if it is switched off."""
    if splashDisabled():
        return None
    splash = SplashWindow()
    splash.show()
    QApplication.processEvents()  # painted now, not after the imports that follow
    return splash


def report(splash: SplashWindow | None, message: str) -> None:
    """Say what is happening, and let Qt actually paint it."""
    if splash is None:
        return
    splash.showMessage(message)
    QApplication.processEvents()


def finish(splash: SplashWindow | None, window: QWidget | None) -> None:
    """Take the splash down as the window appears, not a moment before."""
    if splash is not None:
        splash.close()
        splash.deleteLater()
        if window is not None:
            window.raise_()
            window.activateWindow()
