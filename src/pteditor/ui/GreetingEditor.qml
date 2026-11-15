import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

// 备用开场白编辑：逐条编辑 + 上移/下移/删除/添加。
Item {
    id: editor

    property var greetings: []
    property var items: []

    signal changed(var greetings)

    implicitHeight: layout.implicitHeight

    Theme { id: theme }

    function reload() {
        items = greetings ? greetings.slice() : []
    }

    onGreetingsChanged: reload()
    Component.onCompleted: reload()

    function push() {
        changed(items.slice())
    }

    function setItem(index, text) {
        if (index < 0 || index >= items.length)
            return
        items[index] = text
        push()
    }

    function addItem() {
        var next = items.slice()
        next.push("")
        items = next
        push()
    }

    function removeItem(index) {
        var next = items.slice()
        next.splice(index, 1)
        items = next
        push()
    }

    function moveItem(index, delta) {
        var target = index + delta
        if (target < 0 || target >= items.length)
            return
        var next = items.slice()
        var moved = next.splice(index, 1)[0]
        next.splice(target, 0, moved)
        items = next
        push()
    }

    ColumnLayout {
        id: layout
        width: parent.width
        spacing: 8

        Repeater {
            model: editor.items.length > 0 ? editor.items : []

            Rectangle {
                id: greetingCard

                Layout.fillWidth: true
                implicitHeight: body.implicitHeight + 52
                radius: 8
                color: theme.bgSunken
                border.width: 1
                border.color: theme.border

                property bool syncing: false
                property int outerIndex: index

                Component.onCompleted: {
                    body.text = modelData === undefined || modelData === null ? "" : modelData
                }

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 6

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6

                        Text {
                            text: qsTr("第 ") + (index + 1) + qsTr(" 条")
                            color: theme.textDim
                            font.pixelSize: 10
                        }

                        Item { Layout.fillWidth: true }

                        Repeater {
                            model: [
                                { glyph: "↑", tip: qsTr("上移"), delta: -1, enabled: index > 0 },
                                { glyph: "↓", tip: qsTr("下移"), delta: 1, enabled: index < editor.items.length - 1 }
                            ]

                            Rectangle {
                                width: 22
                                height: 20
                                radius: 5
                                color: moveMouse.containsMouse && modelData.enabled ? theme.bgHover : "transparent"
                                opacity: modelData.enabled ? 1 : 0.3

                                Text {
                                    anchors.centerIn: parent
                                    text: modelData.glyph
                                    color: theme.textMuted
                                    font.pixelSize: 11
                                }

                                MouseArea {
                                    id: moveMouse
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    enabled: modelData.enabled
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: editor.moveItem(greetingCard.outerIndex, modelData.delta)
                                }
                            }
                        }

                        Rectangle {
                            width: 22
                            height: 20
                            radius: 5
                            color: deleteMouse.containsMouse ? "#22ef6b73" : "transparent"

                            Text {
                                anchors.centerIn: parent
                                text: "×"
                                color: deleteMouse.containsMouse ? theme.danger : theme.textDim
                                font.pixelSize: 13
                            }

                            MouseArea {
                                id: deleteMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: editor.removeItem(greetingCard.outerIndex)
                            }
                        }
                    }

                    TextArea {
                        id: body
                        Layout.fillWidth: true
                        color: theme.text
                        font.pixelSize: 11
                        padding: 0
                        background: null
                        wrapMode: TextArea.WrapAtWordBoundaryOrAnywhere
                        selectByMouse: true
                        selectionColor: theme.accent
                        selectedTextColor: "#0e1014"
                        textFormat: TextArea.PlainText
                        placeholderText: qsTr("（空）")
                        placeholderTextColor: theme.textDim
                        onTextChanged: {
                            if (!greetingCard.syncing)
                                editor.setItem(index, text)
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            AccentButton {
                label: qsTr("＋ 添加备用开场白")
                primary: false
                onClicked: editor.addItem()
            }

            Item { Layout.fillWidth: true }

            Text {
                text: qsTr("共 ") + editor.items.length + qsTr(" 条")
                color: theme.textDim
                font.pixelSize: 10
            }
        }
    }
}
