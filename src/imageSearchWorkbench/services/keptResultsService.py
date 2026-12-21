"""Search results after the search was changed: whether they stay, and which images.

Results stay only while the form asks for the same search, or the same in
part of its folders: some taken away, or one narrowed to its subfolders when
they were searched too (stillAnswers). Any other change and they no longer
answer it, so they go.

Of results that stay, an image stays while a folder still listed - searched as
the results were, with or without its subfolders - would find it
(imageSearchService.imagesStillIn). A Duplicates group stays only while two of
its images do, so an image whose copies all went goes too; a Like an Image
list keeps each image's percentage with it.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from pathlib import Path

from imageSearchWorkbench.models.searchParameters import SearchParameters
from imageSearchWorkbench.services.duplicates import groupLabels
from imageSearchWorkbench.services.imageSearchService import folderKey, imagesStillIn, keyIsIn
from imageSearchWorkbench.services.searchParametersService import describe


def stillAnswers(asked: SearchParameters, form: SearchParameters) -> bool:
    """Whether the results of the search `asked` still answer what `form` asks for.

    Compared as the summary lists them, so a setting not in use (how alike,
    say, with no Like an Image search) changes nothing.
    """
    folders = asked.folder.folders
    sameFolders = dataclasses.replace(
        form, folder=dataclasses.replace(form.folder, folders=list(folders)))
    if describe(sameFolders) != describe(asked):
        return False  # something besides the folders changed
    roots = [folderKey(folder) for folder in folders]
    include = asked.folder.includeSubfolders
    return all(any(keyIsIn(folderKey(folder), root, include) for root in roots)
               for folder in form.folder.folders)


@dataclass
class KeptResults:
    found: list[Path]  # the images that stay, in their order
    groupOf: list[int]  # Duplicates: their groups, renumbered; else empty
    alike: list[int]  # Like an Image: how alike each is, in %; else empty
    dropped: int  # images that went with their folders
    alone: int  # Duplicates: images that went for having no copy left


def keepCovered(found: list[Path], groupOf: list[int], alike: list[int],
                folders: list[Path], includeSubfolders: bool) -> KeptResults:
    """The results `found` (with `groupOf` and `alike` beside them, either may be
    empty) less the images none of `folders` holds."""
    kept = imagesStillIn(found, folders, includeSubfolders)
    dropped = len(found) - len(kept)
    alone = 0
    if groupOf and dropped:
        kept, groupOf, alone = groupLabels.keepGroups(found, groupOf, kept)
    if alike and dropped:
        alikeOf = dict(zip(found, alike, strict=True))
        alike = [alikeOf[image] for image in kept]
    return KeptResults(kept, list(groupOf), list(alike), dropped, alone)


def nearestKept(before: list[Path], kept: list[Path], viewed: int) -> int:
    """Where in `kept` the image `before[viewed]` is now, or the next one still there."""
    stays = set(kept)
    earlier = sum(1 for image in before[:viewed] if image in stays)
    return min(earlier, max(0, len(kept) - 1))
