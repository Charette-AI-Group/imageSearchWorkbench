"""Main application window."""

from __future__ import annotations

from functools import partial

from PySide6.QtCore import QUrl
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QCloseEvent,
    QDesktopServices,
    QKeySequence,
)
from PySide6.QtWidgets import QMainWindow, QMessageBox

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.searchParameters import SearchParameters
from imageSearchWorkbench.services import manualSections, themeService, windowStateService
from imageSearchWorkbench.services.manualWorker import ManualWorker
from imageSearchWorkbench.services.statusText import joinStatus
from imageSearchWorkbench.ui.dialogs.aboutDialog import showAbout
from imageSearchWorkbench.ui.dialogs.errorDialog import showError
from imageSearchWorkbench.ui.dialogs.manualViewer import ManualViewer
from imageSearchWorkbench.ui.searchParameters.searchParametersView import SearchParametersView
from imageSearchWorkbench.ui.searchResults.searchResultsView import SearchResultsView
from imageSearchWorkbench.ui.widgets.fullWidthTabWidget import FullWidthTabWidget
from imageSearchWorkbench.ui.widgets.reportingView import ReportingView


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(appConfig.windowTitle)
        # The first-run size; after that, wherever it was when last closed.
        self.resize(appConfig.defaultWindowWidth, appConfig.defaultWindowHeight)
        savedGeometry = windowStateService.loadGeometry()
        if savedGeometry is not None:
            self.restoreGeometry(savedGeometry)
        self.manualWorker: ManualWorker | None = None
        self.manualSection = ""  # where the manual being looked for opens; "" at the top
        self.manualViewer: ManualViewer | None = None

        self.buildMenuBar()
        self.buildTabs()
        self.showStatus("Ready")
        # Saved folders can vanish between sessions; the check reports when it is done.
        self.searchParametersView.checkFolders()

    def buildTabs(self) -> None:
        self.tabWidget = FullWidthTabWidget()
        self.tabWidget.setObjectName("mainTabWidget")
        self.searchParametersView = SearchParametersView()
        self.searchResultsView = SearchResultsView()
        for view in (self.searchParametersView, self.searchResultsView):
            self.connectView(view)
            self.tabWidget.addTab(view, view.tabTitle)
        self.searchParametersView.searchRequested.connect(self.onSearchRequested)
        # Results belong to the folders searched: removing one takes its images off.
        self.searchParametersView.searchFoldersChanged.connect(
            self.searchResultsView.keepFolders)
        # Results belong to the search that found them: they go once the form asks for
        # something else, and Search Again, in their place, searches as it is set now.
        self.searchParametersView.parametersChanged.connect(self.onFormChanged)
        self.searchResultsView.searchAgainRequested.connect(self.onSearchAgain)
        # Right-click > Find Copies of This Image: a Like an Image search, run at once.
        self.searchResultsView.findCopiesRequested.connect(
            self.searchParametersView.findCopiesOf)
        # Images deleted or rotated there change what is counted here.
        self.searchResultsView.imageDeleted.connect(self.searchParametersView.onImageDeleted)
        self.searchResultsView.imageRotated.connect(self.searchParametersView.onImageRotated)
        self.setCentralWidget(self.tabWidget)

    def onFormChanged(self, parameters: SearchParameters) -> None:
        """Results the form no longer asks for are cleared; the news joins what the form
        has just put on the bar, as both happened at once."""
        news = self.searchResultsView.setForm(parameters)
        if news:
            self.showStatus(joinStatus(self.statusBar().currentMessage(), news))

    def onSearchAgain(self) -> None:
        """Search Again, on the results tab: as Start Search, from the form's own tab.

        A search that can run brings the results tab straight back. One that
        cannot leaves the form in front, its status saying what it still needs;
        coming forward first means the tab's own summary does not cover that.
        """
        self.tabWidget.setCurrentWidget(self.searchParametersView)
        self.searchParametersView.onStartSearch()

    def onSearchRequested(self, parameters: SearchParameters) -> None:
        """A checked search goes to the results tab, which comes to the front."""
        self.tabWidget.setCurrentWidget(self.searchResultsView)
        self.searchResultsView.showSearch(parameters)

    def buildMenuBar(self) -> None:
        # Menus are kept as attributes: features can extend them later, and it
        # prevents the Python wrappers from being garbage-collected.
        fileMenu = self.fileMenu = self.menuBar().addMenu("&File")

        self.newAction = QAction("&New", self)
        self.newAction.setShortcut(QKeySequence.StandardKey.New)
        self.newAction.triggered.connect(self.onFileNew)
        fileMenu.addAction(self.newAction)

        self.openAction = QAction("&Open...", self)
        self.openAction.setShortcut(QKeySequence.StandardKey.Open)
        self.openAction.triggered.connect(self.onFileOpen)
        fileMenu.addAction(self.openAction)

        self.saveAction = QAction("&Save", self)
        self.saveAction.setShortcut(QKeySequence.StandardKey.Save)
        self.saveAction.triggered.connect(self.onFileSave)
        fileMenu.addAction(self.saveAction)

        fileMenu.addSeparator()

        self.exitAction = QAction("E&xit", self)
        self.exitAction.setShortcut(QKeySequence("Ctrl+Q"))
        self.exitAction.triggered.connect(self.close)
        fileMenu.addAction(self.exitAction)

        helpMenu = self.helpMenu = self.menuBar().addMenu("&Help")

        self.themeMenu = helpMenu.addMenu("&Theme")
        self.themeGroup = QActionGroup(self)
        self.themeGroup.setExclusive(True)
        self.themeActions: dict[str, QAction] = {}
        activeTheme = themeService.loadTheme()
        for theme in themeService.themeChoices:
            action = QAction(themeService.themeLabels[theme], self)
            action.setCheckable(True)
            action.setChecked(theme == activeTheme)
            action.triggered.connect(partial(self.onThemeChosen, theme))
            self.themeGroup.addAction(action)
            self.themeMenu.addAction(action)
            self.themeActions[theme] = action

        helpMenu.addSeparator()

        self.manualAction = QAction("User &Manual...", self)
        self.manualAction.setShortcut(QKeySequence.StandardKey.HelpContents)  # F1
        self.manualAction.triggered.connect(self.onHelpManual)
        helpMenu.addAction(self.manualAction)

        self.aboutAction = QAction("&About", self)
        self.aboutAction.triggered.connect(self.onHelpAbout)
        helpMenu.addAction(self.aboutAction)

    def connectView(self, view: ReportingView) -> None:
        """Wire a view's status and failures into this window.

        Call this for every view you add. Status goes to the bar, failures go
        to a dialog, and the view is spared knowing which is which.
        """
        view.statusMessage.connect(self.showStatus)
        view.errorMessage.connect(self.showError)
        view.manualRequested.connect(self.openManualAt)

    def showStatus(self, message: str) -> None:
        self.statusBar().showMessage(message)

    def showError(self, title: str, message: str) -> None:
        """Kept a method so tests can watch for it without a dialog opening."""
        showError(self, title, message)

    def onThemeChosen(self, theme: str) -> None:
        themeService.saveTheme(theme)
        themeService.applyTheme(theme)
        if theme == themeService.systemTheme:
            self.showStatus("Theme follows the Windows setting.")
        else:
            self.showStatus(f"{theme.capitalize()} theme applied.")

    # Placeholder slots — replace the bodies with your app's file handling.
    def onFileNew(self) -> None:
        self.showStatus("File > New selected")

    def onFileOpen(self) -> None:
        self.showStatus("File > Open selected")

    def onFileSave(self) -> None:
        self.showStatus("File > Save selected")

    def onHelpManual(self) -> None:
        self.openManualAt("")

    def openManualAt(self, section: str) -> None:
        """Open the manual at a section, preferring the published copy when there is one.

        Whether it is reachable has to be asked separately: openUrl reports
        that a browser launched, not that the page loaded. The ask can hang
        until its timeout, so it happens off this thread. With manualUrl empty
        - which is how a new app starts - the service answers no immediately
        and the copy on this disk is shown, by the app, without touching the
        network.
        """
        self.manualSection = section  # a second ask while looking wins
        if self.manualWorker is not None:
            return
        self.manualAction.setEnabled(False)
        self.showStatus("Looking for the manual...")
        worker = ManualWorker(parent=self)
        worker.resolved.connect(self.openManual)
        worker.finished.connect(self.onManualCheckFinished)
        self.manualWorker = worker
        worker.start()

    def openManual(self, publishedIsReachable: bool) -> None:
        section = self.manualSection
        if publishedIsReachable and QDesktopServices.openUrl(
            QUrl(manualSections.sectionUrl(appConfig.manualUrl, section))
        ):
            self.showStatus("The manual is opening in your browser.")
            return
        if self.showManualSection(section):
            return
        # Leaving the reader with nothing is worse than making them copy a path.
        QMessageBox.information(
            self,
            "User Manual",
            "Could not open the manual. It is at:\n\n"
            f"{appConfig.manualUrl or '(nothing published)'}\n\n{appConfig.manualPath}",
        )

    def showManualSection(self, section: str) -> bool:
        """The copy on this disk, shown by the app; False if it cannot be read.

        Shown by the app rather than handed to Windows: the program .md files
        open with may show the raw markup, and cannot be sent to a heading.
        `section` "" opens it at the top.
        """
        try:
            if self.manualViewer is None:
                self.manualViewer = ManualViewer(appConfig.manualPath, self)
                # F1 there too: a window of its own, it would not hear this one's.
                self.manualViewer.addAction(self.manualAction)
            else:
                self.manualViewer.load()  # the copy may have changed since
        except OSError:
            return False
        self.manualViewer.showSection(section)
        self.showStatus("The manual is open beside the window.")
        return True

    def onManualCheckFinished(self) -> None:
        if self.manualWorker is not None:
            self.manualWorker.deleteLater()
            self.manualWorker = None
        self.manualAction.setEnabled(True)

    def closeEvent(self, event: QCloseEvent) -> None:
        # Where the window is and what the search form holds, for the next start.
        windowStateService.saveGeometry(self.saveGeometry())
        self.searchParametersView.shutDown(appConfig.folderCheckWaitMilliseconds)
        self.searchResultsView.shutDown(appConfig.folderCheckWaitMilliseconds)
        if self.manualWorker is not None:
            # Short, but a thread running into interpreter shutdown turns a
            # clean exit into a crash.
            self.manualWorker.wait(int(appConfig.manualTimeoutSeconds * 1000) + 1000)
        super().closeEvent(event)

    def onHelpAbout(self) -> None:
        if showAbout(self):
            self.showStatus(
                "Thank you - the donation page is opening in your browser."
            )
