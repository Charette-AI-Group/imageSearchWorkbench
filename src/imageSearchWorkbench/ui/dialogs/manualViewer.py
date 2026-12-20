"""The user manual, shown by the app, at the top or at a section.

The copy on this disk is Markdown. The program Windows opens .md files with
may show it as raw markup, and cannot be sent to a heading, so the app shows
the manual itself: from Help > User Manual at the top, and from a Details
link beside a control scrolled so that section's heading is at the top.
Links inside the manual to another section scroll there; links to anywhere
else open in the browser.

One window, kept: asking again brings it forward at the new section.

Pages are read here, not glanced at, so the text is larger than the app's
labels and the lines a little apart. Smaller Text and Larger Text (or Ctrl
with + and -, or with the mouse wheel) change its size, keeping the reader's
place, and the size chosen is remembered.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QPoint, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QAction,
    QDesktopServices,
    QFont,
    QGuiApplication,
    QKeySequence,
    QTextBlockFormat,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.services import manualSections, manualTextSize

viewerTitle = "User Manual"
viewerSize = (900, 780)  # at most; less on a smaller screen
screenShare = 0.9  # of the screen's free room, at most
pageMargin = 16  # px around the text
lineSpacingPercent = 125  # of the font's height, from one line to the next
barTextSize = 11  # points, for the size buttons: a reader who needs them must read them
codeScale = 1.2  # a lone symbol in code, such as * or ;, a little larger than the text
symbolLength = 2  # code this short is a symbol; longer code reads well as it is


class ManualViewer(QDialog):
    def __init__(self, manualPath: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{viewerTitle} - {appConfig.appName}")
        self.resize(*fittedSize())
        self.manualPath = manualPath
        self.textSize = 0  # points; set below
        self.browser = QTextBrowser()
        self.browser.setObjectName("manualBrowser")
        self.browser.setOpenLinks(False)
        self.browser.anchorClicked.connect(self.onLinkClicked)
        # Ctrl and the wheel: QTextBrowser would zoom by itself, past the
        # symbols' emphasis and without remembering.
        self.browser.viewport().installEventFilter(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.buildSizeBar())
        layout.addWidget(self.browser, 1)
        self.setTextSize(manualTextSize.loadTextSize(), remember=False)
        self.load()

    def buildSizeBar(self) -> QWidget:
        """Text Size, then Smaller Text, Larger Text and Normal Size, at the top right."""
        self.smallerAction = self.sizeAction(
            "Smaller Text", QKeySequence.StandardKey.ZoomOut, "Ctrl+Minus", -1)
        self.largerAction = self.sizeAction(
            "Larger Text", QKeySequence.StandardKey.ZoomIn, "Ctrl+Plus", 1)
        self.normalAction = QAction("Normal Size", self)
        self.normalAction.setShortcut(QKeySequence("Ctrl+0"))
        self.normalAction.setToolTip(
            f"Text at its usual size, {appConfig.manualTextSize} points (Ctrl+0)")
        self.normalAction.triggered.connect(
            lambda: self.setTextSize(appConfig.manualTextSize))
        self.addAction(self.normalAction)

        bar = QWidget()
        bar.setObjectName("manualSizeBar")
        barFont = QFont(bar.font())
        barFont.setPointSize(barTextSize)
        bar.setFont(barFont)
        row = QHBoxLayout(bar)
        row.setContentsMargins(pageMargin, 8, pageMargin, 8)
        row.addStretch()
        row.addWidget(QLabel("Text Size:"))
        self.sizeButtons: list[QPushButton] = []
        for action in (self.smallerAction, self.largerAction, self.normalAction):
            button = QPushButton(action.text())
            button.setToolTip(action.toolTip())
            # The page keeps the keys: in a dialog Enter presses the focused
            # button, and the arrows and Page Down should scroll the text.
            button.setAutoDefault(False)
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            button.clicked.connect(action.trigger)
            row.addWidget(button)
            self.sizeButtons.append(button)
        self.smallerButton, self.largerButton, self.normalButton = self.sizeButtons
        return bar

    def sizeAction(self, text: str, key: QKeySequence.StandardKey, keyName: str,
                   steps: int) -> QAction:
        action = QAction(text, self)
        action.setShortcut(QKeySequence(key))
        action.setToolTip(f"{text} ({keyName}, or Ctrl and the mouse wheel)")
        action.triggered.connect(lambda: self.setTextSize(
            manualTextSize.stepped(self.textSize, steps)))
        self.addAction(action)
        return action

    def setTextSize(self, size: int, remember: bool = True) -> None:
        """Text at `size` points, kept in range; the reader stays where they were."""
        size = manualTextSize.clamped(size)
        if size == self.textSize:
            return
        topBlock = self.topBlock()
        self.textSize = size
        # The symbols before the font: an edit after it leaves the scroll range
        # the smaller text's, too short to reach the reader's place.
        self.emphasiseCode()
        font = QFont(self.browser.font())
        font.setPointSize(size)
        self.browser.setFont(font)  # the document's text; headings keep their proportion
        if topBlock is not None:
            self.scrollToBlock(topBlock)
        smallest, largest = appConfig.manualTextSizeRange
        self.smallerButton.setEnabled(size > smallest)
        self.largerButton.setEnabled(size < largest)
        self.normalButton.setEnabled(size != appConfig.manualTextSize)
        if remember:
            manualTextSize.saveTextSize(size)

    def topBlock(self):
        """The block at the top of the view, or None at the very top."""
        if self.browser.verticalScrollBar().value() == 0:
            return None
        return self.browser.cursorForPosition(QPoint(pageMargin, 0)).block()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (event.type() == QEvent.Type.Wheel and isinstance(event, QWheelEvent)
                and event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            turned = event.angleDelta().y()
            if turned:
                self.setTextSize(manualTextSize.stepped(self.textSize, 1 if turned > 0 else -1))
            return True
        return super().eventFilter(watched, event)

    def load(self) -> None:
        """Read the manual; raises OSError if it cannot be read."""
        text = self.manualPath.read_text(encoding="utf-8")
        document = self.browser.document()
        document.setBaseUrl(QUrl.fromLocalFile(str(self.manualPath.parent) + "/"))
        document.setMarkdown(text, QTextDocument.MarkdownFeature.MarkdownDialectGitHub)
        document.setDocumentMargin(pageMargin)
        self.spaceLines()
        self.emphasiseCode()
        # Loaded into the document, the cursor is left at the end, where showing scrolls to.
        self.browser.moveCursor(QTextCursor.MoveOperation.Start)

    def spaceLines(self) -> None:
        """Every line a little apart from the next, which long reading needs."""
        spacing = QTextBlockFormat()
        spacing.setLineHeight(lineSpacingPercent,
                              QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        cursor = QTextCursor(self.browser.document())
        cursor.select(QTextCursor.SelectionType.Document)
        cursor.mergeBlockFormat(spacing)

    def emphasiseCode(self) -> None:
        """Symbols in code bold and a little larger, as the keys under File Name Contains.

        Qt draws Markdown's code in a fixed-pitch font smaller than the text,
        where a lone * or ; is easy to miss. Longer code reads well as it is,
        and would shout in the middle of a sentence.
        """
        emphasis = QTextCharFormat()
        emphasis.setFontWeight(QFont.Weight.Bold)
        emphasis.setFontPointSize(self.textSize * codeScale)
        block = self.browser.document().begin()
        while block.isValid():
            iterator = block.begin()
            while not iterator.atEnd():
                fragment = iterator.fragment()
                if (fragment.isValid() and fragment.charFormat().fontFixedPitch()
                        and len(fragment.text().strip()) <= symbolLength):
                    cursor = QTextCursor(self.browser.document())
                    cursor.setPosition(fragment.position())
                    cursor.setPosition(fragment.position() + fragment.length(),
                                       QTextCursor.MoveMode.KeepAnchor)
                    cursor.mergeCharFormat(emphasis)
                iterator += 1
            block = block.next()

    def showSection(self, section: str) -> None:
        """Bring the manual forward with `section`'s heading at the top; "" for the top."""
        self.show()
        self.raise_()
        self.activateWindow()
        self.browser.setFocus()
        # Laid out at the window's width only once shown, so scroll after that.
        QTimer.singleShot(0, lambda: self.scrollToSection(section))

    def scrollToSection(self, section: str) -> bool:
        if not section:
            self.browser.moveCursor(QTextCursor.MoveOperation.Start)
            self.browser.verticalScrollBar().setValue(0)
            return True
        block = self.headingBlock(section)
        if block is None:
            return False
        self.browser.setTextCursor(QTextCursor(block))
        self.scrollToBlock(block)
        return True

    def scrollToBlock(self, block) -> None:
        document = self.browser.document()
        # All of it laid out first. Qt lays a changed document out a part at a
        # time, and until it reaches the end the scroll range can be too short
        # for a place further down; the view stopped a section back.
        document.documentLayout().documentSize()
        top = document.documentLayout().blockBoundingRect(block).top()
        # Right at the heading, which keeps its own space above it; text that ends
        # just before it would show in any more. A heading at the very top keeps
        # the page's margin, as when the manual opens.
        self.browser.verticalScrollBar().setValue(
            int(top) if top > document.documentMargin() else 0)

    def headingBlock(self, section: str):
        """The document's heading block named `section`, or None."""
        block = self.browser.document().begin()
        while block.isValid():
            if (block.blockFormat().headingLevel()
                    and manualSections.sectionOf(block.text()) == section):
                return block
            block = block.next()
        return None

    def onLinkClicked(self, url: QUrl) -> None:
        if url.hasFragment() and (not url.path() or url.isRelative()
                                  and url.path() == self.manualPath.name):
            self.scrollToSection(url.fragment())
        else:
            QDesktopServices.openUrl(self.browser.document().baseUrl().resolved(url))


def fittedSize() -> tuple[int, int]:
    """`viewerSize`, or less where the screen has less room."""
    width, height = viewerSize
    screen = QGuiApplication.primaryScreen()
    if screen is not None:
        room = screen.availableGeometry()
        width = min(width, int(room.width() * screenShare))
        height = min(height, int(room.height() * screenShare))
    return width, height
