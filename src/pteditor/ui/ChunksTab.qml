import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

Item {
    id: tab

    property var chunks: []

    Theme { id: theme }

    Flickable {
        id: flick
        anchors.fill: parent
        contentWidth: width
        contentHeight: column.height
        clip: true
        boundsBehavior: Flickable.StopAtBounds

        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        Column {
            id: column
            width: flick.width
            spacing: 0

            // 表头
            Rectangle {
                width: parent.width
                height: 30
                color: theme.bgSunken

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 10
                    anchors.rightMargin: 10
                    spacing: 8

                    Text { text: "#"; color: theme.textDim; font.pixelSize: 10; Layout.preferredWidth: 26 }
                    Text { text: qsTr("类型"); color: theme.textDim; font.pixelSize: 10; Layout.preferredWidth: 62 }
                    Text { text: qsTr("长度"); color: theme.textDim; font.pixelSize: 10; Layout.preferredWidth: 62 }
                    Text { text: "CRC"; color: theme.textDim; font.pixelSize: 10; Layout.preferredWidth: 36 }
                    Text { text: qsTr("关键字"); color: theme.textDim; font.pixelSize: 10; Layout.preferredWidth: 104 }
                    Text { text: qsTr("说明"); color: theme.textDim; font.pixelSize: 10; Layout.fillWidth: true }
                }
            }

            Repeater {
                model: tab.chunks

                Rectangle {
                    width: column.width
                    height: 30
                    color: index % 2 === 0 ? "transparent" : theme.bgSunken

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 10
                        anchors.rightMargin: 10
                        spacing: 8

                        Text {
                            text: index
                            color: theme.textDim
                            font.pixelSize: 10
                            font.family: theme.monoFamily
                            Layout.preferredWidth: 26
                        }
                        Text {
                            text: modelData.type
                            color: modelData.kind !== "" ? theme.accent : theme.text
                            font.pixelSize: 11
                            font.family: theme.monoFamily
                            Layout.preferredWidth: 62
                        }
                        Text {
                            text: modelData.length
                            color: theme.textMuted
                            font.pixelSize: 10
                            font.family: theme.monoFamily
                            Layout.preferredWidth: 62
                        }
                        Text {
                            text: modelData.crcOk ? "ok" : "BAD"
                            color: modelData.crcOk ? theme.ok : theme.danger
                            font.pixelSize: 10
                            font.family: theme.monoFamily
                            Layout.preferredWidth: 36
                        }
                        Text {
                            text: modelData.keyword
                            color: theme.textMuted
                            font.pixelSize: 10
                            elide: Text.ElideRight
                            Layout.preferredWidth: 104
                        }
                        Text {
                            text: modelData.description
                            color: theme.textMuted
                            font.pixelSize: 11
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                        }
                    }
                }
            }
        }
    }

    Text {
        anchors.centerIn: parent
        visible: !tab.chunks || tab.chunks.length === 0
        text: qsTr("没有可显示的块")
        color: theme.textDim
        font.pixelSize: 12
    }
}
