"""Python ↔ QML 桥接层。

只做“取数据 → 整理成 QML 好用的字典”，不掺业务判断；卡片语义在 card.py。
"""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication

from pteditor.card import KNOWN_FIELDS, CardError, CharacterCard, normalize, read_card
from pteditor.pngchunks import PngError, PngImage, decode_text_chunk

TEXT_CHUNK_TYPES = ("tEXt", "zTXt", "iTXt")

# 块详情里最多展示的文本字符数
CHUNK_PREVIEW_CHARS = 4000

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


def _backup_path(source: Path) -> Path:
    """覆盖保存前的备份：`名字 (备份 20261115-031500).png`。"""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    candidate = source.with_name(f"{source.stem} (备份 {stamp}){source.suffix}")
    # 同一秒内多次保存时避免撞名
    counter = 2
    while candidate.exists():
        candidate = source.with_name(f"{source.stem} (备份 {stamp}-{counter}){source.suffix}")
        counter += 1
    return candidate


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
                "offset": chunk.offset,
                "crc": f"{chunk.crc:08X}",
                "crcOk": chunk.crc_valid,
                "description": chunk.description,
                "keyword": "",
                "kind": "",
            }
            if chunk.type in TEXT_CHUNK_TYPES:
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
                    "isCard": text.keyword in ("chara", "ccv3"),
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

    # ── 详情 / 原始 JSON ──────────────────────────────────

    @Slot(int, result="QVariantMap")
    def chunk_detail(self, index: int) -> dict:
        """单个块的详细信息；`index` 为 load() 返回的块序号。"""
        if self._image is None:
            return {"ok": False, "error": "还没有打开文件"}
        chunks = self._image.chunks
        if not 0 <= index < len(chunks):
            return {"ok": False, "error": "块序号越界"}

        chunk = chunks[index]
        detail = {
            "ok": True,
            "index": index,
            "type": chunk.type,
            "length": chunk.length,
            "offset": chunk.offset,
            "crc": f"{chunk.crc:08X}",
            "crcOk": chunk.crc_valid,
            "description": chunk.description,
            "keyword": "",
            "kind": "",
            "preview": "",
            "previewLabel": "",
            "note": "",
            "textError": "",
        }

        if chunk.type in TEXT_CHUNK_TYPES:
            text = decode_text_chunk(chunk)
            detail["keyword"] = text.keyword
            detail["kind"] = text.kind
            detail["textError"] = text.error or ""
            detail["previewLabel"] = "文本内容"
            if text.keyword in ("chara", "ccv3"):
                detail["note"] = "角色卡数据（base64 JSON），可在“角色卡”页签查看与编辑"
                detail["preview"] = ""
            elif text.error:
                detail["preview"] = ""
            else:
                body = text.text
                if len(body) > CHUNK_PREVIEW_CHARS:
                    body = body[:CHUNK_PREVIEW_CHARS] + f"\n…（共 {len(text.text)} 字符）"
                detail["preview"] = body
        else:
            detail["previewLabel"] = "前 64 字节（十六进制）"
            detail["preview"] = (
                chunk.data[:64].hex(" ").upper() if chunk.data else "（无数据）"
            )
        return detail

    @Slot(str, result="QVariantMap")
    def card_json(self, view: str = "v3") -> dict:
        """当前卡片的原始 JSON 文本（`v2` / `v3`）。"""
        if self._card is None:
            return {"ok": False, "error": "这个 PNG 没有角色卡"}
        payload = self._card.to_v2_dict() if view == "v2" else self._card.to_v3_dict()
        return {
            "ok": True,
            "view": view,
            "text": json.dumps(payload, ensure_ascii=False, indent=2),
        }

    @Slot(str)
    def copy_to_clipboard(self, text: str) -> None:
        clipboard = QGuiApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(text or "")

    # ── 保存 ──────────────────────────────────────────────

    def _render_png(self) -> bytes:
        """生成写盘用的字节：在副本上改文本块，不动内存里的原图。"""
        if self._image is None:
            raise PngError("还没有打开文件")
        image = PngImage.from_bytes(self._image.to_bytes())
        if self._card is not None:
            self._card.apply_to_png(image)
        return image.to_bytes()

    @Slot(str, result="QVariantMap")
    def save_copy(self, path: str) -> dict:
        """另存为：写到新路径，成功后把该路径作为当前文件。"""
        if self._image is None:
            return {"ok": False, "error": "还没有打开文件"}
        target = Path(path)
        if target.suffix.lower() != ".png":
            target = target.with_suffix(".png")
        try:
            payload = self._render_png()
            target.write_bytes(payload)
        except (OSError, PngError) as exc:
            return {"ok": False, "error": f"保存失败：{exc}"}

        data = self.load(str(target))
        if not data.get("ok"):
            return data
        data["savedPath"] = str(target)
        data["backupPath"] = ""
        return data

    @Slot(result="QVariantMap")
    def save_overwrite(self) -> dict:
        """覆盖保存：先在同目录留一份带时间戳的备份。"""
        if self._image is None or self._path is None:
            return {"ok": False, "error": "还没有打开文件"}

        backup = _backup_path(self._path)
        backed_up = False
        try:
            shutil.copy2(self._path, backup)
            backed_up = True
            self._path.write_bytes(self._render_png())
        except (OSError, PngError) as exc:
            hint = f"（备份在 {backup.name}）" if backed_up else ""
            return {"ok": False, "error": f"保存失败{hint}：{exc}"}

        data = self.load(str(self._path))
        if not data.get("ok"):
            return data
        data["savedPath"] = str(self._path)
        data["backupPath"] = str(backup)
        return data

    @Slot(result=str)
    def backup_preview(self) -> str:
        """覆盖保存将使用的备份文件名，用于确认对话框。"""
        if self._path is None:
            return ""
        return _backup_path(self._path).name

    @Slot(str, result="QVariantMap")
    def export_json(self, path: str) -> dict:
        """导出当前卡片的 V2 JSON（未编码）。"""
        if self._card is None:
            return {"ok": False, "error": "没有可导出的角色卡"}
        target = Path(path)
        if target.suffix.lower() != ".json":
            target = target.with_suffix(".json")
        payload = self._card.to_v2_dict()
        try:
            target.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            return {"ok": False, "error": f"导出失败：{exc.strerror or exc}"}
        return {"ok": True, "path": str(target), "name": target.name}

    @Slot(str, str, result="QVariantMap")
    def import_json(self, path: str, mode: str = "replace") -> dict:
        """导入 JSON 覆盖当前卡片字段；`mode` 目前只支持 replace。

        导入只影响卡片数据（内存中），写盘仍需显式保存。
        """
        if self._card is None:
            return {"ok": False, "error": "当前文件没有角色卡，无法导入"}
        try:
            raw = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        except OSError as exc:
            return {"ok": False, "error": f"读取失败：{exc.strerror or exc}"}
        except json.JSONDecodeError as exc:
            return {"ok": False, "error": f"JSON 解析失败：{exc}"}

        try:
            incoming = normalize(raw, keyword=self._card.keyword)
        except CardError as exc:
            return {"ok": False, "error": str(exc)}

        if mode == "replace":
            # 保留旧卡里没有出现过的未知字段，避免导入丢掉扩展
            merged = dict(incoming.data)
            for key, value in self._card.data.items():
                if key not in merged:
                    merged[key] = value
            self._card.data = merged
        else:
            return {"ok": False, "error": f"未知导入模式：{mode}"}

        self._mark_changed()
        return {"ok": True, "card": _card_to_qml(self._card)}
