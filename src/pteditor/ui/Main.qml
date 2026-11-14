import QtQuick
import QtQuick.Window
import QtQuick.Layouts

Window {
    id: root

    width: Math.min(1100, Screen.desktopAvailableWidth - 80)
    height: Math.min(740, Screen.desktopAvailableHeight - 80)
    minimumWidth: Math.min(880, Screen.desktopAvailableWidth - 120)
    minimumHeight: Math.min(600, Screen.desktopAvailableHeight - 120)
    visible: true
    title: qsTr("PT Editor · PNG 元数据查看器")
    color: theme.bg

    // 启动时居中并主动置前：从终端/后台启动时 Windows 不会自动把新窗口带到前台
    Component.onCompleted: {
        x = Math.round((Screen.desktopAvailableWidth - width) / 2)
        y = Math.round((Screen.desktopAvailableHeight - height) / 2)
        raise()
        requestActivate()
    }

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
