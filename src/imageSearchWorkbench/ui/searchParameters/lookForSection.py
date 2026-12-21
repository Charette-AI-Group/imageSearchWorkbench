"""Step 2, What to Look For: the file name first, then what the images look like.

File Name Contains works with every kind of search, so it leads. Under it, a
check box turns on searching by what images show, off at first: off, the kind
is Anything and the cards wait, greyed; on, one card per kind of search, the
last chosen still chosen. Only the chosen card's options are shown. The kinds
whose engines are still being developed say so on their cards, rather than
only after a search.
Under the options of the kinds that compare what images show, the image
index they need: how many images are indexed, and indexing the rest.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QGridLayout,
    QSizePolicy,
    QStackedWidget,
    QWidget,
)

from imageSearchWorkbench.models.searchParameters import (
    SearchKind,
    SearchParameters,
    SimilarityMethod,
)
from imageSearchWorkbench.services.imageSearchService import kindsNotAppliedYet
from imageSearchWorkbench.services.searchParametersService import kindLabels, needsImageIndex
from imageSearchWorkbench.ui.imageIndex.imageIndexBar import ImageIndexBar
from imageSearchWorkbench.ui.searchParameters.descriptionPanel import DescriptionPanel
from imageSearchWorkbench.ui.searchParameters.fileNameBox import FileNameBox
from imageSearchWorkbench.ui.searchParameters.searchSection import SearchSection
from imageSearchWorkbench.ui.searchParameters.similarityPanel import SimilarityPanel
from imageSearchWorkbench.ui.widgets.choiceCard import ChoiceCard
from imageSearchWorkbench.ui.widgets.textTones import toneLabel

comingSoonText = "Coming Soon"
byContentText = "Also Search by What Images Show"
byContentTip = ("Find copies among your images, images like one you pick, or images "
                "matching words you type")
# The cards, in order; the first is chosen when the box is first ticked.
cardKinds = (SearchKind.duplicates, SearchKind.similarTo, SearchKind.description)
kindDescriptions = {
    SearchKind.duplicates: "Copies among your images",
    SearchKind.similarTo: "Copies of, or like, one you pick",
    SearchKind.description: "Matches words you type",
}
# Kinds a search cannot apply yet: imageSearchService.kindsNotAppliedYet.
comingSoon = set(kindsNotAppliedYet)
anythingHint = "Every image whose name matches, narrowed by the filters below."


class LookForSection(SearchSection):
    submitted = Signal()  # Enter in File Name Contains or the description

    def __init__(self, parent: QWidget | None = None) -> None:
        # Optional as step 3 is: left as it is, the name empty and the box unticked, the
        # search lists every image.
        super().__init__(2, "What to Look For", "Optional", parent=parent)
        self.nameBox = FileNameBox()
        self.nameBox.textChanged.connect(self.changed)
        self.nameBox.submitted.connect(self.submitted)

        self.byContentCheck = QCheckBox(byContentText)
        self.byContentCheck.setObjectName("byContentCheck")
        self.byContentCheck.setToolTip(byContentTip)

        self.kindGroup = QButtonGroup(self)
        self.kindGroup.setExclusive(True)
        self.cards: dict[SearchKind, ChoiceCard] = {}
        cardRow = QGridLayout()
        cardRow.setHorizontalSpacing(8)
        badged = any(kind in comingSoon for kind in cardKinds)  # else no card has the row
        for column, kind in enumerate(cardKinds):
            card = ChoiceCard(kindLabels[kind], kindDescriptions[kind],
                              comingSoonText if kind in comingSoon else "", badged)
            self.kindGroup.addButton(card, column)
            self.cards[kind] = card
            cardRow.addWidget(card, 0, column)
            cardRow.setColumnStretch(column, 1)
        self.cards[cardKinds[0]].setChecked(True)

        self.anythingPage = toneLabel(anythingHint, "muted", wrap=True)
        self.similarityPanel = SimilarityPanel()
        self.similarityPanel.changed.connect(self.changed)
        self.similarityPanel.methodCombo.currentIndexChanged.connect(self.showIndexBarIfNeeded)
        self.descriptionPanel = DescriptionPanel()
        self.descriptionPanel.changed.connect(self.changed)
        self.descriptionPanel.submitted.connect(self.submitted)
        self.optionsStack = QStackedWidget()
        for page in (self.anythingPage, self.similarityPanel, self.descriptionPanel):
            self.optionsStack.addWidget(page)

        self.bodyLayout.addWidget(self.nameBox)
        self.bodyLayout.addSpacing(6)
        self.bodyLayout.addWidget(self.byContentCheck)
        self.bodyLayout.addLayout(cardRow)
        self.bodyLayout.addWidget(self.optionsStack)
        self.indexBar = ImageIndexBar()
        self.bodyLayout.addWidget(self.indexBar)
        self.kindGroup.idToggled.connect(self.onCardToggled)
        self.byContentCheck.toggled.connect(self.onByContentToggled)
        self.setKind(SearchKind.anything)

    def kind(self) -> SearchKind:
        """Anything while the box is off; otherwise the chosen card's kind."""
        if not self.byContentCheck.isChecked():
            return SearchKind.anything
        return cardKinds[max(self.kindGroup.checkedId(), 0)]

    def setKind(self, kind: SearchKind) -> None:
        """Anything turns the box off and keeps the card chosen; any other kind turns it on."""
        if kind != SearchKind.anything:
            self.cards[kind].setChecked(True)
        self.byContentCheck.setChecked(kind != SearchKind.anything)
        self.showKind()

    def showKind(self) -> None:
        for card in self.cards.values():
            card.setEnabled(self.byContentCheck.isChecked())
        self.showOptionsOf(self.kind())

    def onByContentToggled(self, _checked: bool) -> None:
        self.showKind()
        self.changed.emit()

    def usePicture(self, picture: Path, atLeastPercent: int | None = None) -> None:
        """Look for images like `picture`; at least `atLeastPercent` alike, if given."""
        self.similarityPanel.setPicture(picture)
        if atLeastPercent is not None:
            self.similarityPanel.raiseTo(atLeastPercent)
        if self.kind() != SearchKind.similarTo:
            self.setKind(SearchKind.similarTo)
            self.changed.emit()

    def onCardToggled(self, _id: int, checked: bool) -> None:
        if checked and self.byContentCheck.isChecked():
            self.showOptionsOf(self.kind())
            self.changed.emit()

    def showOptionsOf(self, kind: SearchKind) -> None:
        page = {SearchKind.anything: self.anythingPage,
                SearchKind.description: self.descriptionPanel}.get(kind, self.similarityPanel)
        self.similarityPanel.setKind(kind)
        # A stack is as tall as its tallest page unless the others give way.
        for index in range(self.optionsStack.count()):
            other = self.optionsStack.widget(index)
            policy = (QSizePolicy.Policy.Preferred if other is page
                      else QSizePolicy.Policy.Ignored)
            other.setSizePolicy(policy, policy)
        self.optionsStack.setCurrentWidget(page)
        # Its layout sizes it to the section; adjustSize() left it at its own width
        # once the cards had been turned off and on.
        self.optionsStack.updateGeometry()
        self.showIndexBarIfNeeded()

    def showIndexBarIfNeeded(self) -> None:
        method = SimilarityMethod(self.similarityPanel.methodCombo.currentData())
        kind = self.kind()
        self.indexBar.setWanted(needsImageIndex(kind, method),
                                withText=kind == SearchKind.description)

    def loadFrom(self, parameters: SearchParameters) -> None:
        self.nameBox.setText(parameters.fileNameText)
        self.similarityPanel.loadFrom(parameters.similarity)
        self.descriptionPanel.loadFrom(parameters.textSearch)
        self.setKind(parameters.kind)

    def applyTo(self, parameters: SearchParameters) -> None:
        parameters.fileNameText = self.nameBox.text().strip()
        parameters.kind = self.kind()
        self.similarityPanel.applyTo(parameters.similarity)
        self.descriptionPanel.applyTo(parameters.textSearch)
