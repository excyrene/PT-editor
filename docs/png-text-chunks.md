# PNG 文本块与角色卡格式速查

给未来的自己看的格式笔记，实现以本文件为准。

## 1. PNG 文件结构

```
89 50 4E 47 0D 0A 1A 0A      8 字节签名
[长度(4, 大端)] [类型(4, ASCII)] [数据(长度)] [CRC32(4, 大端)]
... 重复 ...
IEND 块结束
```

- CRC32 覆盖 **类型 + 数据**（不含长度字段）。
- 块类型大小写有意义：首字母大写 = 关键块（`IHDR`、`IDAT`、`IEND`），小写 = 辅助块（`tEXt` 等）。
- 文本块必须位于第一个 `IDAT` 之前，或最后一个 `IDAT` 之后，不能夹在 `IDAT` 序列中间。

### 常用辅助块

| 类型 | 含义 | 本项目用途 |
|---|---|---|
| `IHDR` | 宽、高、位深、颜色类型、压缩/过滤/隔行 | 显示尺寸 |
| `IDAT` | 压缩后的像素数据，可能有多个 | 原样复制，绝不触碰 |
| `tEXt` | Latin-1 文本，`关键字\0文本` | 角色卡主载体 |
| `zTXt` | zlib 压缩文本，`关键字\0 压缩方法(1) 数据` | 读取 |
| `iTXt` | UTF-8 文本，可压缩 | 读取；V3 常见 |
| `pHYs` | 物理像素尺寸 / DPI | 显示 |
| `tIME` | 最后修改时间 | 显示 |
| `eXIf` | Exif 数据 | 显示存在与大小 |
| `gAMA` / `sRGB` / `cHRM` / `iCCP` | 色彩信息 | 显示 |

### `iTXt` 数据布局

```
关键字 \0
压缩标志(1: 0/1) 压缩方法(1, 恒为 0)
语言标签 \0
翻译后的关键字 \0
文本(UTF-8，若压缩标志=1 则为 zlib 数据)
```

## 2. 角色卡

### 2.1 载体

| 关键字 | 内容 | 备注 |
|---|---|---|
| `chara` | base64(JSON)，通常是 V2 结构 | V1 卡也可能是扁平 JSON |
| `ccv3` | base64(JSON)，V3 结构 | 存在时优先于 `chara` |

容错要求：值可能是 **base64**、**原始 JSON**，或带多余的空白/换行。解析失败时必须降级而不崩溃。

### 2.2 V2 结构

```json
{
  "spec": "chara_card_v2",
  "spec_version": "2.0",
  "data": {
    "name": "", "description": "", "personality": "", "scenario": "",
    "first_mes": "", "mes_example": "",
    "creator_notes": "", "system_prompt": "", "post_history_instructions": "",
    "alternate_greetings": [], "character_book": null,
    "tags": [], "creator": "", "character_version": "",
    "extensions": {}
  }
}
```

### 2.3 V3 相对 V2 的新增字段

`nickname`、`creator_notes_multilingual`、`source`、`group_only_greetings[]`、
`creation_date`、`modification_date`、`assets[]`，以及更完整的 `character_book`（lorebook）。

### 2.4 V1（扁平）

顶层直接是 `name` / `description` / `personality` / `scenario` / `first_mes` / `mes_example`，
没有 `spec` 与 `data`。归一化时包装成 V2 的 `data`，并记为“来源 V1”。

### 2.5 写回策略

- 同时写入 `chara`（V2 视图）与 `ccv3`（V3 全量），保证新旧前端都能识别。
- **未知字段必须原样保留**：编辑时只覆盖用户改动的字段，不做白名单重建。
- 文本块优先用 `tEXt`（base64 为纯 ASCII，兼容性最好）。

## 3. 安全与隐私

- 角色卡常含个人创作内容，`samples/` 不入库。
- 覆盖保存前自动备份原文件，备份与源文件同目录。
- 全程离线，不上传任何数据。
