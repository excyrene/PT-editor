import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

Item {
    id: tab

    property var texts: []

    Theme { id: theme }

    Flickable {
        id: flick
        anchors.fill: parent
        contentWidth: width
        contentHeight: column.height + 20
        clip: true
        boundsBehavior: Flickable.StopAtBounds

        ScrollBar.vertical: AppScrollBar {}

        Column {
            id: column
            width: flick.width
            spacing: 10
            topPadding: 12

            Repeater {
                model: tab.texts

                Rectangle {
                    id: card
                    property bool expanded: false

                    width: column.width
                    height: body.height + 44
                    radius: theme.radius
                    color: theme.bgElevated
                    border.width: 1
                    border.color: mouse.containsMouse ? theme.borderStrong : theme.border

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 12
                        spacing: 6

                        RowLayout {
                            spacing: 8

                            Rectangle {
                                implicitWidth: kindLabel.implicitWidth + 12
                                implicitHeight: 18
                                radius: 4
                                color: theme.accentSoft

                                Text {
                                    id: kindLabel
                                    anchors.centerIn: parent
                                    text: modelData.kind
                                    color: theme.accent
                                    font.pixelSize: 9
                                    font.family: theme.monoFamily
                                }
                            }

                            Text {
                                text: modelData.keyword
                                color: theme.text
                                font.pixelSize: 12
                                font.bold: true
                                font.family: theme.monoFamily
                            }

                            Text {
                                text: modelData.chars + qsTr(" 字符")
                                color: theme.textDim
                                font.pixelSize: 10
                            }

                            Item { Layout.fillWidth: true }

                            Text {
                                text: card.expanded ? qsTr("收起") : qsTr("展开")
                                color: theme.textDim
                                font.pixelSize: 10
                                visible: body.lineCount > 6
                            }
                        }

                        Text {
                            id: body
                            Layout.fillWidth: true
                            text: modelData.error
                                  ? qsTr("⚠ 无法解码：") + modelData.error
                                  : (modelData.isCard
                                     ? qsTr("角色卡数据（base64 JSON）· 共 ") + modelData.chars + qsTr(" 字符\n请到「角色卡」页签查看解析后的字段。")
                                     : modelData.text)
                            color: modelData.error ? theme.danger
                                                   : (modelData.isCard ? theme.accent : theme.textMuted)
                            font.pixelSize: 11
                            font.family: modelData.isCard ? "" : theme.monoFamily
                            wrapMode: Text.WrapAnywhere
                            maximumLineCount: card.expanded ? -1 : 6
                            elide: Text.ElideRight
                            textFormat: Text.PlainText
                        }
                    }

                    MouseArea {
                        id: mouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: card.expanded = !card.expanded
                    }
                }
            }
        }
    }

    Text {
        anchors.centerIn: parent
        visible: !tab.texts || tab.texts.length === 0
        text: qsTr("这个 PNG 没有文本块")
        color: theme.textDim
        font.pixelSize: 12
    }
}
