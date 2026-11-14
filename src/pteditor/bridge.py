"""Python ↔ QML 桥接层。

只做“取数据 → 整理成 QML 好用的字典”，不掺业务判断；卡片语义在 card.py。
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Slot

from pteditor.pngchunks import PngError, PngImage


def _human_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / 1024 / 1024:.2f} MB"


class Bridge(QObject):
    """暴露给 QML 的对象（context property `bridge`）。"""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._path: Path | None = None
        self._image: PngImage | None = None

    # ── 状态 ──────────────────────────────────────────────

    @property
    def current_path(self) -> Path | None:
        return self._path

    @property
    def current_image(self) -> PngImage | None:
        """P2/P6 复用：当前文件的 PngImage，保存时在此基础上改。"""
        return self._image

    # ── QML 接口 ──────────────────────────────────────────

    @Slot(str, result="QVariantMap")
    def load(self, path: str) -> dict:
        """读取并解析 PNG，返回给 QML 的结构化数据；失败时 ok=False。"""
        try:
            file_path = Path(path)
            raw = file_path.read_bytes()
            image = PngImage.from_bytes(raw)
        except OSError as exc:
            return {"ok": False, "error": f"读取失败：{exc.strerror or exc}", "path": path}
        except PngError as exc:
            return {"ok": False, "error": f"不是有效的 PNG：{exc}", "path": path}

        self._path = file_path
        self._image = image

        header = image.header
        stat = file_path.stat()
        texts = image.text_chunks()

        chunks = []
        for index, chunk in enumerate(image.chunks):
            entry = {
                "index": index,
                "type": chunk.type,
                "length": chunk.length,
                "crcOk": chunk.crc_valid,
                "description": chunk.description,
                "keyword": "",
                "kind": "",
            }
            if chunk.type in ("tEXt", "zTXt", "iTXt"):
                entry["keyword"] = chunk.data.split(b"\x00", 1)[0].decode(
                    "latin-1", errors="replace"
                )
                entry["kind"] = chunk.type
            chunks.append(entry)

        return {
            "ok": True,
            "path": str(file_path),
            "name": file_path.name,
            "directory": str(file_path.parent),
            "imageUrl": QUrl.fromLocalFile(str(file_path)).toString(),
            "size": len(raw),
            "sizeText": _human_size(len(raw)),
            "mtime": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M"),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "width": header.width,
            "height": header.height,
            "bitDepth": header.bit_depth,
            "colorTypeName": header.color_type_name,
            "interlaced": header.interlace == 1,
            "chunkCount": len(image.chunks),
            "textCount": len(texts),
            "crcErrors": len(image.crc_error_chunks()),
            "trailing": len(image.trailing),
            "chunks": chunks,
            "texts": [
                {
                    "keyword": text.keyword,
                    "kind": text.kind,
                    "text": text.text,
                    "error": text.error or "",
                    "chars": len(text.text),
                }
                for text in texts
            ],
        }

    @Slot(str, result=str)
    def path_from_url(self, url: str) -> str:
        """把 `file:///D:/x.png` 转回 `D:/x.png`。"""
        return QUrl(url).toLocalFile() or url
