"""角色卡解析与归一化（V1 / V2 / V3）。

只处理数据，不碰界面：
- 从 PNG 文本块里取 `ccv3`（优先）或 `chara`
- 值可能是 base64 编码的 JSON，也可能是裸 JSON
- V1 的扁平结构映射到 V2 的 `data` 视图
- 未知字段一律保留，写回时不丢

参考：docs/png-text-chunks.md
"""

from __future__ import annotations

import base64
import binascii
import json
from dataclasses import dataclass, field
from typing import Any

from pteditor.pngchunks import PngImage

SPEC_V1 = "chara_card_v1"
SPEC_V2 = "chara_card_v2"
SPEC_V3 = "chara_card_v3"

CARD_KEYWORDS = ("ccv3", "chara")

TEXT_FIELDS = (
    "name",
    "description",
    "personality",
    "scenario",
    "first_mes",
    "mes_example",
    "creator_notes",
    "system_prompt",
    "post_history_instructions",
    "creator",
    "character_version",
    "nickname",
    "source",
)

LIST_FIELDS = ("alternate_greetings", "tags", "group_only_greetings")

DICT_FIELDS = ("extensions", "character_book")

# 只存在于 V3 的字段；写回 V2 视图时剔除
V3_ONLY_FIELDS = frozenset(
    {
        "nickname",
        "creator_notes_multilingual",
        "source",
        "group_only_greetings",
        "creation_date",
        "modification_date",
        "assets",
    }
)

# 归一化后会保证存在的字段（界面用不到的可视为“扩展/未知字段”）
KNOWN_FIELDS = (
    frozenset(TEXT_FIELDS) | frozenset(LIST_FIELDS) | frozenset(DICT_FIELDS) | V3_ONLY_FIELDS
)

# V1 时代的别名 → V2 字段
V1_ALIASES = {
    "char_name": "name",
    "char_persona": "description",
    "char_greeting": "first_mes",
    "world_scenario": "scenario",
    "example_dialogue": "mes_example",
    "creatorcomment": "creator_notes",
    "avatar": None,  # 丢弃，但原始 JSON 会保留
    "chat": None,
    "talkativeness": None,
    "fav": None,
}


class CardError(Exception):
    """角色卡数据无法解析。"""


@dataclass
class CharacterCard:
    """归一化后的角色卡。

    `data` 是统一的 V2/V3 视图；`raw` 保留原始 JSON，写回时以 `data` 为准。
    """

    spec: str = SPEC_V2
    spec_version: str = "2.0"
    data: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)
    keyword: str = ""

    @property
    def is_v3(self) -> bool:
        return self.spec == SPEC_V3

    @property
    def version_label(self) -> str:
        return {
            SPEC_V1: "V1",
            SPEC_V2: "V2",
            SPEC_V3: "V3",
        }.get(self.spec, self.spec or "未知")

    @property
    def name(self) -> str:
        return str(self.data.get("name", "") or "")

    def get(self, key: str, default: Any = "") -> Any:
        return self.data.get(key, default)

    # ── 写回 ──────────────────────────────────────────────

    def to_v2_dict(self, *, spec: str = SPEC_V2, spec_version: str = "2.0") -> dict:
        data = {k: v for k, v in self.data.items() if k not in V3_ONLY_FIELDS}
        return {"spec": spec, "spec_version": spec_version, "data": data}

    def to_v3_dict(self) -> dict:
        return {"spec": SPEC_V3, "spec_version": "3.0", "data": dict(self.data)}

    def png_payloads(self) -> dict[str, str]:
        """生成写回 PNG 的文本块内容：`chara`(V2) 与 `ccv3`(V3)，均为 base64。"""
        return {
            "chara": encode_payload(self.to_v2_dict()),
            "ccv3": encode_payload(self.to_v3_dict()),
        }

    def apply_to_png(self, image: PngImage) -> None:
        """把卡片写进 PngImage（只改文本块，不动像素）。"""
        for keyword, payload in self.png_payloads().items():
            image.replace_text(keyword, payload)


# ── 编解码 ──────────────────────────────────────────────


def encode_payload(data: dict) -> str:
    return base64.b64encode(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).decode("ascii")


def decode_payload(value: str) -> dict:
    """把文本块内容解析成 dict：先按 JSON 试，再按 base64 试。"""
    text = value.strip().lstrip("\ufeff")
    if not text:
        raise CardError("文本块为空")

    # 1) 裸 JSON
    if text.startswith("{"):
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise CardError(f"JSON 解析失败：{exc}") from exc
        if not isinstance(parsed, dict):
            raise CardError("卡片数据不是 JSON 对象")
        return parsed

    # 2) base64
    cleaned = "".join(text.split())
    padded = cleaned + "=" * (-len(cleaned) % 4)
    try:
        raw = base64.b64decode(padded, validate=False)
    except (binascii.Error, ValueError) as exc:
        raise CardError(f"base64 解码失败：{exc}") from exc

    try:
        decoded = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CardError("base64 内容不是 UTF-8 文本") from exc

    try:
        parsed = json.loads(decoded)
    except json.JSONDecodeError as exc:
        raise CardError("base64 内容不是有效的卡片 JSON") from exc

    if not isinstance(parsed, dict):
        raise CardError("卡片数据不是 JSON 对象")
    return parsed


def normalize(raw: dict, keyword: str = "") -> CharacterCard:
    """任意版本的卡片 JSON → 统一视图。"""
    if not isinstance(raw, dict):
        raise CardError("卡片数据不是 JSON 对象")

    spec = str(raw.get("spec", "") or "")
    inner = raw.get("data")

    if isinstance(inner, dict) and spec.startswith("chara_card"):
        data = dict(inner)
        resolved_spec = spec
        spec_version = str(raw.get("spec_version", "") or "")
    elif isinstance(inner, dict):
        data = dict(inner)
        resolved_spec = SPEC_V2
        spec_version = str(raw.get("spec_version", "2.0") or "2.0")
    else:
        data = _upgrade_v1(raw)
        resolved_spec = SPEC_V1
        spec_version = "1.0"

    _fill_defaults(data)
    return CharacterCard(
        spec=resolved_spec,
        spec_version=spec_version,
        data=data,
        raw=raw,
        keyword=keyword,
    )


def _upgrade_v1(raw: dict) -> dict:
    """把 V1 扁平结构升级成 V2 的 data 视图，保留所有未知字段。"""
    data: dict[str, Any] = {}

    # 先铺别名，再用规范字段覆盖（同名时以规范字段为准）
    for alias, target in V1_ALIASES.items():
        if target and alias in raw:
            data[target] = raw[alias]

    for key, value in raw.items():
        if key in V1_ALIASES:
            continue
        data[key] = value

    return data


def _fill_defaults(data: dict) -> None:
    for key in TEXT_FIELDS:
        data.setdefault(key, "")
    for key in LIST_FIELDS:
        data.setdefault(key, [])
    for key in DICT_FIELDS:
        data.setdefault(key, {})
    # 已知字段类型纠偏
    for key in TEXT_FIELDS:
        if not isinstance(data.get(key), str):
            data[key] = "" if data.get(key) is None else str(data[key])
    for key in LIST_FIELDS:
        if not isinstance(data.get(key), list):
            data[key] = []
    for key in DICT_FIELDS:
        if not isinstance(data.get(key), dict):
            data[key] = {}


# ── 从 PNG 读取 ────────────────────────────────────────


def read_card(image: PngImage) -> tuple[CharacterCard | None, str | None]:
    """读取卡片。返回 (卡片, 错误信息)；没有卡片时二者都是 None。"""
    found = False
    errors: list[str] = []

    for keyword in CARD_KEYWORDS:
        chunk = image.find_text(keyword)
        if chunk is None or not chunk.text.strip():
            continue
        found = True
        try:
            raw = decode_payload(chunk.text)
            return normalize(raw, keyword=keyword), None
        except CardError as exc:
            errors.append(f"{keyword}: {exc}")

    if not found:
        return None, None
    return None, "；".join(errors)
