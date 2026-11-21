"""文件夹检索的 QML 侧入口：后台线程扫描，信号回到界面线程。

界面只跟这个类打交道，不碰 fieldsearch 的内部结构。
"""

from __future__ import annotations

import html
import threading
import traceback
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

from .fieldsearch import (
    MAX_HITS_PER_FILE,
    FolderSignature,
    SearchReport,
    folder_signature,
    search_folder,
)

MAX_ROWS = 3000  # 传给界面的最大结果条数，防止一张卡刷爆列表
HIT_COLOR = "#f0b429"  # 与 Theme.accent 一致，用于富文本高亮


class SearchController(QObject):
    progress = Signal(int, int)          # (已扫, 总数)
    finished = Signal("QVariantMap")
    failed = Signal(str)
    runningChanged = Signal()
    cachedHit = Signal()                 # 复用了上次结果（没有重新扫盘）

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._thread: threading.Thread | None = None
        self._cancel = threading.Event()
        self._running = False
        self._cache_key: tuple | None = None
        self._cache_signature: FolderSignature | None = None
        self._cache_report: SearchReport | None = None

    # ── 状态 ──────────────────────────────────────────────

    @Property(bool, notify=runningChanged)
    def running(self) -> bool:
        return self._running

    def _set_running(self, value: bool) -> None:
        if self._running != value:
            self._running = value
            self.runningChanged.emit()

    # ── QML 接口 ──────────────────────────────────────────

    @Slot(str, str, bool, bool, bool)
    def start(
        self,
        root: str,
        keyword: str,
        recursive: bool = True,
        case_sensitive: bool = False,
        include_backups: bool = False,
    ) -> None:
        if self._running:
            return
        if not root or not keyword.strip():
            self.failed.emit("请先选择文件夹并输入关键词")
            return

        self._cancel = threading.Event()
        self._set_running(True)
        self._thread = threading.Thread(
            target=self._run,
            args=(root, keyword.strip(), recursive, case_sensitive, include_backups),
            name="pt-folder-search",
            daemon=True,
        )
        self._thread.start()

    @Slot()
    def cancel(self) -> None:
        self._cancel.set()

    @Slot()
    def forget(self) -> None:
        """清空会话缓存（换文件夹时由界面调用）。"""
        self._cache_key = None
        self._cache_signature = None
        self._cache_report = None

    # ── 后台线程 ──────────────────────────────────────────

    def _run(self, root: str, keyword: str, recursive: bool, case_sensitive: bool,
             include_backups: bool) -> None:
        try:
            key = (str(Path(root)), keyword, recursive, case_sensitive, include_backups)
            signature = folder_signature(
                root, recursive=recursive, include_backups=include_backups
            )

            reused = (
                self._cache_key == key
                and self._cache_signature == signature
                and self._cache_report is not None
            )

            if reused:
                report = self._cache_report
                assert report is not None
                self.cachedHit.emit()
                self.progress.emit(report.files, report.files)
            else:
                report = search_folder(
                    root,
                    keyword,
                    recursive=recursive,
                    case_sensitive=case_sensitive,
                    include_backups=include_backups,
                    progress=self._on_progress,
                    cancel=self._cancel,
                    limit=MAX_HITS_PER_FILE,
                )
                if not report.cancelled:
                    self._cache_key = key
                    self._cache_signature = signature
                    self._cache_report = report

            self.finished.emit(_payload(report, reused))
        except Exception:  # 后台线程里的异常必须回传，否则界面会一直转圈
            self.failed.emit(traceback.format_exc(limit=3))
        finally:
            self._set_running(False)

    def _on_progress(self, done: int, total: int) -> None:
        self.progress.emit(done, total)


def _payload(report: SearchReport, reused: bool) -> dict:
    # 按命中数从多到少分组；同分按目录/文件名，保证顺序稳定
    ordered = sorted(
        (result for result in report.results if result.hits),
        key=lambda result: (-result.match_count, result.folder.lower(), result.name.lower()),
    )

    groups: list[dict] = []
    shown = 0
    truncated_rows = False

    for result in ordered:
        if shown >= MAX_ROWS:
            truncated_rows = True
            break

        hits: list[dict] = []
        for hit in result.hits:
            if shown >= MAX_ROWS:
                truncated_rows = True
                break
            hits.append(
                {
                    "field": hit.field,
                    "offset": hit.offset,
                    "pathParts": list(hit.path),
                    "matched": hit.matched,
                    "contextHtml": (
                        html.escape(hit.prefix)
                        + f'<font color="{HIT_COLOR}"><b>'
                        + html.escape(hit.middle)
                        + "</b></font>"
                        + html.escape(hit.suffix)
                    ),
                }
            )
            shown += 1

        if not hits:
            break

        groups.append(
            {
                "path": result.path,
                "name": result.name,
                "folder": result.folder,
                "version": result.version,
                "cardName": result.card_name,
                "count": result.match_count,
                "shown": len(hits),
                "partial": len(hits) < result.match_count,
                "hits": hits,
            }
        )

    failures = [
        {"path": r.path, "name": r.name, "error": r.error}
        for r in report.results
        if r.error
    ][:50]

    return {
        "ok": True,
        "reused": reused,
        "cancelled": report.cancelled,
        "root": report.root,
        "keyword": report.keyword,
        "files": report.files,
        "cards": report.cards,
        "noCard": report.no_card,
        "failed": report.failed,
        "hits": report.hits,
        "matchedFiles": report.matched_files,
        "truncated": report.truncated,
        "rowsTruncated": truncated_rows,
        "elapsed": round(report.elapsed, 2),
        "groups": groups,
        "failures": failures,
    }
