"""整文件夹字段检索（纯逻辑，无 GUI 依赖）。

为什么快：PNG 的每个块都把长度写在头部，所以可以直接 `seek` 跳过 `IDAT`。
一张 50MB 的图和一张 30KB 的图，读的字节数几乎一样——只读文本块。

为什么准：卡片数据走 `card.normalize()`，字段路径与「原始 JSON」页签显示的
完全一致，因此搜到的位置能直接映射回 JSON 文本的字符偏移。

为什么保守：不在 base64 文本上做字节预筛。base64 的编码会随对齐位置变化，
预筛漏判的后果是「明明有却搜不到」——这是最不能接受的错误，宁可慢一点。
"""

from __future__ import annotations

import os
import re
import struct
import threading
import time
import zlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterator, Sequence

from .card import CARD_KEYWORDS, CardError, CharacterCard, decode_payload, normalize

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_TEXT_TYPES = (b"tEXt", b"zTXt", b"iTXt")
MAX_TEXT_BYTES = 64 * 1024 * 1024  # 单个文本块解压上限，防压缩炸弹
MAX_HITS_PER_FILE = 400           # 单张卡最多收集多少条，防止一张长卡刷屏
_BACKUP_RE = re.compile(r" \(备份 \d{8}-\d{6}\)\.png$", re.IGNORECASE)
_PREFIX_CHARS = 24
_SUFFIX_CHARS = 40


class ScanError(Exception):
    """读取单个 PNG 失败（不是 PNG、被截断、块长度非法等）。"""


# ── PNG 文本块：流式读取，跳过 IDAT ──────────────────────────


def read_text_blobs(path: str | os.PathLike[str]) -> list[tuple[str, bytes]]:
    """只读 PNG 的文本块，返回 [(块类型, 原始数据), ...]。

    `IDAT` 等大块只 seek 不读，所以大图不会拖慢检索。
    """
    try:
        handle = open(path, "rb")
    except OSError as exc:
        raise ScanError(f"无法打开：{exc.strerror or exc}") from exc

    with handle:
        if handle.read(8) != PNG_SIGNATURE:
            raise ScanError("不是 PNG 文件")

        handle.seek(0, os.SEEK_END)
        total = handle.tell()
        handle.seek(8)
        pos = 8
        blobs: list[tuple[str, bytes]] = []

        while pos + 8 <= total:
            head = handle.read(8)
            if len(head) < 8:
                raise ScanError("文件被截断")
            (length,) = struct.unpack(">I", head[:4])
            ctype = head[4:8]
            if length > 0x7FFFFFFF:
                raise ScanError("块长度非法")
            if pos + 12 + length > total:
                raise ScanError("块数据被截断")

            if ctype in _TEXT_TYPES:
                data = handle.read(length)
                if len(data) < length:
                    raise ScanError("文本块被截断")
                handle.seek(4, os.SEEK_CUR)  # CRC 不校验，坏 CRC 的文件也要能搜
                blobs.append((ctype.decode("ascii"), data))
            else:
                handle.seek(length + 4, os.SEEK_CUR)

            pos += 12 + length
            if ctype == b"IEND":
                break

        return blobs


def _inflate(data: bytes, limit: int = MAX_TEXT_BYTES) -> bytes:
    try:
        inflater = zlib.decompressobj()
        out = inflater.decompress(data, limit + 1)
    except zlib.error as exc:
        raise ScanError(f"解压失败：{exc}") from exc
    if len(out) > limit:
        raise ScanError("文本块解压后超过 64MB")
    return out


def decode_blob(chunk_type: str, data: bytes) -> tuple[str, str]:
    """把 tEXt / zTXt / iTXt 解成 (关键字, 文本)。"""
    if chunk_type == "tEXt":
        key, _, value = data.partition(b"\x00")
        return key.decode("latin-1", "replace"), value.decode("latin-1", "replace")

    if chunk_type == "zTXt":
        key, _, rest = data.partition(b"\x00")
        if len(rest) < 1:
            raise ScanError("zTXt 缺少压缩方法字节")
        if rest[0] != 0:
            raise ScanError("zTXt 压缩方法不支持")
        return (
            key.decode("latin-1", "replace"),
            _inflate(rest[1:]).decode("latin-1", "replace"),
        )

    if chunk_type == "iTXt":
        key, _, rest = data.partition(b"\x00")
        if len(rest) < 2:
            raise ScanError("iTXt 头部被截断")
        compressed, rest = rest[0], rest[2:]
        _language, _, rest = rest.partition(b"\x00")
        _translated, _, value = rest.partition(b"\x00")
        if compressed:
            value = _inflate(value)
        return key.decode("latin-1", "replace"), value.decode("utf-8", "replace")

    raise ScanError(f"不是文本块：{chunk_type}")


# ── 字段抽取 ────────────────────────────────────────────


def flatten_strings(node: object, path: tuple = ()) -> Iterator[tuple[tuple, str]]:
    """按文档顺序把 JSON 拉平成 (路径, 文本)，只产出非空字符串。"""
    if isinstance(node, str):
        if node:
            yield path, node
    elif isinstance(node, dict):
        for key, value in node.items():
            yield from flatten_strings(value, path + (key,))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from flatten_strings(value, path + (index,))


def format_path(path: Sequence) -> str:
    """('data', 'character_book', 'entries', 12, 'content') → data.character_book.entries[12].content"""
    out = ""
    for part in path:
        if isinstance(part, int):
            out += f"[{part}]"
        else:
            out += ("." if out else "") + str(part)
    return out


def read_card_fields(path: str | os.PathLike[str]) -> tuple[CharacterCard | None, str]:
    """读取卡片。返回 (卡片, 错误信息)；没有卡片时二者分别是 None / ''。"""
    blobs = read_text_blobs(path)

    decoded: list[tuple[str, str]] = []
    for chunk_type, data in blobs:
        try:
            decoded.append(decode_blob(chunk_type, data))
        except ScanError:
            continue  # 坏掉的非卡片块不影响检索

    errors: list[str] = []
    for keyword in CARD_KEYWORDS:
        for key, text in decoded:
            if key != keyword or not text.strip():
                continue
            try:
                raw = decode_payload(text)
                return normalize(raw, keyword=keyword), ""
            except CardError as exc:
                errors.append(f"{keyword}: {exc}")
    return None, "；".join(errors)


# ── 结果模型 ────────────────────────────────────────────


@dataclass(frozen=True)
class FieldHit:
    path: tuple
    field: str          # 便于显示的路径，如 data.description
    offset: int         # 命中位置在该字段文本内的字符偏移
    matched: str        # 原文里的命中片段（大小写/换行保持原样）
    prefix: str         # 以下三个是给界面单行显示的版本（换行已替换）
    middle: str
    suffix: str


@dataclass
class FileResult:
    path: str
    name: str
    folder: str
    version: str = ""
    card_name: str = ""
    hit_count: int = 0        # 实际保存下来的明细条数（可能被 limit 截断）
    match_count: int = 0      # 真实命中总数，用于排名
    hits: list[FieldHit] = field(default_factory=list)
    truncated: bool = False
    error: str = ""

    @property
    def has_card(self) -> bool:
        return self.version != "" and not self.error


@dataclass
class SearchReport:
    root: str
    keyword: str
    files: int = 0
    cards: int = 0
    no_card: int = 0
    failed: int = 0
    hits: int = 0
    matched_files: int = 0
    truncated: bool = False
    cancelled: bool = False
    elapsed: float = 0.0
    results: list[FileResult] = field(default_factory=list)


# ── 单文件检索 ──────────────────────────────────────────


def _snippet(text: str, offset: int, length: int) -> tuple[str, str, str]:
    start = max(0, offset - _PREFIX_CHARS)
    end = min(len(text), offset + length + _SUFFIX_CHARS)
    prefix = text[start:offset].replace("\r", "").replace("\n", " ⏎ ")
    middle = text[offset : offset + length].replace("\r", "").replace("\n", " ⏎ ")
    suffix = text[offset + length : end].replace("\r", "").replace("\n", " ⏎ ")
    return prefix, middle, suffix


def scan_text(
    text: str,
    pattern: re.Pattern[str],
    path: tuple,
    budget: int,
) -> tuple[list[FieldHit], int]:
    """扫一个字段，返回 (最多 budget 条命中明细, 该字段的真实命中总数)。

    真实总数要的是「这张卡到底提了多少次」，所以即使明细截断也要数完。
    """
    hits: list[FieldHit] = []
    total = 0
    for match in pattern.finditer(text):
        total += 1
        if len(hits) >= budget:
            continue
        start, end = match.span()
        prefix, middle, suffix = _snippet(text, start, end - start)
        hits.append(
            FieldHit(
                path=path,
                field=format_path(path),
                offset=start,
                matched=text[start:end],
                prefix=prefix,
                middle=middle,
                suffix=suffix,
            )
        )
    return hits, total


def search_file(
    path: str | os.PathLike[str],
    pattern: re.Pattern[str],
    *,
    limit: int = MAX_HITS_PER_FILE,
) -> FileResult:
    """检索单个 PNG。不会抛异常——坏文件记进 error 字段。"""
    file_path = Path(path)
    result = FileResult(path=str(file_path), name=file_path.name, folder=str(file_path.parent))

    try:
        card, error = read_card_fields(file_path)
    except ScanError as exc:
        result.error = str(exc)
        return result

    if card is None:
        if error:
            result.error = error
        return result

    result.version = card.version_label
    result.card_name = card.name

    total = 0
    for field_path, text in flatten_strings(card.data, ("data",)):
        if not text:
            continue
        hits, count = scan_text(text, pattern, field_path, limit - len(result.hits))
        result.hits.extend(hits)
        total += count

    result.hit_count = len(result.hits)
    result.match_count = total
    result.truncated = total > len(result.hits)
    return result


# ── 文件夹枚举 ──────────────────────────────────────────


def is_backup_file(name: str) -> bool:
    return bool(_BACKUP_RE.search(name))


def iter_png_files(
    root: str | os.PathLike[str],
    *,
    recursive: bool = True,
    include_backups: bool = False,
) -> list[str]:
    """列出文件夹里的 PNG（默认递归、默认跳过本工具生成的备份副本）。"""
    root_path = Path(root)
    if not root_path.is_dir():
        return []

    found: list[str] = []

    if recursive:
        for dirpath, dirnames, filenames in os.walk(root_path):
            dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
            for name in filenames:
                if not name.lower().endswith(".png"):
                    continue
                if not include_backups and is_backup_file(name):
                    continue
                found.append(os.path.join(dirpath, name))
    else:
        for entry in os.scandir(root_path):
            if entry.is_file() and entry.name.lower().endswith(".png"):
                if not include_backups and is_backup_file(entry.name):
                    continue
                found.append(entry.path)

    found.sort()
    return found


@dataclass(frozen=True)
class FolderSignature:
    """文件夹的轻量指纹：用来判断「上次的检索结果还能不能直接用」。"""

    files: int
    total_bytes: int
    newest_mtime_ns: int


def folder_signature(
    root: str | os.PathLike[str],
    *,
    recursive: bool = True,
    include_backups: bool = False,
) -> FolderSignature:
    files = 0
    total = 0
    newest = 0
    for path in iter_png_files(root, recursive=recursive, include_backups=include_backups):
        try:
            stat = os.stat(path)
        except OSError:
            continue
        files += 1
        total += stat.st_size
        newest = max(newest, stat.st_mtime_ns)
    return FolderSignature(files=files, total_bytes=total, newest_mtime_ns=newest)


# ── 整文件夹检索 ────────────────────────────────────────

ProgressFn = Callable[[int, int], None]


def search_folder(
    root: str | os.PathLike[str],
    keyword: str,
    *,
    recursive: bool = True,
    case_sensitive: bool = False,
    include_backups: bool = False,
    progress: ProgressFn | None = None,
    cancel: threading.Event | None = None,
    workers: int = 4,
    limit: int = MAX_HITS_PER_FILE,
) -> SearchReport:
    """检索整个文件夹。`progress(已完成, 总数)` 会被反复调用；cancel 置位后尽快停。"""
    started = time.perf_counter()
    report = SearchReport(root=str(root), keyword=keyword)
    report.files = 0

    if not keyword.strip():
        report.elapsed = time.perf_counter() - started
        return report

    files = iter_png_files(root, recursive=recursive, include_backups=include_backups)
    report.files = len(files)
    if not files:
        report.elapsed = time.perf_counter() - started
        return report

    flags = 0 if case_sensitive else re.IGNORECASE
    pattern = re.compile(re.escape(keyword), flags)

    total = len(files)
    done = 0
    step = 1 if total <= 200 else 8

    if progress:
        progress(0, total)

    # 用小线程池重叠磁盘等待；解析仍受 GIL 限制，所以 worker 数不必大。
    pool = ThreadPoolExecutor(max_workers=max(1, min(workers, total)))
    try:
        futures = {
            pool.submit(search_file, path, pattern, limit=limit): path for path in files
        }
        for future in as_completed(futures):
            if cancel is not None and cancel.is_set():
                report.cancelled = True
                for other in futures:
                    other.cancel()
                break

            result = future.result()
            done += 1
            if result.error:
                report.failed += 1
            elif result.version:
                report.cards += 1
            else:
                report.no_card += 1

            if result.hits:
                report.matched_files += 1
                report.hits += result.match_count
                report.truncated = report.truncated or result.truncated
            report.results.append(result)

            if progress and (done % step == 0 or done == total):
                progress(done, total)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    report.results.sort(key=lambda item: (item.folder.lower(), item.name.lower()))
    report.elapsed = time.perf_counter() - started
    return report
