"""What a search found, in words: the sentence for the status bar, and the notes under it."""

from __future__ import annotations

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.searchOutcome import SearchOutcome
from imageSearchWorkbench.services.resultPagesService import pageCount

openHint = ("Double-click an image to open it in your default viewer. "
            "To rename one, click the name of the selected image, or press F2.")
groupsHint = ("Each group is a picture and its copies, one after the other; every other "
              "group is shaded.")
notRunText = "The search could not run."


def likeHint(outcome: SearchOutcome) -> str:
    return f"Each name says how alike the image is to {outcome.reference.name}."


def alikeCaption(percent: int) -> str:
    return f"{percent} % alike"


def plural(count: int, word: str, many: str | None = None) -> str:
    return f"{count:,} {word if count == 1 else many or word + 's'}"


def outcomeStatus(outcome: SearchOutcome, shown: int | None = None) -> str:
    """The search's result in a sentence; `shown` is how many are listed now, if fewer."""
    if outcome.failure:
        return notRunText
    if outcome.reference is not None:
        like = f"at least {outcome.thresholdPercent} % like {outcome.reference.name}"
        if not outcome.matchedCount:
            return f"No image {like} among the {plural(outcome.compared, 'image')} compared."
        found = f"Found {plural(outcome.matchedCount, 'image')} {like}"
        if not outcome.truncated:
            return withPages(f"{found}, the most alike first.", outcome, shown)
        listed = len(outcome.images)
        mostAlike = ("only the most alike is listed" if listed == 1
                     else f"the {listed:,} most alike are listed")
        return withPages(f"{found}; {mostAlike}.", outcome, shown)
    elif outcome.duplicates:
        if not outcome.matchedCount:
            return f"No duplicates among the {plural(outcome.compared, 'image')} compared."
        found = (f"Found {plural(outcome.groupCount, 'group')} of duplicates, "
                 f"{plural(outcome.matchedCount, 'image')} in all.")
    elif not outcome.matchedCount:
        return "No images matched the search."
    else:
        found = f"Found {plural(outcome.matchedCount, 'image')}."
    listed = len(outcome.images)
    if outcome.truncated:
        inPages = pagesPart(outcome, shown)
        return f"{found} Only the first {listed:,} are listed{', ' + inPages if inPages else ''}."
    return withPages(found, outcome, shown)


def pagesPart(outcome: SearchOutcome, shown: int | None) -> str:
    """"in pages of N" when the images listed fill more than a page, else nothing."""
    shown = len(outcome.images) if shown is None else shown
    perPage = appConfig.imagesPerPage
    return f"in pages of {perPage:,}" if pageCount(shown, perPage) > 1 else ""


def withPages(found: str, outcome: SearchOutcome, shown: int | None) -> str:
    inPages = pagesPart(outcome, shown)
    return f"{found} Shown {inPages}." if inPages else found


def leftOutNotes(outcome: SearchOutcome) -> list[str]:
    """Duplicates and Like an Image: the images not compared or not listed, and why."""
    notes: list[str] = []
    if outcome.referenceInFolders:
        notes.append(f"{outcome.reference.name} itself is in the search folders, so it is "
                     "not listed.")
    if outcome.reference is not None and outcome.truncated:
        notes.append(maxResultsNote(outcome.matchedCount - len(outcome.images),
                                    outcome.thresholdPercent))
    if outcome.notDescribed:
        notes.append(f"{plural(outcome.notDescribed, 'image')} not compared, as not "
                     "described yet: Describe Images, on the Search Parameters tab, "
                     "describes them.")
    if outcome.unreadableImages:
        notes.append(f"{plural(outcome.unreadableImages, 'file')} not compared, as "
                     f"{'it cannot' if outcome.unreadableImages == 1 else 'they cannot'} "
                     "be read as pictures.")
    return notes


def maxResultsNote(notListed: int, percent: int) -> str:
    """Like an Image: those alike enough that Maximum Results left off the list."""
    verb = "is" if notListed == 1 else "are"
    return (f"{plural(notListed, 'more image')} at least {percent} % alike {verb} not "
            "listed: Maximum Results, under More Options on the Search Parameters tab, "
            "sets how many are.")


def takenOffNote(takenOff: int, alone: int, left: int) -> str:
    """Images taken off with removed folders, and copies left with no copy in the rest."""
    verb = "was" if takenOff == 1 else "were"
    note = f"{takenOff:,} {verb} taken off with folders removed from the search folders"
    if alone:
        note += (f", and {plural(alone, 'image')} with no copy left in the rest "
                 f"{'was' if alone == 1 else 'were'} taken off too")
    return f"{note}; {left:,} left."
