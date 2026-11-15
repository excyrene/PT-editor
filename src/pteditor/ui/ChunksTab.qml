import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

Item {
    id: tab

    property var chunks: []
    property int selected: -1
    property var detail: null

    Theme { id: theme }

    function selectChunk(index) {
        if (tab.selected === index) {
            tab.selected = -1
            tab.detail = null
            return
        }
        tab.selected = index
        tab.detail = bridge.chunk_detail(index)
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        Flickable {
            id: flick

            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: width
            contentHeight: column.height
            clip: true
            boundsBehavior: Flickable.StopAtBounds

            ScrollBar.vertical: AppScrollBar {}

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
                        id: row

                        width: column.width
                        height: 30
                        color: tab.selected === index
                               ? theme.accentSoft
                               : (rowMouse.containsMouse ? theme.bgHover : (index % 2 === 0 ? "transparent" : theme.bgSunken))

                        Rectangle {
                            anchors.left: parent.left
                            width: 2
                            height: parent.height
                            color: theme.accent
                            visible: tab.selected === index
                        }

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

                        MouseArea {
                            id: rowMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: tab.selectChunk(index)
                        }
                    }
                }
            }
        }

        // ── 块详情 ────────────────────────────────────────
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: {
                if (tab.selected < 0)
                    return 0
                return tab.detail && tab.detail.preview.length > 0 ? 168 : 118
            }
            visible: tab.selected >= 0
            color: theme.bgSunken

            Rectangle {
                anchors.top: parent.top
                width: parent.width
                height: 1
                color: theme.border
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 12
                spacing: 6

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    Text {
                        text: tab.detail ? tab.detail.type : ""
                        color: theme.accent
                        font.pixelSize: 12
                        font.bold: true
                        font.family: theme.monoFamily
                    }

                    Text {
                        text: tab.detail
                              ? tab.detail.length + qsTr(" 字节 · 偏移 ") + tab.detail.offset
                                + " · CRC " + tab.detail.crc
                                + (tab.detail.crcOk ? qsTr("（正常）") : qsTr("（校验失败）"))
                              : ""
                        color: tab.detail && !tab.detail.crcOk ? theme.danger : theme.textMuted
                        font.pixelSize: 10
                        font.family: theme.monoFamily
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }

                    Rectangle {
                        width: 20
                        height: 20
                        radius: 5
                        color: closeMouse.containsMouse ? theme.bgHover : "transparent"

                        Text {
                            anchors.centerIn: parent
                            text: "×"
                            color: theme.textDim
                            font.pixelSize: 13
                        }

                        MouseArea {
                            id: closeMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                tab.selected = -1
                                tab.detail = null
                            }
                        }
                    }
                }

                Text {
                    Layout.fillWidth: true
                    visible: text.length > 0
                    text: tab.detail ? tab.detail.description : ""
                    color: theme.text
                    font.pixelSize: 11
                }

                Text {
                    Layout.fillWidth: true
                    visible: text.length > 0
                    text: tab.detail ? tab.detail.note : ""
                    color: theme.accent
                    font.pixelSize: 10
                    wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                }

                Text {
                    Layout.fillWidth: true
                    visible: text.length > 0
                    text: tab.detail ? (tab.detail.textError ? qsTr("⚠ 无法解码：") + tab.detail.textError
                                                             : tab.detail.preview) : ""
                    color: tab.detail && tab.detail.textError ? theme.danger : theme.textDim
                    font.pixelSize: 10
                    font.family: theme.monoFamily
                    wrapMode: Text.WrapAnywhere
                    maximumLineCount: 4
                    elide: Text.ElideRight
                    textFormat: Text.PlainText
                }

                Item { Layout.fillHeight: true }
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
