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
