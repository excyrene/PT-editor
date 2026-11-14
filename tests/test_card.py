"""角色卡解析与归一化测试。"""

from __future__ import annotations

import base64
import json

import pytest

from pteditor.card import (
    SPEC_V1,
    SPEC_V2,
    SPEC_V3,
    CardError,
    CharacterCard,
    decode_payload,
    encode_payload,
    normalize,
    read_card,
)
from tests.test_pngchunks import make_png
from pteditor.pngchunks import PngImage


def card_png(keyword: str, payload: dict | str, *, kind: str = "tEXt") -> PngImage:
    text = payload if isinstance(payload, str) else encode_payload(payload)
    image = PngImage.from_bytes(make_png())
    image.replace_text(keyword, text, kind=kind)
    return PngImage.from_bytes(image.to_bytes())


V2 = {
    "spec": "chara_card_v2",
    "spec_version": "2.0",
    "data": {
        "name": "龙女",
        "description": "会写代码的龙",
        "personality": "懒散",
        "first_mes": "又熬夜？",
        "tags": ["测试"],
        "creator": "loraine",
        "custom_field": {"keep": True},
    },
}


# ── 编解码 ──────────────────────────────────────────────


def test_encode_decode_roundtrip():
    assert decode_payload(encode_payload(V2)) == V2


def test_decode_accepts_raw_json():
    assert decode_payload(json.dumps(V2, ensure_ascii=False)) == V2


def test_decode_tolerates_whitespace_and_padding():
    payload = encode_payload(V2).rstrip("=")
    wrapped = "\n".join(payload[i : i + 60] for i in range(0, len(payload), 60))
    assert decode_payload(wrapped) == V2


def test_decode_rejects_garbage():
    with pytest.raises(CardError):
        decode_payload("这不是 JSON")
    with pytest.raises(CardError):
        decode_payload("")


def test_decode_rejects_json_array():
    with pytest.raises(CardError):
        decode_payload("[1, 2, 3]")


# ── 版本识别 ────────────────────────────────────────────


def test_normalize_v2():
    card = normalize(V2, keyword="chara")
    assert card.spec == SPEC_V2
    assert card.version_label == "V2"
    assert card.name == "龙女"
    assert card.keyword == "chara"


def test_normalize_v3_keeps_v3_fields():
    v3 = {
        "spec": "chara_card_v3",
        "spec_version": "3.0",
        "data": {**V2["data"], "nickname": "小龙", "assets": [{"type": "icon"}]},
    }
    card = normalize(v3, keyword="ccv3")
    assert card.spec == SPEC_V3
    assert card.is_v3
    assert card.get("nickname") == "小龙"
    assert card.get("assets") == [{"type": "icon"}]


def test_normalize_v1_flat_maps_legacy_names():
    v1 = {
        "char_name": "旧卡",
        "char_persona": "旧描述",
        "char_greeting": "你好",
        "world_scenario": "酒馆",
        "example_dialogue": "{{char}}: 嗨",
        "creatorcomment": "备注",
        "unknown_thing": 42,
    }
    card = normalize(v1)
    assert card.spec == SPEC_V1
    assert card.name == "旧卡"
    assert card.get("description") == "旧描述"
    assert card.get("first_mes") == "你好"
    assert card.get("scenario") == "酒馆"
    assert card.get("mes_example") == "{{char}}: 嗨"
    assert card.get("creator_notes") == "备注"
    assert card.get("unknown_thing") == 42  # 未知字段保留


def test_normalize_fills_defaults_and_fixes_types():
    card = normalize({"name": "A", "tags": "not-a-list", "extensions": None})
    assert card.get("description") == ""
    assert card.get("alternate_greetings") == []
    assert card.get("tags") == []
    assert card.get("extensions") == {}


def test_normalize_keeps_unknown_fields_in_data():
    card = normalize(V2)
    assert card.get("custom_field") == {"keep": True}


# ── 写回 ────────────────────────────────────────────────


def test_to_v2_drops_v3_only_fields():
    v3 = {
        "spec": "chara_card_v3",
        "spec_version": "3.0",
        "data": {**V2["data"], "nickname": "小龙", "assets": []},
    }
    card = normalize(v3)
    payload = card.to_v2_dict()
    assert payload["spec"] == "chara_card_v2"
    assert "nickname" not in payload["data"]
    assert "assets" not in payload["data"]
    assert payload["data"]["name"] == "龙女"


def test_to_v3_keeps_everything():
    card = normalize(V2)
    payload = card.to_v3_dict()
    assert payload["spec"] == "chara_card_v3"
    assert payload["data"]["custom_field"] == {"keep": True}


def test_png_payloads_are_readable_cards():
    card = normalize(V2)
    payloads = card.png_payloads()
    assert set(payloads) == {"chara", "ccv3"}
    assert decode_payload(payloads["chara"])["spec"] == "chara_card_v2"
    assert decode_payload(payloads["ccv3"])["spec"] == "chara_card_v3"


def test_apply_to_png_writes_both_keywords():
    image = PngImage.from_bytes(make_png())
    card = normalize(V2)
    card.apply_to_png(image)

    rebuilt = PngImage.from_bytes(image.to_bytes())
    assert rebuilt.find_text("chara") is not None
    assert rebuilt.find_text("ccv3") is not None
    assert decode_payload(rebuilt.find_text("ccv3").text)["data"]["name"] == "龙女"


# ── 从 PNG 读取 ────────────────────────────────────────


def test_read_card_from_chara():
    card, error = read_card(card_png("chara", V2))
    assert error is None
    assert card is not None
    assert card.name == "龙女"
    assert card.keyword == "chara"


def test_read_card_prefers_ccv3():
    v3 = {"spec": "chara_card_v3", "spec_version": "3.0", "data": {**V2["data"], "nickname": "新"}}
    image = PngImage.from_bytes(make_png())
    image.replace_text("chara", encode_payload(V2))
    image.replace_text("ccv3", encode_payload(v3))
    card, error = read_card(PngImage.from_bytes(image.to_bytes()))
    assert error is None
    assert card is not None
    assert card.spec == SPEC_V3
    assert card.keyword == "ccv3"


def test_read_card_falls_back_when_ccv3_broken():
    image = PngImage.from_bytes(make_png())
    image.replace_text("chara", encode_payload(V2))
    image.replace_text("ccv3", "这不是 base64 也不是 JSON")
    card, error = read_card(PngImage.from_bytes(image.to_bytes()))
    assert card is not None and card.spec == SPEC_V2
    assert error is None  # 成功回退不当作错误


def test_read_card_reports_error_when_all_broken():
    card, error = read_card(card_png("chara", "definitely-not-a-card"))
    assert card is None
    assert error and "chara" in error


def test_read_card_without_any_card():
    card, error = read_card(PngImage.from_bytes(make_png()))
    assert card is None and error is None


def test_read_card_from_itxt_with_chinese():
    card, error = read_card(card_png("ccv3", V2, kind="iTXt"))
    assert error is None and card is not None
    assert card.name == "龙女"
