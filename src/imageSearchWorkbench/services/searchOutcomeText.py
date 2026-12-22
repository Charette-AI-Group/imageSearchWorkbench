"""What a search found, in words: the sentence for the status bar, and the notes under it."""

from __future__ import annotations

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.searchOutcome import SearchOutcome
from imageSearchWorkbench.models.searchParameters import SimilarityMethod
from imageSearchWorkbench.services.resultPagesService import pageCount

openHint = ("Double-click an image to open it in your default viewer. "
            "To rename one, click the name of the selected image, or press F2.")
groupsHint = ("Each group is a picture and its copies, one after the other; every other "
              "group is shaded.")
describeHint = ("The list is as long as Maximum Results asks, whatever the images show, so "
                "the last ones may not show it at all.")
cropNote = ("If it is a scanned print, or was cut from a larger picture, choose Cropped or "
            "Printed Copy as the Method, under More Options on the Search Parameters tab: "
            "it looks for the original.")
notRunText = "The search could not run."


def likeHint(outcome: SearchOutcome) -> str:
    return f"Each name says how alike the image is to {outcome.reference.name}."


def alikeCaption(percent: int) -> str:
    return f"{percent} % alike"


def sizeText(size: int) -> str:
    """A file's size as File Explorer's Size column gives it: in whole KB, rounded up."""
    return f"{-(-size // 1024):,} KB"


def plural(count: int, word: str, many: str | None = None) -> str:
    return f"{count:,} {word if count == 1 else many or word + 's'}"


def outcomeStatus(outcome: SearchOutcome, shown: int | None = None) -> str:
    """The search's result in a sentence; `shown` is how many are listed now, if fewer."""
    if outcome.failure:
        return notRunText
    if outcome.query:
        return withPages(describedStatus(outcome), outcome, shown)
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


def describedStatus(outcome: SearchOutcome) -> str:
    """Describe It: how many are listed, of how many could be compared."""
    quoted = f'"{outcome.query}"'
    listed, compared = len(outcome.images), outcome.compared
    if not listed:
        return f"No indexed images to compare with {quoted}."
    if compared == 1:
        return f"Only one image could be compared with {quoted}."
    if listed == compared:
        return f"All {compared:,} images compared, the best match for {quoted} first."
    if listed == 1:
        return f"The image that best matches {quoted}, of {compared:,} compared."
    return (f"The {listed:,} images that best match {quoted}, of {compared:,} compared, "
            "the best first.")


def pagesPart(outcome: SearchOutcome, shown: int | None) -> str:
    """"in pages of N" when the images listed fill more than a page, else nothing."""
    shown = len(outcome.images) if shown is None else shown
    perPage = appConfig.imagesPerPage
    return f"in pages of {perPage:,}" if pageCount(shown, perPage) > 1 else ""


def withPages(found: str, outcome: SearchOutcome, shown: int | None) -> str:
    inPages = pagesPart(outcome, shown)
    return f"{found} Shown {inPages}." if inPages else found


def leftOutNotes(outcome: SearchOutcome) -> list[str]:
    """Duplicates, Like an Image and Describe It: the images not compared or not listed,
    and why."""
    notes: list[str] = []
    if outcome.referenceInFolders:
        notes.append(f"{outcome.reference.name} itself is in the search folders, so it is "
                     "not listed.")
    if (outcome.method == SimilarityMethod.perceptualHash and outcome.compared
            and not outcome.matchedCount):
        notes.append(cropNote)
    if outcome.reference is not None and outcome.truncated:
        notes.append(maxResultsNote(outcome.matchedCount - len(outcome.images),
                                    outcome.thresholdPercent))
    if outcome.query and 0 < len(outcome.images) < outcome.compared:
        notes.append(lessWellNote(outcome.compared - len(outcome.images)))
    if outcome.notDescribed:
        notes.append(f"{plural(outcome.notDescribed, 'image')} not compared, as not "
                     "indexed yet: Index Images, on the Search Parameters tab, "
                     "indexes them.")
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


def lessWellNote(notListed: int) -> str:
    """Describe It: the images compared that Maximum Results left off the list."""
    verbs = "matches less well is" if notListed == 1 else "match less well are"
    return (f"{plural(notListed, 'more image')} that {verbs} not listed: Maximum Results, "
            "under More Options on the Search Parameters tab, sets how many are.")


def takenOffNote(takenOff: int, alone: int, left: int) -> str:
    """Images taken off with removed folders, and copies left with no copy in the rest."""
    verb = "was" if takenOff == 1 else "were"
    note = f"{takenOff:,} {verb} taken off with folders removed from the search folders"
    if alone:
        note += (f", and {plural(alone, 'image')} with no copy left in the rest "
                 f"{'was' if alone == 1 else 'were'} taken off too")
    return f"{note}; {left:,} left."


def takenOffStatus(dropped: int, alone: int, left: int) -> str:
    """The status bar's news when removing search folders took images off the results."""
    alsoAlone = f", and {alone:,} with no copy left," if alone else ""
    return (f"{plural(dropped, 'image')} from removed folders{alsoAlone} taken off the "
            f"search results; {left:,} left.")


def deletedNote(deleted: int, alone: int, left: int) -> str:
    """Images moved to the Recycle Bin since the search, and copies left with no copy."""
    note = f"{deleted:,} {'was' if deleted == 1 else 'were'} moved to the Recycle Bin"
    if alone:
        note += (f", and {plural(alone, 'image')} with no copy left "
                 f"{'was' if alone == 1 else 'were'} taken off the list too")
    return f"{note}; {left:,} left."


def deletedStatus(name: str, alone: str = "") -> str:
    """The status bar's news of an image deleted; `alone` is the last copy of it, if one was
    left by itself, and so taken off the list of duplicates."""
    news = f"Moved {name} to the Recycle Bin"
    return (f"{news}, and took {alone} off the list, as it has no copy left." if alone
            else f"{news}.")


def noneLeftAfterDeleting(inGroups: bool) -> str:
    """The last image listed, or the last with a copy, was deleted: the results go."""
    what = "No image found has a copy left" if inGroups else "No image found is left"
    return f"{what}, so the search results were cleared."


def noneLeftStatus(found: int) -> str:
    """The search folders changed and none of the `found` images is in them: the results go."""
    if found == 1:
        return ("The image found is not in the search folders now, so the search results "
                "were cleared.")
    if found:
        return (f"None of the {found:,} images found are in the search folders now, so the "
                "search results were cleared.")
    return "The search folders have changed, so the results of the last search were cleared."
