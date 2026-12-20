"""Which parts of a picture are described: the whole of it, then overlapping tiles.

A car filling a tenth of a photograph is a small part of the whole picture's
description; in a tile around it, it is most of it. With a grid of 3, nine
half-size tiles overlap by half each way, so anything up to about a quarter of
the picture across lies wholly inside one of them.

A box is (left, top, right, bottom), each a fraction of the picture's width or
height, so it holds at whatever size the picture is read.
"""

from __future__ import annotations

Box = tuple[float, float, float, float]

wholePicture: Box = (0.0, 0.0, 1.0, 1.0)


def tileBoxes(grid: int) -> list[Box]:
    """The whole picture first, then `grid` x `grid` tiles, row by row, overlapping by half."""
    if grid < 2:
        return [wholePicture]
    size = 2 / (grid + 1)
    starts = [index / (grid + 1) for index in range(grid)]
    return [wholePicture] + [(left, top, left + size, top + size)
                             for top in starts for left in starts]


def pixelBox(box: Box, width: int, height: int) -> tuple[int, int, int, int]:
    """`box` in pixels of a `width` x `height` picture: (x, y, width, height), at least 1 x 1."""
    left, top = round(box[0] * width), round(box[1] * height)
    right, bottom = round(box[2] * width), round(box[3] * height)
    return left, top, max(1, right - left), max(1, bottom - top)
