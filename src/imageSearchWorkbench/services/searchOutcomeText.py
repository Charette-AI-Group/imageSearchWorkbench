"""What a search found, in words: the sentence for the status bar, and the notes under it."""

from __future__ import annotations

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.searchOutcome import SearchOutcome
from imageSearchWorkbench.services.resultPagesService import pageCount

openHint = ("Double-click an image to open it in your default viewer. "
            "To rename one, click the name of the selected image, or press F2.")
groupsHint = ("Each group is a picture and its copies, one after the other; every other "
              "group is shaded.")


def plural(count: int, word: str, many: str | None = None) -> str:
    return f"{count:,} {word if count == 1 else many or word + 's'}"


def outcomeStatus(outcome: SearchOutcome, shown: int | None = None) -> str:
    """The search's result in a sentence; `shown` is how many are listed now, if fewer."""
    if outcome.duplicates:
        if not outcome.matchedCount:
            return f"No duplicates among the {plural(outcome.compared, 'image')} compared."
        found = (f"Found {plural(outcome.groupCount, 'group')} of duplicates, "
                 f"{plural(outcome.matchedCount, 'image')} in all.")
    elif not outcome.matchedCount:
        return "No images matched the search."
    else:
        found = f"Found {plural(outcome.matchedCount, 'image')}."
    listed, perPage = len(outcome.images), appConfig.imagesPerPage
    shown = listed if shown is None else shown
    inPages = f"in pages of {perPage:,}" if pageCount(shown, perPage) > 1 else ""
    if outcome.truncated:
        found += f" Only the first {listed:,} are listed{', ' + inPages if inPages else ''}."
    elif inPages:
        found += f" Shown {inPages}."
    return found


def leftOutNotes(outcome: SearchOutcome) -> list[str]:
    """Duplicates: the images that could not be compared, and why."""
    notes: list[str] = []
    if outcome.notDescribed:
        notes.append(f"{plural(outcome.notDescribed, 'image')} not compared, as not "
                     "described yet: Describe Images, on the Search Parameters tab, "
                     "describes them.")
    if outcome.unreadableImages:
        notes.append(f"{plural(outcome.unreadableImages, 'file')} not compared, as "
                     f"{'it cannot' if outcome.unreadableImages == 1 else 'they cannot'} "
                     "be read as pictures.")
    return notes


def takenOffNote(takenOff: int, alone: int, left: int) -> str:
    """Images taken off with removed folders, and copies left with no copy in the rest."""
    verb = "was" if takenOff == 1 else "were"
    note = f"{takenOff:,} {verb} taken off with folders removed from the search folders"
    if alone:
        note += (f", and {plural(alone, 'image')} with no copy left in the rest "
                 f"{'was' if alone == 1 else 'were'} taken off too")
    return f"{note}; {left:,} left."
