"""The self-test a packaged copy is checked with, and where that copy finds its files."""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

import pytest

from imageSearchWorkbench import appConfig, selfTest
from imageSearchWorkbench import main as mainModule


def testTheSelfTestPassesAndWritesOneLineForEachCheck(qapp, tmp_path, monkeypatch) -> None:
    report = tmp_path / "report.txt"
    monkeypatch.setattr(sys, "argv", ["app.exe", "--selftest", str(report)])

    assert mainModule.main() == 0

    lines = report.read_text(encoding="utf-8").splitlines()
    # The build scripts read the version from this line.
    assert lines[0] == f"version={appConfig.appVersion}"
    assert lines[-1] == "result=OK"
    for name in selfTest.checks:
        assert any(line.startswith(f"{name}=OK") for line in lines)


@pytest.mark.parametrize("name, setting", [("icon", "iconFile"), ("manual", "manualPath")])
def testAMissingFileFailsTheSelfTestByName(qapp, tmp_path, monkeypatch, name, setting) -> None:
    monkeypatch.setattr(appConfig, setting, tmp_path / "notThere")
    report = tmp_path / "report.txt"

    assert selfTest.runSelfTest(str(report)) == 1

    text = report.read_text(encoding="utf-8")
    assert f"{name}=FAILED" in text
    assert text.endswith(f"result=FAILED: {name}\n")


def testAReportThatCannotBeWrittenIsAFailure(qapp, tmp_path) -> None:
    assert selfTest.runSelfTest(str(tmp_path / "noFolder" / "report.txt")) == 1


def testThePackagedAppLooksForTheManualWhereItsFilesAre(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)

    packaged = runpy.run_path(appConfig.__file__)  # a copy: the real module is left alone

    assert packaged["manualPath"] == tmp_path / "docs" / "manual" / "README.md"
    assert appConfig.manualPath == Path(__file__).parents[1] / "docs" / "manual" / "README.md"
