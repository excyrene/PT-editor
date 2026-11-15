import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

// 可编辑的文本字段。
// 不在内部回写 value：value 由父级绑定，赋值会破坏绑定并导致不同步。
Item {
    id: field

    property string label: ""
    property string fieldKey: ""
    property string value: ""
    property bool singleLine: false

    signal edited(string key, string text)

    property bool syncing: false

    implicitHeight: layout.implicitHeight

    Theme { id: theme }

    function syncText() {
        var text = field.value === undefined || field.value === null ? "" : field.value
        field.syncing = true
        if (area.text !== text)
            area.text = text
        if (input.text !== text)
            input.text = text
        field.syncing = false
    }

    onValueChanged: syncText()
    Component.onCompleted: syncText()

    ColumnLayout {
        id: layout
        width: parent.width
        spacing: 4

        Text {
            text: field.label
            color: theme.textDim
            font.pixelSize: 10
            font.letterSpacing: 1
        }

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: field.singleLine ? 34 : Math.max(38, area.implicitHeight + 16)
            radius: 7
            color: theme.bgSunken
            border.width: 1
            border.color: (field.singleLine ? input.activeFocus : area.activeFocus)
                          ? theme.accent : theme.border

            TextField {
                id: input
                anchors.fill: parent
                anchors.leftMargin: 10
                anchors.rightMargin: 10
                visible: field.singleLine
                color: theme.text
                font.pixelSize: 12
                padding: 0
                background: null
                selectByMouse: true
                selectionColor: theme.accent
                selectedTextColor: "#0e1014"
                onTextEdited: field.edited(field.fieldKey, text)
            }

            TextArea {
                id: area
                anchors.fill: parent
                anchors.margins: 8
                visible: !field.singleLine
                color: theme.text
                font.pixelSize: 12
                padding: 0
                background: null
                wrapMode: TextArea.WrapAtWordBoundaryOrAnywhere
                selectByMouse: true
                selectionColor: theme.accent
                selectedTextColor: "#0e1014"
                placeholderText: qsTr("（空）")
                placeholderTextColor: theme.textDim
                textFormat: TextArea.PlainText
                onTextChanged: {
                    if (field.syncing || field.singleLine)
                        return
                    if (text !== field.value)
                        field.edited(field.fieldKey, text)
                }
            }
        }
    }
}
