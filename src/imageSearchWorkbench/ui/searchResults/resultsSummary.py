"""The summary at the top of the Search Results tab, as rich text for its label.

What was searched for, one line per criterion, then how it went: the result in
a sentence, notes on what was left out, and hints on what to do with the
images. The words come from services/searchOutcomeText.py; this only lays
them out. Results that no longer answer the Search Parameters tab are cleared,
summary and all, and in their place the tab says why, with Search Again.
"""

from __future__ import annotations

import html

from imageSearchWorkbench.models.searchOutcome import SearchOutcome
from imageSearchWorkbench.services.keptResultsService import TakenOff
from imageSearchWorkbench.services.searchOutcomeText import (
    deletedNote,
    describeHint,
    groupsHint,
    leftOutNotes,
    likeHint,
    noneLeftAfterDeleting,
    noneLeftStatus,
    notRunText,
    openHint,
    outcomeStatus,
    takenOffNote,
)

searchAgainLink = "searchAgain"  # the address of Search Again, which the view acts on
noSearchYet = "No search has been run yet. Set up a search on the Search Parameters tab."
foldersClearedText = ("The search folders were cleared, and the results of the last search "
                      "with them. Add folders on the Search Parameters tab to search again.")


# Results cleared as the form asks for something else: on the bar, after what the form says.
clearedNews = "Search results cleared."
# ...and on coming back to the tab, which says it at more length.
changedStatus = "The search parameters have changed, so the search results were cleared."


def clearedHtml(why: str, again: str) -> str:
    """In place of results that were cleared: `why`, then Search Again and `again`."""
    return (f"<p>{html.escape(why)}</p>"
            f'<p><a href="{searchAgainLink}">Search Again</a> {html.escape(again)}</p>')


def noneLeftHtml(found: int) -> str:
    """In place of a search none of whose `found` images is in the search folders now."""
    return clearedHtml(noneLeftStatus(found), "looks in the folders listed now.")


def allDeletedHtml(inGroups: bool) -> str:
    """In place of a search whose images were all deleted, or left with no copy."""
    return clearedHtml(noneLeftAfterDeleting(inGroups), "looks in the folders as they are now.")


changedHtml = clearedHtml(
    "The search parameters have changed since the last search, so its results were cleared.",
    "searches as the Search Parameters tab is set now.")


def summaryHtml(criteriaLines: list[str], footer: str) -> str:
    """The criteria searched for, as a list, then `footer`: how the search went."""
    items = "".join(f"<li>{html.escape(line)}</li>" for line in criteriaLines)
    return f"<b>Searching for</b><ul>{items}</ul>{footer}"


def outcomeHtml(outcome: SearchOutcome, found: int, inGroups: bool, takenOff: TakenOff) -> str:
    """How the search went; `found` is how many images are listed now, after any taken off."""
    if outcome.failure:
        return f"<b>{notRunText}</b><br>" + html.escape(outcome.failure).replace("\n", "<br>")
    parts = [f"<b>{html.escape(outcomeStatus(outcome, found))}</b>"]
    if takenOff.withFolders:
        parts.append("<i>" + html.escape(takenOffNote(
            takenOff.withFolders, takenOff.aloneAfterFolders, found)) + "</i>")
    if takenOff.deleted:
        parts.append("<i>" + html.escape(deletedNote(
            takenOff.deleted, takenOff.aloneAfterDeleting, found)) + "</i>")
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
