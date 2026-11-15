import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

// 标签编辑：chip + 删除，输入框回车添加。
Item {
    id: editor

    property var tags: []
    property var items: []

    signal changed(var tags)

    implicitHeight: layout.implicitHeight

    Theme { id: theme }

    function reload() {
        items = tags ? tags.slice() : []
    }

    onTagsChanged: reload()
    Component.onCompleted: reload()

    function addTag(text) {
        var tag = String(text || "").trim()
        if (tag === "")
            return
        var next = items.slice()
        if (next.indexOf(tag) === -1)
            next.push(tag)
        items = next
        changed(items)
    }

    function removeTag(tag) {
        var next = []
        for (var i = 0; i < items.length; i++) {
            if (items[i] !== tag)
                next.push(items[i])
        }
        items = next
        changed(items)
    }

    ColumnLayout {
        id: layout
        width: parent.width
        spacing: 8

        Flow {
            Layout.fillWidth: true
            Layout.preferredHeight: implicitHeight
            spacing: 6

            Repeater {
                model: editor.items.length > 0 ? editor.items : []

                Rectangle {
                    height: 24
                    width: chipRow.implicitWidth + 16
                    radius: 12
                    color: theme.bgHover
                    border.width: 1
                    border.color: theme.borderStrong

                    RowLayout {
                        id: chipRow
                        anchors.centerIn: parent
                        spacing: 6

                        Text {
                            text: modelData
                            color: theme.textMuted
                            font.pixelSize: 10
                        }

                        Text {
                            text: "×"
                            color: chipMouse.containsMouse ? theme.danger : theme.textDim
                            font.pixelSize: 13

                            MouseArea {
                                id: chipMouse
                                anchors.fill: parent
                                anchors.margins: -4
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: editor.removeTag(modelData)
                            }
                        }
                    }
                }
            }

            Text {
                visible: editor.items.length === 0
                text: qsTr("暂无标签")
                color: theme.textDim
                font.pixelSize: 10
                height: 24
                verticalAlignment: Text.AlignVCenter
            }
        }

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: 30
            radius: 7
            color: theme.bgSunken
            border.width: 1
            border.color: addInput.activeFocus ? theme.accent : theme.border

            TextField {
                id: addInput
                anchors.fill: parent
                anchors.leftMargin: 10
                anchors.rightMargin: 10
                color: theme.text
                font.pixelSize: 11
                padding: 0
                background: null
                selectByMouse: true
                placeholderText: qsTr("输入标签后回车添加")
                placeholderTextColor: theme.textDim
                onAccepted: {
                    editor.addTag(text)
                    text = ""
                }
            }
        }

        Text {
            visible: addInput.text.length > 0
            text: qsTr("回车添加")
            color: theme.textDim
            font.pixelSize: 9
        }
    }
}
