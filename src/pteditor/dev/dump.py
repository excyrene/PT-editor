"""开发工具：打印 PNG 的块结构与文本内容。

    python -m pteditor.dev.dump 角色卡.png
    python -m pteditor.dev.dump 角色卡.png --full
    python -m pteditor.dev.dump 角色卡.png --card      # 解析角色卡字段

P1 阶段没有界面，用这个工具肉眼验证解析结果。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from pteditor.card import CARD_KEYWORDS, KNOWN_FIELDS, read_card
from pteditor.pngchunks import PngError, PngImage


def _human_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / 1024 / 1024:.2f} MB"


def _preview(text: str, full: bool, limit: int = 240) -> str:
    text = text.replace("\r\n", "\n")
    if full or len(text) <= limit:
        return text
    return text[:limit] + f"… (+{len(text) - limit} 字符)"


def _print_field(label: str, value: Any, *, full: bool, limit: int = 400) -> None:
    text = "" if value is None else str(value)
    if not text.strip():
        return
    print()
    print(f"▍{label}")
    for line in _preview(text, full, limit).splitlines():
        print(f"  {line}")


def _one_line(text: str, limit: int = 80) -> str:
    flat = " / ".join(part.strip() for part in text.replace("\r\n", "\n").split("\n") if part.strip())
    return flat if len(flat) <= limit else flat[:limit] + "…"


def _dump_card(image: PngImage, *, full: bool) -> bool:
    """解析并打印角色卡字段；返回是否成功解析到卡片。"""
    card, error = read_card(image)
    if card is None and error is None:
        print("角色卡 : 无（没有 chara / ccv3 文本块）")
        return False
    if card is None:
        print(f"角色卡 : 解析失败 — {error}", file=sys.stderr)
        return False

    print(
        f"角色卡 : {card.version_label}"
        f"（spec={card.spec}，spec_version={card.spec_version}，来源块 {card.keyword}）"
    )

    identity = [
        ("名字", card.get("name")),
        ("昵称", card.get("nickname")),
        ("创建者", card.get("creator")),
        ("卡版本", card.get("character_version")),
    ]
    for label, value in identity:
        if value:
            print(f"{label:<5}: {value}")

    _print_field("描述", card.get("description"), full=full)
    _print_field("性格", card.get("personality"), full=full)
    _print_field("场景", card.get("scenario"), full=full)
    _print_field("开场白", card.get("first_mes"), full=full)
    _print_field("示例对话", card.get("mes_example"), full=full)
    _print_field("作者备注", card.get("creator_notes"), full=full)
    _print_field("系统提示", card.get("system_prompt"), full=full)
    _print_field("历史后指令", card.get("post_history_instructions"), full=full)

    tags = card.get("tags") or []
    if tags:
        print()
        print(f"▍标签 ({len(tags)})")
        print("  " + ", ".join(str(tag) for tag in tags))

    greetings = card.get("alternate_greetings") or []
    print()
    print(f"▍备用开场白 ({len(greetings)})")
    for index, greeting in enumerate(greetings):
        print(f"  [{index}] {_one_line(str(greeting), 100)}")
    if not greetings:
        print("  （无）")

    book = card.get("character_book")
    if isinstance(book, dict) and book:
        entries = book.get("entries")
        count = len(entries) if isinstance(entries, list) else 0
        print()
        print(f"▍世界书: {book.get('name') or '(未命名)'} · {count} 条")

    extensions = card.get("extensions")
    if isinstance(extensions, dict) and extensions:
        print()
        print(f"▍扩展 ({len(extensions)})")
        for key, value in extensions.items():
            print(f"  {key}: {_one_line(json.dumps(value, ensure_ascii=False), 100)}")

    unknown = sorted(key for key in card.data if key not in KNOWN_FIELDS)
    if unknown:
        print()
        print(f"▍保留的未知字段 ({len(unknown)}): " + ", ".join(unknown))

    return True


def dump(
    path: Path,
    *,
    full: bool = False,
    show_text: bool = True,
    show_card: bool = False,
) -> int:
    raw = path.read_bytes()
    size = len(raw)
    sha256 = hashlib.sha256(raw).hexdigest()

    print(f"文件   : {path}")
    print(f"体积   : {_human_size(size)} ({size} 字节)")
    print(f"SHA-256: {sha256}")

    try:
        image = PngImage.from_bytes(raw)
    except PngError as exc:
        print(f"解析失败: {exc}", file=sys.stderr)
        return 1

    header = image.header
    print(
        f"图像   : {header.width} × {header.height} px, "
        f"{header.bit_depth} bit, {header.color_type_name}, 隔行 {header.interlace_name}"
    )
    bad = [c.type for c in image.crc_error_chunks()]
    print(f"块数量 : {len(image.chunks)}" + (f"，CRC 异常：{', '.join(bad)}" if bad else "，CRC 全部正确"))
    if image.trailing:
        print(f"尾部   : IEND 之后还有 {len(image.trailing)} 字节")

    if show_card:
        print()
        _dump_card(image, full=full)

    print()
    print(f"{'#':>3}  {'类型':<6} {'长度':>9}  CRC  说明")
    print("-" * 72)
    for index, chunk in enumerate(image.chunks):
        crc_mark = "ok " if chunk.crc_valid else "BAD"
        print(
            f"{index:>3}  {chunk.type:<6} {chunk.length:>9}  {crc_mark}  {chunk.description}"
        )
        if chunk.type in ("tEXt", "zTXt", "iTXt") and show_text:
            keyword = chunk.data.split(b"\x00", 1)[0].decode("latin-1", errors="replace")
            print(f"      └─ 关键字 {keyword!r}")

    if not show_text:
        return 0

    texts = image.text_chunks()
    print()
    if not texts:
        print("文本块: 无")
        return 0

    print(f"文本块: {len(texts)} 个")
    for text in texts:
        head = f"  [{text.kind}] {text.keyword!r}"
        if text.language:
            head += f"  lang={text.language!r}"
        if text.translated_keyword:
            head += f"  translated={text.translated_keyword!r}"
        print(head)
        if text.error:
            print(f"    ⚠ 解码失败：{text.error}")
            continue
        if show_card and text.keyword in CARD_KEYWORDS:
            print(f"    （角色卡数据，{len(text.text)} 字符，已按卡片解析）")
            print()
            continue
        body = _preview(text.text, full)
        for line in body.splitlines() or [""]:
            print(f"    {line}")
        print()

    return 0


def main(argv: list[str] | None = None) -> int:
    # Windows 控制台默认 GBK，中文/emoji 容易乱码或直接抛错
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):  # pragma: no cover - 非标准流
            pass

    parser = argparse.ArgumentParser(
        prog="python -m pteditor.dev.dump",
        description="打印 PNG 块结构与文本块内容（开发用）",
    )
    parser.add_argument("path", type=Path, help="PNG 文件路径")
    parser.add_argument("--full", action="store_true", help="完整打印文本内容，不截断")
    parser.add_argument("--no-text", action="store_true", help="只列块结构，不打印文本")
    parser.add_argument("--card", action="store_true", help="解析并打印角色卡字段")
    args = parser.parse_args(argv)

    if not args.path.is_file():
        print(f"文件不存在：{args.path}", file=sys.stderr)
        return 2

    return dump(
        args.path,
        full=args.full,
        show_text=not args.no_text,
        show_card=args.card,
    )


if __name__ == "__main__":
    sys.exit(main())
