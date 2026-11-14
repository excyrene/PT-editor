r"""生成应用图标（开发脚本，只在需要重做图标时运行）。

    .\.venv\Scripts\python.exe tools\make_icon.py

产物：
- src/pteditor/resources/icon.png  （256×256，界面/文档用）
- src/pteditor/resources/icon.ico  （多尺寸，Windows 标题栏与快捷方式用）
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QGuiApplication,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
)

RESOURCES = Path(__file__).resolve().parent.parent / "src" / "pteditor" / "resources"

BG = QColor("#0e1014")
ACCENT = QColor("#f0b429")
INK = QColor("#12151c")
SIZES = (16, 24, 32, 48, 64, 128, 256)


def render(size: int) -> QImage:
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)

    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

    pad = size * 0.06
    body = QRectF(pad, pad, size - 2 * pad, size - 2 * pad)
    radius = size * 0.24

    # 深色圆角底
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(BG)
    painter.drawRoundedRect(body, radius, radius)

    # 琥珀色描边
    painter.setBrush(Qt.BrushStyle.NoBrush)
    pen = QPen(ACCENT)
    pen.setWidthF(max(1.0, size * 0.045))
    painter.setPen(pen)
    inner = body.adjusted(
        size * 0.11, size * 0.11, -size * 0.11, -size * 0.11
    )
    painter.drawRoundedRect(inner, radius * 0.7, radius * 0.7)

    # 小尺寸（16/24px）只画中心圆点，保证任务栏里也认得出
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(ACCENT)
    if size < 32:
        dot_r = size * 0.16
        painter.drawEllipse(
            QRectF(size / 2 - dot_r, size / 2 - dot_r, dot_r * 2, dot_r * 2)
        )
    else:
        font = QFont("Segoe UI")
        font.setBold(True)
        font.setPixelSize(int(size * 0.34))
        painter.setFont(font)
        painter.setPen(ACCENT)
        painter.drawText(
            QRectF(0, 0, size, size),
            Qt.AlignmentFlag.AlignCenter,
            "PT",
        )

    painter.end()
    return image


def png_bytes(image: QImage) -> bytes:
    from PySide6.QtCore import QBuffer, QByteArray

    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QBuffer.OpenModeFlag.WriteOnly)
    image.save(buf, "PNG")
    buf.close()
    return bytes(data)


def write_ico(path: Path, images: list[QImage]) -> None:
    """写出 PNG 压缩的 ICO（Vista 以后支持）。"""
    payloads = [png_bytes(img) for img in images]
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = []
    for img, payload in zip(images, payloads):
        wide = 0 if img.width() >= 256 else img.width()
        high = 0 if img.height() >= 256 else img.height()
        entries.append(
            struct.pack("<BBBBHHII", wide, high, 0, 0, 1, 32, len(payload), offset)
        )
        offset += len(payload)
    path.write_bytes(header + b"".join(entries) + b"".join(payloads))


def main() -> int:
    RESOURCES.mkdir(parents=True, exist_ok=True)
    images = {size: render(size) for size in SIZES}

    png_path = RESOURCES / "icon.png"
    images[256].save(str(png_path), "PNG")

    ico_path = RESOURCES / "icon.ico"
    write_ico(ico_path, [images[size] for size in SIZES])

    print(f"已生成: {png_path} ({png_path.stat().st_size} 字节)")
    print(f"已生成: {ico_path} ({ico_path.stat().st_size} 字节)")
    return 0


if __name__ == "__main__":
    app = QGuiApplication(sys.argv)
    sys.exit(main())
