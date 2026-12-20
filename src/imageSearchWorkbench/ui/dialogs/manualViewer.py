"""The user manual, shown by the app, at the top or at a section.

The copy on this disk is Markdown. The program Windows opens .md files with
may show it as raw markup, and cannot be sent to a heading, so the app shows
the manual itself: from Help > User Manual at the top, and from a Details
link beside a control scrolled so that section's heading is at the top.
Links inside the manual to another section scroll there; links to anywhere
else open in the browser.

One window, kept: asking again brings it forward at the new section.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QFont, QTextCharFormat, QTextCursor, QTextDocument
from PySide6.QtWidgets import QDialog, QTextBrowser, QVBoxLayout, QWidget

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.services import manualSections

viewerTitle = "User Manual"
viewerSize = (820, 720)
pageMargin = 16  # px around the text
codeScale = 1.2  # a lone symbol in code, such as * or ;, a little larger than the text
symbolLength = 2  # code this short is a symbol; longer code reads well as it is


class ManualViewer(QDialog):
    def __init__(self, manualPath: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{viewerTitle} - {appConfig.appName}")
        self.resize(*viewerSize)
        self.manualPath = manualPath
        self.browser = QTextBrowser()
        self.browser.setObjectName("manualBrowser")
        self.browser.setOpenLinks(False)
        self.browser.anchorClicked.connect(self.onLinkClicked)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.browser)
        self.load()

    def load(self) -> None:
        """Read the manual; raises OSError if it cannot be read."""
        text = self.manualPath.read_text(encoding="utf-8")
        document = self.browser.document()
        document.setBaseUrl(QUrl.fromLocalFile(str(self.manualPath.parent) + "/"))
        document.setMarkdown(text, QTextDocument.MarkdownFeature.MarkdownDialectGitHub)
        document.setDocumentMargin(pageMargin)
        self.emphasiseCode()
        # Loaded into the document, the cursor is left at the end, where showing scrolls to.
        self.browser.moveCursor(QTextCursor.MoveOperation.Start)

    def emphasiseCode(self) -> None:
        """Symbols in code bold and a little larger, as the keys under File Name Contains.

        Qt draws Markdown's code in a fixed-pitch font smaller than the text,
        where a lone * or ; is easy to miss. Longer code reads well as it is,
        and would shout in the middle of a sentence.
        """
        emphasis = QTextCharFormat()
        emphasis.setFontWeight(QFont.Weight.Bold)
        emphasis.setFontPointSize(self.browser.font().pointSizeF() * codeScale)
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
        document = self.browser.document()
        top = document.documentLayout().blockBoundingRect(block).top()
        # Right at the heading, which keeps its own space above it; text that ends
        # just before it would show in any more. A heading at the very top keeps
        # the page's margin, as when the manual opens.
        self.browser.verticalScrollBar().setValue(
            int(top) if top > document.documentMargin() else 0)
        return True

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
