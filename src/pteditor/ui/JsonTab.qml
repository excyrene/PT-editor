import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

// 原始 JSON 视图：只读，V2 / V3 两种写回结构可切换，支持检索跳转。
//
// 为什么不用一个 TextArea：QQuickTextEdit 处理不了「一个超长文本块」。
// 角色卡的 description 在 JSON 里是一整行（换行被转义成 \n），几万字被折成
// 几千个视觉行后，TextEdit 往下一滚就整块不画了（点一下才补画）。
// 实测：同样高度、换成 5000 行短文本就正常，单行 7 万字必坏。
// 所以正文改成「分块 + ListView」：每块两千字符左右且尽量在换行处切，
// 每块的文字都不长，渲染不会出问题，同时也只有可见的块才会被创建。
Item {
    id: tab

    objectName: "jsonTab"

    property string view: "v3"
    property string jsonText: ""
    property string jsonError: ""

    // 正文分块：每项 { text, start }，start 是该块在 jsonText 里的起始字符下标
    property var chunks: []

    // 当前高亮的块（只有含命中词的那一块渲染成富文本）
    property int hitChunk: -1
    property string hitHtml: ""

    // 检索状态
    property var matchStarts: []
    property int matchIndex: -1

    readonly property int chunkSize: 2000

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
        tab.hitHtml = ""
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

    function escapeHtml(text) {
        return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    }

    // 空格换成 &nbsp;、换行换成 <br/>：富文本会吞掉连续空格，不换就没缩进了
    function toHtml(text) {
        return escapeHtml(text).replace(/ /g, "&nbsp;").replace(/\n/g, "<br/>")
    }

    function clearHighlight() {
        tab.hitChunk = -1
        tab.hitHtml = ""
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

        tab.hitChunk = index
        tab.hitHtml = toHtml(chunk.text.substring(0, local))
                    + '<font color="' + theme.accent + '"><b>'
                    + toHtml(chunk.text.substring(local, local + span))
                    + "</b></font>"
                    + toHtml(chunk.text.substring(local + span))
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

        // 先让目标块顶部对齐视口，再按块内比例往下推一点，让命中行落在上部
        bodyList.positionViewAtIndex(index, ListView.Beginning)

        var chunk = tab.chunks[index]
        var local = Math.max(0, pos - chunk.start)
        var ratio = chunk.text.length > 0 ? local / chunk.text.length : 0

        Qt.callLater(function () {
            var item = bodyList.itemAtIndex(index)
            if (!item || item.height <= 0)
                return
            var maxY = Math.max(0, bodyList.contentHeight - bodyList.height)
            var target = bodyList.contentY + ratio * item.height - bodyList.height * 0.25
            bodyList.contentY = Math.max(0, Math.min(maxY, target))
        })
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

                delegate: Text {
                    required property var modelData
                    required property int index

                    width: bodyList.width - 20
                    x: 10
                    text: index === tab.hitChunk ? tab.hitHtml : modelData.text
                    textFormat: index === tab.hitChunk ? Text.StyledText : Text.PlainText
                    wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                    color: theme.textMuted
                    font.pixelSize: 11
                    font.family: theme.monoFamily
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
