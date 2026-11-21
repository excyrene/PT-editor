"""整文件夹字段检索的测试（不需要显示窗口）。"""

from __future__ import annotations

import threading
from pathlib import Path

import pytest

from pteditor.bridge import Bridge
from pteditor.card import encode_payload
from pteditor.fieldsearch import (
    folder_signature,
    format_path,
    iter_png_files,
    read_card_fields,
    read_text_blobs,
    search_file,
    search_folder,
)
from pteditor.pngchunks import PngImage
from pteditor.searchcontroller import _payload
from tests.test_pngchunks import make_png

CARD = {
    "spec": "chara_card_v2",
    "spec_version": "2.0",
    "data": {
        "name": "沈眠",
        "description": "她穿着一双细跟的黑色高跟鞋，走路时有很轻的响声。",
        "personality": "安静",
        "first_mes": "……你听见了吗？",
        "tags": ["测试", "高跟鞋"],
        "alternate_greetings": ["又来晚了。"],
        "character_book": {
            "entries": [
                {"keys": ["走廊"], "content": "长廊尽头的高跟鞋声，是她的习惯。"},
                {"keys": ["雨"], "content": "雨天的伞永远只有一把。"},
            ]
        },
    },
}


def write_card(path: Path, card: dict | None = None, keyword: str = "chara") -> Path:
    image = PngImage.from_bytes(make_png())
    image.replace_text(keyword, encode_payload(card if card is not None else CARD))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(image.to_bytes())
    return path


@pytest.fixture()
def folder(tmp_path):
    write_card(tmp_path / "a.png")
    write_card(tmp_path / "nested" / "deeper" / "b.png")
    write_card(tmp_path / "nested" / "c.png")
    # 没有卡片的脸图，应该被算进「没有卡」而不是「失败」
    (tmp_path / "plain.png").write_bytes(make_png())
    # 本工具的备份副本，默认跳过
    write_card(tmp_path / "a (备份 20260101-010101).png")
    return tmp_path


# ── 文本块读取 ──────────────────────────────────────────


def test_stream_reader_matches_full_parser(folder):
    from pteditor.pngchunks import PngImage as Image

    path = folder / "a.png"
    blobs = read_text_blobs(path)
    expected = [(c.type, c.data) for c in Image.from_bytes(path.read_bytes()).chunks
                if c.type in ("tEXt", "zTXt", "iTXt")]
    assert blobs == expected


def test_stream_reader_rejects_non_png(tmp_path):
    bad = tmp_path / "x.png"
    bad.write_bytes(b"not a png at all")
    with pytest.raises(Exception):
        read_text_blobs(bad)


def test_card_fields_flattened_with_paths(folder):
    card, error = read_card_fields(folder / "a.png")
    assert error == ""
    assert card is not None
    assert card.get("name") == "沈眠"

    from pteditor.fieldsearch import flatten_strings

    paths = [format_path(p) for p, _t in flatten_strings(card.data, ("data",))]
    assert "data.description" in paths
    assert "data.character_book.entries[0].content" in paths
    assert "data.tags[1]" in paths


# ── 单文件检索 ──────────────────────────────────────────


def test_search_file_finds_all_occurrences(folder):
    import re

    pattern = re.compile("高跟鞋")
    result = search_file(folder / "a.png", pattern)
    assert not result.error
    fields = [hit.field for hit in result.hits]
    assert fields.count("data.description") == 1
    assert "data.tags[1]" in fields
    assert "data.character_book.entries[0].content" in fields
    assert result.hit_count == 3
    assert result.match_count == 3
    assert result.truncated is False


def test_match_count_survives_hit_limit(folder):
    """明细可以截断，但排名用的真实总数不能截断。"""
    import re

    result = search_file(folder / "a.png", re.compile("高跟鞋"), limit=2)
    assert len(result.hits) == 2
    assert result.hit_count == 2
    assert result.match_count == 3
    assert result.truncated is True


def test_search_is_case_insensitive_by_default(folder):
    import re

    card = {
        "spec": "chara_card_v2",
        "spec_version": "2.0",
        "data": {"name": "X", "description": "High Heels and HIGH heels"},
    }
    path = write_card(folder / "case.png", card)

    loose = search_file(path, re.compile("high heels", re.IGNORECASE))
    strict = search_file(path, re.compile("heels"))
    assert len(loose.hits) == 2
    assert len(strict.hits) == 1


def test_broken_card_is_reported_not_raised(folder):
    path = folder / "broken.png"
    image = PngImage.from_bytes(make_png())
    image.replace_text("chara", "这不是 base64 也不是 JSON")
    path.write_bytes(image.to_bytes())

    import re

    result = search_file(path, re.compile("高跟鞋"))
    assert result.error != ""
    assert result.hits == []


def test_file_without_card_has_no_error(folder):
    import re

    result = search_file(folder / "plain.png", re.compile("高跟鞋"))
    assert result.error == ""
    assert result.version == ""
    assert result.hits == []


# ── 文件夹枚举 ──────────────────────────────────────────


def test_recursive_scan_skips_backups(folder):
    files = [Path(p).name for p in iter_png_files(folder, recursive=True)]
    assert "a.png" in files
    assert "b.png" in files
    assert "c.png" in files
    assert not any("备份" in name for name in files)


def test_shallow_scan_only_top_level(folder):
    files = [Path(p).name for p in iter_png_files(folder, recursive=False)]
    assert "a.png" in files
    assert "b.png" not in files


def test_include_backups_switch(folder):
    files = [Path(p).name for p in iter_png_files(folder, include_backups=True)]
    assert any("备份" in name for name in files)


def test_signature_changes_when_file_added(folder):
    before = folder_signature(folder)
    write_card(folder / "new.png")
    after = folder_signature(folder)
    assert after.files == before.files + 1
    assert after != before


# ── 整文件夹检索 ────────────────────────────────────────


def test_search_folder_counts(folder):
    report = search_folder(folder, "高跟鞋")
    assert report.cancelled is False
    assert report.files == 4          # a, nested/b, nested/c, plain
    assert report.cards == 3
    assert report.no_card == 1
    assert report.failed == 0
    assert report.matched_files == 3
    assert report.hits == 9           # 每张卡 3 处
    assert report.results[0].name == "a.png"


def test_search_folder_records_progress(folder):
    seen: list[tuple[int, int]] = []
    search_folder(folder, "高跟鞋", progress=lambda done, total: seen.append((done, total)))
    assert seen[0] == (0, 4)
    assert seen[-1] == (4, 4)


def test_search_folder_can_be_cancelled(folder):
    cancel = threading.Event()
    cancel.set()
    report = search_folder(folder, "高跟鞋", cancel=cancel)
    assert report.cancelled is True
    assert report.hits == 0


def test_search_folder_empty_keyword(folder):
    report = search_folder(folder, "  ")
    assert report.hits == 0
    assert report.files == 0


def test_search_folder_missing_directory(tmp_path):
    report = search_folder(tmp_path / "不存在", "高跟鞋")
    assert report.files == 0
    assert report.hits == 0


# ── 结果分组与排名 ──────────────────────────────────────


def test_payload_groups_sorted_by_hit_count(tmp_path):
    many = dict(CARD)
    many["data"] = dict(CARD["data"])
    many["data"]["description"] = "高跟鞋高跟鞋高跟鞋"      # 3 处
    many["data"]["tags"] = []
    many["data"]["character_book"] = {}

    few = dict(CARD)
    few["data"] = dict(CARD["data"])
    few["data"]["description"] = "只有一处高跟鞋"
    few["data"]["tags"] = []
    few["data"]["character_book"] = {}

    write_card(tmp_path / "many.png", many)
    write_card(tmp_path / "few.png", few)

    report = search_folder(tmp_path, "高跟鞋")
    payload = _payload(report, False)

    counts = [group["count"] for group in payload["groups"]]
    assert counts == sorted(counts, reverse=True)
    assert payload["groups"][0]["name"] == "many.png"
    assert payload["groups"][0]["count"] == 3
    assert payload["groups"][0]["shown"] == 3
    assert payload["hits"] == 4


def test_payload_marks_partial_groups(tmp_path):
    card = dict(CARD)
    card["data"] = dict(CARD["data"])
    card["data"]["description"] = "高跟鞋" * 6
    card["data"]["tags"] = []
    card["data"]["character_book"] = {}
    write_card(tmp_path / "a.png", card)

    report = search_folder(tmp_path, "高跟鞋", limit=2)
    payload = _payload(report, False)
    group = payload["groups"][0]

    assert group["count"] == 6
    assert group["shown"] == 2
    assert group["partial"] is True
    assert payload["rowsTruncated"] is False


def test_payload_group_carries_first_hit(tmp_path):
    write_card(tmp_path / "a.png")
    report = search_folder(tmp_path, "高跟鞋")
    payload = _payload(report, False)

    group = payload["groups"][0]
    assert group["hits"][0]["pathParts"] == ["data", "description"]
    assert group["hits"][0]["matched"] == "高跟鞋"


# ── 跳转到 JSON 的精确位置 ──────────────────────────────


@pytest.fixture()
def bridge_with_card(folder):
    bridge = Bridge()
    result = bridge.load(str(folder / "a.png"))
    assert result["ok"]
    return bridge


def test_locate_in_json_selects_exact_text(bridge_with_card):
    bridge = bridge_with_card
    report = search_folder(bridge.current_path.parent, "高跟鞋")
    hit = next(h for h in report.results[0].hits if h.field == "data.description")

    spot = bridge.locate_in_json(list(hit.path), hit.offset, hit.matched)
    assert spot["ok"] is True
    assert spot["text"][spot["start"] : spot["start"] + spot["length"]] == "高跟鞋"


def test_locate_in_json_nested_entry(bridge_with_card):
    bridge = bridge_with_card
    report = search_folder(bridge.current_path.parent, "长廊尽头")
    hit = next(
        h for h in report.results[0].hits
        if h.field == "data.character_book.entries[0].content"
    )

    spot = bridge.locate_in_json(list(hit.path), hit.offset, hit.matched)
    assert spot["ok"] is True
    assert spot["text"][spot["start"] : spot["start"] + spot["length"]] == "长廊尽头"


def test_locate_in_json_survives_stale_offset(bridge_with_card):
    """文件被改过导致偏移过期时，退回按文本查找，而不是选错位置。"""
    bridge = bridge_with_card
    spot = bridge.locate_in_json(["data", "description"], 0, "高跟鞋")
    assert spot["ok"] is True
    assert spot["text"][spot["start"] : spot["start"] + spot["length"]] == "高跟鞋"


def test_locate_in_json_rejects_bad_path(bridge_with_card):
    spot = bridge_with_card.locate_in_json(["data", "不存在"], 0, "x")
    assert spot["ok"] is False


def test_locate_in_json_handles_quotes_and_newlines(tmp_path):
    """引号与换行在 JSON 里会转义，偏移必须换算，不能直接用字符下标。"""
    card = {
        "spec": "chara_card_v2",
        "spec_version": "2.0",
        "data": {
            "name": "转义",
            "description": "他说：“这里有\"引号\"和\n换行”，然后是高跟鞋。",
        },
    }
    path = write_card(tmp_path / "esc.png", card)
    bridge = Bridge()
    assert bridge.load(str(path))["ok"]

    desc = card["data"]["description"]
    offset = desc.index("高跟鞋")
    spot = bridge.locate_in_json(["data", "description"], offset, "高跟鞋")
    assert spot["ok"] is True
    assert spot["text"][spot["start"] : spot["start"] + spot["length"]] == "高跟鞋"


def test_locate_in_json_prefers_v3(tmp_path):
    card = {
        "spec": "chara_card_v3",
        "spec_version": "3.0",
        "data": {"name": "V3", "description": "高跟鞋", "nickname": "小名"},
    }
    path = write_card(tmp_path / "v3.png", card)
    bridge = Bridge()
    assert bridge.load(str(path))["ok"]
    spot = bridge.locate_in_json(["data", "nickname"], 0, "小名")
    assert spot["ok"] is True
    assert spot["view"] == "v3"
    assert spot["text"][spot["start"] : spot["start"] + spot["length"]] == "小名"
