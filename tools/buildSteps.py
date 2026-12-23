"""What buildStandalone.py and buildInstaller.py share: packaging the app and checking it.

Both use imageSearchWorkbench.spec, as the GitHub workflow does, so a copy
built here and one built there are the same thing.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

projectRoot = Path(__file__).resolve().parents[1]
specFile = projectRoot / "imageSearchWorkbench.spec"
distDir = projectRoot / "dist"
fileStem = "ImageSearchWorkbench"
portableExe = distDir / f"{fileStem}.exe"
bundledExe = distDir / fileStem / f"{fileStem}.exe"

buildTimeoutSeconds = 900
selfTestTimeoutSeconds = 120


def appVersion() -> str:
    """The version the app itself gives, so the installer cannot say another."""
    sys.path.insert(0, str(projectRoot / "src"))
    from imageSearchWorkbench import appConfig  # reads no settings and starts no Qt

    return appConfig.appVersion


def installerFile() -> Path:
    return distDir / f"{fileStem}Setup-{appVersion()}.exe"


def megabytes(path: Path) -> str:
    return f"{path.stat().st_size / 1_000_000:.0f} MB"


def run(command: list[str], environment: dict[str, str] | None = None) -> bool:
    print(f"$ {subprocess.list2cmdline(command)}", flush=True)
    done = subprocess.run(command, cwd=projectRoot, env=environment, timeout=buildTimeoutSeconds)
    if done.returncode != 0:
        print(f"\nThat failed, with code {done.returncode}.")
    return done.returncode == 0


def canBuild() -> bool:
    """Whether this computer can package the app; says what is missing if not."""
    if sys.platform != "win32":
        print("The standalone app is built for Windows, on Windows.")
        return False
    if importlib.util.find_spec("PyInstaller") is None:
        print('PyInstaller is not installed here. Run:  python -m pip install -e ".[dev,build]"')
        return False
    return True


def buildApp(asFolder: bool) -> bool:
    """One file, or the folder the installer packages. True once it is built and checked."""
    environment = dict(os.environ, IMAGE_SEARCH_WORKBENCH_ONEDIR="1" if asFolder else "0")
    target = bundledExe if asFolder else portableExe
    target.unlink(missing_ok=True)  # so an older build is never taken for this one
    if not run([sys.executable, "-m", "PyInstaller", str(specFile), "--noconfirm"], environment):
        return False
    if not target.is_file():
        print(f"\nPyInstaller reported success, but {target} is not there.")
        return False
    return selfTest(target)


def selfTest(exe: Path) -> bool:
    """Have a packaged copy check itself, and see that it is this version."""
    print(f"\nChecking {exe}", flush=True)
    with tempfile.TemporaryDirectory() as folder:
        report = Path(folder) / "selfTest.txt"
        try:
            code = subprocess.run([str(exe), "--selftest", str(report)],
                                  timeout=selfTestTimeoutSeconds).returncode
        except subprocess.TimeoutExpired:
            print("It did not finish: it may be showing an error message.")
            return False
        if not report.is_file():
            print(f"It wrote no report (code {code}).")
            return False
        text = report.read_text(encoding="utf-8")
    print(text, flush=True)
    if code != 0:
        print("The copy is not complete.")
        return False
    if f"version={appVersion()}" not in text.splitlines():
        print(f"The copy is not version {appVersion()}, which the source is.")
        return False
    return True
