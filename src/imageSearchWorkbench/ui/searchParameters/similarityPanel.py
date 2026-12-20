"""The options of Duplicates and Like an Image: comparing images by how they look.

Both kinds share how alike images must be and the method that compares them,
so one panel serves both; Like an Image adds the image to compare with. How
alike reads in words at either end of the slider, and the method sits under
More Options, as its default suits a first search.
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
    QLineEdit,
    QPushButton,
    QSlider,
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
from imageSearchWorkbench.ui.widgets.textTones import toneLabel

imageFilter = "Images (*.jpg *.jpeg *.png *.tif *.tiff *.bmp *.gif *.webp *.heic);;All Files (*)"
hints = {
    SearchKind.duplicates: ("Finds images that are copies of each other in the search "
                            "folders, even resized or saved again."),
    SearchKind.similarTo: ("Finds images that look like the one you choose: the same "
                           "kind of thing, or the same scene."),
}
lowestPercent = 50


def alikeText(percent: int) -> str:
    return f"{percent} % alike"


class SimilarityPanel(QWidget):
    changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.hintLabel = toneLabel("", "muted", wrap=True)

        self.referenceEdit = QLineEdit()
        self.referenceEdit.setObjectName("referenceEdit")
        self.referenceEdit.setPlaceholderText("The image to find others like")
        self.referenceEdit.textChanged.connect(self.changed)
        self.browseReferenceButton = QPushButton("Choose Image...")
        self.browseReferenceButton.clicked.connect(self.onBrowseReference)
        self.referenceRow = QWidget()
        referenceLayout = QHBoxLayout(self.referenceRow)
        referenceLayout.setContentsMargins(0, 0, 0, 0)
        referenceLayout.addWidget(QLabel("Image:"))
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
        options = QWidget()
        optionsForm = QFormLayout(options)
        optionsForm.setContentsMargins(0, 0, 0, 0)
        optionsForm.addRow("Method:", self.methodCombo)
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

    def onThresholdChanged(self, percent: int) -> None:
        self.thresholdValueLabel.setText(alikeText(percent))
        self.changed.emit()

    def onBrowseReference(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(
            self, "Choose an Image to Find Others Like", self.referenceEdit.text(), imageFilter
        )
        if chosen:
            self.referenceEdit.setText(str(Path(chosen)))

    def loadFrom(self, criteria: SimilarityCriteria) -> None:
        self.referenceEdit.setText(str(criteria.referenceImage or ""))
        self.methodCombo.setCurrentIndex(self.methodCombo.findData(criteria.method))
        self.thresholdSlider.setValue(criteria.thresholdPercent)
        self.onThresholdChanged(self.thresholdSlider.value())

    def applyTo(self, criteria: SimilarityCriteria) -> None:
        reference = self.referenceEdit.text().strip()
        criteria.referenceImage = Path(reference) if reference else None
        criteria.method = SimilarityMethod(self.methodCombo.currentData())
        criteria.thresholdPercent = self.thresholdSlider.value()
