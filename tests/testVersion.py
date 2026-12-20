"""The version number, set in two places, is the same in both."""

from __future__ import annotations

import tomllib
from pathlib import Path

import imageSearchWorkbench
from imageSearchWorkbench import appConfig

projectFile = Path(__file__).resolve().parents[1] / "pyproject.toml"


def testThePackageAndTheProjectFileHaveTheSameVersion() -> None:
    project = tomllib.loads(projectFile.read_text(encoding="utf-8"))["project"]
    assert project["version"] == imageSearchWorkbench.__version__


def testTheAppShowsThePackagesVersion() -> None:
    assert appConfig.appVersion == imageSearchWorkbench.__version__ == "0.6.1"
