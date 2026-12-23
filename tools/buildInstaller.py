r"""Build the Windows installer: the app as a folder, checked, then packed by Inno Setup.

    .venv\Scripts\python.exe tools\buildInstaller.py

Writes dist\ImageSearchWorkbenchSetup-<version>.exe, with the version read from
the app rather than typed into the .iss. dist\ImageSearchWorkbench.exe is left
alone, so both downloads can sit side by side in dist\.

Needs Inno Setup 6. GitHub's Windows machines have it; here,
winget install JRSoftware.InnoSetup puts it under LOCALAPPDATA rather than in
Program Files, so both are looked for.
"""

from __future__ import annotations

import os
from pathlib import Path

import buildSteps

scriptFile = buildSteps.projectRoot / "installer" / "imageSearchWorkbench.iss"
compilerPlaces = [
    Path(os.environ.get(variable, "")) / folder / "Inno Setup 6" / "ISCC.exe"
    for variable, folder in (("LOCALAPPDATA", "Programs"), ("ProgramFiles(x86)", ""),
                             ("ProgramFiles", ""))
]


def main() -> int:
    if not buildSteps.canBuild():
        return 1
    compiler = next((place for place in compilerPlaces if place.is_file()), None)
    if compiler is None:
        print("Inno Setup 6 was not found. Install it with:  winget install JRSoftware.InnoSetup")
        print("Looked for:", *compilerPlaces, sep="\n  ")
        return 1
    if not buildSteps.buildApp(asFolder=True):
        return 1

    installer = buildSteps.installerFile()
    installer.unlink(missing_ok=True)
    version = buildSteps.appVersion()
    if not buildSteps.run([str(compiler), "/Qp", f"/DAppVersion={version}", str(scriptFile)]):
        return 1
    if not installer.is_file():
        print(f"\nInno Setup reported success, but {installer} is not there.")
        return 1
    print(f"\nBuilt {installer} ({buildSteps.megabytes(installer)}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
