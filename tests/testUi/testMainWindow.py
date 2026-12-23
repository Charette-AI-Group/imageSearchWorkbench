"""Smoke tests for the main window."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from searchFixtures import makeImages

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.searchParameters import SearchKind
from imageSearchWorkbench.services import themeService, windowStateService
from imageSearchWorkbench.ui.mainWindow import MainWindow


def testMainWindowOpens(qtbot) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    mainWindow.show()

    assert mainWindow.isVisible()
    assert mainWindow.windowTitle() == "Image Search Workbench"
    # The Search Parameters tab, shown, says what the search needs first.
    assert mainWindow.statusBar().currentMessage() == "Add at least one search folder."


def testTheMainTabsAreSearchParametersThenSearchResults(qtbot) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)

    tabs = mainWindow.tabWidget
    assert mainWindow.centralWidget() is tabs
    assert [tabs.tabText(i) for i in range(tabs.count())] == [
        "Search Parameters", "Search Results",
    ]
    assert tabs.currentWidget() is mainWindow.searchParametersView
    assert tabs.property("topLevelTabs") is True  # the open tab is highlighted


def testAStartedSearchBringsTheResultsTabForwardWithItsImages(qtbot, tmp_path) -> None:
    makeImages(tmp_path, "a.png", "b.png")
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    mainWindow.searchParametersView.folderSection.addFolders([tmp_path])

    mainWindow.searchParametersView.startSearchButton.click()

    results = mainWindow.searchResultsView
    assert mainWindow.tabWidget.currentWidget() is results
    assert str(tmp_path) in results.summaryLabel.text()
    qtbot.waitUntil(lambda: results.filmStrip.count() == 2, timeout=5000)
    assert mainWindow.statusBar().currentMessage() == "Found 2 images."


def testAnIncompleteSearchStaysOnItsTabAndSaysWhy(qtbot) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)

    mainWindow.searchParametersView.startSearchButton.click()

    assert mainWindow.tabWidget.currentWidget() is mainWindow.searchParametersView
    assert "search folder" in mainWindow.statusBar().currentMessage()


def testMenuBarStructure(qtbot) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)

    menuTitles = [action.text() for action in mainWindow.menuBar().actions()]
    assert menuTitles == ["&File", "&Help"]

    # Exit alone, with no separator left above it.
    assert [a.text() for a in mainWindow.fileMenu.actions()] == ["E&xit"]

    helpItems = [a.text() for a in mainWindow.helpMenu.actions() if not a.isSeparator()]
    assert helpItems == ["&Theme", "User &Manual...", "App &Website", "&About"]


def testThemeMenuOffersSystemLightDark(qtbot) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)

    labels = [a.text() for a in mainWindow.themeMenu.actions()]
    assert labels == ["Use &System Theme", "&Light", "&Dark"]
    assert all(a.isCheckable() for a in mainWindow.themeMenu.actions())
    assert mainWindow.themeGroup.isExclusive()
    # Following Windows is the default.
    assert mainWindow.themeActions[themeService.systemTheme].isChecked()


def testChoosingDarkAppliesAndRemembersIt(qtbot, observableColorScheme) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)

    mainWindow.themeActions[themeService.darkTheme].trigger()

    # The window's own job: remember the choice and say so.
    assert themeService.loadTheme() == themeService.darkTheme
    assert "Dark theme applied" in mainWindow.statusBar().currentMessage()
    # Whether Qt then paints dark is only observable on some platforms.
    if observableColorScheme:
        assert themeService.currentColorScheme() == Qt.ColorScheme.Dark


def testSavedThemeIsRestoredOnNextLaunch(qtbot) -> None:
    first = MainWindow()
    qtbot.addWidget(first)
    first.themeActions[themeService.lightTheme].trigger()

    reopened = MainWindow()
    qtbot.addWidget(reopened)

    assert reopened.themeActions[themeService.lightTheme].isChecked()


def testExitClosesTheWindow(qtbot) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    mainWindow.show()

    mainWindow.exitAction.trigger()

    assert not mainWindow.isVisible()


def testAboutOpensTheDialogAndReportsADonation(qtbot, monkeypatch) -> None:
    """The About text itself is covered in testAboutDialog."""
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    monkeypatch.setattr(
        "imageSearchWorkbench.ui.mainWindow.showAbout", lambda parent: True
    )

    mainWindow.onHelpAbout()

    assert "donation page" in mainWindow.statusBar().currentMessage()


def openedUrls(monkeypatch) -> list[str]:
    """Collect what the app asked the desktop to open, and say it worked."""
    opened: list[str] = []
    monkeypatch.setattr(
        "imageSearchWorkbench.ui.mainWindow.QDesktopServices.openUrl",
        lambda url: opened.append(url.toString()) or True,
    )
    return opened


def testTheWebsiteOpensInTheBrowser(qtbot, monkeypatch) -> None:
    opened = openedUrls(monkeypatch)
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)

    mainWindow.websiteAction.trigger()

    assert opened == [appConfig.websiteUrl]
    assert "website is opening" in mainWindow.statusBar().currentMessage()


def testAWebsiteThatCannotBeOpenedIsNamedInADialog(qtbot, monkeypatch) -> None:
    """So its address can still be copied into a browser by hand."""
    monkeypatch.setattr("imageSearchWorkbench.ui.mainWindow.QDesktopServices.openUrl",
                        lambda url: False)
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    shown: list[tuple[str, str]] = []
    monkeypatch.setattr(mainWindow, "showError", lambda title, text: shown.append((title, text)))

    mainWindow.websiteAction.trigger()

    assert len(shown) == 1 and appConfig.websiteUrl in shown[0][1]
    assert "opening" not in mainWindow.statusBar().currentMessage()


def testManualHasTheStandardHelpShortcut(qtbot) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)

    assert mainWindow.manualAction.shortcut() == QKeySequence.StandardKey.HelpContents


def testTheStubManualShipsWithTheTemplate() -> None:
    """Without it the menu item would fail the first time anybody clicked it."""
    assert appConfig.manualPath.exists()
    assert appConfig.manualPath.read_text(encoding="utf-8").strip()


def testNothingIsPublishedUntilTheAuthorSaysSo() -> None:
    """A new app has no manual online, so the default must not pretend it has."""
    assert appConfig.manualUrl == ""


def testTheLocalCopyIsShownByTheAppWhenNothingIsPublished(qtbot, monkeypatch) -> None:
    """Not handed to Windows, whose program for .md files may show the raw markup."""
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    opened = openedUrls(monkeypatch)

    mainWindow.openManual(publishedIsReachable=False)

    assert opened == []
    viewer = mainWindow.manualViewer
    assert viewer is not None and viewer.isVisible()
    assert viewer.manualPath == appConfig.manualPath
    assert "manual is open" in mainWindow.statusBar().currentMessage()
    viewer.close()


def testHelpUserManualOpensAtTheTopEvenAfterASection(qtbot, monkeypatch) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    openedUrls(monkeypatch)
    mainWindow.manualSection = "file-name-contains"
    mainWindow.openManual(publishedIsReachable=False)
    viewer = mainWindow.manualViewer
    qtbot.waitUntil(lambda: viewer.browser.verticalScrollBar().value() > 0, timeout=3000)

    mainWindow.manualSection = ""  # as onHelpManual sets it
    mainWindow.openManual(publishedIsReachable=False)

    qtbot.waitUntil(lambda: viewer.browser.verticalScrollBar().value() == 0, timeout=3000)
    assert mainWindow.manualViewer is viewer  # one window, brought forward again
    viewer.close()


def testThePublishedCopyWinsWhenItAnswers(qtbot, monkeypatch) -> None:
    """Set manualUrl and the behaviour switches, with no other change."""
    monkeypatch.setattr(appConfig, "manualUrl", "https://example.invalid/manual")
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    opened = openedUrls(monkeypatch)

    mainWindow.openManual(publishedIsReachable=True)

    assert opened == ["https://example.invalid/manual"]
    assert "browser" in mainWindow.statusBar().currentMessage()


def testAMissingManualLeavesTheReaderAnAddress(qtbot, monkeypatch, tmp_path) -> None:
    """Nothing opened, so the path has to be readable somewhere."""
    monkeypatch.setattr(appConfig, "manualPath", tmp_path / "gone.md")
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    openedUrls(monkeypatch)
    shown: list[str] = []
    monkeypatch.setattr(
        "imageSearchWorkbench.ui.mainWindow.QMessageBox.information",
        lambda parent, title, text: shown.append(text),
    )

    mainWindow.openManual(publishedIsReachable=False)

    assert shown and "gone.md" in shown[0]
    assert "nothing published" in shown[0]


def testTheCheckRunsOffTheInterfaceThread(qtbot, monkeypatch) -> None:
    """A network probe can hang until its timeout; the window must not."""
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    openedUrls(monkeypatch)

    with qtbot.waitSignal(mainWindow.manualAction.changed, timeout=5000):
        mainWindow.onHelpManual()
    # Disabled while the probe is in flight, so it cannot be started twice.
    assert not mainWindow.manualAction.isEnabled()

    assert mainWindow.manualWorker is not None
    mainWindow.manualWorker.wait(5000)
    qtbot.waitUntil(lambda: mainWindow.manualWorker is None, timeout=5000)
    assert mainWindow.manualAction.isEnabled()


def testTheWindowSavesItsGeometryOnCloseAndRestoresItNextTime(qtbot, monkeypatch) -> None:
    """Placing it is Qt's job - restoreGeometry fits it to the screens there are - so
    this checks the hand-off."""
    first = MainWindow()
    qtbot.addWidget(first)
    first.show()
    first.close()
    saved = windowStateService.loadGeometry()
    assert saved is not None and not saved.isEmpty()
    restored: list = []
    monkeypatch.setattr(MainWindow, "restoreGeometry",
                        lambda self, state: restored.append(state) or True)

    second = MainWindow()
    qtbot.addWidget(second)

    assert restored == [saved]


def testAMovedAndResizedWindowReopensWhereItWasLeft(qtbot) -> None:
    first = MainWindow()
    qtbot.addWidget(first)
    first.show()
    # Small enough for a 1024 x 768 screen, as GitHub's machines have: a window
    # that does not fit is moved and cut to size when it reopens, and rightly so.
    first.setGeometry(120, 60, 860, 600)
    qtbot.wait(20)
    expected = first.geometry()
    first.close()

    second = MainWindow()
    qtbot.addWidget(second)
    second.show()

    assert second.geometry() == expected


def testTheFirstRunUsesTheDefaultSize(qtbot, monkeypatch) -> None:
    """Nothing saved yet, so nothing to restore: the configured size."""
    restored: list = []
    monkeypatch.setattr(MainWindow, "restoreGeometry",
                        lambda self, state: restored.append(state) or True)

    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)

    assert restored == []
    assert mainWindow.size().toTuple() == (
        appConfig.defaultWindowWidth, appConfig.defaultWindowHeight
    )


def testTheSavedFoldersAreCheckedWhenTheAppOpens(qtbot, tmp_path) -> None:
    gone = tmp_path / "unplugged"
    first = MainWindow()
    qtbot.addWidget(first)
    first.searchParametersView.folderSection.addFolders([tmp_path, gone])
    first.close()

    reopened = MainWindow()
    qtbot.addWidget(reopened)
    section = reopened.searchParametersView.folderSection

    assert section.folders() == [tmp_path, gone]  # kept: the drive may come back
    qtbot.waitUntil(lambda: section.missingFolders() == [gone], timeout=5000)
    assert "no longer exists" in reopened.statusBar().currentMessage()


def testClosingKeepsTheSearchFormForNextTime(qtbot, tmp_path) -> None:
    first = MainWindow()
    qtbot.addWidget(first)
    first.searchParametersView.narrowSection.cameraMakeEdit.setText("Fujifilm")
    first.close()

    reopened = MainWindow()
    qtbot.addWidget(reopened)

    assert reopened.searchParametersView.parameters().filters.cameraMake == "Fujifilm"


def testClearingTheSearchFoldersClearsTheirResults(qtbot, tmp_path) -> None:
    makeImages(tmp_path, "a.png", "b.png")
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    parameters = mainWindow.searchParametersView
    parameters.folderSection.addFolders([tmp_path])
    parameters.startSearchButton.click()
    results = mainWindow.searchResultsView
    qtbot.waitUntil(lambda: results.filmStrip.count() == 2, timeout=5000)

    parameters.folderSection.clearFoldersButton.click()

    assert results.filmStrip.count() == 0
    assert "search folders were cleared" in results.summaryLabel.text()
    assert mainWindow.statusBar().currentMessage() == (
        "Search folders cleared, and the search results with them.")
    mainWindow.searchResultsView.shutDown(5000)
    parameters.shutDown(5000)


def testRemovingASearchFolderTakesItsImagesOffTheResults(qtbot, tmp_path) -> None:
    kept = makeImages(tmp_path / "A", "a.png")
    makeImages(tmp_path / "B", "b.png")
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    parameters = mainWindow.searchParametersView
    section = parameters.folderSection
    section.addFolders([tmp_path / "A", tmp_path / "B"])
    parameters.startSearchButton.click()
    results = mainWindow.searchResultsView
    qtbot.waitUntil(lambda: results.filmStrip.count() == 2, timeout=5000)

    section.folderList.item(1).setSelected(True)  # B
    section.removeFolderButton.click()

    assert results.filmStrip.images() == kept
    results.shutDown(5000)
    parameters.shutDown(5000)


def testF1InTheManualTakesItBackToTheTop(qtbot, monkeypatch) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    openedUrls(monkeypatch)
    mainWindow.manualSection = "file-name-contains"
    mainWindow.openManual(publishedIsReachable=False)
    viewer = mainWindow.manualViewer
    qtbot.waitUntil(lambda: viewer.browser.verticalScrollBar().value() > 0, timeout=3000)

    assert mainWindow.manualAction in viewer.actions()
    with qtbot.waitSignal(mainWindow.manualAction.triggered, timeout=3000):
        qtbot.keyClick(viewer.browser, Qt.Key.Key_F1)

    qtbot.waitUntil(lambda: mainWindow.manualWorker is None, timeout=5000)
    qtbot.waitUntil(lambda: viewer.browser.verticalScrollBar().value() == 0, timeout=3000)
    viewer.close()


def testFindCopiesOfAnImageFoundSearchesForItAtOnce(qtbot, tmp_path) -> None:
    a, _ = makeImages(tmp_path, "a.png", "b.png")
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    parametersView, results = mainWindow.searchParametersView, mainWindow.searchResultsView
    parametersView.folderSection.addFolders([tmp_path])

    results.findCopiesRequested.emit(a)

    assert parametersView.lookForSection.kind() == SearchKind.similarTo
    assert mainWindow.tabWidget.currentWidget() is results
    qtbot.waitUntil(lambda: not results.isSearching(), timeout=5000)
    # Plain blue pictures of one size: b is a copy of a, which itself is left out.
    assert results.filmStrip.images() == [tmp_path / "b.png"]
