import QtQuick
import QtQuick.Layouts

Item {
    id: field

    property string label: ""
    property string value: ""

    visible: value.length > 0
    implicitHeight: layout.implicitHeight

    Theme { id: theme }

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

        Text {
            Layout.fillWidth: true
            text: field.value
            color: theme.text
            font.pixelSize: 12
            lineHeight: 1.4
            wrapMode: Text.WrapAtWordBoundaryOrAnywhere
            textFormat: Text.PlainText
        }
    }
}
