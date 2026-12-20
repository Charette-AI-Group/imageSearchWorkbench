"""Step 3, Narrow It Down: filters by date, camera and location, all optional.

Each filter is folded into a line saying what it is set to ("Any date",
'Make contains "Canon"'); a filter that is set stands out, so the ones in
force can be seen without opening any. Click a line to open it. A filter
applies once it says something - there is no section to tick.
"""

from __future__ import annotations

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from imageSearchWorkbench.models.searchParameters import DateSource, SearchParameters
from imageSearchWorkbench.services import searchSummaryService
from imageSearchWorkbench.services.searchParametersService import dateSourceLabels
from imageSearchWorkbench.ui.searchParameters.searchSection import SearchSection
from imageSearchWorkbench.ui.widgets.foldingSection import FoldingSection

dateFormat = "yyyy-MM-dd"
filterTitleWidth = 110  # px, so the summaries line up in a column


def dateEdit() -> QDateEdit:
    edit = QDateEdit()
    edit.setCalendarPopup(True)
    edit.setDisplayFormat(dateFormat)
    return edit


def divider() -> QFrame:
    """A hairline between two filters, in the colour of the step's border (stepStyle)."""
    line = QFrame()
    line.setObjectName("stepDivider")
    line.setFixedHeight(1)
    return line


class NarrowSection(SearchSection):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(3, "Narrow It Down", "Optional", parent=parent)
        self.dateRow = FoldingSection("Date", self.buildDateControls(), filterTitleWidth)
        self.cameraRow = FoldingSection("Camera", self.buildCameraControls(), filterTitleWidth)
        self.locationRow = FoldingSection("Location", self.buildLocationControls(),
                                          filterTitleWidth)
        self.rows = [self.dateRow, self.cameraRow, self.locationRow]
        self.bodyLayout.setSpacing(4)
        for index, row in enumerate(self.rows):
            if index:
                self.bodyLayout.addWidget(divider())
            self.bodyLayout.addWidget(row)
        self.updateDateControls()
        self.onFiltersChanged()

    def buildDateControls(self) -> QWidget:
        self.filterByDateCheck = QCheckBox("Filter by Date")
        self.filterByDateCheck.toggled.connect(self.updateDateControls)
        self.dateSourceCombo = QComboBox()
        for source, label in dateSourceLabels.items():
            self.dateSourceCombo.addItem(label, source)
        self.fromDateEdit = dateEdit()
        self.toDateEdit = dateEdit()
        controls = QWidget()
        row = QHBoxLayout(controls)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.filterByDateCheck)
        row.addWidget(self.dateSourceCombo)
        row.addWidget(QLabel("From"))
        row.addWidget(self.fromDateEdit)
        row.addWidget(QLabel("To"))
        row.addWidget(self.toDateEdit)
        row.addStretch()
        self.filterByDateCheck.toggled.connect(self.onFiltersChanged)
        self.dateSourceCombo.currentIndexChanged.connect(self.onFiltersChanged)
        self.fromDateEdit.dateChanged.connect(self.onFiltersChanged)
        self.toDateEdit.dateChanged.connect(self.onFiltersChanged)
        return controls

    def buildCameraControls(self) -> QWidget:
        self.cameraMakeEdit = QLineEdit()
        self.cameraMakeEdit.setPlaceholderText("Any (e.g. Canon)")
        self.cameraModelEdit = QLineEdit()
        self.cameraModelEdit.setPlaceholderText("Any (e.g. EOS R6)")
        for edit in (self.cameraMakeEdit, self.cameraModelEdit):
            edit.setClearButtonEnabled(True)
            edit.textChanged.connect(self.onFiltersChanged)
        controls = QWidget()
        form = QFormLayout(controls)
        form.setContentsMargins(0, 0, 0, 0)
        form.addRow("Camera Make:", self.cameraMakeEdit)
        form.addRow("Camera Model:", self.cameraModelEdit)
        return controls

    def buildLocationControls(self) -> QWidget:
        self.requireGpsCheck = QCheckBox("Only Images with a GPS Location")
        self.requireGpsCheck.toggled.connect(self.onFiltersChanged)
        controls = QWidget()
        layout = QVBoxLayout(controls)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.requireGpsCheck)
        return controls

    def updateDateControls(self, *_args: object) -> None:
        on = self.filterByDateCheck.isChecked()
        for widget in (self.dateSourceCombo, self.fromDateEdit, self.toDateEdit):
            widget.setEnabled(on)

    def onFiltersChanged(self, *_args: object) -> None:
        parameters = SearchParameters()
        self.applyTo(parameters)
        filters = parameters.filters
        for row, summary in ((self.dateRow, searchSummaryService.dateSummary(filters)),
                             (self.cameraRow, searchSummaryService.cameraSummary(filters)),
                             (self.locationRow, searchSummaryService.locationSummary(filters))):
            row.setSummary(summary.text, summary.isSet)
        self.changed.emit()

    def loadFrom(self, parameters: SearchParameters) -> None:
        filters = parameters.filters
        self.blockSignals(True)  # one change, said once everything is in place
        self.filterByDateCheck.setChecked(filters.filterByDate)
        self.dateSourceCombo.setCurrentIndex(self.dateSourceCombo.findData(filters.dateSource))
        self.fromDateEdit.setDate(QDate(filters.fromDate))
        self.toDateEdit.setDate(QDate(filters.toDate))
        self.cameraMakeEdit.setText(filters.cameraMake)
        self.cameraModelEdit.setText(filters.cameraModel)
        self.requireGpsCheck.setChecked(filters.requireGps)
        self.blockSignals(False)
        self.updateDateControls()
        self.onFiltersChanged()

    def applyTo(self, parameters: SearchParameters) -> None:
        filters = parameters.filters
        filters.filterByDate = self.filterByDateCheck.isChecked()
        filters.dateSource = DateSource(self.dateSourceCombo.currentData())
        filters.fromDate = self.fromDateEdit.date().toPython()
        filters.toDate = self.toDateEdit.date().toPython()
        filters.cameraMake = self.cameraMakeEdit.text().strip()
        filters.cameraModel = self.cameraModelEdit.text().strip()
        filters.requireGps = self.requireGpsCheck.isChecked()
