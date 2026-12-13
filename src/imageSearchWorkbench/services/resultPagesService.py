"""Splitting search results into pages, and which page buttons to offer.

Pages are numbered from 1. The buttons work like those under a web search's
results: the first and last page are always offered, with the pages around
the current one, and a gap of hidden pages is shown as an ellipsis (None).
The row keeps the same length wherever you are, so the buttons do not jump
about under the mouse as you go from page to page.
"""

from __future__ import annotations

import math

pagesAround = 2  # page buttons either side of the current page
allPagesUpTo = 9  # this many pages or fewer: a button for every one


def pageCount(total: int, perPage: int) -> int:
    """How many pages `total` images take; none for no images."""
    return math.ceil(total / perPage) if total > 0 and perPage > 0 else 0


def clampPage(page: int, count: int) -> int:
    return max(1, min(page, count))


def pageSlice(page: int, perPage: int) -> slice:
    """The part of the whole list of images that `page` shows."""
    start = (page - 1) * perPage
    return slice(start, start + perPage)


def pageNumbers(current: int, count: int) -> list[int | None]:
    """The page buttons to offer, in order; None where pages are left out.

    With 20 pages: 1 2 3 4 5 6 7 ... 20 near the start,
    1 ... 8 9 10 11 12 ... 20 in the middle, and 1 ... 14 15 16 17 18 19 20 near the end.
    """
    if count <= allPagesUpTo:
        return list(range(1, count + 1))
    edge = 2 * pagesAround + 3  # buttons before the gap while near an end
    wanted = {1, count, *range(current - pagesAround, current + pagesAround + 1)}
    if current <= pagesAround + 3:
        wanted.update(range(1, edge + 1))
    if current >= count - pagesAround - 2:
        wanted.update(range(count - edge + 1, count + 1))
    shown: list[int | None] = []
    previous = 0
    for page in sorted(page for page in wanted if 1 <= page <= count):
        if page - previous == 2:
            shown.append(previous + 1)  # one page left out: offer it rather than "..."
        elif page - previous > 2:
            shown.append(None)
        shown.append(page)
        previous = page
    return shown


def describeView(first: int, last: int, total: int) -> str:
    """What is on screen, counted in all the images found (from 0 here, from 1 in words).

    Currently viewing image 602 of 1,298, or images 601-612 of 1,298 for a row.
    """
    if first == last:
        return f"Currently viewing image {first + 1:,} of {total:,}"
    return f"Currently viewing images {first + 1:,}–{last + 1:,} of {total:,}"


def describePage(page: int, perPage: int, total: int) -> str:
    """The images a page shows, in words: Images 501-1,000 of 2,345."""
    first = (page - 1) * perPage + 1
    last = min(page * perPage, total)
    if first == last:
        return f"Image {first:,} of {total:,}"
    return f"Images {first:,}–{last:,} of {total:,}"
