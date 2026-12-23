r"""Prove the installer works: install, have the installed copy check itself, uninstall.

    .venv\Scripts\python.exe tools\checkInstaller.py

Run it after buildInstaller.py. Everything is silent and goes to a temporary
folder. The GitHub workflow runs it on every build, so an installer that leaves
something out is found there rather than on someone's computer.

It does not run where Image Search Workbench is installed already: Windows
would take the test for an upgrade of that copy, and then uninstall it.
"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import time
import winreg
from pathlib import Path

import buildSteps

silently = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]
setupTimeoutSeconds = 300
# The uninstaller goes on in a copy of itself after the first one has ended.
uninstallWaitSeconds = 60


def uninstallKey() -> str:
    """Where Windows lists the installed app: under the AppId in the .iss."""
    script = buildSteps.projectRoot / "installer" / "imageSearchWorkbench.iss"
    appId = re.search(r"^AppId=\{(\{.+\})", script.read_text(encoding="utf-8"), re.M)[1]
    return rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{appId}_is1"


def isInstalled() -> bool:
    try:
        winreg.OpenKey(winreg.HKEY_CURRENT_USER, uninstallKey()).Close()
    except FileNotFoundError:
        return False
    return True


def waitUntilGone(exe: Path) -> bool:
    deadline = time.monotonic() + uninstallWaitSeconds
    while exe.exists() or isInstalled():
        if time.monotonic() > deadline:
            return False
        time.sleep(0.5)
    return True


def check(installer: Path, folder: Path) -> str | None:
    """Install into `folder`, check, uninstall; what went wrong, or None."""
    log = folder.parent / "install.log"
    subprocess.run([str(installer), *silently, f"/DIR={folder}", "/MERGETASKS=!desktopicon",
                    f"/LOG={log}"], timeout=setupTimeoutSeconds)
    exe = folder / f"{buildSteps.fileStem}.exe"
    if not exe.is_file() or not isInstalled():
        if log.is_file():
            print(log.read_text(encoding="utf-8", errors="replace")[-3000:])
        return "It did not install. (Is Image Search Workbench open? Setup stops if it is.)"
    size = sum(file.stat().st_size for file in folder.rglob("*") if file.is_file())
    print(f"Installed: {size / 1_000_000:.0f} MB")
    complete = buildSteps.selfTest(exe)
    subprocess.run([str(folder / "unins000.exe"), *silently], timeout=setupTimeoutSeconds)
    if not waitUntilGone(exe):
        return "It is still there after uninstalling."
    return None if complete else "The installed copy failed its own check."


def main() -> int:
    installer = buildSteps.installerFile()
    if not installer.is_file():
        print(f"{installer} is not there. Run buildInstaller.py first.")
        return 1
    if isInstalled():
        print("Image Search Workbench is installed on this computer, so this check would "
              "replace that copy and then uninstall it. Uninstall it yourself first.")
        return 1
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        problem = check(installer, Path(temporary) / "installed")
    print(problem or "Installed, checked and uninstalled cleanly.")
    return 1 if problem else 0


if __name__ == "__main__":
    sys.exit(main())
