# 开发日志 · PT Editor

> 记录“为什么这么做”，而不只是“做了什么”。每次提交前更新本文件，历史用 git 保存。

---

## 0. 项目概览

| 项 | 内容 |
|---|---|
| 项目 | PT Editor |
| 目标 | 图形化查看、编辑 PNG 内嵌元数据，重点支持 SillyTavern 角色卡（`chara` / `ccv3`） |
| 仓库 | `D:\Projects\pt-editor`（项目级独立仓库，`main` 分支） |
| 技术栈 | Python 3.14 + PySide6-Essentials + QML（Qt Quick） |
| 版本 | 0.1.0（可用的查看 + 编辑 + 保存） |
| 当前阶段 | P0–P8 全部完成 |

### 0.1 硬性需求（来自用户）

1. 图形化，不是网页；要有“这是个正经软件”的观感。
2. 稳定优先，启动要快。
3. 能看 PNG 元数据，尤其是酒馆角色卡。
4. 要开发日志，要做好版本管理。

### 0.2 明确不做（第一版）

- 不做批量处理（留到 0.2）。
- 不重编码图像像素，只增删/替换元数据块，避免画质与体积损失。
- 不联网、不上传任何角色卡内容。

---

## 1. 决策记录

### D-001 仓库范围：项目文件夹内，而非整个 `D:\Projects`

`D:\Projects` 下还有其他无关目录（虚拟机镜像、手机备份、学习资料等），体积很大。
若把父目录整体作为仓库，一次 `git add .` 会把数十 GB 无关文件纳入索引。
**结论：仓库单位 = 项目单位，只在 `pt-editor` 内 `git init`。父目录保持普通目录。**

### D-002 应用形态：网页 → Electron → Tauri → Python + PySide6

| 方案 | 放弃原因 |
|---|---|
| 网页 | 不符合“像正经软件”的观感 |
| Electron | 打包整个 Chromium + Node：150MB 包体、1–2s 冷启动、200MB+ 内存，窗口与控件带浏览器痕迹 |
| Tauri | 包体小（5–8MB），但界面仍是 WebView2 渲染的 HTML/CSS；且需 rustup + MSVC Build Tools（约 3–4GB），首次编译 5–15 分钟 |
| **PySide6 + QML** | **采纳**：真原生窗口，无浏览器内核；启动 0.3–0.6s；不需要庞大工具链 |

代价（已知并接受）：打包体积约 40–60MB；复杂动画效果的成本高于 CSS。

### D-003 界面层：QML（Qt Quick）而非 Widgets

Widgets + QSS 最稳，但动画与毛玻璃等效果做不了。用户明确把“美观”放在优先位置，故选 QML：
GPU 渲染、声明式布局、支持状态动画与自定义绘制。逻辑仍全在 Python，界面层可替换。

### D-004 窗口框架：使用系统原生标题栏

放弃无边框 + 自绘标题栏。原因：Windows 上自绘会丢掉贴边分屏（Snap Layouts）、多屏 DPI 缩放、
系统菜单与无障碍支持等细节，用稳定性换一点视觉收益，不划算。

### D-005 依赖隔离：项目内 `.venv`

不污染系统 Python 3.14（用户还会用同一解释器做其他 AI 小工具）。
删除 `.venv` 即彻底卸载，可逆性最好。

### D-006 PNG 处理策略：只动块，不动像素

解析 PNG 签名与块序列（`IHDR` / `IDAT` / `IEND` / 文本块等），重建时原样复制所有非文本块，
仅在 `IHDR` 之后插入新的文本块，并重算 CRC32。好处：无损、快（不解码图像）、实现可控。
PNG 文本块三种编码都要支持读取：`tEXt`（Latin-1）、`zTXt`（zlib）、`iTXt`（UTF-8，可压缩）。

### D-007 角色卡兼容：v1 / v2 / v3 全读，写回双写

读：`chara`（V2/V1）与 `ccv3`（V3）都识别，值可能是 base64 或原始 JSON，需容错。
写：同时写入 `chara`（V2 视图）与 `ccv3`（V3 全量），保证新旧前端都能读。
（细节在 P2 落地时补充到 `docs/character-card.md`。）

### D-008 开源：MIT，仓库可公开

工具本身离线、无服务端、无账号，公开源码几乎零额外成本；读者能直接核对“是否真的不联网”，比任何承诺都可信。
选 MIT 而非 GPL：这类小工具更适合被随意内嵌、二次分发，减少使用摩擦比“强制回馈”更重要。
版权方写 `PT Editor contributors`，避免把个人身份绑死在项目上；后续贡献者增多也不需要改授权文件。

---

## 2. 阶段计划与状态

| 阶段 | 内容 | 状态 |
|---|---|---|
| P0 | 清理 Electron 残留、Python 包骨架、`.venv`、QML 空窗口、首次提交 | ✅ 完成 |
| P0.5 | 双击入口（`PT Editor.cmd` + 快捷方式）、应用图标、`--screenshot` 自截图 | ✅ 完成 |
| P1 | PNG 块编解码（解析/重建/CRC32/三种文本块）+ 单元测试 | ✅ 完成 |
| P2 | 角色卡 v1/v2/v3 解析与归一化 + 单元测试 | ✅ 完成 |
| P3 | Python ↔ QML 桥接、文件选择、图片预览、状态栏 | ✅ 完成 |
| P4 | 角色卡编辑器（基本信息/设定/对话/扩展、标签、多开场白） | ✅ 完成 |
| P5 | 原始 JSON 视图、块级详情 | ✅ 完成 |
| P6 | 保存副本 / 覆盖自动备份 / JSON 导入导出 / 快捷键 | ✅ 完成 |
| P7 | 文档、CHANGELOG、tag `v0.1.0`、PyInstaller 打包 | ✅ 完成 |
| P8 | 开源准备：MIT 许可、隐私说明、`.gitattributes`、公开前清理 | ✅ 完成 |
| P9 | 实测反馈修复：未保存确认、JSON 滚动与检索 | ✅ 完成 |
| P10 | 整文件夹字段检索：只读文本块、结果表、精确跳转 | ✅ 完成 |
| P11 | 修复 JSON 页长文本滚动后空白（改分块 ListView） | ✅ 完成 |
| P12 | 检索结果按命中数排名 + 分组标题 | ✅ 完成 |
| P13 | 开源发布：身份改写、注解 tag 重建、远端配置 | ✅ 完成（推送待用户建库） |

---

## 3. 日志

### 2026-11-15 · P0 骨架

**做了什么**

- 确认仓库范围（D-001），`git init -b main`。
- 走过一轮形态选型：网页 → Electron（已下载 45.3.2 后弃用）→ 讨论 Tauri → 定 Python + PySide6。
- 删除 `node_modules`、`package.json`、`package-lock.json` 等 Electron 残留。
- 建 `.venv`，安装 `PySide6-Essentials`、`pytest`，并以可编辑模式安装本项目。
- 建立 `src/pteditor/` 包结构、`app.py` 启动入口、`ui/Main.qml` 与 `ui/Theme.qml`。
- 加入 `--smoke-test` 无头自检参数，便于在无 GUI 环境验证 QML 能否加载。

**为什么**

- 先把“跑起来的最小闭环”立住，再往里填解析逻辑；避免一次性写一大堆无法验证的代码。
- 主题色、间距集中到 `Theme.qml`，后续调风格只改一个文件。
- `app.py` 只用 `QGuiApplication` + QtQuick，不引入 QtWidgets，减少启动开销。

**验证方式**

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pteditor --smoke-test
```

**故障排查：窗口“没弹出”**

现象：`python -m pteditor` 进程存活，但看不到窗口。

排查过程（值得记住，以后同类问题直接照这个顺序）：

1. 用 `QT_LOGGING_RULES="qt.qpa.*=true"` 观察 Qt 平台插件日志 → 平台插件加载正常，`CreateWindowEx` 成功，说明窗口确实创建了。
2. 加 `--diagnose` 参数打印根窗口状态 → `visible=True`、有 `winId`、`pos=90,40`，说明 QML 层没问题。
3. 枚举顶层窗口发现窗口在 `(-16000,-16000)` / 被前台窗口覆盖 → 是**可见性/置前**问题，不是崩溃。
4. 用 DPI 感知的 PowerShell 截图确认（**注意**：PowerShell 默认非 DPI 感知，`CopyFromScreen` 只会截到 2560×1600 屏幕的左上 1280×800，容易误判成“窗口超出屏幕”）。

根因与修复：

- Qt 新建窗口默认不抢前台，从后台进程启动时 Windows 也拒绝焦点切换 → 在 `Component.onCompleted` 里显式 `raise()` + `requestActivate()`。
- 固定尺寸在 200% 缩放的屏幕上过大 → 改为 `Math.min(1100, Screen.desktopAvailableWidth - 80)` 并居中。
- 移除 `setApplicationDisplayName`，避免标题栏出现 “PT Editor · … - PT Editor” 的重复后缀。

留了 `--diagnose` 参数（打印窗口/屏幕状态后自动退出），后续调布局可复用。

**下一步（P1）**

实现 `pngchunks.py`：块解析、CRC32、`tEXt`/`zTXt`/`iTXt` 编解码、重建；配套测试用程序化生成的最小 PNG 做夹具。

### 2026-11-15 · P1 PNG 块编解码

**做了什么**

- `src/pteditor/pngchunks.py`（约 460 行）：块解析、CRC32 校验、三种文本块解编码、重建。
- `src/pteditor/dev/dump.py`：命令行查看器，打印块表与文本内容，支持 `--full` / `--no-text`。
- `tests/test_pngchunks.py`：24 个用例，全部程序化生成夹具，不依赖外部素材。

**关键设计决定**

| 决定 | 原因 |
|---|---|
| 保留块原始数据，重建时逐块复制 | 避免理解所有块语义；`IDAT`、调色板、私有块零风险 |
| 只重算被改块的 CRC | 原文件若有 CRC 错误，未改动的块不应被“悄悄修正”，否则无法察觉源文件已损坏 |
| CRC 错误只标记不抛错 | 现实中的卡常被工具改坏 CRC，仍要看内容；解析失败才抛 `InvalidPngError` |
| 解码优先 UTF-8，失败退回 Latin-1 | 规范要求 Latin-1，但大量工具（含部分角色卡导出器）实际写 UTF-8 |
| 写入时 `kind="auto"`：Latin-1 可表示用 `tEXt`，否则 `iTXt` | 兼容性最好；中文/emoji 不会因为塞进 `tEXt` 变成乱码 |
| 解压上限 64MB（`decompressobj` + max_length） | 防御压缩炸弹；宁可报错也不吃满内存 |
| 保留 IEND 之后的尾部字节 | 有些工具会在结尾追加数据；重建时不丢，保证可逆 |
| 同关键字多块视为重复，替换时全部移除 | 避免写出自相矛盾的卡（两个 `chara` 谁生效取决于读取方） |

**验证**

- `pytest`：24 passed。
- 真实文件（一张 643×399 RGBA 的 PNG）解析正常，6 个块 CRC 全对。
- 端到端：往该图写入 base64 的 V2 卡 → 读回字段正确，`IDAT` 字节与写入前完全一致，块顺序 `IHDR, tEXt, sRGB, gAMA, pHYs, IDAT, IEND` 符合规范（文本块在首个 `IDAT` 之前）。

**已知限制**

- `dump` 目前把 `chara` 显示为 base64，不解析卡片语义——P2 的 `card.py` 负责。
- 未处理 APNG（`acTL` / `fcTL` / `fdAT`）：块会被原样保留，但不会解析动画信息。

**下一步（P2）**

`card.py`：识别 `chara` / `ccv3`，处理 base64 与裸 JSON 两种值，V1/V2/V3 归一化到统一视图，并保证“未知字段原样保留”。

### 2026-11-15 · P0.5 双击入口与图标

用户反馈“东西在哪里，能不能像 exe 一样点开”——这个反馈是对的：只有 `python -m pteditor` 的话，对使用者来说等于没有入口。

**做了什么**

- `PT Editor.cmd`：双击启动，自动切到脚本所在目录，找不到 `.venv` 时给出可复制的修复命令。
- `PT Editor.lnk`：指向该 `.cmd` 的快捷方式，图标来自 `icon.ico`，可直接拖到桌面/开始菜单。
- `src/pteditor/resources/icon.ico`：程序生成（`tools/make_icon.py`），多尺寸 16–256，Windows 支持 PNG 压缩的 ICO。
- `app.py`：`setWindowIcon`，任务栏与标题栏显示自制图标。
- `--screenshot 路径`：用 `QQuickWindow.grabWindow()` 截取窗口自身内容后退出，供文档配图与无人值守验证。

**踩到的坑**

| 坑 | 现象 | 解决 |
|---|---|---|
| `.cmd` 用 LF 换行 | cmd.exe 解析错位，报 `'al' 不是内部或外部命令`，`if (...)` 块整体失效 | 写文件时强制 CRLF，并在 `.gitattributes` 固定 `*.cmd eol=crlf` |
| QML 颜色 `#RRGGBBAA` | 按 CSS 习惯写 `#f0b42922`，被 Qt 解释成 `#AARRGGBB`，按钮变成 94% 不透明的暗红 | 改成 `#22f0b429`，并在注释里标注 |
| `root.grabWindow()` | 报 `QWindow object has no attribute grabWindow` | 用 `QQuickWindow.grabWindow(root)` 静态调用 |
| 从后台进程启动 | 窗口不会自动到前台 | 已在 P0 用 `raise() + requestActivate()` 处理；从资源管理器双击不受此限制 |

**验证**

- 双击 `.cmd`（模拟方式：`Start-Process "PT Editor.cmd"`）→ `pythonw` 进程存活，主窗口标题为 `PT Editor · PNG 元数据查看器`。
- `--screenshot` 输出 2200×1344（200% DPI），界面元素完整。
- `.venv\Scripts\pythonw.exe` 在 venv 中会派生一个子进程再运行解释器，任务管理器看到两个同名进程属正常现象。

### 2026-11-15 · P3 打开文件、预览与块列表

**做了什么**

- `src/pteditor/bridge.py`：`Bridge(QObject)` 暴露给 QML，`load(path)` 返回结构化字典（文件信息、全部块、全部文本块）。
- `ui/` 拆成组件：`Main.qml`（窗口与状态）、`InfoPanel.qml`（预览+文件信息）、`ChunksTab.qml`（块表格）、`TextsTab.qml`（文本块卡片）、`InfoRow.qml`、`AccentButton.qml`、`EmptyState.qml`。
- 支持拖拽整窗接收、文件对话框、标题显示文件名、状态栏显示块数。
- 新增 `--open <路径>` 与 `--tab <0|1>`，便于无人值守截图与调试。

**踩到的坑（这次很值钱）**

| 坑 | 现象 | 原因 / 解决 |
|---|---|---|
| 组件里声明 `property var data` | 界面框架正常，但组件内部所有子元素凭空消失，且**没有任何 QML 报错** | `data` 是 `Item` 的默认属性，所有子元素本来要写进 `data`；同名属性把子元素列表顶掉了。改名为 `fileData` |
| 用 PowerShell `Get-Content -Raw` + `Set-Content` 改源码 | 中文变成 `�?`，QML 报 `Expected token` | `Get-Content` 默认按 cp936 读取 UTF-8 文件。**结论：改源码只用编辑工具，不用 PowerShell 回写** |
| `QML` 报错被吞 | 界面空白但无提示 | `QQmlApplicationEngine.warnings` 默认只输出到 stderr；本次接入了 `engine.warnings` 统一打印，后续空白界面先看这个 |

**验证**

- `--open samples/sample-card.png` 截图：7 个块全部列出，`chara` 行高亮，CRC 列全 `ok`，左侧预览与 SHA-256 正常。
- `--tab 1`：文本块页签显示 `[tEXt] chara 452 字符`。
- `pytest` 24 passed，`--smoke-test` 通过。

**下一步（P2）**

`card.py`：识别 `chara` / `ccv3`，base64 与裸 JSON 容错，V1/V2/V3 归一化，未知字段保留；随后接进“角色卡”页签。

### 2026-11-15 · P2 角色卡解析与“角色卡”页签

**做了什么**

- `src/pteditor/card.py`
  - `read_card(image)`：按 `ccv3` → `chara` 顺序找卡，某个坏了自动回退，全部坏掉才报错。
  - `decode_payload`：先试裸 JSON，再试 base64（容忍换行、缺 padding、BOM）。
  - `normalize`：识别 V1/V2/V3，V1 的 `char_name` / `char_persona` 等旧名映射到 V2 字段，其余未知字段原样留在 `data` 里。
  - `CharacterCard.to_v2_dict` / `to_v3_dict` / `png_payloads` / `apply_to_png`：写回时同时产出 `chara`（V2 视图）与 `ccv3`（V3 视图），V3 独有字段不写进 V2。
- `tests/test_card.py`：20 个用例，覆盖编解码、V1/V2/V3、写回、从 PNG 读取（含 `iTXt` 中文、坏卡回退）。
- `dev/dump.py --card`：命令行直接打印卡片字段，不再显示 base64 大段文本。
- `bridge.py`：`load()` 增加 `card` / `cardError`，字段转成 QML 友好的 camelCase。
- 新组件 `CardTab.qml` + `CardField.qml`：版本徽章、名字、作者/版本/来源块、标签、各文本字段、备用开场白列表、扩展/未知字段摘要。

**页签顺序改动**

改为 `角色卡 / 块结构 / 文本块`（0/1/2），`--tab` 语义随之变化；未指定 `--tab` 时不再强制覆盖当前页，普通 PNG 自动落在“块结构”。

**踩到的坑**

| 坑 | 现象 | 原因 / 解决 |
|---|---|---|
| Python `None` 传到 QML 是 `undefined` 而不是 `null` | `result.card !== null` 恒为真，普通 PNG 的状态栏读 `versionLabel` 直接 `TypeError` | QML 里统一用真值判断（`if (result.card)`、`!!tab.card`） |
| `tEXt` 只能存 Latin-1 | 测试里往 `tEXt` 写中文直接抛 `UnicodeEncodeError` | 测试改用 ASCII 垃圾数据；真实中文卡仍是 `iTXt`/base64 |
| 测试导入 `tests.test_pngchunks.make_png` | 需要 `tests` 是包才能导入 | 已有 `tests/__init__.py`；也可用 `from tests.test_pngchunks import make_png` |

**验证**

- `pytest` 44 passed（P1 的 24 + 卡片 20）。
- `dump --card samples/sample-card.png`：V2、名字/作者/标签/2 条备用开场白全部正确。
- 截图：带卡文件默认打开“角色卡”页签；普通 PNG 隐藏“角色卡”页签并落在“块结构”。

**下一步（P4）**

字段编辑器：文本框改为 `TextArea` + 脏标记，标签增删、备用开场白增删排序，保存时走 `apply_to_png`。

### 2026-11-15 · P4 角色卡编辑

**做了什么**

- `bridge.py` 增加编辑接口：
  - `set_field(key, value)`：只接受白名单字段（`EDITABLE_FIELDS`），QML camelCase → 卡片字段名。
  - `set_tags(list)` / `set_greetings(list)`：去空、去重后整体替换。
  - `reset_card()`：从已载入的 PNG 重新读取，丢弃修改。
  - `card_snapshot()`：保存后刷新界面用。
  - `dirty` 属性（`Property(bool, notify=dirtyChanged)`）：用 `json.dumps(data, sort_keys=True)` 与基线比对，改回原值会自动变干净。
- `CardField.qml`：单行/多行自适应文本框，`TextArea.implicitHeight` 驱动高度，聚焦时描边高亮。
- `TagEditor.qml`：chip + `×` 删除，回车添加，自动去重。
- `GreetingEditor.qml`：逐条编辑、上移/下移/删除/新增，顺序变化立即回写。
- `CardTab.qml` 全部改为可编辑；顶部出现“● 未保存”与“还原”按钮，窗口标题也带 `●`。
- `AppScrollBar.qml` 统一滚动条外观。

**踩到的坑**

| 坑 | 现象 | 原因 / 解决 |
|---|---|---|
| `TextArea` 没有 `lineHeight` | QML 加载失败 `Cannot assign to non-existent property` | 行高只有 `Text` 支持；`TextArea` 用字号与换行控制 |
| 默认控件样式是 Windows 原生风格 | 自定义 `ScrollBar.contentItem` 报 “current style does not support customization” | 启动前设 `QT_QUICK_CONTROLS_STYLE=Basic`，全部控件自绘，跨机器外观一致 |
| QML 里给绑定的属性赋值 | 输入后父级数据不再更新 | 不在 `CardField` 内部回写 `value`，只发 `edited` 信号；外部变更靠 `onValueChanged` 回灌文本 |
| 嵌套 `Repeater` 的 `index` 被内层覆盖 | 开场白“上移/下移”操作错位 | 外层委托上存 `property int outerIndex: index` |
| **又一次**用 PowerShell 回写 QML | 中文变 `�`，文件报废，只能整篇重写 | 已写进纪律：改源码只走编辑工具。这次仍犯，代价是重写 250 行 |

**验证**

- `pytest` 56 passed（新增 `tests/test_bridge.py` 12 个：脏标记、白名单、去重、还原、换文件清脏）。
- 脚本驱动 `bridge.set_field/tags/greetings` 后截图：标题与顶栏出现“● 未保存”，内容随之更新，滚动条为主题色。

**下一步（P6）**

保存闭环：另存为、覆盖前自动备份、保存后刷新块列表与 SHA-256、快捷键。

### 2026-11-15 · P6 保存闭环与 JSON 导入导出

**做了什么**

- `bridge.py`
  - `_render_png()`：先 `PngImage.from_bytes(to_bytes())` 取副本，再 `apply_to_png`，最后序列化。写盘失败也不会污染内存里的原图。
  - `save_copy(path)`：另存为；自动补 `.png`；写成功后 `load()` 新路径，块列表/SHA-256 立即与磁盘一致。
  - `save_overwrite()`：先 `shutil.copy2` 出备份，再写原文件；返回 `backupPath`。
  - `backup_preview()`：给出确认对话框里要显示的备份文件名。
  - `export_json(path)`：导出 V2 结构、UTF-8、两空格缩进。
  - `import_json(path, mode)`：解析后按 `replace` 合并，**旧卡里有、新 JSON 里没有的字段保留**，避免导入偷走扩展数据。
- 界面
  - 顶栏：`另存为…`、`保存`（仅在有修改时可用）、`还原`、`打开文件`。
  - 卡片页签：`导入 JSON…` / `导出 JSON…`。
  - `Ctrl+S` 覆盖保存（弹确认）、`Ctrl+Shift+S` 另存为。
  - 保存后状态栏显示“已保存 xxx · 备份 yyy”。

**关键决定**

| 决定 | 原因 |
|---|---|
| 覆盖前强制备份，且备份用时间戳而非 `.bak` | `.bak` 会被下一次覆盖顶掉；时间戳能保住历史版本 |
| 覆盖前弹确认框（写明备份文件名） | 即使有备份，覆盖仍是破坏性操作，用户应当知情 |
| 在副本上改块再写盘 | 写失败时内存状态不变，不会出现“界面显示已改、磁盘没变、再保存又基于坏状态”的连锁问题 |
| JSON 导入采用“保留旧未知字段”的合并 | 角色卡生态里扩展字段五花八门，导入丢字段是最难察觉的数据损失 |
| 只改文本块，IDAT 原样复制 | 像素零重编码；测试里直接断言新旧 `IDAT` 数据一致 |

**验证**

- `pytest` 64 passed（新增 8 个保存/导入导出用例，含 `IDAT` 不变、备份字节等于原文件、缺卡拒绝导入）。
- 真实链路脚本：改名字/描述/标签 → `dirty=True` → 覆盖保存 → `dirty=False`，目录里出现 `card (备份 20261115-130530).png`，且备份与原始样例逐字节相同。
- `--smoke-test` 通过，QML 无警告。

**下一步（P5）**

原始 JSON 视图：只读全文 + 复制、按块查看文本块详情，便于排查第三方工具写坏的卡。

### 2026-11-15 · P5 原始 JSON 与块详情

**做了什么**

- `bridge.chunk_detail(index)`：类型、长度、**偏移**、CRC、说明；文本块给出关键字/编码/内容预览（卡片块只给提示，不铺 base64），二进制块给前 64 字节十六进制。
- `bridge.card_json(view)`：当前卡片按 `v2` / `v3` 渲染成缩进 JSON，供只读查看。
- `bridge.copy_to_clipboard(text)`：走 `QGuiApplication.clipboard()`。
- `ChunksTab`：行可点选并高亮，底部展开详情面板（再点一次或 `×` 收起）。
- 新页签 `JsonTab`：`V2 · chara` / `V3 · ccv3` 切换、字符数、复制按钮；进入页签或卡片改动时重新生成。

**为无人值守验证加的钩子**

- `ChunksTab` 加了 `objectName: "chunksTab"`，测试脚本可以 `win.findChild(object, "chunksTab")` 后 `QMetaObject.invokeMethod(..., Q_ARG("QVariant", 5))` 直接选中第 5 个块。
- 注意 QML 函数参数是 `QVariant`，用 `Q_ARG(int, ...)` 会静默返回 `False`。

**验证**

- `pytest` 70 passed（新增 6 个：文本块/二进制块详情、越界、JSON 两种视图、编辑后 JSON 同步）。
- 截图：`--tab 3` 显示 V3 JSON（595 字符）；选中 `tEXt` 显示“偏移 33 · CRC C210620B · 角色卡数据”；选中 `IDAT` 显示十六进制前 64 字节。

**下一步（P7）**

文档收尾、CHANGELOG、`v0.1.0` tag、PyInstaller 打包与首次运行验证。

### 2026-11-15 · P7 文档、打包与 v0.1.0

**做了什么**

- `CHANGELOG.md`：0.1.0 的功能清单、设计说明与已知限制。
- `README.md`：目录结构更新、打包命令、能力清单。
- `tools/run_app.py`：PyInstaller 入口。
- `tools/build.ps1`：onedir 打包脚本（ASCII-only，避免 PowerShell 5.1 读 UTF-8 出错）。
- `.gitignore` 已覆盖 `build/`、`dist/`、`*.spec`。
- `git tag v0.1.0`。

**打包参数**

```powershell
python -m PyInstaller --noconfirm --clean --windowed --onedir \
  --name "PT Editor" \
  --icon "src/pteditor/resources/icon.ico" \
  --add-data "src/pteditor/ui;pteditor/ui" \
  --add-data "src/pteditor/resources;pteditor/resources" \
  --paths src tools/run_app.py
```

- PyInstaller 6.22.3 在 Python 3.14 + PySide6 6.12 上构建通过，`PySide6` 的 hook 已自动带上 Qt QML 模块，不需要 `--collect-all`。
- 产物 `dist\PT Editor\`，整体约 156 MB（Qt 运行时占大头）。
- 用 `--onedir` 而不是 `--onefile`：启动不需要解压到临时目录，更快也更好排查。

**验证（针对打包产物本身）**

| 项目 | 结果 |
|---|---|
| `PT Editor.exe --smoke-test` | 退出码 0，QML 无警告 |
| `--screenshot --open samples/sample-card.png --tab 3` | 截图正常，中文、emoji、JSON 视图全部正常 |
| 窗口出现耗时（3 次） | 1916 / 1948 / 1942 ms |

**踩到的坑**

- `--smoke-test` 会故意等 1200 ms 再退出，所以 `Measure-Command` 得到的 4.1s **不是**启动时间；改用轮询 `MainWindowHandle`/`MainWindowTitle` 测得真实值约 1.9s。
- `Start-Process -ArgumentList @()` 传空数组会报参数绑定错误，改为传一个无害参数（`--tab=-1`）。

**下一步**

0.1.0 收尾完成。0.2 可考虑：最近文件、批量处理、WebP/JPEG 内嵌卡片、界面草图确认后的配色调整。

### 2026-11-15 · P8 开源准备

**做了什么**

- `LICENSE`：标准 MIT 全文，版权方 `PT Editor contributors`。
- `README.md`
  - 顶部状态改为 `v0.1.0`，链接 `CHANGELOG.md`。
  - 新增「隐私」小节：全程本地、不联网、不埋点、不上传；仓库不含真实角色卡。
  - 打包与目录结构补齐；末尾「许可」由“MIT（计划）”改为正式 MIT 并指向 `LICENSE`。
- `.gitattributes`：源码 LF、`*.cmd` / `*.bat` / `*.ps1` CRLF、图片与图标按二进制处理（在原有文件上补齐，未覆盖原规则）。
- **公开前清理**：`git grep` 扫私密路径，`DEVLOG.md` 里两处本机绝对路径（虚拟机目录、具体图片路径）改为通用描述。

**为什么现在做**

代码只是“能跑”，但开源的价值不在完成度，而在可核查：读者能自己确认“是否真的不联网”。越早公开，越早有人指出哪里写错了。

**验证**

- `pytest` 70 passed，`--smoke-test` 退出码 0。
- `git grep` 复查：仓库内已无个人目录名与真实文件路径。

**已知未做**

- 仓库级 git 身份仍是本地占位邮箱，推公开远端前需替换为真实（或 noreply）地址。
- 尚无 CI、issue 模板、贡献指南；先让代码公开，再按实际反馈补。

### 2026-11-15 · P9 实测反馈：未保存确认、JSON 滚动与检索

**怎么发现的**

用户上手实测，先确认了两条我怀疑的静默丢数据路径（有改动时点窗口 × / 点「打开文件」换另一张），再提了两条体验问题：原始 JSON 页内容超出却没有滚动条，且不能检索。

这次和之前不同：**先让人点，再动代码**。测试要放在自己写的东西上，别人一上手就会踩到的位置通常刚好是自己测不到的。

**改了什么**

- 未保存确认（`Main.qml`）
  - `openPath()` 拆成「守门」+ `loadPath()`；有脏标记时记住目标路径，弹确认框。
  - `Window.onClosing` 拦截关闭，`allowClose` 标记避免自己关自己时又弹一次。
  - 三个选项：保存并继续（走覆盖保存，照旧留备份）/ 不保存 / 取消。
- 原始 JSON 页（`JsonTab.qml`）
  - 检索：输入即扫全文（大小写不敏感，最多 2000 处），`1 / 160` 计数，`‹ ›` 或回车跳转，命中处用选区高亮。
  - 跳转定位：`contentItem.positionToRectangle()` 拿命中行的矩形再调 `contentY`；拿不到时按字符比例估算兜底。
  - `Ctrl+F` 聚焦搜索框，`Esc` 清空。
- 滚动条（`AppScrollBar.qml`）
  - 原来 `opacity: active ? 1 : 0`，只在拖动/滚动瞬间可见——等于隐藏了“这里还能滚”的提示。
  - 改成内容超出时（`size < 1`）常驻半透明，hover/拖动变亮。

**踩到的坑**

| 坑 | 现象 | 原因 / 解决 |
|---|---|---|
| Qt 6 的 `ScrollView` 不是 `Flickable` | 检索跳转报 `Cannot assign to non-existent property "contentY"` | Qt 6 起 ScrollView 只提供 `contentWidth/contentHeight`；改用显式 `Flickable` + `contentHeight: output.implicitHeight` |
| 用 Python `setProperty("contentY", 900)` 验证滚动 | 读到 900，误以为支持 | `setProperty` 对不存在的属性会创建动态属性，**读得回来不代表 QML 里有**；应以 QML 报错为准 |
| `findChildren(object, "jsonSearch")` 找不到 | 返回 0 条 | 只给 `id` 不够，`id` 不是 `objectName`；验证用组件需显式 `objectName` |
| **又一次**用 PowerShell 回写脚本文件 | 中文变 `�`，脚本直接 `SyntaxError` | 同一坑第三次；改源码/脚本只走编辑工具 |

**验证**

- `pytest` 70 passed；`--smoke-test` 退出码 0。
- 关窗口：`close()` 被拦下，窗口保持可见，弹「退出前要保存吗？」；选不保存后窗口才关。
- 换文件：选「保存并继续」后，原文件被写入、同目录出现 `甲 (备份 20261115-160034).png`，备份与原文件逐字节相同，随后载入新文件且脏标记归零。
- JSON 页：6819 字符的卡，搜索 `emoji` 显示 `1 / 160` 并滚到首个命中；滚动条常驻可见。

**下一步**

等用户自己再测一轮（覆盖保存、V1 升 V2、只读文件、大图），确认没问题再改身份并推送。

### 2026-11-15 · P10 整文件夹字段检索

**需求**

用户手里有几个 G 的角色卡，想「对高跟鞋元素感兴趣，不挨个点开就能查到哪些卡里有」。参考项目 `soso`（同机、同作者的 TXT/MD 全文检索工具）。

**做了什么**

- `fieldsearch.py`（纯逻辑，无 GUI 依赖）
  - `read_text_blobs()`：流式读块，`IDAT` 等大块只 `seek` 不读。
  - `decode_blob()`：`tEXt` / `zTXt` / `iTXt` 解码，解压有 64MB 上限。
  - `flatten_strings()`：把卡片 JSON 按文档顺序拉平成 `(路径, 文本)`，路径形如 `data.character_book.entries[3].content`。
  - `search_file()` / `search_folder()`：正则一次性编译、线程池、`progress` 回调、`cancel` 事件。
  - `folder_signature()`：文件数 + 总字节 + 最新 mtime，用来判断会话缓存是否还有效。
- `searchcontroller.py`：QML 侧入口，后台线程扫描，`progress` / `finished` / `failed` 信号回界面；结果压成扁平行（附 `contextHtml` 富文本），最多 3000 条。
- `ui/SearchWindow.qml`：独立窗口（文件夹、子文件夹开关、备份开关、关键词、进度、结果表）。
- `ui/Chip.qml`：可切换的小胶囊。
- `bridge.locate_in_json()`：把「字段路径 + 字段内偏移」换算成 JSON 文本里的字符区间。
- `Main.qml`：顶栏「文件夹检索」；`openSearchHit()` / `applyJump()`；未保存时同样走确认框。
- `JsonTab.jumpToRange()`：按桥返回的视图与区间选中并滚动。

**关键决定**

| 决定 | 原因 |
|---|---|
| 只读文本块，`seek` 跳过 `IDAT` | 图片多大都不影响速度。实测 1000 张 312KB 重卡（129 个字段）单线程 1.43 秒；2000 张 28KB 小卡 0.42 秒 |
| **不做** base64 字节预筛 | base64 随对齐位置变化，预筛漏判的后果是「有却搜不到」，比慢一点严重得多 |
| **不做** 持久索引（首版） | 万张卡约 14 秒，有进度条、可取消；索引要处理外部改动与文件移动，首版不值得 |
| 线程池，不用多进程 | PyInstaller `--onedir` + Windows `spawn` 需要 `freeze_support`，是打包后才爆的坑；瓶颈是磁盘与 JSON 解析，线程够用 |
| 字段路径与「原始 JSON」页签共用同一套渲染 | 否则偏移对不上，跳转就会指错位置 |
| 默认跳过本工具生成的 `(备份 …)` 副本 | 备份是原文件的副本，一起搜会让每条结果都出现两遍 |
| 单卡最多 400 处、界面最多 3000 行 | 一张长卡搜「的」能把列表刷爆；宁可截断并提示 |

**精确跳转怎么算的**

JSON 里的 `"` `\` 换行都会转义，字符下标不能直接用。做法是：

1. 按路径取出字段值 `value`，`json.dumps(value)` 得到它在文本里的字面量；
2. 在文档里找这个字面量，得到值的起始引号位置（同值多处时按文档顺序算第几个）；
3. 前缀转义长度 = `len(json.dumps(value[:offset])) - 2`，因为转义是逐字符独立的；
4. 起始 = 引号后 + 前缀长度，长度 = 命中片段的转义长度。

**踩到的坑**

| 坑 | 现象 | 原因 / 解决 |
|---|---|---|
| `RowLayout` 里放长 `Text` | 「字段」列被挤到中间，上下文从半屏开始 | `Text` 的 `implicitWidth` 是按全文算的，`Layout.fillWidth` 也压不住；改成显式 `Row` + 固定宽度 + `y` 居中 |
| `<span style="color:#...">` 在 `Text.StyledText` 里不显示颜色 | 命中词没有高亮 | Qt 的富文本子集对 `span style` 支持不稳，换 `<font color="..."><b>` |
| 测试脚本里 `win.raise()` | `SyntaxError` | `raise` 是 Python 关键字，用 `getattr(win, "raise")()` |
| `resolveUnsaved()` 没有待处理动作时也会保存 | 状态栏被「已保存」覆盖，还多出一个备份 | 加守卫：`pendingAction === ""` 直接返回；「取消」抽成 `cancelUnsaved()` |
| 自己的验证脚本把「不保存」当成「取消」 | 误判成「跳转后状态栏错误」的真 bug | 分支语义要和 UI 一致：取消 = `cancelUnsaved()`，不保存 = `resolveUnsaved(false)` |

**验证**

- `pytest` 92 passed（新增 `tests/test_fieldsearch.py` 26 个：流式读取与完整解析器一致、三层目录递归、备份跳过、大小写、坏卡不抛异常、取消、进度回调、精确跳转含引号与换行转义、V3 优先）。
- 端到端脚本 23/23：
  - 2 层子目录的卡全部扫到，4 个 PNG / 3 处命中；
  - 点世界书条目 → 打开该卡 → JSON 页选中「高跟鞋」，状态栏 `已定位到 data.character_book.entries[0].content`；
  - 有改动时点别的卡：取消 → 文件没换、改动还在、无备份、磁盘未变；不保存 → 换文件、无备份、磁盘未变；保存并继续 → 备份 1 个、改动落盘、随后跳转成功；
  - 点当前卡自己的结果 → 不重新读盘，改动保留。

**下一步**

1. 用户实测（重点：几千张的大文件夹、真实卡库里的坏文件、Windows 高 DPI）。
2. 0.2 收尾：身份改写 + 首次推送。
3. 之后才是「批量改写」（跨卡片改标签 / 去重 / 加前缀）——那才是「卡库管理」真正值钱的部分。

### 2026-11-21 · P11 修复：原始 JSON 页长文本滚动后空白

**现象**

用户反馈：JSON 页往下滑，刚看过的文字上去了，下面升上来的是一片空白，**必须鼠标单击一下正文才会补画**。

**先复现，再改**

写了一张 3000 行的卡（`description` 里有 3000 个换行），渲染出的 JSON 有 11.3 万字、正文高度 24969 px。把 `contentY` 设到 20000 截图 —— 整片空白，确认不是偶发。

然后做对照实验，只改一个变量：

| 变量 | contentY=4000 时 |
|---|---|
| `TextArea`（默认） | 空白 |
| `TextArea` + `QtRendering` | 空白 |
| `TextArea` + `NativeRendering` | 空白 |
| `TextArea` + 三种 `wrapMode` | 全空白 |
| `Text`（默认） | 正常 |
| `Text` + `QtRendering` | 正常 |

再换文档形状：

| 文档 | 总高度 | 滚动后 |
|---|---|---|
| 单行 7 万字（CJK） | ~25000 px | 空白 |
| 5000 行短文本 | ~75000 px | **正常** |

**根因**：不是「文档太高」，是「单个文本块太长」。角色卡的 `description` 在 JSON 里本来就是一整行（换行被转义成 `\n`），靠自动换行折成几千个视觉行，`QQuickTextEdit` 处理不了，超出某一点后干脆不画。`QQuickText` 没有这个限制。

**改法：分块 + 每块一个原生 TextEdit**

`JsonTab.qml` 从「一个 TextArea 塞进 Flickable」改成「分块 + ListView」，每块一个只读 `TextEdit`：

- 每块 1500 字符，**优先切在真实换行处**——正常 JSON 的切点都在行尾，视觉上和原来一模一样；
- 只有单行就超过 1500 字符时才硬切（超长卡才会走到），代价是每 1500 字出现一处断行锯齿；
- 单块高度约 345 px，远低于触发渲染失效的那条线；窗口再窄也不会超过一屏，所以「块顶对齐」就等于「命中一定在屏幕里」；
- ListView 只创建可见的块，几百万字符的 JSON 也不会卡；
- 选中、高亮、定位全都用 `TextEdit` 原生能力：`select()` / `selectedText` / `positionToRectangle()`。

**中途试错（记下来，免得下次再走）**

1. 第一版图省事，把正文换成 `Text`：渲染确实好了，但 `QText` 的元对象里没有 `selectable`，**拖选复制没了**。用户直接否掉——「为什么非要舍弃体验」。
2. 第二版想用「一屏高的 `TextEdit` + 负 `topPadding` 搬内容」，理论上能同时拿到选中和精确坐标，实测渲染、点选坐标都准（点击落点误差 0），但要自己接管滚轮、滚动条、点击穿透，接一个坏一个（`interactive: false` 的 Flickable 上挂 `ScrollBar.vertical` 没被创建出来）。不够稳，放弃。
3. 最终版：把长文本拆成小段喂给多个 `TextEdit`。渲染问题从根上消失（没有长块），选中/高亮/定位全用原生接口。

**已知取舍（已写进 CHANGELOG）**

拖选不能跨块（一块 1500 字符）。正常 JSON 的块是按行切的，选一段多行内容通常没问题；要整份 JSON 用「复制」按钮。

**验证**

- `contentY` = 0 / 4000 / 12000 / 20000 四档，正文区域非背景像素 28354 / 32367 / 33157 / 31109（修前 4000 起全是 0）。
- 11.3 万字里搜「第 2557 行」→ 78 块、命中块 65；命中文字就是那块的原生选区，屏幕上 y=172（视口高 1344 的设备像素），状态栏 1/1。
- 鼠标拖选：模拟按下 → 拖动 → 抬起，块内选中 160 个字符，截图里是琥珀色跨行选区。
- 滚轮：`contentY` 21326 → 21578，生效。
- 文件夹检索点结果 → 打开卡、切 JSON、选中命中字段，状态栏 `已定位到 data.character_book.entries[0].content`。
- 未保存确认三条分支（取消 / 不保存 / 保存并继续）23/23 通过。
- `pytest` 92 passed；`--smoke-test` 退出码 0。

**教训**

「有时候会这样」的 bug 先用可量化的复现压住：`contentY` 一档档试、统计区域里的非背景像素，「看着像好了」不算验证。这次能一次定位到 `TextEdit` 而不是在 QML 里乱试，靠的就是那张对照表。

另一条更重要的：**修 bug 不一定要牺牲功能**。第一版用 `Text` 换掉了 `TextEdit`，省事但砍了拖选；继续往下挖才发现「拆成多个小 `TextEdit`」既能修渲染、又能保住全部原生能力。省事的那一步往往只是没想够。

**补记（同日，用户实测立刻发现）**

第一版改完之后用户报：「搜索出问题了，跳转位置内没有搜索词，也没有高亮」。

原因：委托只监听了「命中在哪一块」（`isHit`）。同一块内换位置时这个值不变，`onIsHitChanged` 不触发，`select()` 就不会再执行——列表滚走了，选区却留在原地。多块卡片上表现就是「跳到的地方没有词、也没有高亮」。

修法：委托同时监听块号、块内起点、块内长度三项，任何一项变化都重新 `select()`/`deselect()`。

验证：4 块、11 处命中的卡，连按 4 次「下一个」，计数 3/11 → 4/11，命中词始终在视口内高亮；跨块时 `contentY` 371 → 671。

教训：事件驱动的高亮要监听**所有**影响它的输入。只绑最显眼的那个（块号），在「同块内微调」这种增量变化时就会失效；而这种 bug 单看「第一次搜索结果对不对」是测不出来的，必须连点「下一个」。

### 2026-11-21 · P12 检索结果按命中数排名

**需求与判断**

用户提：「加个按钮，按卡的命中数量排名，最多的一直显示完，再是第二多的」。

这个改动的价值不在按钮，在默认行为：搜「高跟鞋」时真正想问的是「哪张卡最像在讲这个」，按文件名排序回答不了。所以默认按命中数，按钮只用来切回文件名顺序。

**先修了一个前提**

原来的命中数是「保存下来的明细条数」，单卡上限 400。也就是说重卡全部并列 400，排名没意义。改成：明细照旧截断，但**真实总数单独统计**（`scan_text()` 数完所有匹配，只给前 budget 条生成上下文）。`FileResult.match_count` 用于排名，`hit_count` 仍是明细数。

**改了什么**

- `fieldsearch.py`：`search_text` → `scan_text`，返回 (明细, 真实总数)；`report.hits` 累加真实总数。
- `searchcontroller.py`：`_payload` 先按 `-match_count` 分组排序（同分按目录/文件名稳定），再逐组切明细，全局上限 3000 条按这个顺序算。
- `SearchWindow.qml`：分组标题行（卡名 + N 处 + 文件名）、`sortByHits` 开关（默认开）、`rebuildRows()` 统一重建。
- 点分组标题 → 打开该卡并跳到它的第一个命中。

**踩到的坑**

| 坑 | 现象 | 原因 / 解决 |
|---|---|---|
| `sortByHits` 只在点击回调里重建 | 用属性赋值改状态时列表不重排 | 加 `onSortByHitsChanged: rebuildRows()`，让状态和视图始终一致 |
| ListModel 里的数组角色 | 点击时 `pathParts` 变成 `QAbstractListModel`，`locate_in_json` 拿不到路径，跳转失效 | 存 `JSON.stringify(pathParts)`，点击时 `JSON.parse` 还原；同时把分组标题的「第一个命中」也拍平成三个标量字段 |
| 子窗口拿不到鼠标事件 | 想用 `findChild` 拿检索窗口发点击，一点反应都没有 | 它被包装成 `QObject`；验证时把 `SearchWindow.qml` 直接当根窗口加载，才是真正的 `QQuickWindow` |

**验证**

- 4 张卡（6 / 5 / 3 / 0 处）：默认顺序 沈眠 6 → 周野 5 → 林晚 3；切到「按文件名」变成 沈眠 → 林晚 → 周野，确认两种排序都生效。
- 真实点击：点分组标题、点明细行都触发 `openRequested`，带出 `['data','description']` + 偏移 + 命中词。
- 全应用链路：`activateRow` → 主窗口打开「周野.png」→ 切 JSON → 状态栏 `已定位到 data.description`。
- `pytest` 96 passed（新增 4 个：真实总数不被明细上限截断、分组按命中数排序、部分截断标注、分组携带第一个命中）；`--smoke-test` 退出码 0。

### 2026-11-28 · P13 开源发布准备

**做了什么**

1. 文件整理（`04e56e8`，改写前提交）：README 更新到 0.2.0、`pyproject` 版本/作者、移除 `PT Editor.lnk`（内含本机绝对路径）、修 `.gitignore` 里 `node_modules/` 的行内注释（gitignore 不支持行内注释，那行其实一直没生效）。
2. 整库备份：`git bundle create ... --all`（含分支与 tag），落在临时目录。
3. 身份改写：`tools/publish.ps1 -User excyrene -Email 253425127+excyrene@users.noreply.github.com`。

**踩到的坑**

| 坑 | 现象 | 原因 / 解决 |
|---|---|---|
| `filter-branch` 不重写注解 tag 的 tagger | 21 个提交的作者都换了，`git cat-file -p v0.1.0` 里仍是 `loraine <loraine@users.noreply.local>` | tag 对象自带 tagger 身份，`--tag-name-filter` 只换指向不改 tagger。解决：删掉再 `git tag -a` 重建，脚本里已加这一步（`%(contents)` 取原文，写临时文件用 `-F` 传，避免 PowerShell 编码问题） |
| `git remote get-url` 在无远端时中止脚本 | 改写完成后脚本直接退出，远端没加上 | 它写 stderr 且返回非零，撞上 `$ErrorActionPreference = "Stop"`。改成 `git config --get remote.<name>.url`（缺失时静默返回 1） |
| 验证时把 blob 也算进去 | 扫到 1 个对象仍含占位邮箱，虚惊 | 那是 `tools/publish.ps1` 自身的检测字符串。身份泄漏只看 commit / tag 对象 |

**验证**

- 21 个提交的 tree 序列与改写前逐一相同（内容零变化，只有 SHA 变了）。
- 全部 commit 的 author/committer、`v0.1.0` 的 tagger 均为 `excyrene <253425127+excyrene@users.noreply.github.com>`。
- `git remote -v` → `origin https://github.com/excyrene/pt-editor.git`；**未推送**。

**没做**：推送。等 GitHub 上的空仓库建好后执行 `git push -u origin main --tags`。


---

## 4. 待定问题

| # | 问题 | 处理时机 |
|---|---|---|
| Q-1 | 覆盖保存时备份命名规则（时间戳后缀 vs `.bak`） | 已定：`名字 (备份 20261115-031500).png`，见 P6 |
| Q-2 | 是否需要支持 WebP / JPEG 内嵌卡片 | 0.2 评估 |
| Q-3 | 界面最终配色（琥珀 / 青紫） | P4 前给草图确认 |
| Q-4 | 是否提供命令行批量模式（复用同一解析层） | 已部分：0.2 做了文件夹检索（只读）；批量**写**仍待定 |

## 5. 已知风险

- Python 3.14 较新，PySide6 6.12 使用 `cp310-abi3` 轮子；PyInstaller 6.22.3 已实测可打包并运行（`v0.1.0`）。
- QML 运行期错误不易在无 GUI 环境暴露，故保留 `--smoke-test` 并关注 stderr 的 QML 警告。
- 角色卡字段存在大量非标准扩展，编辑时需保留未知字段，不能“读进来再写出去就丢字段”。
