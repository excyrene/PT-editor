"""PNG 块编解码测试。夹具全部程序化生成，不依赖外部素材。"""

from __future__ import annotations

import binascii
import struct
import zlib

import pytest

from pteditor.pngchunks import (
    PNG_SIGNATURE,
    InvalidPngError,
    PngError,
    PngImage,
    decode_text_chunk,
    encode_text_chunk,
)


# ── 夹具 ────────────────────────────────────────────────


def chunk(chunk_type: str, data: bytes) -> bytes:
    t = chunk_type.encode("ascii")
    crc = binascii.crc32(t + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + t + data + struct.pack(">I", crc)


def make_png(*extra: bytes, width: int = 2, height: int = 2) -> bytes:
    """生成合法的最小 RGBA PNG；extra 块插在 IHDR 与 IDAT 之间。"""
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    raw = b"".join(b"\x00" + b"\x10\x20\x30\xff" * width for _ in range(height))
    return (
        PNG_SIGNATURE
        + chunk("IHDR", ihdr)
        + b"".join(extra)
        + chunk("IDAT", zlib.compress(raw))
        + chunk("IEND", b"")
    )


def itxt(
    keyword: str,
    text: str,
    *,
    compressed: bool = False,
    language: str = "",
    translated: str = "",
) -> bytes:
    payload = text.encode("utf-8")
    flag = 0
    if compressed:
        payload = zlib.compress(payload)
        flag = 1
    data = (
        keyword.encode("latin-1")
        + b"\x00"
        + bytes([flag, 0])
        + language.encode("latin-1")
        + b"\x00"
        + translated.encode("utf-8")
        + b"\x00"
        + payload
    )
    return chunk("iTXt", data)


# ── 结构解析 ────────────────────────────────────────────


def test_roundtrip_is_byte_exact():
    original = make_png(chunk("tEXt", b"Comment\x00hello"))
    assert PngImage.from_bytes(original).to_bytes() == original


def test_header_fields():
    image = PngImage.from_bytes(make_png(width=7, height=3))
    header = image.header
    assert (header.width, header.height) == (7, 3)
    assert header.bit_depth == 8
    assert header.color_type == 6
    assert header.color_type_name == "RGBA"
    assert header.interlace_name == "无"


def test_chunk_order_preserved():
    image = PngImage.from_bytes(make_png(chunk("pHYs", b"\x00" * 9)))
    assert [c.type for c in image.chunks] == ["IHDR", "pHYs", "IDAT", "IEND"]


def test_unknown_chunk_is_preserved():
    original = make_png(chunk("prIV", b"\x01\x02\x03"))
    rebuilt = PngImage.from_bytes(original)
    rebuilt.replace_text("chara", "abc")
    result = PngImage.from_bytes(rebuilt.to_bytes())
    assert result.chunks_of("prIV")[0].data == b"\x01\x02\x03"


def test_trailing_bytes_after_iend_preserved():
    original = make_png() + b"junk-trailing"
    image = PngImage.from_bytes(original)
    assert image.trailing == b"junk-trailing"
    assert image.to_bytes() == original


def test_invalid_signature_rejected():
    with pytest.raises(InvalidPngError, match="签名"):
        PngImage.from_bytes(b"not a png at all")


def test_truncated_chunk_rejected():
    broken = make_png()[:-6]
    with pytest.raises(InvalidPngError):
        PngImage.from_bytes(broken)


def test_missing_iend_rejected():
    original = make_png()
    without_iend = original[: -12]
    with pytest.raises(InvalidPngError, match="IEND"):
        PngImage.from_bytes(without_iend)


def test_crc_mismatch_is_flagged_not_fatal():
    original = bytearray(make_png())
    idat_offset = original.find(b"IDAT")
    original[idat_offset + 4] ^= 0xFF  # 破坏 IDAT 的一个数据字节

    image = PngImage.from_bytes(bytes(original))
    assert image.has_crc_errors()
    assert [c.type for c in image.crc_error_chunks()] == ["IDAT"]


# ── 文本块解码 ──────────────────────────────────────────


def test_texT_decoded():
    image = PngImage.from_bytes(make_png(chunk("tEXt", b"Author\x00loraine")))
    text = image.find_text("Author")
    assert text is not None
    assert (text.text, text.kind, text.compressed) == ("loraine", "tEXt", False)


def test_zTXt_decoded():
    data = b"chara\x00\x00" + zlib.compress(b"{\"spec\":1}")
    image = PngImage.from_bytes(make_png(chunk("zTXt", data)))
    text = image.find_text("chara")
    assert text is not None
    assert text.text == '{"spec":1}'
    assert text.kind == "zTXt" and text.compressed


def test_iTXt_with_language_and_translation():
    image = PngImage.from_bytes(
        make_png(itxt("Title", "角色名", language="zh-CN", translated="标题"))
    )
    text = image.find_text("Title")
    assert text is not None
    assert text.text == "角色名"
    assert text.language == "zh-CN"
    assert text.translated_keyword == "标题"


def test_iTXt_compressed_and_emoji():
    image = PngImage.from_bytes(
        make_png(itxt("Notes", "设定：🐉 龙女", compressed=True))
    )
    text = image.find_text("Notes")
    assert text is not None
    assert text.text == "设定：🐉 龙女"
    assert text.compressed is True


def test_utf8_in_texT_tolerated():
    """现实中有人往 tEXt 里塞 UTF-8，解码应尽量还原而不是报错。"""
    image = PngImage.from_bytes(make_png(chunk("tEXt", "Comment\x00中文".encode("utf-8"))))
    text = image.find_text("Comment")
    assert text is not None and text.text == "中文"


def test_broken_text_chunk_is_reported_not_raised():
    image = PngImage.from_bytes(make_png(chunk("zTXt", b"chara\x00\x00not-zlib")))
    texts = image.text_chunks()
    assert len(texts) == 1
    assert texts[0].error is not None
    assert texts[0].keyword == "chara"
    assert image.find_text("chara") is None


def test_decode_rejects_non_text_chunk():
    image = PngImage.from_bytes(make_png())
    with pytest.raises(PngError):
        decode_text_chunk(image.chunks[0])  # IHDR


# ── 文本块写入 ──────────────────────────────────────────


def test_replace_inserts_after_ihdr_and_keeps_idat_untouched():
    original = PngImage.from_bytes(make_png())
    before_idat = original.chunks_of("IDAT")[0].data

    original.replace_text("chara", '{"name":"A"}')
    rebuilt = PngImage.from_bytes(original.to_bytes())

    assert [c.type for c in rebuilt.chunks][:3] == ["IHDR", "tEXt", "IDAT"]
    assert rebuilt.chunks_of("IDAT")[0].data == before_idat
    assert rebuilt.find_text("chara").text == '{"name":"A"}'


def test_replace_removes_same_keyword_across_encodings():
    image = PngImage.from_bytes(
        make_png(
            chunk("tEXt", b"chara\x00old1"),
            chunk("iTXt", b"chara\x00\x00\x00\x00\x00old2"),
        )
    )
    assert image.replace_text("chara", "new") == "tEXt"
    texts = [t for t in image.text_chunks() if t.keyword == "chara"]
    assert len(texts) == 1 and texts[0].text == "new"


def test_replace_keeps_other_keywords():
    image = PngImage.from_bytes(
        make_png(chunk("tEXt", b"Comment\x00keep"), chunk("tEXt", b"chara\x00old"))
    )
    image.replace_text("chara", "new")
    assert image.find_text("Comment").text == "keep"
    assert image.find_text("chara").text == "new"


def test_remove_text_reports_count():
    image = PngImage.from_bytes(
        make_png(chunk("tEXt", b"chara\x00a"), chunk("tEXt", b"chara\x00b"))
    )
    assert image.remove_text("chara") == 2
    assert image.remove_text("chara") == 0


def test_auto_kind_switches_to_itxt_for_chinese():
    image = PngImage.from_bytes(make_png())
    assert image.replace_text("chara", "中文内容") == "iTXt"
    assert PngImage.from_bytes(image.to_bytes()).find_text("chara").text == "中文内容"


def test_texT_rejects_non_latin1():
    with pytest.raises(ValueError, match="Latin-1"):
        encode_text_chunk("chara", "中文", kind="tEXt")


def test_keyword_validation():
    with pytest.raises(ValueError):
        encode_text_chunk("", "x")
    with pytest.raises(ValueError):
        encode_text_chunk("k" * 80, "x")
    with pytest.raises(ValueError):
        encode_text_chunk("中", "x")
