import QtQuick
import QtQuick.Window
import QtQuick.Layouts

Window {
    id: root

    width: 1100
    height: 740
    minimumWidth: 900
    minimumHeight: 620
    visible: true
    title: qsTr("PT Editor · PNG 元数据查看器")
    color: theme.bg

    Theme { id: theme }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // ── 顶栏 ────────────────────────────────────────────
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 60
            color: theme.bgElevated

            Rectangle {
                anchors.bottom: parent.bottom
                width: parent.width
                height: 1
                color: theme.border
            }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 22
                anchors.rightMargin: 22
                spacing: 10

                Rectangle {
                    width: 9
                    height: 9
                    radius: 4.5
                    color: theme.accent
                }

                ColumnLayout {
                    spacing: 1
                    Text {
                        text: "PT EDITOR"
                        color: theme.text
                        font.pixelSize: 14
                        font.bold: true
                        font.letterSpacing: 2.5
                    }
                    Text {
                        text: qsTr("PNG 元数据查看器")
                        color: theme.textDim
                        font.pixelSize: 10
                    }
                }

                Item { Layout.fillWidth: true }

                Text {
                    text: qsTr("未打开文件")
                    color: theme.textMuted
                    font.pixelSize: 12
                }
            }
        }

        // ── 主体 ────────────────────────────────────────────
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            Rectangle {
                id: dropZone
                anchors.centerIn: parent
                width: Math.min(parent.width - 120, 720)
                height: 300
                radius: theme.radius
                color: theme.bgElevated
                border.color: theme.border
                border.width: 1

                Column {
                    anchors.centerIn: parent
                    spacing: 16

                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: "⇩"
                        color: theme.accent
                        font.pixelSize: 44
                    }

                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: qsTr("把 PNG 角色卡拖到这里")
                        color: theme.text
                        font.pixelSize: 18
                    }

                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: qsTr("P0 骨架已就绪 · 解析与预览将在 P1–P4 接入")
                        color: theme.textDim
                        font.pixelSize: 12
                    }

                    Rectangle {
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: 160
                        height: 34
                        radius: 8
                        color: theme.accentSoft
                        border.color: theme.accent
                        border.width: 1

                        Text {
                            anchors.centerIn: parent
                            text: qsTr("选择文件…")
                            color: theme.accent
                            font.pixelSize: 12
                            font.bold: true
                        }
                    }
                }
            }
        }

        // ── 状态栏 ──────────────────────────────────────────
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 30
            color: theme.bgElevated

            Rectangle {
                anchors.top: parent.top
                width: parent.width
                height: 1
                color: theme.border
            }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 22
                anchors.rightMargin: 22

                Text {
                    text: qsTr("就绪")
                    color: theme.textMuted
                    font.pixelSize: 11
                }

                Item { Layout.fillWidth: true }

                Text {
                    text: "v0.1.0"
                    color: theme.textDim
                    font.pixelSize: 11
                    font.family: theme.monoFamily
                }
            }
        }
    }
}
