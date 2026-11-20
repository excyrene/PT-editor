import QtQuick

// 可切换的小胶囊（用于「含子文件夹」「含备份副本」这类开关）
Rectangle {
    id: chip

    property string label: ""
    property bool checked: false
    property bool hovered: false

    signal toggled(bool checked)

    implicitWidth: chipText.implicitWidth + 26
    implicitHeight: 26
    radius: 6
    color: chip.checked ? theme.accentSoft : (chip.hovered ? theme.bgHover : "transparent")
    border.width: 1
    border.color: chip.checked ? theme.accent : theme.border

    Theme { id: theme }

    Text {
        id: chipText

        anchors.centerIn: parent
        text: (chip.checked ? "✓ " : "") + chip.label
        color: chip.checked ? theme.accent : theme.textMuted
        font.pixelSize: 10
    }

    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onEntered: chip.hovered = true
        onExited: chip.hovered = false
        onClicked: {
            chip.checked = !chip.checked
            chip.toggled(chip.checked)
        }
    }
}
