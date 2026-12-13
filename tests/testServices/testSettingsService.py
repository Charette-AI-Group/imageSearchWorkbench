"""Tests for carrying settings over from the app's earlier name."""

from __future__ import annotations

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.services import settingsService


def legacyFile(tmp_path, monkeypatch, content: str | None):
    legacy = tmp_path / "Images Search Tool" / "settings.ini"
    if content is not None:
        legacy.parent.mkdir()
        legacy.write_text(content, encoding="utf-8")
    monkeypatch.setattr(appConfig, "legacySettingsFiles", [legacy])
    return legacy


def testSettingsUnderTheOldNameComeAlongOnce(tmp_path, monkeypatch) -> None:
    legacy = legacyFile(tmp_path, monkeypatch, "[window]\ngeometry=old\n")

    assert settingsService.carryOverLegacySettings()

    assert appConfig.settingsFile.read_text(encoding="utf-8") == "[window]\ngeometry=old\n"
    assert legacy.exists()  # left where it was
    assert not settingsService.carryOverLegacySettings()  # once only


def testSettingsAlreadyUnderTheNewNameAreNeverOverwritten(tmp_path, monkeypatch) -> None:
    legacyFile(tmp_path, monkeypatch, "old")
    settingsService.writeValue("theme/choice", "dark")
    before = appConfig.settingsFile.read_text(encoding="utf-8")

    assert not settingsService.carryOverLegacySettings()

    assert appConfig.settingsFile.read_text(encoding="utf-8") == before


def testNoOldSettingsMeansNothingToDo(tmp_path, monkeypatch) -> None:
    legacyFile(tmp_path, monkeypatch, None)
    assert not settingsService.carryOverLegacySettings()
    assert not appConfig.settingsFile.exists()


def testTheCarriedSettingsAreReadable(tmp_path, monkeypatch) -> None:
    legacyFile(tmp_path, monkeypatch, "[search]\nanswer=42\n")
    settingsService.carryOverLegacySettings()
    assert settingsService.openSettings().value("search/answer") == "42"
