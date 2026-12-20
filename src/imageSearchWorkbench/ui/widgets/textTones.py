"""Quieter and stronger text, in the colours of whichever theme is on.

A label's text is painted in its foreground role, so pointing it at another
role of the palette changes its tone and still follows a theme change - a
colour written into a style sheet would stay behind in the theme just left.
"""

from __future__ import annotations

from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QLabel

tones = {
    "normal": QPalette.ColorRole.WindowText,
    "muted": QPalette.ColorRole.PlaceholderText,  # hints and captions
    "accent": QPalette.ColorRole.Link,  # what is set, or what to notice
}


def setTone(label: QLabel, tone: str) -> None:
    label.setForegroundRole(tones[tone])


def toneLabel(text: str, tone: str, wrap: bool = False) -> QLabel:
    label = QLabel(text)
    setTone(label, tone)
    label.setWordWrap(wrap)
    return label
