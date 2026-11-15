"""Python ↔ QML 桥接层。

只做“取数据 → 整理成 QML 好用的字典”，不掺业务判断；卡片语义在 card.py。
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot

from pteditor.card import KNOWN_FIELDS, CharacterCard, read_card
from pteditor.pngchunks import PngError, PngImage

# 允许界面直接改写的文本字段（QML camelCase → 卡片字段名）
EDITABLE_FIELDS = {
    "name": "name",
    "nickname": "nickname",
    "creator": "creator",
    "characterVersion": "character_version",
    "description": "description",
    "personality": "personality",
    "scenario": "scenario",
    "firstMes": "first_mes",
    "mesExample": "mes_example",
    "creatorNotes": "creator_notes",
    "systemPrompt": "system_prompt",
    "postHistoryInstructions": "post_history_instructions",
}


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


def _fingerprint(card: CharacterCard) -> str:
    """用于判断是否有未保存修改。"""
    return json.dumps(card.data, sort_keys=True, ensure_ascii=False, default=str)


class Bridge(QObject):
    """暴露给 QML 的对象（context property `bridge`）。"""

    dirtyChanged = Signal()
    cardChanged = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._path: Path | None = None
        self._image: PngImage | None = None
        self._card: CharacterCard | None = None
        self._baseline = ""

    # ── 状态 ──────────────────────────────────────────────

    @property
    def current_path(self) -> Path | None:
        return self._path

    @property
    def current_image(self) -> PngImage | None:
        """P2/P6 复用：当前文件的 PngImage，保存时在此基础上改。"""
        return self._image

    @property
    def current_card(self) -> CharacterCard | None:
        return self._card

    @property
    def is_dirty(self) -> bool:
        return self._card is not None and _fingerprint(self._card) != self._baseline

    @Property(bool, notify=dirtyChanged)
    def dirty(self) -> bool:
        return self.is_dirty

    def _mark_changed(self) -> None:
        self.dirtyChanged.emit()
        self.cardChanged.emit()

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
        self._card = card
        self._baseline = _fingerprint(card) if card is not None else ""
        self.dirtyChanged.emit()
        self.cardChanged.emit()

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

    # ── 编辑 ──────────────────────────────────────────────

    @Slot(str, str)
    def set_field(self, key: str, value: str) -> None:
        """改一个文本字段（`key` 为 QML camelCase 名）。"""
        if self._card is None:
            return
        field = EDITABLE_FIELDS.get(key)
        if field is None:
            return
        text = "" if value is None else str(value)
        if self._card.data.get(field) == text:
            return
        self._card.data[field] = text
        self._mark_changed()

    @Slot("QVariantList")
    def set_tags(self, tags) -> None:
        if self._card is None:
            return
        cleaned: list[str] = []
        for tag in tags or []:
            text = str(tag).strip()
            if text and text not in cleaned:
                cleaned.append(text)
        if self._card.data.get("tags") == cleaned:
            return
        self._card.data["tags"] = cleaned
        self._mark_changed()

    @Slot("QVariantList")
    def set_greetings(self, greetings) -> None:
        if self._card is None:
            return
        cleaned = [str(item) for item in (greetings or [])]
        if self._card.data.get("alternate_greetings") == cleaned:
            return
        self._card.data["alternate_greetings"] = cleaned
        self._mark_changed()

    @Slot(result="QVariantMap")
    def reset_card(self) -> dict:
        """放弃修改，从已载入的 PNG 重新读取卡片。"""
        if self._image is None:
            return {"ok": False}
        card, error = read_card(self._image)
        self._card = card
        self._baseline = _fingerprint(card) if card is not None else ""
        self.dirtyChanged.emit()
        self.cardChanged.emit()
        if card is None:
            return {"ok": False, "error": error or ""}
        return {"ok": True, "card": _card_to_qml(card)}

    @Slot(result="QVariantMap")
    def card_snapshot(self) -> dict:
        """当前（可能已修改）卡片的最新字典，保存后刷新界面用。"""
        if self._card is None:
            return {"ok": False}
        return {"ok": True, "card": _card_to_qml(self._card)}
