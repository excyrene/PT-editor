import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

// 原始 JSON 视图：只读，V2 / V3 两种写回结构可切换，支持检索跳转。
//
// 为什么不是一个 TextArea：QQuickTextEdit 处理不了「一个超长文本块」。
// 角色卡的 description 在 JSON 里是一整行（换行被转义成 \n），几万字被折成
// 几千个视觉行后，TextEdit 往下一滚就整块不画了（点一下才补画）。
// 实测：同样高度、换成 5000 行短文本就正常，单行 7 万字必坏。
//
// 做法：把正文切成 1500 字符左右的小块，每块一个只读 TextEdit，放进 ListView。
// 每块都很小，所以不会触发上面那个渲染问题；同时选中、命中高亮、按行定位
// 全部沿用 TextEdit 的原生能力（select / selectedText / positionToRectangle）。
// 只有单行本身就超过一块时才硬切，超长卡上会看到每 1500 字一处断行。
Item {
    id: tab

    objectName: "jsonTab"

    property string view: "v3"
    property string jsonText: ""
    property string jsonError: ""

    // 正文分块：每项 { text, start }，start 是该块在 jsonText 里的起始字符下标。
    // 每块两三千字符、且优先切在换行处——单个 TextEdit 的文本块一旦太长，
    // 往下滚会整片不画（Qt 的已知限制），所以要把长文本拆开喂给小块。
    property var chunks: []

    // 当前高亮：命中在 jsonText 里的偏移，换算到所属块内
    property int hitChunk: -1
    property int hitStart: 0
    property int hitLength: 0

    // 检索状态
    property var matchStarts: []
    property int matchIndex: -1

    // 每块控制在 1500 字符：即使窗口很窄、折行变多，单块高度也不会超过一屏，
    // 这样「块顶对齐视口」就等于「命中行一定在屏幕里」
    readonly property int chunkSize: 1500

    Theme { id: theme }

    function reload() {
        if (!tab.visible)
            return
        var result = bridge.card_json(tab.view)
        if (result.ok) {
            tab.jsonText = result.text
            tab.jsonError = ""
        } else {
            tab.jsonText = ""
            tab.jsonError = result.error
        }
    }

    // ── 分块 ──────────────────────────────────────────────

    function buildChunks() {
        var text = tab.jsonText
        var limit = tab.chunkSize
        var n = text.length
        var out = []

        var pendingStart = -1
        var pendingLen = 0

        function flush(endPos) {
            if (pendingStart < 0)
                return
            var piece = text.substring(pendingStart, endPos)
            if (piece.length > 0)
                out.push({ text: piece.replace(/\n$/, ""), start: pendingStart })
            pendingStart = -1
            pendingLen = 0
        }

        var lineStart = 0
        while (lineStart <= n) {
            var nl = text.indexOf("\n", lineStart)
            var lineEnd = nl < 0 ? n : nl
            var lineLen = lineEnd - lineStart + (nl < 0 ? 0 : 1)

            if (lineLen > limit) {
                // 单行就超过一块：先冲掉前面的，再按长度硬切（超长卡才会走到这里）
                flush(lineStart)
                var line = text.substring(lineStart, lineEnd)
                for (var s = 0; s < line.length; s += limit)
                    out.push({ text: line.substr(s, limit), start: lineStart + s })
            } else {
                if (pendingStart < 0) {
                    pendingStart = lineStart
                    pendingLen = 0
                }
                pendingLen += lineLen
                if (pendingLen >= limit)
                    flush(nl < 0 ? n : nl + 1)
            }

            if (nl < 0)
                break
            lineStart = nl + 1
        }
        flush(n)

        tab.chunks = out
        tab.hitChunk = -1
        tab.hitStart = 0
        tab.hitLength = 0
    }

    function chunkIndexFor(offset) {
        var list = tab.chunks
        if (list.length === 0)
            return -1
        var lo = 0
        var hi = list.length - 1
        var best = 0
        while (lo <= hi) {
            var mid = (lo + hi) >> 1
            if (list[mid].start <= offset) {
                best = mid
                lo = mid + 1
            } else {
                hi = mid - 1
            }
        }
        return best
    }

    // ── 高亮 ──────────────────────────────────────────────

    function clearHighlight() {
        tab.hitChunk = -1
        tab.hitStart = 0
        tab.hitLength = 0
    }

    function highlight(start, length) {
        if (tab.chunks.length === 0 || start < 0) {
            tab.clearHighlight()
            return
        }
        var index = tab.chunkIndexFor(start)
        if (index < 0) {
            tab.clearHighlight()
            return
        }
        var chunk = tab.chunks[index]
        var local = start - chunk.start
        if (local < 0 || local >= chunk.text.length) {
            tab.clearHighlight()
            return
        }
        var span = Math.max(1, Math.min(length, chunk.text.length - local))
        tab.hitStart = local
        tab.hitLength = span
        tab.hitChunk = index       // 放最后：委托在绑定变化时读另外两个值
    }

    // ── 检索 ──────────────────────────────────────────────

    function refreshMatches() {
        var needle = searchField.text
        if (!needle || tab.jsonText.length === 0) {
            tab.matchStarts = []
            tab.matchIndex = -1
            tab.clearHighlight()
            return
        }
        var hay = tab.jsonText.toLowerCase()
        var target = needle.toLowerCase()
        var starts = []
        var at = hay.indexOf(target)
        while (at >= 0 && starts.length < 2000) {
            starts.push(at)
            at = hay.indexOf(target, at + Math.max(1, target.length))
        }
        tab.matchStarts = starts
        tab.matchIndex = starts.length > 0 ? 0 : -1
        if (starts.length > 0)
            tab.jumpToMatch()
    }

    function stepMatch(delta) {
        var total = tab.matchStarts.length
        if (total === 0)
            return
        tab.matchIndex = (tab.matchIndex + delta + total) % total
        tab.jumpToMatch()
    }

    function jumpToMatch() {
        var total = tab.matchStarts.length
        if (tab.matchIndex < 0 || tab.matchIndex >= total)
            return
        var start = tab.matchStarts[tab.matchIndex]
        tab.highlight(start, searchField.text.length)
        tab.scrollToOffset(start)
    }

    // 从文件夹检索跳过来：view 用桥算好的视图，text 是同一份文本（偏移才对得上）
    function jumpToRange(view, text, start, length) {
        tab.view = view
        tab.jsonText = text
        searchField.text = ""
        tab.matchStarts = []
        tab.matchIndex = -1
        tab.highlight(start, length)
        Qt.callLater(tab.scrollToOffset, start)
    }

    function scrollToOffset(pos) {
        var index = tab.chunkIndexFor(pos)
        if (index < 0)
            return

        // 每块都不到一屏高，所以把块顶对齐视口就足以让命中行出现在屏幕里，
        // 不需要（也不依赖）itemAtIndex 去二次微调。
        bodyList.positionViewAtIndex(index, ListView.Beginning)
    }

    onVisibleChanged: {
        if (visible)
            reload()
    }
    onViewChanged: reload()
    onJsonTextChanged: {
        tab.buildChunks()
        tab.refreshMatches()
    }

    Connections {
        target: bridge
        function onCardChanged() { tab.reload() }
    }

    Shortcut {
        sequence: "Ctrl+F"
        enabled: tab.visible
        onActivated: {
            searchField.forceActiveFocus()
            searchField.selectAll()
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // ── 工具条 ────────────────────────────────────────
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 44
            color: theme.bgSunken

            Rectangle {
                anchors.bottom: parent.bottom
                width: parent.width
                height: 1
                color: theme.border
            }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 12
                anchors.rightMargin: 12
                spacing: 6

                Repeater {
                    model: [
                        { key: "v2", label: "V2 · chara" },
                        { key: "v3", label: "V3 · ccv3" }
                    ]

                    Rectangle {
                        implicitWidth: viewLabel.implicitWidth + 22
                        implicitHeight: 24
                        radius: 6
                        color: tab.view === modelData.key ? theme.accentSoft : "transparent"
                        border.width: 1
                        border.color: tab.view === modelData.key ? theme.accent : theme.border

                        Text {
                            id: viewLabel
                            anchors.centerIn: parent
                            text: modelData.label
                            color: tab.view === modelData.key ? theme.accent : theme.textMuted
                            font.pixelSize: 10
                            font.family: theme.monoFamily
                        }

                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: tab.view = modelData.key
                        }
                    }
                }

                Item { Layout.fillWidth: true }

                // ── 检索 ──────────────────────────────────
                TextField {
                    id: searchField

                    objectName: "jsonSearch"
                    Layout.preferredWidth: 210
                    implicitHeight: 26
                    placeholderText: qsTr("搜索 JSON…")
                    placeholderTextColor: theme.textDim
                    color: theme.text
                    font.pixelSize: 11
                    font.family: theme.monoFamily
                    selectByMouse: true
                    leftPadding: 10
                    rightPadding: 10
                    verticalAlignment: TextInput.AlignVCenter
                    onTextChanged: tab.refreshMatches()
                    onAccepted: tab.stepMatch(1)

                    background: Rectangle {
                        radius: 6
                        color: theme.bg
                        border.width: 1
                        border.color: searchField.activeFocus ? theme.accent : theme.border
                    }

                    Keys.onEscapePressed: function (event) {
                        searchField.text = ""
                        event.accepted = true
                    }
                }

                Text {
                    Layout.preferredWidth: 62
                    horizontalAlignment: Text.AlignRight
                    text: {
                        if (searchField.text.length === 0)
                            return ""
                        if (tab.matchStarts.length === 0)
                            return qsTr("无结果")
                        return (tab.matchIndex + 1) + " / " + tab.matchStarts.length
                    }
                    color: searchField.text.length > 0 && tab.matchStarts.length === 0
                           ? theme.danger : theme.textDim
                    font.pixelSize: 10
                    font.family: theme.monoFamily
                }

                MiniButton {
                    label: "‹"
                    enabled: tab.matchStarts.length > 0
                    onClicked: tab.stepMatch(-1)
                }

                MiniButton {
                    label: "›"
                    enabled: tab.matchStarts.length > 0
                    onClicked: tab.stepMatch(1)
                }

                Rectangle {
                    width: 1
                    height: 20
                    color: theme.border
                }

                Text {
                    text: tab.jsonText.length > 0 ? tab.jsonText.length + qsTr(" 字符") : tab.jsonError
                    color: tab.jsonError.length > 0 ? theme.danger : theme.textDim
                    font.pixelSize: 10
                }

                AccentButton {
                    label: qsTr("复制")
                    primary: false
                    implicitWidth: 62
                    implicitHeight: 28
                    enabled: tab.jsonText.length > 0
                    onClicked: bridge.copy_to_clipboard(tab.jsonText)
                }
            }
        }

        // ── 正文 ──────────────────────────────────────────
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: "transparent"

            ListView {
                id: bodyList

                objectName: "jsonList"
                anchors.fill: parent
                anchors.margins: 10
                clip: true
                model: tab.chunks
                spacing: 0
                boundsBehavior: Flickable.StopAtBounds
                cacheBuffer: 2000

                ScrollBar.vertical: AppScrollBar {}

                delegate: TextEdit {
                    id: chunkText

                    required property var modelData
                    required property int index

                    // 命中在哪一块、块内从哪到哪——三个都要监听，
                    // 否则同一块里换位置时 isHit 没变化，选区就不会跟着走
                    readonly property bool isHit: index === tab.hitChunk && tab.hitLength > 0
                    readonly property int hitFrom: tab.hitStart
                    readonly property int hitTo: tab.hitStart + tab.hitLength

                    width: bodyList.width - 20
                    x: 10
                    text: modelData.text
                    textFormat: TextEdit.PlainText
                    readOnly: true
                    selectByMouse: true
                    persistentSelection: true
                    wrapMode: TextEdit.WrapAtWordBoundaryOrAnywhere
                    color: theme.textMuted
                    font.pixelSize: 11
                    font.family: theme.monoFamily
                    selectionColor: theme.accent
                    selectedTextColor: "#0e1014"
                    leftPadding: 0
                    rightPadding: 0
                    topPadding: 0
                    bottomPadding: 0

                    function syncSelection() {
                        if (isHit)
                            select(hitFrom, hitTo)
                        else if (selectionStart !== selectionEnd)
                            deselect()
                    }

                    onIsHitChanged: syncSelection()
                    onHitFromChanged: syncSelection()
                    onHitToChanged: syncSelection()
                    Component.onCompleted: syncSelection()

                    // TextEdit 会自己处理滚轮，显式接管，保证滚动行为统一
                    WheelHandler {
                        onWheel: function (event) {
                            var dy = event.pixelDelta.y !== 0
                                     ? event.pixelDelta.y
                                     : event.angleDelta.y * 0.7
                            var maxY = Math.max(0, bodyList.contentHeight - bodyList.height)
                            bodyList.contentY = Math.max(0, Math.min(maxY, bodyList.contentY - dy))
                        }
                    }
                }
            }

            Text {
                anchors.centerIn: parent
                visible: tab.jsonError.length > 0
                text: tab.jsonError
                color: theme.danger
                font.pixelSize: 12
            }
        }
    }
}
