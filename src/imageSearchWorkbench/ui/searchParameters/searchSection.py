"""The base for one block of the Search Parameters tab.

A section shows part of a SearchParameters and writes it back. The tab only
knows the list of sections, so a new search option is a new section added to
that list - nothing else in the tab changes.

Optional criteria are checkable group boxes: unticked, Qt greys out everything
inside, and `enabled` on the criterion is False.
"""

from __future__ import annotations

from PySide6.QtWidgets import QGroupBox, QWidget

from imageSearchWorkbench.models.searchParameters import SearchParameters


class SearchSection(QGroupBox):
    def __init__(self, title: str, optional: bool, parent: QWidget | None = None) -> None:
        super().__init__(title, parent)
        self.setCheckable(optional)
        if optional:
            self.setChecked(False)

    def loadFrom(self, parameters: SearchParameters) -> None:
        """Show what `parameters` holds for this section."""
        raise NotImplementedError

    def applyTo(self, parameters: SearchParameters) -> None:
        """Write this section's controls into `parameters`."""
        raise NotImplementedError
