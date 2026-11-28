# PT Editor

图形化查看与编辑 PNG 内嵌元数据，重点面向 [SillyTavern](https://github.com/SillyTavern/SillyTavern) 角色卡（`chara` / `ccv3`）。

> 状态：**v0.2.0**（查看 + 编辑 + 保存 + 整文件夹检索）。开发过程与取舍见 [DEVLOG.md](DEVLOG.md)，版本变更见 [CHANGELOG.md](CHANGELOG.md)。

![PT Editor 界面](docs/screenshot.png)

## 隐私

- 全程本地处理，不联网、不埋点、不上传任何文件。
- 仓库不包含任何真实角色卡；`samples/` 已在 `.gitignore` 中。
- 覆盖保存会在同目录生成带时间戳的备份，误操作可回退。

## 为什么是桌面应用

PNG 元数据查看器需要读本地文件、写回文件、批量扫描目录。浏览器里做不到这些，网页版会变成“上传 → 服务器处理 → 下载”。本项目用 Python + PySide6（Qt Quick）做原生窗口，不打包浏览器内核。

## 已具备的能力

- 拖入 PNG，立即显示图片、尺寸、体积、SHA-256
- 解析全部文本块：`tEXt` / `zTXt` / `iTXt`，并展示所有 PNG 块的原始结构
- 识别角色卡 V1 / V2 / V3（`ccv3` 优先，`chara` 回退）
- 编辑角色卡字段：名字、描述、性格、场景、开场白、示例对话、系统提示、作者备注，以及标签与多条备用开场白
- 未保存标记与“还原”（丢弃修改、回到文件内容）；关闭窗口或换文件前会提示保存
- 保存：另存为、覆盖（自动在同目录留时间戳备份），只改文本块、像素零重编码
- 角色卡 JSON 导入 / 导出
- 快捷键：`Ctrl+S` 保存、`Ctrl+Shift+S` 另存为、`Ctrl+F` 检索原始 JSON
- 块级详情（偏移、CRC、十六进制预览）与只读原始 JSON（V2 / V3，可复制、可检索跳转）
- **整文件夹检索**：选一个文件夹（含子文件夹），搜所有卡里的任意文本；结果按卡的命中数排名并分组；点结果直接打开那张卡并定位到命中的字段

## 计划中的能力

- 最近打开的文件
- 批量改写：跨卡片改标签 / 去重 / 加前缀
- 检索结果导出为清单
- WebP / JPEG 内嵌卡片评估

## 环境要求

- Windows 10/11
- Python 3.10+（本机为 3.14.3）

## 使用

如果 Releases 里附了打包版，解压后双击 `PT Editor.exe` 即可，不需要装 Python。

从源码跑见下一节；也可以自己打包（见「打包」），产物是免安装的文件夹。

### 在一整个文件夹里找某个词

1. 点顶栏的「文件夹检索」，打开检索窗口
2. 「选择…」挑一个放卡的文件夹（默认连子文件夹一起扫）
3. 输入关键词，回车
4. 结果按卡的命中数从多到少排名：每张卡一行分组标题（卡名 · N 处 · 文件名），下面才是它的命中明细，命中词是琥珀色
5. 点分组标题 → 打开那张卡并跳到它的第一个命中；点任意一条明细 → 跳到那一条
6. 右上角「按命中数排序」可以关掉，切回按文件名 / 目录顺序

搜的是卡里所有文本字段，不只是名字和标签——描述、开场白、示例对话、世界书条目都能搜到。

排名用的是原始命中次数，长卡天然占便宜：一张十万字的卡随便提几次就能压过通篇在写的小卡。这是有意的取舍，简单可解释；想找「通篇都在写这个」的卡时，可以配合关键词本身的专指程度来判断。

Key 记不住也没关系：`Ctrl+F` 聚焦搜索框，`Esc` 取消正在跑的扫描。

## 运行

**双击 `PT Editor.cmd` 即可**（想放桌面就给它建个快捷方式）。

首次使用需要先准备环境：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip install -e .
```

之后也可以用命令行启动（便于看日志）：

```powershell
.\.venv\Scripts\python.exe -m pteditor
```

无头自检（不弹窗，验证 QML 可加载）：

```powershell
.\.venv\Scripts\python.exe -m pteditor --smoke-test
```

界面自截图（文档配图 / 无人值守验证）：

```powershell
.\.venv\Scripts\python.exe -m pteditor --screenshot out.png
```

带文件启动（调试用；`--tab` 0=角色卡 1=块结构 2=文本块 3=原始 JSON）：

```powershell
.\.venv\Scripts\python.exe -m pteditor --open "角色卡.png" --tab 3
```

测试：

```powershell
.\.venv\Scripts\python.exe -m pytest
```

查看任意 PNG 的块结构（开发工具，P1 起的解析层）：

```powershell
.\.venv\Scripts\python.exe -m pteditor.dev.dump 角色卡.png
.\.venv\Scripts\python.exe -m pteditor.dev.dump 角色卡.png --full
.\.venv\Scripts\python.exe -m pteditor.dev.dump 角色卡.png --card   # 解析卡片字段
```

## 目录结构

```
src/pteditor/
├── app.py          # 启动入口：QGuiApplication + QQmlApplicationEngine
├── bridge.py       # Python ↔ QML 桥（加载、编辑、保存、导入导出）
├── pngchunks.py    # PNG 块解析/重建、CRC32、三种文本块编解码
├── card.py         # 角色卡 v1/v2/v3 归一化与写回
├── dev/dump.py     # 命令行查看器
└── ui/             # QML 组件
    ├── Main.qml    # 主窗口、页签、拖拽
    ├── CardTab.qml # 角色卡编辑
    ├── ChunksTab.qml / TextsTab.qml / JsonTab.qml
    └── Theme.qml   # 配色、圆角、字体集中定义
tests/              # pytest（96 个用例）
docs/               # 格式说明与界面截图
tools/              # run_app.py、build.ps1、make_icon.py、make_screenshot.py、publish.ps1
samples/            # 本地测试用角色卡（不入库）
```

## 打包

生成免 Python 环境的目录版：

```powershell
powershell -ExecutionPolicy Bypass -File tools\build.ps1
```

产物：`dist\PT Editor\PT Editor.exe`（整个 `dist\PT Editor` 文件夹可整体拷贝走）。
构建缓存与产物 `build/`、`dist/`、`*.spec` 均不入库。

## 版本管理

- 每个阶段一个提交，提交信息采用 `feat:` / `fix:` / `docs:` / `chore:` / `test:` 前缀
- 版本遵循语义化版本；变更记录见 [CHANGELOG.md](CHANGELOG.md)
- 仓库仅覆盖本项目目录，不含 `samples/` 中的真实角色卡

## 许可

[MIT](LICENSE) © 2026 PT Editor contributors

随便用：改、分发、商用、塞进自己的工具里都行，保留版权声明即可。
这个项目没有服务端、没有账号、也没有收费计划；问题与改进欢迎开 issue 或 PR。
