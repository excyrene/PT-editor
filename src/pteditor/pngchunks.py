"""PNG 块级读写（纯标准库，不解码像素）。

设计要点：
- 解析后保留每个块的原始字节，重建时原样复制，因此对 `IDAT`、调色板、未知块完全无损。
- 只重算被修改块的 CRC32；未修改的块即使原 CRC 有误也照原样写回（并在 `crc_valid` 标记）。
- 文本块三种编码全部支持：`tEXt`（Latin-1）、`zTXt`（zlib）、`iTXt`（UTF-8，可压缩）。
"""

from __future__ import annotations

import binascii
import struct
import zlib
from dataclasses import dataclass, field

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

# 文本块解压上限，防御压缩炸弹
MAX_TEXT_BYTES = 64 * 1024 * 1024

TEXT_CHUNK_TYPES = ("tEXt", "zTXt", "iTXt")

COLOR_TYPE_NAMES = {
    0: "灰度",
    2: "真彩 RGB",
    3: "索引色",
    4: "灰度 + Alpha",
    6: "RGBA",
}

INTERLACE_NAMES = {0: "无", 1: "Adam7"}

CHUNK_DESCRIPTIONS = {
    "IHDR": "图像头（尺寸/位深/颜色类型）",
    "PLTE": "调色板",
    "IDAT": "像素数据（压缩）",
    "IEND": "文件结束",
    "tEXt": "未压缩文本（Latin-1）",
    "zTXt": "压缩文本（zlib）",
    "iTXt": "国际化文本（UTF-8）",
    "pHYs": "物理尺寸 / DPI",
    "tIME": "最后修改时间",
    "eXIf": "Exif 数据",
    "gAMA": "伽马",
    "sRGB": "sRGB 色彩空间",
    "cHRM": "色度坐标",
    "iCCP": "ICC 色彩配置",
    "bKGD": "默认背景色",
    "tRNS": "透明度",
    "sBIT": "有效位数",
    "hIST": "调色板直方图",
    "sPLT": "建议调色板",
}


class PngError(Exception):
    """PNG 结构或文本块错误。"""


class InvalidPngError(PngError):
    """不是合法 PNG，或结构被截断。"""


@dataclass(slots=True)
class Chunk:
    """一个 PNG 块。`offset` 指向长度字段在原始文件中的位置。"""

    type: str
    data: bytes
    offset: int = -1
    crc: int = 0
    crc_valid: bool = True

    @property
    def length(self) -> int:
        return len(self.data)

    @property
    def description(self) -> str:
        return CHUNK_DESCRIPTIONS.get(self.type, "未知块")

    def to_bytes(self) -> bytes:
        type_bytes = self.type.encode("ascii")
        crc = binascii.crc32(type_bytes + self.data) & 0xFFFFFFFF
        return (
            struct.pack(">I", len(self.data))
            + type_bytes
            + self.data
            + struct.pack(">I", crc)
        )


@dataclass(slots=True)
class PngHeader:
    width: int
    height: int
    bit_depth: int
    color_type: int
    compression: int = 0
    filter_method: int = 0
    interlace: int = 0

    @property
    def color_type_name(self) -> str:
        return COLOR_TYPE_NAMES.get(self.color_type, f"未知({self.color_type})")

    @property
    def interlace_name(self) -> str:
        return INTERLACE_NAMES.get(self.interlace, f"未知({self.interlace})")


@dataclass(slots=True)
class TextChunk:
    """解码后的文本块。`error` 非空表示这个块解不开，但文件本身仍可继续处理。"""

    keyword: str
    text: str
    kind: str
    compressed: bool = False
    language: str = ""
    translated_keyword: str = ""
    error: str | None = None


def is_png(data: bytes) -> bool:
    return data.startswith(PNG_SIGNATURE)


def _decode_text(raw: bytes) -> str:
    """文本解码：优先 UTF-8（现实中很多工具这么写），失败退回规范的 Latin-1。"""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def _inflate(data: bytes, limit: int = MAX_TEXT_BYTES) -> bytes:
    decompressor = zlib.decompressobj()
    try:
        out = decompressor.decompress(data, limit)
    except zlib.error as exc:  # pragma: no cover - 依赖损坏输入
        raise PngError(f"zlib 解压失败：{exc}") from exc
    if decompressor.unconsumed_tail:
        raise PngError(f"文本解压后超过上限 {limit} 字节")
    return out


def _split_nul(buf: bytes) -> tuple[bytes, bytes]:
    """按第一个 NUL 切分；找不到 NUL 时抛错。"""
    idx = buf.find(b"\x00")
    if idx < 0:
        raise PngError("文本块字段缺少 NUL 分隔符")
    return buf[:idx], buf[idx + 1 :]


def decode_text_chunk(chunk: Chunk) -> TextChunk:
    """把 `tEXt` / `zTXt` / `iTXt` 块解码成 `TextChunk`。"""
    if chunk.type not in TEXT_CHUNK_TYPES:
        raise PngError(f"不是文本块：{chunk.type}")

    keyword_raw, body = _split_nul(chunk.data)
    if not keyword_raw:
        raise PngError("文本块关键字为空")
    keyword = keyword_raw.decode("latin-1")

    if chunk.type == "tEXt":
        return TextChunk(keyword=keyword, text=_decode_text(body), kind="tEXt")

    if chunk.type == "zTXt":
        if not body:
            raise PngError("zTXt 块缺少压缩方法字段")
        if body[0] != 0:
            raise PngError(f"不支持的 zTXt 压缩方法：{body[0]}")
        return TextChunk(
            keyword=keyword,
            text=_decode_text(_inflate(body[1:])),
            kind="zTXt",
            compressed=True,
        )

    # iTXt
    if len(body) < 2:
        raise PngError("iTXt 块缺少压缩标志字段")
    compressed = bool(body[0])
    method = body[1]
    if method != 0:
        raise PngError(f"不支持的 iTXt 压缩方法：{method}")
    rest = body[2:]
    language_raw, rest = _split_nul(rest)
    translated_raw, text_raw = _split_nul(rest)
    if compressed:
        text_raw = _inflate(text_raw)
    return TextChunk(
        keyword=keyword,
        text=text_raw.decode("utf-8", errors="replace"),
        kind="iTXt",
        compressed=compressed,
        language=language_raw.decode("latin-1"),
        translated_keyword=translated_raw.decode("utf-8", errors="replace"),
    )


def _validate_keyword(keyword: str) -> bytes:
    if not keyword or len(keyword) > 79:
        raise ValueError("关键字长度必须在 1–79 字节之间")
    try:
        encoded = keyword.encode("latin-1")
    except UnicodeEncodeError as exc:
        raise ValueError(f"关键字只能使用 Latin-1 字符：{keyword!r}") from exc
    if b"\x00" in encoded:
        raise ValueError("关键字不能包含 NUL")
    return encoded


def encode_text_chunk(
    keyword: str,
    text: str,
    *,
    kind: str = "auto",
    compressed: bool = False,
    language: str = "",
    translated_keyword: str = "",
) -> tuple[str, bytes]:
    """生成文本块的 (类型, 数据)。

    `kind="auto"` 时：能用 Latin-1 表示就用 `tEXt`，否则用 `iTXt`（UTF-8）。
    """
    key = _validate_keyword(keyword)

    if kind == "auto":
        try:
            text.encode("latin-1")
            kind = "tEXt"
        except UnicodeEncodeError:
            kind = "iTXt"

    if kind in ("tEXt", "zTXt"):
        try:
            payload = text.encode("latin-1")
        except UnicodeEncodeError as exc:
            raise ValueError("tEXt/zTXt 只能存放 Latin-1 文本，请改用 iTXt") from exc
        if kind == "tEXt":
            return "tEXt", key + b"\x00" + payload
        return "zTXt", key + b"\x00\x00" + zlib.compress(payload, 9)

    if kind == "iTXt":
        payload = text.encode("utf-8")
        flag = 0
        if compressed:
            payload = zlib.compress(payload, 9)
            flag = 1
        lang = language.encode("latin-1", errors="replace")
        translated = translated_keyword.encode("utf-8")
        return "iTXt", b"".join(
            [
                key,
                b"\x00",
                bytes([flag, 0]),
                lang,
                b"\x00",
                translated,
                b"\x00",
                payload,
            ]
        )

    raise ValueError(f"未知的文本块类型：{kind}")


@dataclass
class PngImage:
    """解析后的 PNG：块列表 + IEND 之后的尾部字节。"""

    chunks: list[Chunk] = field(default_factory=list)
    trailing: bytes = b""

    # ── 解析 / 序列化 ──────────────────────────────────────

    @classmethod
    def from_bytes(cls, raw: bytes) -> "PngImage":
        if not raw.startswith(PNG_SIGNATURE):
            raise InvalidPngError("不是 PNG 文件（签名不匹配）")

        chunks: list[Chunk] = []
        pos = len(PNG_SIGNATURE)
        total = len(raw)

        while pos + 8 <= total:
            (length,) = struct.unpack(">I", raw[pos : pos + 4])
            if length > 0x7FFFFFFF:
                raise InvalidPngError(f"块长度非法：{length}")
            type_bytes = raw[pos + 4 : pos + 8]
            end = pos + 8 + length + 4
            if end > total:
                raise InvalidPngError(f"块 {type_bytes!r} 数据被截断")
            try:
                chunk_type = type_bytes.decode("ascii")
            except UnicodeDecodeError as exc:
                raise InvalidPngError(f"块类型不是 ASCII：{type_bytes!r}") from exc

            data = raw[pos + 8 : pos + 8 + length]
            (stored_crc,) = struct.unpack(">I", raw[pos + 8 + length : end])
            actual_crc = binascii.crc32(type_bytes + data) & 0xFFFFFFFF

            chunks.append(
                Chunk(
                    type=chunk_type,
                    data=data,
                    offset=pos,
                    crc=stored_crc,
                    crc_valid=stored_crc == actual_crc,
                )
            )
            pos = end
            if chunk_type == "IEND":
                break

        if not chunks or chunks[0].type != "IHDR":
            raise InvalidPngError("缺少 IHDR 块")
        if chunks[-1].type != "IEND":
            raise InvalidPngError("文件不完整：缺少 IEND 块")

        return cls(chunks=chunks, trailing=raw[pos:])

    def to_bytes(self) -> bytes:
        return PNG_SIGNATURE + b"".join(c.to_bytes() for c in self.chunks) + self.trailing

    # ── 基本信息 ──────────────────────────────────────────

    @property
    def header(self) -> PngHeader:
        ihdr = next((c for c in self.chunks if c.type == "IHDR"), None)
        if ihdr is None or len(ihdr.data) < 13:
            raise InvalidPngError("IHDR 块缺失或长度不足")
        return PngHeader(*struct.unpack(">IIBBBBB", ihdr.data[:13]))

    def chunks_of(self, chunk_type: str) -> list[Chunk]:
        return [c for c in self.chunks if c.type == chunk_type]

    def has_crc_errors(self) -> bool:
        return any(not c.crc_valid for c in self.chunks)

    # ── 文本块 ────────────────────────────────────────────

    def text_chunks(self, *, strict: bool = False) -> list[TextChunk]:
        """解码全部文本块。`strict=False` 时坏块记录到 `error` 而不抛异常。"""
        results: list[TextChunk] = []
        for chunk in self.chunks:
            if chunk.type not in TEXT_CHUNK_TYPES:
                continue
            try:
                results.append(decode_text_chunk(chunk))
            except PngError as exc:
                if strict:
                    raise
                keyword_raw = chunk.data.split(b"\x00", 1)[0]
                results.append(
                    TextChunk(
                        keyword=keyword_raw.decode("latin-1", errors="replace"),
                        text="",
                        kind=chunk.type,
                        error=str(exc),
                    )
                )
        return results

    def find_text(self, keyword: str) -> TextChunk | None:
        """按关键字取第一个可解码的文本块。"""
        for chunk in self.chunks:
            if chunk.type not in TEXT_CHUNK_TYPES:
                continue
            if _chunk_keyword(chunk) != keyword:
                continue
            try:
                return decode_text_chunk(chunk)
            except PngError:
                continue
        return None

    def replace_text(
        self,
        keyword: str,
        text: str,
        *,
        kind: str = "auto",
        compressed: bool = False,
        language: str = "",
        translated_keyword: str = "",
    ) -> str:
        """写入/替换文本块，返回实际使用的块类型。

        同关键字的旧文本块会被移除（不论 tEXt/zTXt/iTXt），新块插在 IHDR 之后，
        保证位于第一个 IDAT 之前。其余块顺序与字节完全不变。
        """
        chunk_type, data = encode_text_chunk(
            keyword,
            text,
            kind=kind,
            compressed=compressed,
            language=language,
            translated_keyword=translated_keyword,
        )
        self.remove_text(keyword)

        insert_at = next(
            (i + 1 for i, c in enumerate(self.chunks) if c.type == "IHDR"), 1
        )
        self.chunks.insert(
            insert_at, Chunk(type=chunk_type, data=data, offset=-1, crc_valid=True)
        )
        return chunk_type

    def remove_text(self, keyword: str) -> int:
        """删除所有匹配关键字的文本块，返回删除数量。"""
        before = len(self.chunks)
        self.chunks = [
            c
            for c in self.chunks
            if not (
                c.type in TEXT_CHUNK_TYPES and _chunk_keyword(c) == keyword
            )
        ]
        return before - len(self.chunks)

    # ── 错误汇总 ──────────────────────────────────────────

    def crc_error_chunks(self) -> list[Chunk]:
        return [c for c in self.chunks if not c.crc_valid]


def _chunk_keyword(chunk: Chunk) -> str:
    return chunk.data.split(b"\x00", 1)[0].decode("latin-1", errors="replace")
