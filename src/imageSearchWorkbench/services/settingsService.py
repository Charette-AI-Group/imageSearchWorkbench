"""Shared access to the app's INI settings file."""

from __future__ import annotations

import logging
import shutil

from PySide6.QtCore import QSettings

from imageSearchWorkbench import appConfig

logger = logging.getLogger(__name__)


def openSettings() -> QSettings:
    return QSettings(str(appConfig.settingsFile), QSettings.Format.IniFormat)


def carryOverLegacySettings() -> bool:
    """Copy settings saved under an earlier app name, once; True if something was copied.

    Only when there are no settings under the current name yet, so nothing
    made since is ever overwritten. The old file is left where it is.
    """
    if appConfig.settingsFile.exists():
        return False
    for legacy in appConfig.legacySettingsFiles:
        if legacy.is_file():
            try:
                appConfig.settingsFile.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(legacy, appConfig.settingsFile)
            except OSError as error:
                logger.warning("Could not carry over %s: %s", legacy, error)
                return False
            logger.info("Carried over settings from %s", legacy)
            return True
    return False


def writeValue(key: str, value: object) -> None:
    appConfig.settingsFile.parent.mkdir(parents=True, exist_ok=True)
    settings = openSettings()
    settings.setValue(key, value)
    settings.sync()
