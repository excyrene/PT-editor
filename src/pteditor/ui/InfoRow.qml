import QtQuick
import QtQuick.Layouts

Item {
    id: row
    property string label: ""
    property string value: ""
    property bool mono: false
    property bool wrap: false

    implicitHeight: valueText.implicitHeight

    Theme { id: theme }

    RowLayout {
        anchors.left: parent.left
        anchors.right: parent.right
        spacing: 8

        Text {
            text: row.label
            color: theme.textDim
            font.pixelSize: 11
            Layout.preferredWidth: 62
            Layout.alignment: Qt.AlignTop
        }

        Text {
            id: valueText
            text: row.value
            color: theme.textMuted
            font.pixelSize: row.mono ? 10 : 11
            font.family: row.mono ? theme.monoFamily : ""
            Layout.fillWidth: true
            wrapMode: row.wrap ? Text.WrapAnywhere : Text.NoWrap
            elide: row.wrap ? Text.ElideNone : Text.ElideMiddle
            maximumLineCount: row.wrap ? -1 : 1
        }
    }
}
