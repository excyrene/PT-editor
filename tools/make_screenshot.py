"""生成 README 用的截图：先画一张中性封面 + 内嵌示例角色卡，再让应用自己截图。

用法（项目根目录）：
    .\\.venv\\Scripts\\python.exe tools\\make_screenshot.py

产物：docs/screenshot.png（需要能显示窗口的环境，不能纯无头跑）
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QRadialGradient
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parent.parent

CARD = {
    "spec": "chara_card_v2",
    "spec_version": "2.0",
    "data": {
        "name": "示例角色",
        "description": "这是一个用于演示的角色卡。\n把 PNG 拖进窗口，就能看到这里的内容。",
        "personality": "话不多，但记得住你说过的每句话。",
        "scenario": "深夜的工位，屏幕还亮着。",
        "first_mes": "还没睡？代码跑通了吗。",
        "tags": ["示例", "演示"],
        "creator": "PT Editor",
        "character_version": "1.0",
    },
}


def draw_cover(width: int = 640, height: int = 400) -> QImage:
    """画一张干净的渐变封面，避免截图里出现任何真实素材。"""
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(QColor("#0e1014"))

    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

    base = QLinearGradient(0, 0, width, height)
    base.setColorAt(0.0, QColor("#131820"))
    base.setColorAt(1.0, QColor("#0b0d11"))
    painter.fillRect(0, 0, width, height, base)

    glow = QRadialGradient(QPointF(width * 0.72, height * 0.24), width * 0.62)
    glow.setColorAt(0.0, QColor(240, 180, 41, 70))
    glow.setColorAt(1.0, QColor(240, 180, 41, 0))
    painter.fillRect(0, 0, width, height, glow)

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 255, 255, 14))
    for index, radius in enumerate((54, 96, 138)):
        painter.drawEllipse(QPointF(width * 0.72, height * 0.24), radius, radius)

    painter.setBrush(QColor("#f0b429"))
    painter.drawEllipse(QPointF(width * 0.72, height * 0.24), 26, 26)

    font = QFont("Segoe UI", 40)
    font.setWeight(QFont.Weight.DemiBold)
    font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 3)
    painter.setFont(font)
    painter.setPen(QColor("#eef1f6"))
    painter.drawText(
        QRectF(48, height * 0.46, width - 96, 60),
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
        "PT EDITOR",
    )

    font.setPointSize(13)
    font.setWeight(QFont.Weight.Normal)
    font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0)
    painter.setFont(font)
    painter.setPen(QColor("#8b97a8"))
    painter.drawText(
        QRectF(48, height * 0.46 + 58, width - 96, 28),
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
        "PNG metadata · character card",
    )

    painter.end()
    return image


def main() -> int:
    app = QApplication.instance() or QApplication([])

    cover = draw_cover()
    sample = ROOT / "samples" / "screenshot-card.png"
    sample.parent.mkdir(exist_ok=True)
    cover.save(str(sample), "PNG")

    sys.path.insert(0, str(ROOT / "src"))
    from pteditor.card import encode_payload
    from pteditor.pngchunks import PngImage

    image = PngImage.from_bytes(sample.read_bytes())
    image.replace_text("chara", encode_payload(CARD))
    sample.write_bytes(image.to_bytes())

    target = ROOT / "docs" / "screenshot.png"
    target.parent.mkdir(exist_ok=True)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pteditor",
            "--screenshot",
            str(target),
            "--open",
            str(sample),
            "--tab",
            "0",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    print(result.stdout.strip() or result.stderr.strip())
    return 0 if target.is_file() else 1


if __name__ == "__main__":
    raise SystemExit(main())
