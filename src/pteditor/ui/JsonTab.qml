import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

// 原始 JSON 视图：只读，V2 / V3 两种写回结构可切换，支持检索跳转。
Item {
    id: tab

    property string view: "v3"
    property string jsonText: ""
    property string jsonError: ""

    // 检索状态
    property var matchStarts: []
    property int matchIndex: -1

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

    function refreshMatches() {
        var needle = searchField.text
        if (!needle || tab.jsonText.length === 0) {
            tab.matchStarts = []
            tab.matchIndex = -1
            output.deselect()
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
        var length = searchField.text.length
        output.select(start, start + length)

        // 把命中行滚到视口上部附近；拿不到行矩形时按比例估算
        var target = -1
        if (output.contentItem && output.contentItem.positionToRectangle) {
            var rect = output.contentItem.positionToRectangle(start)
            if (rect && rect.height > 0)
                target = rect.y - scroller.height * 0.3
        }
        if (target < 0 && tab.jsonText.length > 0)
            target = (start / tab.jsonText.length) * (scroller.contentHeight - scroller.height)

        var maxY = Math.max(0, scroller.contentHeight - scroller.height)
        scroller.contentY = Math.max(0, Math.min(maxY, target))
    }

    onVisibleChanged: {
        if (visible)
            reload()
    }
    onViewChanged: reload()
    onJsonTextChanged: refreshMatches()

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

            // 用 Flickable 而不是 ScrollView：Qt 6 的 ScrollView 不继承 Flickable，
            // 没有 contentY，检索跳转时会报 "Cannot assign to non-existent property contentY"。
            Flickable {
                id: scroller

                objectName: "jsonScroller"
                anchors.fill: parent
                anchors.margins: 10
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                contentWidth: width
                contentHeight: Math.max(output.implicitHeight, height)

                ScrollBar.vertical: AppScrollBar {}

                TextArea {
                    id: output

                    objectName: "jsonOutput"
                    text: tab.jsonText
                    width: scroller.width - 12
                    readOnly: true
                    color: theme.textMuted
                    font.pixelSize: 11
                    font.family: theme.monoFamily
                    wrapMode: TextArea.WrapAtWordBoundaryOrAnywhere
                    padding: 0
                    background: null
                    selectByMouse: true
                    selectionColor: theme.accent
                    selectedTextColor: "#0e1014"
                    textFormat: TextArea.PlainText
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
