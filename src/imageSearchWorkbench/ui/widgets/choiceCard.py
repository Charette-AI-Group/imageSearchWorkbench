"""A large button that is one of several choices, with a line saying what it does.

Cards in one exclusive QButtonGroup act as radio buttons that read better:
the chosen one is outlined in the accent colour. A badge under the line marks
a choice that is still being developed. Without one, a card is its title and
line, unless another card in its row has a badge: then it keeps the badge's
room empty (keepBadgeRow), so the cards in the row stay the same height. A card
turned off is flat and greyed, and the chosen one is not outlined then: none
of them applies.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from imageSearchWorkbench.ui.widgets.textTones import setTone, toneLabel

# A card not chosen, or turned off, is outlined in the grey of the line under its
# title: mid is all but the background's own colour on a dark theme, so the
# cards lost their edges.
cardStyle = """
QPushButton#choiceCard {
    border: 1px solid palette(placeholder-text); border-radius: 6px;
    background: palette(base); padding: 0px;
}
QPushButton#choiceCard:hover { border-color: palette(highlight); }
QPushButton#choiceCard:checked {
    border: 2px solid palette(highlight); background: palette(alternate-base);
}
QPushButton#choiceCard:focus { border-color: palette(highlight); }
QPushButton#choiceCard:disabled, QPushButton#choiceCard:checked:disabled {
    border: 1px solid palette(placeholder-text); background: palette(window);
}
"""


class ChoiceCard(QPushButton):
    def __init__(self, title: str, description: str, badge: str = "",
                 keepBadgeRow: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("choiceCard")
        self.setCheckable(True)
        self.setAutoExclusive(False)  # the group decides
        self.setStyleSheet(cardStyle)
        self.setAccessibleName(title)
        self.setAccessibleDescription(f"{description}. {badge}".strip())
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self.titleLabel = QLabel(title)
        font = QFont(self.titleLabel.font())
        font.setBold(True)
        self.titleLabel.setFont(font)
        self.descriptionLabel = toneLabel(description, "muted")
        self.badgeLabel = toneLabel(badge or " ", "accent")
        small = QFont(self.badgeLabel.font())
        small.setPointSizeF(small.pointSizeF() * 0.85)
        self.badgeLabel.setFont(small)
        policy = self.badgeLabel.sizePolicy()
        policy.setRetainSizeWhenHidden(keepBadgeRow)  # as tall as a card with a badge
        self.badgeLabel.setSizePolicy(policy)
        self.badgeLabel.setVisible(bool(badge))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(2)
        for label in (self.titleLabel, self.descriptionLabel, self.badgeLabel):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            layout.addWidget(label)

    def title(self) -> str:
        return self.titleLabel.text()

    def changeEvent(self, event: QEvent) -> None:
        # The accent turned off is a dark blue on dark themes: grey reads better.
        if event.type() == QEvent.Type.EnabledChange:
            setTone(self.badgeLabel, "accent" if self.isEnabled() else "muted")
        super().changeEvent(event)

    def sizeHint(self) -> QSize:
        return self.layout().sizeHint()

    def minimumSizeHint(self) -> QSize:
        return self.layout().minimumSize()
