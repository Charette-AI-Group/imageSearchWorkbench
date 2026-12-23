"""Application entry point — wiring only.

The order here is deliberate. Qt is ready quickly, while importing the main
window (its views, and numpy for the image index) and building it takes
longer, especially from a cold disk. So the splash goes up first and the
window is imported afterwards: importing it at module scope would spend the
whole wait before `main` runs, and leave nothing to put on screen.
"""

from __future__ import annotations

import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.services import settingsService, themeService
from imageSearchWorkbench.ui import splashScreen

# Followed by a file name: check that this copy of the app is complete, write
# what was found there, and exit without opening a window. See selfTest.py.
selfTestArgument = "--selftest"


def setAppIdentity(app: QApplication) -> None:
    """The app's icon on every window, and a taskbar button under its own name.

    Call before the first window appears: Windows files a window under the
    ID its process had when the window was created.
    """
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                appConfig.appUserModelId
            )
        except (AttributeError, OSError):
            pass  # the taskbar files it under Python instead - nothing worse
    if appConfig.iconFile.is_file():
        app.setWindowIcon(QIcon(str(appConfig.iconFile)))


def main() -> int:
    if selfTestArgument in sys.argv[1:]:
        from imageSearchWorkbench.selfTest import runSelfTest

        after = sys.argv[sys.argv.index(selfTestArgument) + 1:]
        return runSelfTest(after[0] if after else None)

    app = QApplication(sys.argv)
    app.setApplicationName(appConfig.appName)
    app.setApplicationVersion(appConfig.appVersion)
    app.setOrganizationName(appConfig.organizationName)
    setAppIdentity(app)
    # Settings saved before the app was renamed come along, before anything reads them.
    settingsService.carryOverLegacySettings()
    # Follows Windows unless the user picked an override under Help > Theme.
    themeService.applyTheme(themeService.loadTheme())

    # Up now, while Qt is the only thing loaded, and covering the import
    # below - which is where the wait is.
    splash = splashScreen.makeSplash()
    splashScreen.report(splash, "Loading the search tools...")

    from imageSearchWorkbench.ui.mainWindow import MainWindow

    splashScreen.report(splash, "Building the window...")
    mainWindow = MainWindow()
    mainWindow.show()
    splashScreen.finish(splash, mainWindow)

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
