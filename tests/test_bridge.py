"""桥接层编辑逻辑测试（不需要真正显示窗口）。"""

from __future__ import annotations

import pytest

from pteditor.bridge import Bridge, EDITABLE_FIELDS
from pteditor.card import encode_payload
from pteditor.pngchunks import PngImage
from tests.test_pngchunks import make_png

CARDDATA = {
    "spec": "chara_card_v2",
    "spec_version": "2.0",
    "data": {
        "name": "龙女",
        "description": "会写代码的龙",
        "first_mes": "又熬夜？",
        "tags": ["测试", "龙"],
        "alternate_greetings": ["早。", "你迟到了。"],
        "creator": "loraine",
    },
}


@pytest.fixture(scope="module", autouse=True)
def qt_app():
    from PySide6.QtCore import QCoreApplication

    app = QCoreApplication.instance() or QCoreApplication([])
    yield app


@pytest.fixture()
def card_file(tmp_path):
    image = PngImage.from_bytes(make_png())
    image.replace_text("chara", encode_payload(CARDDATA))
    path = tmp_path / "card.png"
    path.write_bytes(image.to_bytes())
    return path


@pytest.fixture()
def bridge(card_file):
    b = Bridge()
    result = b.load(str(card_file))
    assert result["ok"], result.get("error")
    return b


def test_load_exposes_card(bridge):
    snapshot = bridge.card_snapshot()
    assert snapshot["ok"]
    card = snapshot["card"]
    assert card["name"] == "龙女"
    assert card["spec"] == "chara_card_v2"
    assert card["versionLabel"] == "V2"
    assert card["tags"] == ["测试", "龙"]
    assert card["alternateGreetings"] == ["早。", "你迟到了。"]


def test_load_starts_clean(bridge):
    assert bridge.dirty is False


def test_set_field_marks_dirty_and_updates_card(bridge):
    bridge.set_field("description", "新的描述")
    assert bridge.dirty is True
    assert bridge.card_snapshot()["card"]["description"] == "新的描述"
    assert bridge.current_card.data["description"] == "新的描述"


def test_set_field_with_same_value_stays_clean(bridge):
    bridge.set_field("name", "龙女")
    assert bridge.dirty is False


def test_set_field_ignores_unknown_key(bridge):
    bridge.set_field("assets", "x")
    assert bridge.dirty is False
    assert "assets" not in bridge.current_card.data


def test_every_editable_field_maps_to_card_data():
    # 防止 QML 传了 key、Python 静默忽略
    assert "name" in EDITABLE_FIELDS
    assert EDITABLE_FIELDS["characterVersion"] == "character_version"
    assert EDITABLE_FIELDS["firstMes"] == "first_mes"


def test_set_tags_trims_and_dedupes(bridge):
    bridge.set_tags(["  甲方 ", "乙方", "甲方", ""])
    assert bridge.card_snapshot()["card"]["tags"] == ["甲方", "乙方"]


def test_set_greetings_replaces_list(bridge):
    bridge.set_greetings(["一", "二", "三"])
    assert bridge.card_snapshot()["card"]["alternateGreetings"] == ["一", "二", "三"]


def test_reset_card_restores_original(bridge):
    bridge.set_field("name", "改坏了")
    bridge.set_tags([])
    assert bridge.dirty is True

    result = bridge.reset_card()

    assert result["ok"]
    assert result["card"]["name"] == "龙女"
    assert result["card"]["tags"] == ["测试", "龙"]
    assert bridge.dirty is False


def test_load_second_file_clears_dirty(bridge, tmp_path):
    bridge.set_field("name", "临时")
    assert bridge.dirty is True

    image = PngImage.from_bytes(make_png())
    other = tmp_path / "other.png"
    other.write_bytes(image.to_bytes())

    result = bridge.load(str(other))
    assert result["ok"]
    assert bridge.dirty is False
    assert result["card"] is None


def test_load_missing_file_reports_error(bridge, tmp_path):
    result = bridge.load(str(tmp_path / "nope.png"))
    assert result["ok"] is False
    assert "读取失败" in result["error"]


def test_load_non_png_reports_error(bridge, tmp_path):
    path = tmp_path / "notpng.png"
    path.write_bytes(b"hello")
    result = bridge.load(str(path))
    assert result["ok"] is False
    assert "PNG" in result["error"]


# ── 保存 ────────────────────────────────────────────────


def test_save_copy_writes_new_file_and_clears_dirty(bridge, card_file, tmp_path):
    bridge.set_field("description", "改过的描述")
    target = tmp_path / "out.png"

    result = bridge.save_copy(str(target))

    assert result["ok"], result.get("error")
    assert target.is_file()
    assert result["name"] == "out.png"
    assert bridge.dirty is False

    # 新文件里的卡片确实变了，且像素数据未变
    from pteditor.card import read_card
    from pteditor.pngchunks import PngImage

    image = PngImage.from_bytes(target.read_bytes())
    card, error = read_card(image)
    assert error is None and card.get("description") == "改过的描述"

    original = PngImage.from_bytes(card_file.read_bytes())
    assert [c.data for c in original.chunks_of("IDAT")] == [
        c.data for c in image.chunks_of("IDAT")
    ]


def test_save_copy_adds_png_suffix(bridge, tmp_path):
    result = bridge.save_copy(str(tmp_path / "no-suffix"))
    assert result["ok"]
    assert result["name"].endswith(".png")


def test_save_overwrite_makes_backup(bridge, card_file):
    before = card_file.read_bytes()
    bridge.set_field("name", "新名字")
    preview = bridge.backup_preview()
    assert "备份" in preview

    result = bridge.save_overwrite()

    assert result["ok"], result.get("error")
    assert bridge.dirty is False

    from pathlib import Path

    backup = Path(result["backupPath"])
    assert backup.is_file()
    assert backup.read_bytes() == before  # 备份是原样副本
    assert card_file.read_bytes() != before  # 原文件已被改写


def test_save_overwrite_requires_file(bridge, tmp_path):
    bridge._path = None
    assert bridge.save_overwrite()["ok"] is False


def test_export_json_writes_v2(bridge, tmp_path):
    target = tmp_path / "card.json"
    result = bridge.export_json(str(target))

    assert result["ok"], result.get("error")

    import json

    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["spec"] == "chara_card_v2"
    assert payload["data"]["name"] == "龙女"


def test_import_json_replaces_fields_and_marks_dirty(bridge, tmp_path):
    import json

    source = tmp_path / "in.json"
    source.write_text(
        json.dumps(
            {
                "spec": "chara_card_v2",
                "spec_version": "2.0",
                "data": {"name": "导入卡", "description": "来自文件", "tags": ["导入"]},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    result = bridge.import_json(str(source), "replace")

    assert result["ok"], result.get("error")
    assert result["card"]["name"] == "导入卡"
    assert result["card"]["tags"] == ["导入"]
    assert bridge.dirty is True


def test_import_json_keeps_old_unknown_fields(bridge, tmp_path):
    import json

    bridge.current_card.data["custom_field"] = {"keep": True}
    source = tmp_path / "in.json"
    source.write_text(
        json.dumps({"spec": "chara_card_v2", "data": {"name": "只改了名字"}}, ensure_ascii=False),
        encoding="utf-8",
    )

    result = bridge.import_json(str(source), "replace")

    assert result["ok"], result.get("error")
    assert bridge.current_card.data["custom_field"] == {"keep": True}


def test_import_json_without_card_is_rejected(bridge, tmp_path):
    image = PngImage.from_bytes(make_png())
    plain = tmp_path / "plain.png"
    plain.write_bytes(image.to_bytes())
    bridge.load(str(plain))

    source = tmp_path / "in.json"
    source.write_text("{}", encoding="utf-8")
    result = bridge.import_json(str(source))

    assert result["ok"] is False
    assert "角色卡" in result["error"]


# ── 块详情 / 原始 JSON ──────────────────────────────────


def all_details(bridge):
    return [bridge.chunk_detail(i) for i in range(len(bridge.current_image.chunks))]


def test_chunk_detail_for_text_chunk(bridge):
    detail = next(d for d in all_details(bridge) if d["type"] == "tEXt")
    assert detail["ok"]
    assert detail["keyword"] == "chara"
    assert detail["note"]
    assert detail["preview"] == ""  # 卡片块不展示 base64
    assert detail["offset"] >= 8
    assert detail["crcOk"]


def test_chunk_detail_for_binary_chunk_has_hex(bridge):
    detail = next(d for d in all_details(bridge) if d["type"] == "IHDR")
    assert detail["length"] == 13
    assert detail["preview"].startswith("00 00 00 02 00 00 00 02")
    assert detail["crcOk"]


def test_chunk_detail_out_of_range(bridge):
    assert bridge.chunk_detail(999)["ok"] is False
    assert bridge.chunk_detail(-1)["ok"] is False


def test_card_json_v3_and_v2(bridge):
    import json

    v3 = bridge.card_json("v3")
    v2 = bridge.card_json("v2")

    assert json.loads(v3["text"])["spec"] == "chara_card_v3"
    assert json.loads(v2["text"])["spec"] == "chara_card_v2"
    assert json.loads(v3["text"])["data"]["name"] == "龙女"


def test_card_json_reflects_edits(bridge):
    import json

    bridge.set_field("name", "改过之后")
    assert json.loads(bridge.card_json("v3")["text"])["data"]["name"] == "改过之后"


def test_card_json_without_card(bridge, tmp_path):
    image = PngImage.from_bytes(make_png())
    plain = tmp_path / "plain.png"
    plain.write_bytes(image.to_bytes())
    bridge.load(str(plain))

    assert bridge.card_json("v3")["ok"] is False


