"""Search by Text Description: find images matching words, with an AI model."""

from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QFormLayout, QLineEdit, QSpinBox, QWidget

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.searchParameters import SearchParameters
from imageSearchWorkbench.services.searchParametersService import modelNameOf
from imageSearchWorkbench.ui.searchParameters.searchSection import SearchSection


class TextSearchSection(SearchSection):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Search by Text Description (AI Model)", optional=True, parent=parent)

        self.queryEdit = QLineEdit()
        self.queryEdit.setObjectName("queryEdit")
        self.queryEdit.setPlaceholderText("e.g. a red canoe on a lake at sunset")
        self.modelCombo = QComboBox()
        self.modelCombo.addItems(appConfig.textSearchModels)
        self.maxResultsSpin = QSpinBox()
        self.maxResultsSpin.setRange(1, 10000)

        form = QFormLayout(self)
        form.addRow("Description:", self.queryEdit)
        form.addRow("AI Model:", self.modelCombo)
        form.addRow("Maximum Results:", self.maxResultsSpin)

    def loadFrom(self, parameters: SearchParameters) -> None:
        criteria = parameters.textSearch
        self.setChecked(criteria.enabled)
        self.queryEdit.setText(criteria.query)
        self.modelCombo.setCurrentText(modelNameOf(criteria))
        self.maxResultsSpin.setValue(criteria.maxResults)

    def applyTo(self, parameters: SearchParameters) -> None:
        criteria = parameters.textSearch
        criteria.enabled = self.isChecked()
        criteria.query = self.queryEdit.text().strip()
        criteria.modelName = self.modelCombo.currentText()
        criteria.maxResults = self.maxResultsSpin.value()
