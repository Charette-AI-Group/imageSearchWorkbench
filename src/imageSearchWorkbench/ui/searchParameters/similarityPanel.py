"""The options of Duplicates and Like an Image: comparing images by how they look.

Both kinds share how alike images must be and the method that compares them,
so one panel serves both; Like an Image adds the picture to look for, chosen
or dropped from File Explorer, and how many of the most alike it lists. How
alike reads in words at either end of the slider; the method and how many are
listed sit under More Options, as their defaults suit a first search.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from imageSearchWorkbench.models.searchParameters import (
    SearchKind,
    SimilarityCriteria,
    SimilarityMethod,
)
from imageSearchWorkbench.services.searchParametersService import similarityMethodLabels
from imageSearchWorkbench.ui.widgets.foldingSection import FoldingSection
from imageSearchWorkbench.ui.widgets.imagePathEdit import ImagePathEdit
from imageSearchWorkbench.ui.widgets.textTones import toneLabel

imageFilter = "Images (*.jpg *.jpeg *.png *.tif *.tiff *.bmp *.gif *.webp *.heic);;All Files (*)"
hints = {
    SearchKind.duplicates: ("Finds images that are copies of each other in the search "
                            "folders, even resized or saved again."),
    SearchKind.similarTo: ("Is a picture in your folders already? Choose it, or drop it "
                           "here from File Explorer. Toward Nearly Identical, its copies "
                           "are found, even resized or saved again; toward Loosely Alike, "
                           "pictures of the same scene too."),
}
lowestPercent = 50
maxResultsLimit = 10_000  # as for Describe It


def alikeText(percent: int) -> str:
    return f"{percent} % alike"


class SimilarityPanel(QWidget):
    changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.hintLabel = toneLabel("", "muted", wrap=True)

        self.referenceEdit = ImagePathEdit()
        self.referenceEdit.setObjectName("referenceEdit")
        self.referenceEdit.setPlaceholderText("The picture to look for: choose it, or drop it here")
        self.referenceEdit.textChanged.connect(self.changed)
        self.browseReferenceButton = QPushButton("Choose Image...")
        self.browseReferenceButton.clicked.connect(self.onBrowseReference)
        self.referenceRow = QWidget()
        referenceLayout = QHBoxLayout(self.referenceRow)
        referenceLayout.setContentsMargins(0, 0, 0, 0)
        referenceLayout.addWidget(QLabel("Picture:"))
        referenceLayout.addWidget(self.referenceEdit, 1)
        referenceLayout.addWidget(self.browseReferenceButton)

        self.thresholdSlider = QSlider(Qt.Orientation.Horizontal)
        self.thresholdSlider.setObjectName("thresholdSlider")
        self.thresholdSlider.setRange(lowestPercent, 100)
        self.thresholdSlider.setAccessibleName("How Alike")
        self.thresholdValueLabel = toneLabel(alikeText(100), "accent")
        self.thresholdValueLabel.setMinimumWidth(
            self.thresholdValueLabel.sizeHint().width())
        self.thresholdSlider.valueChanged.connect(self.onThresholdChanged)
        thresholdRow = QHBoxLayout()
        thresholdRow.addWidget(toneLabel("Loosely Alike", "muted"))
        thresholdRow.addWidget(self.thresholdSlider, 1)
        thresholdRow.addWidget(toneLabel("Nearly Identical", "muted"))
        thresholdRow.addSpacing(8)
        thresholdRow.addWidget(self.thresholdValueLabel)

        self.methodCombo = QComboBox()
        for method, label in similarityMethodLabels.items():
            self.methodCombo.addItem(label, method)
        self.methodCombo.currentIndexChanged.connect(self.changed)
        self.maxResultsSpin = QSpinBox()
        self.maxResultsSpin.setObjectName("maxResultsSpin")
        self.maxResultsSpin.setRange(1, maxResultsLimit)
        self.maxResultsSpin.setValue(SimilarityCriteria().maxResults)
        self.maxResultsSpin.setToolTip("How many of the most alike images to list")
        self.maxResultsSpin.valueChanged.connect(self.changed)
        options = QWidget()
        self.optionsForm = QFormLayout(options)
        self.optionsForm.setContentsMargins(0, 0, 0, 0)
        self.optionsForm.addRow("Method:", self.methodCombo)
        self.optionsForm.addRow("Maximum Results:", self.maxResultsSpin)
        self.moreOptions = FoldingSection("More Options", options)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.hintLabel)
        layout.addWidget(self.referenceRow)
        layout.addLayout(thresholdRow)
        layout.addWidget(self.moreOptions)
        self.setKind(SearchKind.duplicates)

    def setKind(self, kind: SearchKind) -> None:
        """Show the options of Duplicates or of Like an Image."""
        self.hintLabel.setText(hints.get(kind, ""))
        self.referenceRow.setVisible(kind == SearchKind.similarTo)
        # Duplicates lists every group it finds: a limit would cut groups apart.
        self.optionsForm.setRowVisible(self.maxResultsSpin, kind == SearchKind.similarTo)

    def onThresholdChanged(self, percent: int) -> None:
        self.thresholdValueLabel.setText(alikeText(percent))
        self.changed.emit()

    def onBrowseReference(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(
            self, "Choose the Picture to Look For", self.referenceEdit.text(), imageFilter
        )
        if chosen:
            self.referenceEdit.setText(str(Path(chosen)))

    def setPicture(self, picture: Path) -> None:
        self.referenceEdit.setText(str(picture))

    def raiseTo(self, percent: int) -> None:
        """At least this alike: a slider set lower is raised to it, one set higher stays."""
        self.thresholdSlider.setValue(max(self.thresholdSlider.value(), percent))

    def loadFrom(self, criteria: SimilarityCriteria) -> None:
        self.referenceEdit.setText(str(criteria.referenceImage or ""))
        self.methodCombo.setCurrentIndex(self.methodCombo.findData(criteria.method))
        self.thresholdSlider.setValue(criteria.thresholdPercent)
        self.onThresholdChanged(self.thresholdSlider.value())
        self.maxResultsSpin.setValue(criteria.maxResults)

    def applyTo(self, criteria: SimilarityCriteria) -> None:
        reference = self.referenceEdit.text().strip()
        criteria.referenceImage = Path(reference) if reference else None
        criteria.method = SimilarityMethod(self.methodCombo.currentData())
        criteria.thresholdPercent = self.thresholdSlider.value()
        criteria.maxResults = self.maxResultsSpin.value()
