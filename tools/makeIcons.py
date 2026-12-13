"""Draw Image Search Workbench's application icon, the way 26activeControlBeam&Plate draws its own.

The icon is drawn with QPainter *at each size* rather than scaled down from
one large rendering, because a 16 px icon shrunk from 256 px is mush - its
strokes fall below a pixel and the shape stops reading. Each size thickens
its strokes and drops detail as it shrinks.

The artwork is the app in one picture: a photograph - a sun over two hills -
with a magnifying glass over it, the far hill's peak drawn larger inside the
lens. On a warm sunset-orange tile, so it is not taken for one of the group's
indigo apps or the blue-teal Active Control Beam & Plate.

    python tools/makeIcons.py

Writes ``src/imageSearchWorkbench/resources/imageSearchWorkbench.ico``
(16 to 256 px) and a 1024 px PNG of the same drawing. The app finds them
through ``appConfig``, never by path.
"""

from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

# Before any QApplication exists: draw on the real platform, not offscreen.
os.environ.pop("QT_QPA_PLATFORM", None)

repo = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo / "src"))
outputDir = repo / "src" / "imageSearchWorkbench" / "resources"
stem = "imageSearchWorkbench"

from PySide6.QtCore import QBuffer, QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QBrush,
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)
from PySide6.QtWidgets import QApplication  # noqa: E402

# What a .ico carries: 16 is the title bar and taskbar, 256 the extra-large
# view in Explorer; the sizes between are what Windows picks at other DPIs.
iconSizes = (16, 24, 32, 48, 64, 128, 256)

tileTop = QColor("#F59A45")
tileBottom = QColor("#B8411C")
paperColour = QColor("#FFFFFF")  # the photograph's white border
skyTop = QColor("#7CC4F2")
skyBottom = QColor("#D4EEFF")
sunColour = QColor("#FFD23F")
farHillColour = QColor("#5DAA6B")
nearHillColour = QColor("#2F7A4F")
glassColour = QColor(255, 255, 255, 70)  # the lens, a little brighter than what it covers
rimColour = QColor("#2A1C16")
glintColour = QColor(255, 255, 255, 200)


def roundPen(colour: QColor, width: float) -> QPen:
    pen = QPen(QBrush(colour), width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def isSmall(size: int) -> bool:
    return size < 32


def photoRect(size: int) -> QRectF:
    """The photograph, up and to the left so the glass can sit over its corner."""
    if isSmall(size):  # bigger on the tile: there is little room for anything else
        return QRectF(size * 0.08, size * 0.14, size * 0.74, size * 0.58)
    return QRectF(size * 0.12, size * 0.17, size * 0.66, size * 0.5)


def border(size: int) -> float:
    """The photograph's white border; at least a pixel and a half, or it is lost."""
    return max(1.5, size * (0.06 if isSmall(size) else 0.035))


def pictureRect(size: int) -> QRectF:
    """The picture inside the photograph's white border."""
    inset = border(size)
    return photoRect(size).adjusted(inset, inset, -inset, -inset)


def lens(size: int) -> tuple[QPointF, float]:
    """The lens's centre and radius.

    Large, it sits just under the far hill's peak, so what it magnifies is a
    hilltop against the sky - a plain patch of hill would read as a green
    ball. Small, it shows no close-up and moves down and right, off the
    photograph's middle.
    """
    if isSmall(size):
        return QPointF(size * 0.6, size * 0.6), size * 0.21
    picture = pictureRect(size)
    return (QPointF(picture.left() + picture.width() * 0.72,
                    picture.top() + picture.height() * 0.5), size * 0.19)


def rimWidth(size: int) -> float:
    return max(2.0, size * (0.1 if isSmall(size) else 0.065))


def drawTile(painter: QPainter, size: int) -> None:
    # Tighter corners when small, or the rounding eats the artwork.
    radius = size * (0.18 if isSmall(size) else 0.22)
    tile = QLinearGradient(QPointF(0, 0), QPointF(0, size))
    tile.setColorAt(0.0, tileTop)
    tile.setColorAt(1.0, tileBottom)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(tile)
    painter.drawRoundedRect(QRectF(0, 0, size, size), radius, radius)


def hills(picture: QRectF, scale: float = 1.0, centre: QPointF | None = None) -> list[QPolygonF]:
    """The far and near hill of the picture, as triangles.

    With `scale` and `centre`, drawn that much larger about `centre`: what the
    lens shows of them.
    """
    def at(x: float, y: float) -> QPointF:
        point = QPointF(picture.left() + x * picture.width(), picture.top() + y * picture.height())
        if centre is not None:
            point = centre + (point - centre) * scale
        return point

    far = QPolygonF([at(0.3, 1.0), at(0.7, 0.32), at(1.12, 1.0)])
    near = QPolygonF([at(-0.12, 1.0), at(0.26, 0.56), at(0.66, 1.0)])
    return [far, near]


def drawPicture(painter: QPainter, picture: QRectF, size: int,
                scale: float = 1.0, centre: QPointF | None = None) -> None:
    """The sky, the sun and the hills inside `picture`, at `scale` about `centre`."""
    sky = QLinearGradient(picture.topLeft(), picture.bottomLeft())
    sky.setColorAt(0.0, skyTop)
    sky.setColorAt(1.0, skyBottom)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(sky)
    painter.drawRect(picture)
    if size >= 24:
        sun = QPointF(picture.left() + picture.width() * 0.22,
                      picture.top() + picture.height() * 0.28)
        radius = picture.height() * (0.17 if size >= 48 else 0.2)
        if centre is not None:
            sun, radius = centre + (sun - centre) * scale, radius * scale
        painter.setBrush(sunColour)
        painter.drawEllipse(sun, radius, radius)
    far, near = hills(picture, scale, centre)
    painter.setBrush(farHillColour)
    painter.drawPolygon(far)
    painter.setBrush(nearHillColour)
    painter.drawPolygon(near)


def drawPhoto(painter: QPainter, size: int) -> None:
    """The photograph: a white border round a sun over two hills."""
    frame = photoRect(size)
    corner = size * 0.03
    painter.setPen(Qt.PenStyle.NoPen)
    if size >= 48:  # a soft shadow lifts it off the tile
        painter.setBrush(QColor(0, 0, 0, 45))
        painter.drawRoundedRect(frame.translated(size * 0.015, size * 0.025), corner, corner)
    painter.setBrush(paperColour)
    painter.drawRoundedRect(frame, corner, corner)
    picture = pictureRect(size)
    painter.save()
    painter.setClipRect(picture)
    drawPicture(painter, picture, size)
    painter.restore()


def drawGlass(painter: QPainter, size: int) -> None:
    """The magnifying glass: the hills larger inside the lens, its rim, and its handle."""
    centre, radius = lens(size)
    rim = rimWidth(size)
    # The handle first, so the rim covers where it joins.
    handleWidth = rim * (1.35 if isSmall(size) else 1.45)
    start = centre + QPointF(radius * 0.72, radius * 0.72)
    end = QPointF(size * (0.9 if isSmall(size) else 0.86), size * (0.9 if isSmall(size) else 0.86))
    painter.setPen(roundPen(rimColour, handleWidth))
    painter.drawLine(start, end)

    inner = QPainterPath()
    inner.addEllipse(centre, radius, radius)
    if size >= 48:  # what the lens shows: the picture under it, magnified
        picture = pictureRect(size)
        magnified = 1.7
        painter.save()
        painter.setClipPath(inner)
        drawPicture(painter, picture, size, magnified, centre)
        painter.restore()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(glassColour)
    painter.drawPath(inner)
    if size >= 48:  # a glint on the glass, up and to the left
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(roundPen(glintColour, max(1.5, size * 0.022)))
        glint = QRectF(centre.x() - radius * 0.62, centre.y() - radius * 0.62,
                       radius * 1.24, radius * 1.24)
        painter.drawArc(glint, 105 * 16, 55 * 16)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(roundPen(rimColour, rim))
    painter.drawEllipse(centre, radius, radius)


def render(size: int) -> QPixmap:
    """The icon at one size, drawn rather than scaled."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    drawTile(painter, size)
    drawPhoto(painter, size)
    drawGlass(painter, size)
    painter.end()
    return pixmap


def pngBytes(pixmap: QPixmap) -> bytes:
    buffer = QBuffer()
    buffer.open(QBuffer.OpenModeFlag.WriteOnly)
    pixmap.save(buffer, "PNG")
    return bytes(buffer.data())


def packIco(images: list[tuple[int, bytes]]) -> bytes:
    """A multi-size .ico holding PNG entries.

    Written by hand rather than through Qt's writer, so every size is the one
    drawn at that size. Windows since Vista reads PNG inside an ICO, which
    keeps the 256 px entry small.
    """
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = len(header) + 16 * len(images)
    entries, payload = [], []
    for size, data in images:
        side = 0 if size >= 256 else size  # 0 means 256 in an ICO
        entries.append(struct.pack("<BBBBHHII", side, side, 0, 0, 1, 32, len(data), offset))
        payload.append(data)
        offset += len(data)
    return header + b"".join(entries) + b"".join(payload)


def main() -> int:
    application = QApplication.instance() or QApplication([])  # noqa: F841 - kept alive
    outputDir.mkdir(parents=True, exist_ok=True)
    ico = outputDir / f"{stem}.ico"
    ico.write_bytes(packIco([(size, pngBytes(render(size))) for size in iconSizes]))
    png = outputDir / f"{stem}.png"
    render(1024).save(str(png), "PNG")
    sizes = "/".join(str(size) for size in iconSizes)
    print(f"{ico.relative_to(repo)}  {ico.stat().st_size / 1024:.1f} kB  ({sizes} px)")
    print(f"{png.relative_to(repo)}  1024 px")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
