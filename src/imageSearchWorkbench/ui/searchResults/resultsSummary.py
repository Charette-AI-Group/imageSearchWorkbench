"""The summary at the top of the Search Results tab, as rich text for its label.

What was searched for, one line per criterion, then how it went: the result in
a sentence, notes on what was left out, and hints on what to do with the
images. The words come from services/searchOutcomeText.py; this only lays
them out.
"""

from __future__ import annotations

import html

from imageSearchWorkbench.models.searchOutcome import SearchOutcome
from imageSearchWorkbench.services.searchOutcomeText import (
    describeHint,
    groupsHint,
    leftOutNotes,
    likeHint,
    notRunText,
    openHint,
    outcomeStatus,
    takenOffNote,
)

searchAgainLink = "searchAgain"  # the address of Search Again, which the view acts on
changedSinceText = "The search parameters have changed since this search."


def summaryHtml(criteriaLines: list[str], footer: str, changedSince: bool = False) -> str:
    """The criteria searched for, as a list, then `footer`: how the search went.

    `changedSince`: the Search Parameters tab no longer asks for what is listed,
    so it says so first, with Search Again to search as the tab is set now.
    """
    items = "".join(f"<li>{html.escape(line)}</li>" for line in criteriaLines)
    notice = ""
    if changedSince:
        notice = (f"<p><b>{changedSinceText}</b> The results are still those of the search "
                  f'listed below. <a href="{searchAgainLink}">Search Again</a></p>')
    return f"{notice}<b>Searching for</b><ul>{items}</ul>{footer}"


def outcomeHtml(outcome: SearchOutcome, found: int, inGroups: bool, takenOff: int,
                alone: int) -> str:
    """How the search went; `found` is how many images are listed now, after any taken off."""
    if outcome.failure:
        return f"<b>{notRunText}</b><br>" + html.escape(outcome.failure).replace("\n", "<br>")
    parts = [f"<b>{html.escape(outcomeStatus(outcome, found))}</b>"]
    if takenOff:
        parts.append("<i>" + html.escape(takenOffNote(takenOff, alone, found)) + "</i>")
    if found:
        hints = (groupsHint if inGroups
                 else likeHint(outcome) if outcome.reference is not None
                 else describeHint if outcome.query else "")
        parts.append(html.escape(f"{hints} {openHint}".strip()))
    parts.extend(f"<i>{html.escape(note)}</i>" for note in leftOutNotes(outcome))
    if outcome.notApplied:
        parts.append("<i>Not applied yet (still being developed): "
                     + html.escape(", ".join(outcome.notApplied)) + "</i>")
    if outcome.unreadableFolders:
        parts.append("<i>Could not read: " + html.escape(
            ", ".join(str(path) for path in outcome.unreadableFolders)) + "</i>")
    return "<br>".join(parts)
