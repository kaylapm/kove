"""Generate multi-resolution Windows icon (assets/kove_guard.ico) for Kove Guard AI."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen, QPolygonF


def render_shield_png_bytes(size: int = 256) -> bytes:
    """Render crisp Kove Orange shield with watching eye onto a transparent canvas."""
    _app = QGuiApplication.instance() or QGuiApplication([])
    img = QImage(size, size, QImage.Format_RGBA8888)
    img.fill(Qt.transparent)

    painter = QPainter(img)
    painter.setRenderHint(QPainter.Antialiasing)

    s = float(size)
    shield = QPolygonF(
        [
            QPointF(s * 0.50, s * 0.08),
            QPointF(s * 0.86, s * 0.21),
            QPointF(s * 0.80, s * 0.58),
            QPointF(s * 0.50, s * 0.92),
            QPointF(s * 0.20, s * 0.58),
            QPointF(s * 0.14, s * 0.21),
        ]
    )
    painter.setPen(QPen(QColor("#FFFFFF"), s * 0.035, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    painter.setBrush(QColor("#F05A1F"))
    painter.drawPolygon(shield)

    # White eye sclera + dark pupil + tiny glint
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#FFFFFF"))
    painter.drawEllipse(QPointF(s * 0.50, s * 0.47), s * 0.19, s * 0.15)

    painter.setBrush(QColor("#141416"))
    painter.drawEllipse(QPointF(s * 0.50, s * 0.47), s * 0.08, s * 0.08)

    painter.setBrush(QColor("#FFFFFF"))
    painter.drawEllipse(QPointF(s * 0.465, s * 0.435), s * 0.028, s * 0.028)
    painter.end()

    from PySide6.QtCore import QBuffer, QIODevice

    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def main() -> None:
    out_path = Path(__file__).resolve().parent.parent / "assets" / "kove_guard.ico"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    png_bytes = render_shield_png_bytes(256)
    pil_img = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    pil_img.save(out_path, format="ICO", sizes=sizes)
    print(f"Generated {out_path} ({out_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
