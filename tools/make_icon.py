"""Build ``assets/chemlab.ico`` from the artwork.

    python tools/make_icon.py                 # uses assets/icon_source.png
    python tools/make_icon.py --source X.png  # or an explicit file

The artwork is a rounded glass tile on a blue-grey background.  The tool finds
the tile by luminance projection, crops to it, squares the crop, masks the
corners with an anti-aliased rounded rectangle (so everything outside the frame
becomes transparent) and writes a multi-resolution ICO with PNG entries.

If the artwork is missing, a drawn flask is used instead so the build never
fails.
"""

from __future__ import annotations

import argparse
import os
import struct
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QColor,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "assets" / "icon_source.png"
DEFAULT_OUT = ROOT / "assets" / "chemlab.ico"
DEFAULT_PREVIEW = ROOT / "assets" / "chemlab_icon.png"
SIZES = (16, 32, 48, 64, 128, 256)


# ---------------------------------------------------------------------------
# artwork
# ---------------------------------------------------------------------------
def _luma(image: QImage, x: int, y: int) -> float:
    colour = image.pixelColor(x, y)
    return 0.2126 * colour.red() + 0.7152 * colour.green() + 0.0722 * colour.blue()


def _tile_bounds(image: QImage, threshold: float) -> tuple[int, int, int, int]:
    """Find the bright rounded tile by row/column luminance projections."""
    width, height = image.width(), image.height()
    step = max(1, width // 512)
    rows: list[int] = []
    for y in range(height):
        count = sum(1 for x in range(0, width, step) if _luma(image, x, y) > threshold)
        rows.append(count)
    cols: list[int] = []
    for x in range(width):
        count = sum(1 for y in range(0, height, step) if _luma(image, x, y) > threshold)
        cols.append(count)

    samples = max(1, width // step)
    row_limit = samples * 0.40
    col_limit = samples * 0.40
    good_rows = [y for y, count in enumerate(rows) if count > row_limit]
    good_cols = [x for x, count in enumerate(cols) if count > col_limit]
    if not good_rows or not good_cols:
        # no clear tile: fall back to the centre square
        side = min(width, height)
        return ((width - side) // 2, (height - side) // 2, side, side)

    x0, x1 = min(good_cols), max(good_cols)
    y0, y1 = min(good_rows), max(good_rows)
    return x0, y0, x1 - x0 + 1, y1 - y0 + 1


def build_master(source: Path, threshold: float = 194.0, radius_ratio: float = 0.20) -> QImage:
    image = QImage(str(source)).convertToFormat(QImage.Format_RGB32)
    if image.isNull():
        raise SystemExit(f"cannot read {source}")
    x, y, w, h = _tile_bounds(image, threshold)

    side = max(w, h)
    x -= (side - w) // 2
    y -= (side - h) // 2
    x = max(0, min(x, image.width() - side))
    y = max(0, min(y, image.height() - side))
    crop = image.copy(x, y, side, side)

    master = crop.convertToFormat(QImage.Format_ARGB32)
    mask = QImage(side, side, QImage.Format_ARGB32)
    mask.fill(Qt.transparent)
    painter = QPainter(mask)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(255, 255, 255, 255))
    radius = side * radius_ratio
    painter.drawRoundedRect(QRectF(0, 0, side, side), radius, radius)
    painter.end()

    painter = QPainter(master)
    painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    painter.drawImage(0, 0, mask)
    painter.end()
    return master


def draw_fallback(size: int = 512) -> QImage:
    """Simple flask icon used when the artwork is unavailable."""
    image = QImage(size, size, QImage.Format_ARGB32)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    tile = QPainterPath()
    tile.addRoundedRect(QRectF(0, 0, size, size), size * 0.22, size * 0.22)
    gradient = QLinearGradient(0, 0, 0, size)
    gradient.setColorAt(0.0, QColor("#38BDF8"))
    gradient.setColorAt(1.0, QColor("#0369A1"))
    painter.setPen(Qt.NoPen)
    painter.setBrush(gradient)
    painter.drawPath(tile)
    painter.setPen(QPen(QColor(255, 255, 255, 235), max(1.0, size * 0.045)))
    painter.setBrush(QColor(255, 255, 255, 60))
    cx, top, bottom = size / 2, size * 0.2, size * 0.84
    flask = QPainterPath()
    flask.moveTo(cx - size * 0.13, top)
    flask.lineTo(cx + size * 0.13, top)
    flask.lineTo(cx + size * 0.13, size * 0.44)
    flask.lineTo(size * 0.78, bottom)
    flask.lineTo(size * 0.22, bottom)
    flask.closeSubpath()
    painter.drawPath(flask)
    painter.end()
    return image


# ---------------------------------------------------------------------------
# ico writer
# ---------------------------------------------------------------------------
def png_bytes(image: QImage) -> bytes:
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    image.save(buffer, "PNG")
    data = bytes(buffer.data())
    buffer.close()
    return data


def write_ico(path: Path, master: QImage, sizes: tuple[int, ...] = SIZES) -> None:
    images = [
        (size, png_bytes(master.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)))
        for size in sizes
    ]
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = []
    for size, data in images:
        width = 0 if size >= 256 else size
        entries.append(struct.pack("<BBBBHHII", width, width, 0, 0, 1, 32, len(data), offset))
        offset += len(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + b"".join(entries) + b"".join(data for _size, data in images))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the ChemLab icon")
    parser.add_argument("--source", default=str(DEFAULT_SOURCE))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--preview", default=str(DEFAULT_PREVIEW))
    parser.add_argument("--threshold", type=float, default=194.0)
    parser.add_argument("--radius", type=float, default=0.20)
    args = parser.parse_args(argv)

    application = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    source = Path(args.source)
    if source.is_file():
        master = build_master(source, args.threshold, args.radius)
        origin = f"artwork {source.name} ({master.width()}x{master.height()})"
    else:
        master = draw_fallback()
        origin = "fallback flask (artwork not found)"
        print(f"warning: {source} not found, drawing a fallback icon")

    write_ico(Path(args.out), master)
    preview = master.scaled(256, 256, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    preview.save(args.preview)
    print(f"wrote {args.out} from {origin}")
    print(f"wrote {args.preview}")
    del application
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
