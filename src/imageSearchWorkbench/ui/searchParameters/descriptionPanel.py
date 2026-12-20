"""The options of Describe It: finding images by words, with an AI model.

The description is all a first search needs; the model and how many of the
best matches to keep sit under More Options. Enter starts the search, as it
does in File Name Contains.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.searchParameters import TextSearchCriteria
from imageSearchWorkbench.services.searchParametersService import modelNameOf
from imageSearchWorkbench.ui.widgets.foldingSection import FoldingSection
from imageSearchWorkbench.ui.widgets.textTones import toneLabel


class DescriptionPanel(QWidget):
    changed = Signal()
    submitted = Signal()  # Enter pressed in the description

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.queryEdit = QLineEdit()
        self.queryEdit.setObjectName("queryEdit")
        self.queryEdit.setPlaceholderText("A red canoe on a lake at sunset")
        self.queryEdit.setClearButtonEnabled(True)
        self.queryEdit.textChanged.connect(self.changed)
        self.queryEdit.returnPressed.connect(self.submitted)

        self.modelCombo = QComboBox()
        self.modelCombo.addItems(appConfig.textSearchModels)
        self.modelCombo.currentIndexChanged.connect(self.changed)
        self.maxResultsSpin = QSpinBox()
        self.maxResultsSpin.setRange(1, 10000)
        self.maxResultsSpin.valueChanged.connect(self.changed)
        options = QWidget()
        optionsForm = QFormLayout(options)
        optionsForm.setContentsMargins(0, 0, 0, 0)
        optionsForm.addRow("AI Model:", self.modelCombo)
        optionsForm.addRow("Maximum Results:", self.maxResultsSpin)
        self.moreOptions = FoldingSection("More Options", options)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(toneLabel("Describe what is in the picture, in your own words.",
                                   "muted"))
        layout.addWidget(self.queryEdit)
        layout.addWidget(self.moreOptions)

    def loadFrom(self, criteria: TextSearchCriteria) -> None:
        self.queryEdit.setText(criteria.query)
        self.modelCombo.setCurrentText(modelNameOf(criteria))
        self.maxResultsSpin.setValue(criteria.maxResults)

    def applyTo(self, criteria: TextSearchCriteria) -> None:
        criteria.query = self.queryEdit.text().strip()
        criteria.modelName = self.modelCombo.currentText()
        criteria.maxResults = self.maxResultsSpin.value()
