"""Tests for the manual shown by the app, opened at a section."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QFontInfo, QKeySequence, QWheelEvent
from PySide6.QtWidgets import QApplication

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.ui.dialogs.manualViewer import (
    ManualViewer,
    codeScale,
    lineSpacingPercent,
    pageMargin,
)
from imageSearchWorkbench.ui.mainWindow import MainWindow
from imageSearchWorkbench.ui.searchParameters.fileNameBox import manualSection


def manualWithSections(tmp_path) -> ManualViewer:
    path = tmp_path / "README.md"
    filler = "\n\n".join(f"Paragraph {number} of filler text." for number in range(80))
    path.write_text(f"# Manual\n\n{filler}\n\n## Far Down\n\nHere. [Back up](#manual)\n\n"
                    f"{filler}\n", encoding="utf-8")
    return ManualViewer(path)


def testTheViewerOpensWithTheSectionsHeadingAtTheTop(qtbot, tmp_path) -> None:
    viewer = manualWithSections(tmp_path)
    qtbot.addWidget(viewer)
    viewer.showSection("far-down")
    qtbot.waitUntil(lambda: viewer.browser.verticalScrollBar().value() > 0, timeout=3000)

    cursor = viewer.browser.cursorForPosition(QPoint(pageMargin + 4, 4))
    assert cursor.block().text() == "Far Down"
    assert cursor.block().previous().text() == "Paragraph 79 of filler text."
    above = viewer.browser.document().documentLayout().blockBoundingRect(cursor.block().previous())
    assert above.bottom() <= viewer.browser.verticalScrollBar().value() + 1  # none of it shows


def testALinkToAnotherSectionScrollsThere(qtbot, tmp_path) -> None:
    viewer = manualWithSections(tmp_path)
    qtbot.addWidget(viewer)
    viewer.show()
    viewer.scrollToSection("far-down")

    viewer.onLinkClicked(QUrl("#manual"))

    assert viewer.browser.verticalScrollBar().value() == 0


def testAnUnknownSectionLeavesTheManualAtTheTop(qtbot, tmp_path) -> None:
    viewer = manualWithSections(tmp_path)
    qtbot.addWidget(viewer)
    viewer.show()
    assert not viewer.scrollToSection("nowhere")
    assert viewer.browser.verticalScrollBar().value() == 0


def testTheRealManualOpensAtFileNameContains(qtbot) -> None:
    viewer = ManualViewer(appConfig.manualPath)
    qtbot.addWidget(viewer)
    viewer.show()
    assert viewer.scrollToSection(manualSection)
    assert viewer.browser.textCursor().block().text() == "File Name Contains"


def testDetailsOpensTheManualAtFileNameContains(qtbot, monkeypatch) -> None:
    """Details, under the box, through the tab and the window, with nothing published."""
    window = MainWindow()
    qtbot.addWidget(window)
    opened: list[str] = []
    monkeypatch.setattr("imageSearchWorkbench.ui.mainWindow.QDesktopServices.openUrl",
                        lambda url: opened.append(url.toString()) or True)
    box = window.searchParametersView.lookForSection.nameBox

    box.detailsLink.linkActivated.emit(f"#{manualSection}")
    qtbot.waitUntil(lambda: window.manualViewer is not None, timeout=5000)

    assert window.manualSection == manualSection and opened == []
    assert window.manualViewer.isVisible()
    qtbot.waitUntil(lambda: window.manualViewer.browser.textCursor().block().text()
                    == "File Name Contains", timeout=3000)
    window.manualViewer.close()


def testDetailsOpensThePublishedManualAtTheSectionWhenThereIsOne(qtbot, monkeypatch) -> None:
    monkeypatch.setattr(appConfig, "manualUrl", "https://example.invalid/manual")
    window = MainWindow()
    qtbot.addWidget(window)
    opened: list[str] = []
    monkeypatch.setattr("imageSearchWorkbench.ui.mainWindow.QDesktopServices.openUrl",
                        lambda url: opened.append(url.toString()) or True)
    window.manualSection = manualSection

    window.openManual(publishedIsReachable=True)

    assert opened == [f"https://example.invalid/manual#{manualSection}"]
    assert window.manualViewer is None


def testSymbolsInCodeAreBoldAndLargerButLongerCodeIsNot(qtbot, tmp_path) -> None:
    path = tmp_path / "README.md"
    path.write_text("Type `;` between names, as in `100 jpg, 5 tif`.\n", encoding="utf-8")
    viewer = ManualViewer(path)
    qtbot.addWidget(viewer)
    block = viewer.browser.document().begin()
    formats = {}
    iterator = block.begin()
    while not iterator.atEnd():
        fragment = iterator.fragment()
        formats[fragment.text()] = fragment.charFormat()
        iterator += 1
    assert formats[";"].fontWeight() > formats["Type "].fontWeight()
    assert formats[";"].fontPointSize() > viewer.browser.font().pointSizeF()
    assert formats["100 jpg, 5 tif"].fontWeight() == formats["Type "].fontWeight()


def textPointSize(viewer: ManualViewer) -> float:
    """The size the manual's ordinary text is drawn at."""
    block = viewer.browser.document().begin()
    while not block.text() or block.blockFormat().headingLevel():
        block = block.next()
    return QFontInfo(block.begin().fragment().charFormat().font()).pointSizeF()


def testTheTextIsLargerThanTheAppsAndTheLinesApart(qtbot, tmp_path) -> None:
    viewer = manualWithSections(tmp_path)
    qtbot.addWidget(viewer)
    assert viewer.textSize == appConfig.manualTextSize
    assert textPointSize(viewer) >= viewer.font().pointSizeF() + 3
    assert viewer.browser.document().begin().blockFormat().lineHeight() == lineSpacingPercent


def testLargerAndSmallerTextChangeTheSizeAndItIsRemembered(qtbot, tmp_path) -> None:
    viewer = manualWithSections(tmp_path)
    qtbot.addWidget(viewer)
    start = viewer.textSize

    viewer.largerButton.click()
    viewer.largerButton.click()
    assert viewer.textSize == start + 2 and textPointSize(viewer) > start + 1
    viewer.smallerButton.click()
    assert viewer.textSize == start + 1

    again = manualWithSections(tmp_path)  # opened another time
    qtbot.addWidget(again)
    assert again.textSize == start + 1
    again.normalButton.click()
    assert again.textSize == appConfig.manualTextSize
    assert not again.normalButton.isEnabled()


def testTheButtonsStopAtTheEndsOfTheRange(qtbot, tmp_path) -> None:
    viewer = manualWithSections(tmp_path)
    qtbot.addWidget(viewer)
    smallest, largest = appConfig.manualTextSizeRange
    viewer.setTextSize(largest)
    assert not viewer.largerButton.isEnabled() and viewer.smallerButton.isEnabled()
    viewer.setTextSize(smallest)
    assert not viewer.smallerButton.isEnabled() and viewer.largerButton.isEnabled()


def testTheKeysAndTheWheelChangeTheSizeToo(qtbot, tmp_path) -> None:
    viewer = manualWithSections(tmp_path)
    qtbot.addWidget(viewer)
    viewer.show()
    start = viewer.textSize
    assert viewer.largerAction.shortcuts() and viewer.smallerAction.shortcuts()
    assert viewer.normalAction.shortcut() == QKeySequence("Ctrl+0")

    centre = QPointF(viewer.browser.viewport().rect().center())
    for turn in (120, 120, -120):
        wheel = QWheelEvent(centre, viewer.browser.viewport().mapToGlobal(centre), QPoint(),
                            QPoint(0, turn), Qt.MouseButton.NoButton,
                            Qt.KeyboardModifier.ControlModifier, Qt.ScrollPhase.NoScrollPhase,
                            False)
        QApplication.sendEvent(viewer.browser.viewport(), wheel)
    assert viewer.textSize == start + 1


def testChangingTheSizeKeepsTheReadersPlace(qtbot, tmp_path) -> None:
    viewer = manualWithSections(tmp_path)
    qtbot.addWidget(viewer)
    viewer.show()
    assert viewer.scrollToSection("far-down")

    viewer.setTextSize(viewer.textSize + 6)

    cursor = viewer.browser.cursorForPosition(QPoint(pageMargin + 4, 4))
    assert cursor.block().text() == "Far Down"


def testSymbolsInCodeFollowTheTextSize(qtbot, tmp_path) -> None:
    path = tmp_path / "README.md"
    path.write_text("Type `;` between names.\n", encoding="utf-8")
    viewer = ManualViewer(path)
    qtbot.addWidget(viewer)
    viewer.setTextSize(20)
    block = viewer.browser.document().begin()
    iterator = block.begin()
    while iterator.fragment().text() != ";":
        iterator += 1
    assert iterator.fragment().charFormat().fontPointSize() == 20 * codeScale


def testLargerTextInTheRealManualKeepsTheSectionAtTheTop(qtbot) -> None:
    """It jumped back a section: the scroll range was still the smaller text's."""
    viewer = ManualViewer(appConfig.manualPath)
    qtbot.addWidget(viewer)
    viewer.show()
    qtbot.waitExposed(viewer)  # laid out at its width, as the app scrolls only then

    def topText() -> str:
        return viewer.browser.cursorForPosition(QPoint(pageMargin + 4, 4)).block().text()

    assert viewer.scrollToSection("file-name-contains")
    assert topText() == "File Name Contains"
    for _ in range(3):
        viewer.largerButton.click()
        assert topText() == "File Name Contains"


def testThePageKeepsTheKeysSoEnterDoesNotShrinkTheText(qtbot, tmp_path) -> None:
    viewer = manualWithSections(tmp_path)
    qtbot.addWidget(viewer)
    viewer.showSection("")
    qtbot.waitExposed(viewer)
    start = viewer.textSize

    assert viewer.focusWidget() is viewer.browser
    for button in viewer.sizeButtons:
        assert not button.autoDefault()
        assert button.focusPolicy() == Qt.FocusPolicy.TabFocus  # reached by Tab, not clicks
    qtbot.keyClick(viewer.browser, Qt.Key.Key_Return)
    qtbot.keyClick(viewer, Qt.Key.Key_Return)
    assert viewer.textSize == start


def testTheSizeButtonsAreLargerThanTheAppsLabels(qtbot, tmp_path) -> None:
    viewer = manualWithSections(tmp_path)
    qtbot.addWidget(viewer)
    assert viewer.largerButton.font().pointSizeF() > viewer.font().pointSizeF()
