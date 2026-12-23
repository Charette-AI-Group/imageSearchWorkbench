"""Draws the pictures the website's screenshots search through.

A public page must not show anyone's photographs, so these stand in for them:
landscapes drawn from random ridges, clouds and grain, each scene coming out
different for every seed. They have a photograph's detail, so the app's own
comparisons work on them as they do on real ones. Used by makeSiteImages.py.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)

width, height = 1600, 1200
Scene = Callable[[QPainter, random.Random], None]


def mixed(first: str, second: str, share: float) -> QColor:
    a, b = QColor(first), QColor(second)
    return QColor.fromRgbF(*(a.getRgbF()[i] * (1 - share) + b.getRgbF()[i] * share
                             for i in range(3)))


def fillSky(painter: QPainter, *colours: str, bottom: float = height) -> None:
    gradient = QLinearGradient(0, 0, 0, bottom)
    for index, colour in enumerate(colours):
        gradient.setColorAt(index / (len(colours) - 1), QColor(colour))
    painter.fillRect(QRectF(0, 0, width, bottom), gradient)


def glow(painter: QPainter, x: float, y: float, radius: float, colour: str,
         strength: int = 255) -> None:
    centre = QColor(colour)
    centre.setAlpha(strength)
    edge = QColor(colour)
    edge.setAlpha(0)
    gradient = QRadialGradient(x, y, radius)
    gradient.setColorAt(0, centre)
    gradient.setColorAt(1, edge)
    painter.fillRect(QRectF(x - radius, y - radius, 2 * radius, 2 * radius), gradient)


def disc(painter: QPainter, x: float, y: float, radius: float, colour: str | QColor) -> None:
    painter.setBrush(QColor(colour))
    painter.drawEllipse(QPointF(x, y), radius, radius)


def ridgeLine(rng: random.Random, level: float, relief: float, rough: float = 0.55) -> np.ndarray:
    """Heights along the picture's width, halved again and again at random."""
    line = np.array([rng.uniform(-1, 1), rng.uniform(-1, 1)])
    size = 1.0
    while len(line) < 600:
        size *= rough
        middles = (line[1:] + line[:-1]) / 2 + [rng.uniform(-size, size) for _ in line[1:]]
        joined = np.empty(2 * len(line) - 1)
        joined[::2], joined[1::2] = line, middles
        line = joined
    return level - relief * line


def drawRidge(painter: QPainter, line: np.ndarray, colour: str | QColor,
              bottom: float = height) -> None:
    step = width / (len(line) - 1)
    points = [QPointF(i * step, y) for i, y in enumerate(line)]
    painter.setBrush(QColor(colour))
    painter.drawPolygon(QPolygonF([QPointF(0, bottom), *points, QPointF(width, bottom)]))


def drawClouds(painter: QPainter, rng: random.Random, colour: str, count: int,
               top: float, bottom: float) -> None:
    for _ in range(count):
        x, y, scale = rng.uniform(0, width), rng.uniform(top, bottom), rng.uniform(0.5, 1.3)
        for _ in range(26):
            glow(painter, x + rng.gauss(0, 120) * scale, y + rng.gauss(0, 20) * scale,
                 rng.uniform(40, 90) * scale, colour, 70)


def drawPine(painter: QPainter, x: float, foot: float, size: float, colour: str) -> None:
    painter.setBrush(QColor(colour))
    for tier in range(5):
        half = size * (0.10 + 0.045 * tier)
        top = foot - size + tier * size * 0.17
        painter.drawPolygon(QPolygonF([QPointF(x, top), QPointF(x - half, top + size * 0.30),
                                       QPointF(x + half, top + size * 0.30)]))


def mirror(painter: QPainter, horizon: int, shade: str, strength: int) -> None:
    """The picture above `horizon` upside down below it, as still water shows it."""
    image = painter.device().copy(0, max(0, 2 * horizon - height), width, height - horizon)
    painter.drawImage(0, horizon, image.flipped(Qt.Orientation.Vertical))
    tint = QColor(shade)
    tint.setAlpha(strength)
    painter.fillRect(0, horizon, width, height - horizon, tint)


def ripples(painter: QPainter, rng: random.Random, horizon: float, colour: str,
            count: int = 420, strength: int = 60) -> None:
    for _ in range(count):
        depth = rng.random() ** 1.6
        y = horizon + 6 + depth * (height - horizon)
        length = 30 + 190 * depth * rng.random()
        shade = QColor(colour)
        shade.setAlpha(rng.randint(10, strength))
        x = rng.uniform(-100, width)
        painter.fillRect(QRectF(x, y, length, 1.5 + 3.5 * depth), shade)


def canoe(painter: QPainter, rng: random.Random) -> None:
    fillSky(painter, "#2e2a5e", "#8d4775", "#e8694a", "#ffc36b", bottom=700)
    sunX = rng.uniform(900, 1250)
    glow(painter, sunX, 610, 520, "#ffe0a0", 210)
    disc(painter, sunX, 600, 52, "#fff3cf")
    drawClouds(painter, rng, "#f7a67c", 5, 120, 400)
    for level, relief, share in ((560, 70, 0.15), (610, 55, 0.45), (665, 30, 0.8)):
        drawRidge(painter, ridgeLine(rng, level, relief), mixed("#b05a62", "#1f1a35", share), 702)
    mirror(painter, 700, "#241d3f", 70)
    ripples(painter, rng, 700, "#ffd9a0", 420, 90)
    x, y = rng.uniform(420, 640), 905
    painter.fillRect(QRectF(x - 40, y + 40, 520, 9), QColor(20, 14, 36, 110))
    hull = QPainterPath(QPointF(x - 70, y - 42))
    hull.quadTo(x + 220, y + 45, x + 510, y - 42)
    hull.quadTo(x + 470, y + 52, x + 220, y + 54)
    hull.quadTo(x - 30, y + 52, x - 70, y - 42)
    painter.setBrush(QColor("#cf2a1e"))
    painter.drawPath(hull)
    for seat, coat in ((x + 110, "#27324f"), (x + 325, "#e2a13a")):
        painter.setBrush(QColor(coat))
        painter.drawRoundedRect(QRectF(seat - 34, y - 105, 68, 112), 28, 28)
        disc(painter, seat, y - 130, 25, "#6b4433")
    painter.setPen(QPen(QColor("#e9c999"), 7))
    painter.drawLine(QPointF(x + 350, y - 95), QPointF(x + 425, y + 70))
    painter.setPen(Qt.PenStyle.NoPen)


def snowyMountain(painter: QPainter, rng: random.Random) -> None:
    fillSky(painter, "#2f6fb8", "#86bbe6", "#e4f0f8")
    drawClouds(painter, rng, "#ffffff", 5, 120, 420)
    drawRidge(painter, ridgeLine(rng, 690, 120), "#a9bfd6")
    rocks = ridgeLine(rng, 0, 34, 0.7)
    across = np.linspace(0, 1, len(rocks))
    peak = rng.uniform(0.38, 0.62)
    line = 960 - 720 * np.maximum(0, 1 - np.abs(across - peak) * 1.75) ** 1.1 + rocks
    drawRidge(painter, line, "#66788f")
    for index in range(0, len(line), 3):  # snow, thinner lower down and in the shade
        if line[index] < 860:
            reach = rng.uniform(0.35, 1.0) * (900 - line[index]) * 0.62
            sunny = across[index] < peak
            shade = QColor("#ffffff" if sunny else "#cfdcec")
            shade.setAlpha(235)
            x = across[index] * width
            painter.setBrush(shade)
            painter.drawPolygon(QPolygonF([
                QPointF(x - 6, line[index]), QPointF(x + 7, line[index]),
                QPointF(x + (26 if sunny else -10), line[index] + reach)]))
    drawRidge(painter, ridgeLine(rng, 985, 26), "#eef4fa")
    for _ in range(70):
        drawPine(painter, rng.uniform(0, width), rng.uniform(1010, 1210), rng.uniform(130, 300),
                 rng.choice(("#1f4436", "#27523f", "#183a30")))


def sailboat(painter: QPainter, rng: random.Random) -> None:
    fillSky(painter, "#3f8fd2", "#a7d5f3", "#eef8fd", bottom=640)
    drawClouds(painter, rng, "#ffffff", 7, 120, 460)
    drawRidge(painter, ridgeLine(rng, 610, 28), "#7fa7a6", 642)
    water = QLinearGradient(0, 640, 0, height)
    water.setColorAt(0, QColor("#4fa7c9"))
    water.setColorAt(1, QColor("#0f4f78"))
    painter.fillRect(QRectF(0, 640, width, height - 640), water)
    ripples(painter, rng, 640, "#e3f6ff", 700, 110)
    x, y = rng.uniform(650, 950), 850
    painter.setBrush(QColor("#ffffff"))
    painter.drawPolygon(QPolygonF([QPointF(x, y - 560), QPointF(x, y - 40),
                                   QPointF(x + 250, y - 40)]))
    painter.setBrush(QColor("#e4572e"))
    painter.drawPolygon(QPolygonF([QPointF(x - 14, y - 500), QPointF(x - 14, y - 40),
                                   QPointF(x - 190, y - 40)]))
    painter.fillRect(QRectF(x - 9, y - 570, 9, 570), QColor("#6b4a2f"))
    painter.setBrush(QColor("#f5f1e6"))
    painter.drawPolygon(QPolygonF([QPointF(x - 230, y - 20), QPointF(x + 290, y - 20),
                                   QPointF(x + 210, y + 62), QPointF(x - 160, y + 62)]))
    painter.fillRect(QRectF(x - 214, y + 4, 480, 13), QColor("#1f4e79"))


def birthdayCake(painter: QPainter, rng: random.Random) -> None:
    fillSky(painter, "#33203a", "#5b3147", "#7b4a4a")
    for _ in range(46):
        glow(painter, rng.uniform(0, width), rng.uniform(0, 720), rng.uniform(26, 74),
             rng.choice(("#ffcf7a", "#ff9f6b", "#ffe6b0", "#d98cff")), 120)
    painter.fillRect(0, 930, width, 270, QColor("#5a3524"))
    for _ in range(140):
        painter.fillRect(QRectF(rng.uniform(-100, width), rng.uniform(935, height),
                                rng.uniform(100, 500), 2), QColor(35, 18, 12, 90))
    painter.setBrush(QColor("#f4f1ec"))
    painter.drawEllipse(QPointF(800, 985), 520, 74)
    for top, half, tall, cream, icing in ((690, 400, 290, "#f6dbe2", "#e9849f"),
                                          (500, 270, 215, "#fbeed6", "#7a3f2a")):
        painter.setBrush(QColor(cream))
        painter.drawRoundedRect(QRectF(800 - half, top, 2 * half, tall), 34, 34)
        painter.setBrush(QColor(icing))
        painter.drawRoundedRect(QRectF(800 - half, top, 2 * half, 66), 32, 32)
        for drop in range(int(half / 27)):
            painter.drawRoundedRect(QRectF(800 - half + 14 + drop * 54, top + 30, 36,
                                           rng.uniform(50, 110)), 18, 18)
    for index in range(7):
        x = 800 - 210 + index * 70
        painter.fillRect(QRectF(x - 9, 370, 18, 140),
                         QColor(("#4fa8d8", "#f2b134", "#7cc06b")[index % 3]))
        glow(painter, x, 335, 95, "#ffd98a", 170)
        painter.setBrush(QColor("#fff2b8"))
        painter.drawEllipse(QPointF(x, 338), 11, 25)


def autumnForest(painter: QPainter, rng: random.Random) -> None:
    fillSky(painter, "#dfe9ee", "#f7e6c4", "#e9c188")
    glow(painter, rng.uniform(500, 1100), 380, 620, "#fff6d8", 230)
    for depth in range(4):
        share = depth / 3
        foot = 800 + 110 * depth
        for _ in range(26 - 5 * depth):
            x, wide = rng.uniform(-40, width + 40), 9 + 17 * depth * rng.uniform(0.6, 1.1)
            painter.fillRect(QRectF(x - wide / 2, 0, wide, foot),
                             mixed("#c9ab86", "#33231c", share))
        for _ in range(420):
            leaf = mixed(rng.choice(("#f0b04a", "#e2752e", "#c8452a", "#f5cf62")), "#6b2f1c",
                         0.35 * share * rng.random())
            leaf.setAlpha(150)
            disc(painter, rng.uniform(0, width), abs(rng.gauss(0, 190 + 40 * depth)),
                 rng.uniform(9, 26), leaf)
        drawRidge(painter, ridgeLine(rng, foot, 14), mixed("#d99a4e", "#7a3b1d", share))
    for _ in range(1500):
        painter.fillRect(QRectF(rng.uniform(0, width), rng.uniform(1120, height), 13, 6),
                         QColor(rng.choice(("#e8a03c", "#c2502a", "#f2c95a", "#8f3f20"))))


def cityAtNight(painter: QPainter, rng: random.Random) -> None:
    fillSky(painter, "#070b22", "#142050", "#4a3f74", bottom=860)
    for _ in range(170):
        disc(painter, rng.uniform(0, width), rng.uniform(0, 480), rng.uniform(0.8, 2.4), "#dfe6ff")
    glow(painter, 1240, 210, 210, "#dfe6ff", 110)
    disc(painter, 1240, 210, 58, "#f4f3e6")
    for depth, shade in ((0, "#232c57"), (1, "#141a38")):
        x = -20.0
        while x < width:
            wide = rng.uniform(70, 150)
            top = 860 - rng.uniform(190, 560 - 150 * depth)
            painter.fillRect(QRectF(x, top, wide, 860 - top), QColor(shade))
            for row in range(int((840 - top) / 27)):
                for column in range(int((wide - 16) / 19)):
                    if rng.random() < 0.42:
                        painter.fillRect(QRectF(x + 11 + column * 19, top + 14 + row * 27, 9, 14),
                                         QColor(rng.choice(("#ffd98a", "#ffc25e", "#fff0c4"))))
            x += wide + rng.uniform(0, 14)
    mirror(painter, 860, "#0a1030", 110)
    ripples(painter, rng, 860, "#ffdca0", 500, 80)


def balloons(painter: QPainter, rng: random.Random) -> None:
    fillSky(painter, "#6fb1e4", "#cfe6f5", "#fbe9cf")
    drawClouds(painter, rng, "#ffffff", 5, 200, 700)
    for level, relief, share in ((850, 60, 0.1), (930, 50, 0.5), (1040, 40, 0.95)):
        drawRidge(painter, ridgeLine(rng, level, relief), mixed("#a8c49a", "#33692f", share))
    for index in range(6):
        size = rng.uniform(70, 150)
        x, y = 170 + index * 250 + rng.uniform(-50, 50), rng.uniform(180, 620)
        colours = rng.sample(("#e23d33", "#f4b72f", "#2f77c8", "#3da56a", "#f3f0e4", "#8d4bb0"), 2)
        painter.setPen(QPen(QColor("#5b4a3a"), 3))
        painter.drawLine(QPointF(x - size * 0.4, y + size), QPointF(x - 14, y + size * 1.65))
        painter.drawLine(QPointF(x + size * 0.4, y + size), QPointF(x + 14, y + size * 1.65))
        painter.setPen(Qt.PenStyle.NoPen)
        for stripe in range(6):
            painter.setBrush(QColor(colours[stripe % 2]))
            painter.drawEllipse(QPointF(x, y), size * (1 - stripe / 6), size * 1.18)
        painter.fillRect(QRectF(x - 18, y + size * 1.62, 36, 28), QColor("#7a4d2a"))


def lighthouse(painter: QPainter, rng: random.Random) -> None:
    fillSky(painter, "#5a7fa8", "#b9c9d6", "#f1dcc3", bottom=760)
    drawClouds(painter, rng, "#eef1f4", 9, 80, 560)
    painter.fillRect(0, 760, width, 440, QColor("#2f5d74"))
    ripples(painter, rng, 760, "#e8f3f6", 800, 120)
    x = rng.uniform(480, 640)
    rocks = ridgeLine(rng, 0, 46, 0.68)
    slope = np.linspace(0, 1, len(rocks))
    drawRidge(painter, 800 + 430 * np.clip(slope - x / width - 0.08, 0, 1) * 1.6 + rocks, "#4b4440")
    painter.setBrush(QColor("#f6f3ec"))
    painter.drawPolygon(QPolygonF([QPointF(x - 78, 830), QPointF(x - 50, 300),
                                   QPointF(x + 50, 300), QPointF(x + 78, 830)]))
    for band in range(3):
        top = 370 + band * 165
        lean = 50 + 28 * (top - 300) / 530
        painter.setBrush(QColor("#c8352b"))
        painter.drawPolygon(QPolygonF([QPointF(x - lean, top), QPointF(x + lean, top),
                                       QPointF(x + lean + 4, top + 82),
                                       QPointF(x - lean - 4, top + 82)]))
    glow(painter, x, 255, 250, "#fff0b8", 190)
    painter.fillRect(QRectF(x - 38, 220, 76, 80), QColor("#ffe9a3"))
    painter.fillRect(QRectF(x - 66, 292, 132, 16), QColor("#2a2a2e"))
    painter.setBrush(QColor("#2a2a2e"))
    painter.drawPolygon(QPolygonF([QPointF(x - 52, 222), QPointF(x, 160), QPointF(x + 52, 222)]))


def desertDunes(painter: QPainter, rng: random.Random) -> None:
    fillSky(painter, "#3d86c6", "#a9d0e6", "#f6e3bf", bottom=760)
    glow(painter, rng.uniform(200, 1400), 190, 330, "#fffbe6", 255)
    for index in range(5):
        share = index / 4
        x = np.linspace(0, 1, 700)
        phase = rng.uniform(0, 6)
        line = (640 + 110 * index - 70 * np.sin(x * rng.uniform(3, 6) + phase)
                - 26 * np.sin(x * 11 + phase * 2))
        drawRidge(painter, line, mixed("#f0cd92", "#a8612c", share))
        drawRidge(painter, line + 26 + 40 * (np.sin(x * 5 + phase) + 1),
                  mixed("#e3b26d", "#c37a38", share))
    for _ in range(520):
        painter.fillRect(QRectF(rng.uniform(0, width), rng.uniform(1020, height),
                                rng.uniform(40, 200), 2), QColor(110, 58, 22, 70))


scenes: dict[str, Scene] = {
    "canoe": canoe,
    "mountain": snowyMountain,
    "sailboat": sailboat,
    "cake": birthdayCake,
    "forest": autumnForest,
    "city": cityAtNight,
    "balloons": balloons,
    "lighthouse": lighthouse,
    "desert": desertDunes,
}


def withGrain(image: QImage, seed: int) -> QImage:
    """A camera's grain, and corners a little darker than the middle."""
    pixels = np.frombuffer(image.constBits(), np.uint8).reshape(height, width, 4).astype(np.float32)
    grain = np.random.default_rng(seed).normal(0, 5, (height, width, 1))
    down, across = np.mgrid[-1:1:height * 1j, -1:1:width * 1j]
    shade = 1 - 0.16 * np.clip(down ** 2 + across ** 2 - 0.5, 0, None)
    pixels = np.clip(pixels * shade[..., None] + grain, 0, 255).astype(np.uint8)
    return QImage(pixels.tobytes(), width, height, 4 * width, QImage.Format.Format_RGB32).copy()


def draw(scene: str, seed: int) -> QImage:
    image = QImage(width, height, QImage.Format.Format_RGB32)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    scenes[scene](painter, random.Random(seed))
    painter.end()
    return withGrain(image, seed)


def scannedPrint(image: QImage, share: float = 0.72) -> QImage:
    """What an old scanned print of it looks like: cut from it, faded and yellowed."""
    wide, high = int(width * share), int(height * share * 0.86)
    cut = image.copy(int((width - wide) * 0.3), int((height - high) * 0.4), wide, high)
    pixels = np.frombuffer(cut.constBits(), np.uint8).reshape(high, wide, 4)
    colours = pixels[..., :3].astype(np.float32) / 255  # blue, green, red
    faded = (0.16 + 0.76 * colours ** 0.9) * np.array([0.74, 0.96, 1.05], np.float32)
    pixels = np.dstack([np.clip(faded * 255, 0, 255).astype(np.uint8), pixels[..., 3]])
    return QImage(pixels.tobytes(), wide, high, 4 * wide, QImage.Format.Format_RGB32).copy()


def save(image: QImage, path: Path, quality: int = 90) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(path), None, quality):
        raise OSError(f"could not write {path}")

