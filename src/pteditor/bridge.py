"""Python ↔ QML 桥接层。

只做“取数据 → 整理成 QML 好用的字典”，不掺业务判断；卡片语义在 card.py。
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Slot

from pteditor.card import KNOWN_FIELDS, read_card
from pteditor.pngchunks import PngError, PngImage


def _human_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / 1024 / 1024:.2f} MB"


def _text(value) -> str:
    if value is None:
        return ""
    return value if isinstance(value, str) else str(value)


def _string_list(value) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item if isinstance(item, str) else str(item) for item in value]


def _card_to_qml(card) -> dict:
    """CharacterCard → QML 字典（字段名用 camelCase）。"""
    book = card.get("character_book")
    book_name = ""
    book_entries = 0
    if isinstance(book, dict) and book:
        book_name = _text(book.get("name"))
        entries = book.get("entries")
        book_entries = len(entries) if isinstance(entries, list) else 0

    extensions = card.get("extensions")
    extension_keys = sorted(extensions) if isinstance(extensions, dict) else []
    unknown = sorted(key for key in card.data if key not in KNOWN_FIELDS)

    extras = []
    if book:
        extras.append(f"世界书 {book_name or '（未命名）'} · {book_entries} 条")
    if extension_keys:
        extras.append(f"扩展 {len(extension_keys)} 个")
    if unknown:
        extras.append(f"保留未知字段 {len(unknown)} 个")

    return {
        "versionLabel": card.version_label,
        "spec": card.spec,
        "specVersion": card.spec_version,
        "keyword": card.keyword,
        "name": card.name,
        "creator": _text(card.get("creator")),
        "characterVersion": _text(card.get("character_version")),
        "nickname": _text(card.get("nickname")),
        "description": _text(card.get("description")),
        "personality": _text(card.get("personality")),
        "scenario": _text(card.get("scenario")),
        "firstMes": _text(card.get("first_mes")),
        "mesExample": _text(card.get("mes_example")),
        "creatorNotes": _text(card.get("creator_notes")),
        "systemPrompt": _text(card.get("system_prompt")),
        "postHistoryInstructions": _text(card.get("post_history_instructions")),
        "tags": _string_list(card.get("tags")),
        "alternateGreetings": _string_list(card.get("alternate_greetings")),
        "extensionKeys": extension_keys,
        "unknownFields": unknown,
        "extraSummary": " · ".join(extras),
    }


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

        card, card_error = read_card(image)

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
            "card": _card_to_qml(card) if card is not None else None,
            "cardError": card_error or "",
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
