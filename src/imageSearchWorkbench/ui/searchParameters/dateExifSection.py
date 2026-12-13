"""Date and EXIF Data: when an image was taken, what took it, and what it is called."""

from __future__ import annotations

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QWidget,
)

from imageSearchWorkbench.models.searchParameters import DateSource, SearchParameters
from imageSearchWorkbench.services.searchParametersService import dateSourceLabels
from imageSearchWorkbench.ui.searchParameters.searchSection import SearchSection

dateFormat = "yyyy-MM-dd"


def dateEdit() -> QDateEdit:
    edit = QDateEdit()
    edit.setCalendarPopup(True)
    edit.setDisplayFormat(dateFormat)
    return edit


class DateExifSection(SearchSection):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Date and EXIF Data", optional=True, parent=parent)

        self.filterByDateCheck = QCheckBox("Filter by Date")
        self.filterByDateCheck.toggled.connect(self.updateDateControls)
        self.dateSourceCombo = QComboBox()
        for source, label in dateSourceLabels.items():
            self.dateSourceCombo.addItem(label, source)
        self.fromDateEdit = dateEdit()
        self.toDateEdit = dateEdit()

        dateRow = QHBoxLayout()
        dateRow.addWidget(self.dateSourceCombo)
        dateRow.addWidget(QLabel("From"))
        dateRow.addWidget(self.fromDateEdit)
        dateRow.addWidget(QLabel("To"))
        dateRow.addWidget(self.toDateEdit)
        dateRow.addStretch()

        self.cameraMakeEdit = QLineEdit()
        self.cameraMakeEdit.setPlaceholderText("Any (e.g. Canon)")
        self.cameraModelEdit = QLineEdit()
        self.cameraModelEdit.setPlaceholderText("Any (e.g. EOS R6)")
        self.fileNameEdit = QLineEdit()
        self.fileNameEdit.setObjectName("fileNameEdit")
        self.fileNameEdit.setPlaceholderText(
            "Any (e.g. 2041, IMG_20?1, Louise*Francois, Andy;Andie)"
        )
        self.fileNameEdit.setToolTip(
            "Keep images whose file name contains this text, anywhere in the name.\n"
            "Upper and lower case are the same.\n\n"
            "*  stands for any characters, or none: Louise*Francois\n"
            "?  stands for exactly one character: Gr?y finds Gray and Grey\n"
            ";  separates alternatives: Andy;Andie finds either"
        )
        self.fileNameEdit.setClearButtonEnabled(True)
        self.requireGpsCheck = QCheckBox("Only Images with a GPS Location")

        form = QFormLayout(self)
        form.addRow(self.filterByDateCheck, dateRow)
        form.addRow("Camera Make:", self.cameraMakeEdit)
        form.addRow("Camera Model:", self.cameraModelEdit)
        form.addRow("File Name Contains:", self.fileNameEdit)
        form.addRow(self.requireGpsCheck)
        self.updateDateControls()

    def updateDateControls(self, *_args: object) -> None:
        on = self.filterByDateCheck.isChecked()
        for widget in (self.dateSourceCombo, self.fromDateEdit, self.toDateEdit):
            widget.setEnabled(on)

    def loadFrom(self, parameters: SearchParameters) -> None:
        criteria = parameters.dateExif
        self.setChecked(criteria.enabled)
        self.filterByDateCheck.setChecked(criteria.filterByDate)
        self.dateSourceCombo.setCurrentIndex(self.dateSourceCombo.findData(criteria.dateSource))
        self.fromDateEdit.setDate(QDate(criteria.fromDate))
        self.toDateEdit.setDate(QDate(criteria.toDate))
        self.cameraMakeEdit.setText(criteria.cameraMake)
        self.cameraModelEdit.setText(criteria.cameraModel)
        self.fileNameEdit.setText(criteria.fileNameText)
        self.requireGpsCheck.setChecked(criteria.requireGps)
        self.updateDateControls()

    def applyTo(self, parameters: SearchParameters) -> None:
        criteria = parameters.dateExif
        criteria.enabled = self.isChecked()
        criteria.filterByDate = self.filterByDateCheck.isChecked()
        criteria.dateSource = DateSource(self.dateSourceCombo.currentData())
        criteria.fromDate = self.fromDateEdit.date().toPython()
        criteria.toDate = self.toDateEdit.date().toPython()
        criteria.cameraMake = self.cameraMakeEdit.text().strip()
        criteria.cameraModel = self.cameraModelEdit.text().strip()
        criteria.fileNameText = self.fileNameEdit.text().strip()
        criteria.requireGps = self.requireGpsCheck.isChecked()
