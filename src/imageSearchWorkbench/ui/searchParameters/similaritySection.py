"""Similar or Duplicate Images: compare the images by what they look like."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from imageSearchWorkbench.models.searchParameters import (
    SearchParameters,
    SimilarityMethod,
    SimilarityMode,
)
from imageSearchWorkbench.services.searchParametersService import similarityMethodLabels
from imageSearchWorkbench.ui.searchParameters.searchSection import SearchSection

imageFilter = "Images (*.jpg *.jpeg *.png *.tif *.tiff *.bmp *.gif *.webp *.heic);;All Files (*)"


class SimilaritySection(SearchSection):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Similar or Duplicate Images", optional=True, parent=parent)

        self.duplicatesRadio = QRadioButton("Find Duplicates within the Search Folders")
        self.similarRadio = QRadioButton("Find Images Similar to a Reference Image")
        self.modeGroup = QButtonGroup(self)
        self.modeGroup.addButton(self.duplicatesRadio)
        self.modeGroup.addButton(self.similarRadio)
        self.similarRadio.toggled.connect(self.updateReferenceControls)

        self.referenceEdit = QLineEdit()
        self.referenceEdit.setObjectName("referenceEdit")
        self.referenceEdit.setPlaceholderText("Reference image")
        self.browseReferenceButton = QPushButton("Browse...")
        self.browseReferenceButton.clicked.connect(self.onBrowseReference)
        referenceRow = QHBoxLayout()
        referenceRow.addWidget(self.referenceEdit, 1)
        referenceRow.addWidget(self.browseReferenceButton)

        self.methodCombo = QComboBox()
        for method, label in similarityMethodLabels.items():
            self.methodCombo.addItem(label, method)

        self.thresholdSlider = QSlider(Qt.Orientation.Horizontal)
        self.thresholdSpin = QSpinBox()
        self.thresholdSpin.setSuffix(" %")
        for control in (self.thresholdSlider, self.thresholdSpin):
            control.setRange(50, 100)
        self.thresholdSlider.valueChanged.connect(self.thresholdSpin.setValue)
        self.thresholdSpin.valueChanged.connect(self.thresholdSlider.setValue)
        thresholdRow = QHBoxLayout()
        thresholdRow.addWidget(self.thresholdSlider, 1)
        thresholdRow.addWidget(self.thresholdSpin)

        modes = QVBoxLayout()
        modes.addWidget(self.duplicatesRadio)
        modes.addWidget(self.similarRadio)

        form = QFormLayout(self)
        form.addRow("Find:", modes)
        form.addRow("Reference Image:", referenceRow)
        form.addRow("Method:", self.methodCombo)
        form.addRow("Similarity:", thresholdRow)
        self.duplicatesRadio.setChecked(True)
        self.updateReferenceControls()

    def updateReferenceControls(self, *_args: object) -> None:
        on = self.similarRadio.isChecked()
        self.referenceEdit.setEnabled(on)
        self.browseReferenceButton.setEnabled(on)

    def onBrowseReference(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(
            self, "Choose Reference Image", self.referenceEdit.text(), imageFilter
        )
        if chosen:
            self.referenceEdit.setText(str(Path(chosen)))

    def loadFrom(self, parameters: SearchParameters) -> None:
        criteria = parameters.similarity
        self.setChecked(criteria.enabled)
        if criteria.mode == SimilarityMode.similarTo:
            self.similarRadio.setChecked(True)
        else:
            self.duplicatesRadio.setChecked(True)
        self.referenceEdit.setText(str(criteria.referenceImage or ""))
        self.methodCombo.setCurrentIndex(self.methodCombo.findData(criteria.method))
        self.thresholdSpin.setValue(criteria.thresholdPercent)
        self.updateReferenceControls()

    def applyTo(self, parameters: SearchParameters) -> None:
        criteria = parameters.similarity
        criteria.enabled = self.isChecked()
        criteria.mode = (SimilarityMode.similarTo if self.similarRadio.isChecked()
                         else SimilarityMode.duplicates)
        reference = self.referenceEdit.text().strip()
        criteria.referenceImage = Path(reference) if reference else None
        criteria.method = SimilarityMethod(self.methodCombo.currentData())
        criteria.thresholdPercent = self.thresholdSpin.value()
