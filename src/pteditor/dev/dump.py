"""开发工具：打印 PNG 的块结构与文本内容。

    python -m pteditor.dev.dump 角色卡.png
    python -m pteditor.dev.dump 角色卡.png --full

P1 阶段没有界面，用这个工具肉眼验证解析结果。
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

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


def dump(path: Path, *, full: bool = False, show_text: bool = True) -> int:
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
    args = parser.parse_args(argv)

    if not args.path.is_file():
        print(f"文件不存在：{args.path}", file=sys.stderr)
        return 2

    return dump(args.path, full=args.full, show_text=not args.no_text)


if __name__ == "__main__":
    sys.exit(main())
