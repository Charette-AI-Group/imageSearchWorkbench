"""Tests for the manual shown by the app, opened at a section."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QUrl

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.ui.dialogs.manualViewer import ManualViewer, pageMargin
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
