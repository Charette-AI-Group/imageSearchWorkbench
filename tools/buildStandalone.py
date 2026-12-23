r"""Build the portable app: one file that runs anywhere, with nothing to install.

    .venv\Scripts\python.exe tools\buildStandalone.py

Writes dist\ImageSearchWorkbench.exe and has it check itself.
"""

from __future__ import annotations

import buildSteps


def main() -> int:
    if not buildSteps.canBuild() or not buildSteps.buildApp(asFolder=False):
        return 1
    exe = buildSteps.portableExe
    print(f"Built {exe} ({buildSteps.megabytes(exe)}).")
    print("Copy it anywhere and run it: it needs no Python.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
