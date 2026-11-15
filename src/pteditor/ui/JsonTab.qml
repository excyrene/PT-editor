import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

// 原始 JSON 视图：只读，V2 / V3 两种写回结构可切换。
Item {
    id: tab

    property string view: "v3"
    property string jsonText: ""
    property string jsonError: ""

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

    onVisibleChanged: {
        if (visible)
            reload()
    }
    onViewChanged: reload()

    Connections {
        target: bridge
        function onCardChanged() { tab.reload() }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // ── 工具条 ────────────────────────────────────────
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 42
            color: theme.bgSunken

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

                Text {
                    text: tab.jsonText.length > 0 ? tab.jsonText.length + qsTr(" 字符") : tab.jsonError
                    color: tab.jsonError.length > 0 ? theme.danger : theme.textDim
                    font.pixelSize: 10
                }

                AccentButton {
                    label: qsTr("复制")
                    primary: false
                    enabled: tab.jsonText.length > 0
                    onClicked: bridge.copy_to_clipboard(tab.jsonText)
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: "transparent"

            ScrollView {
                anchors.fill: parent
                anchors.margins: 10
                clip: true

                ScrollBar.vertical: AppScrollBar {}

                TextArea {
                    id: output

                    text: tab.jsonText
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
        }
    }
}
