"""Measure the exposed red pole on either side of the grip. Read-only."""

from math import hypot
from statistics import linear_regression, mean
from sys import argv

from PIL import Image


def measure(path):
    with Image.open(path) as image:
        assert image.size == (1672, 941)
        pixels = image.convert("RGB")
    columns = (1175, 1185, 1195, 1205, 1215, 1265, 1275, 1295, 1315, 1345, 1375, 1395, 1415)
    centers = []
    for x in columns:
        red = []
        for y in range(1584 - x - 15, 1584 - x + 16):
            r, g, b = pixels.getpixel((x, y))
            if r > max(42, 1.9 * g, 1.8 * b):
                red.append(y)
        centers.append(round(mean(red), 1))
    a, b = linear_regression(columns, centers)
    deviation = max(abs(y - a * x - b) for x, y in zip(columns, centers)) / hypot(a, 1)
    print(path)
    print("x", *columns)
    print("y", *centers)
    print(f"maximum perpendicular deviation {deviation:.2f} px")


if __name__ == "__main__":
    for path in argv[1:] or ["game/assets/loading/history/baima.webp"]:
        measure(path)
