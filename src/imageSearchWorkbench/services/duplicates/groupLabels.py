"""Duplicates on the Search Results tab: saying which group an image is in, and keeping
the groups whole when images are taken off.

The images found are listed group by group, with `groupOf` beside them: the
group of each, numbered from 1 in the order listed. Groups are renumbered
whenever some are taken off, so the numbers always run 1, 2, 3... and never
go down, which lets a group's first and last image be found by bisection.
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import Counter
from pathlib import Path


def captionAt(groupOf: list[int], index: int) -> str:
    """Group 5 of 120, copy 2 of 3, for the image at `index`."""
    group = groupOf[index]
    start, end = bisect_left(groupOf, group), bisect_right(groupOf, group)
    return f"Group {group:,} of {groupOf[-1]:,}, copy {index - start + 1} of {end - start}"


def captionsFor(groupOf: list[int], rows: range) -> list[str]:
    return [captionAt(groupOf, index) for index in rows]


def shadedRows(groupOf: list[int]) -> list[bool]:
    """Every other group shaded, so where one ends and the next starts shows."""
    return [group % 2 == 0 for group in groupOf]


def describeGroupView(groupOf: list[int], first: int, last: int) -> str:
    """What is on screen, by group: Currently viewing group 5 of 120, copy 2 of 3."""
    if not groupOf:
        return ""
    total = groupOf[-1]
    if first == last:
        caption = captionAt(groupOf, first)
        return f"Currently viewing {caption[0].lower()}{caption[1:]}"
    if groupOf[first] == groupOf[last]:
        return f"Currently viewing group {groupOf[first]:,} of {total:,}"
    return f"Currently viewing groups {groupOf[first]:,}–{groupOf[last]:,} of {total:,}"


def keepGroups(found: list[Path], groupOf: list[int],
               kept: list[Path]) -> tuple[list[Path], list[int], int]:
    """(the images of `kept` whose group still has two, their groups renumbered,
    how many were dropped for having no copy left).

    `kept` is `found` with some images taken off, in the same order.
    """
    stays = set(kept)
    remaining = [(image, group) for image, group in zip(found, groupOf) if image in stays]
    sizes = Counter(group for _image, group in remaining)
    numbers: dict[int, int] = {}
    images: list[Path] = []
    groups: list[int] = []
    for image, group in remaining:
        if sizes[group] < 2:
            continue
        images.append(image)
        groups.append(numbers.setdefault(group, len(numbers) + 1))
    return images, groups, len(remaining) - len(images)
