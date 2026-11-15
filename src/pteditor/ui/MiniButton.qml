import QtQuick

// 工具条上的小方按钮（上一个 / 下一个、关闭等）
Rectangle {
    id: button

    property string label: ""
    property string tooltip: ""
    property bool hovered: false

    signal clicked()

    implicitWidth: 26
    implicitHeight: 26
    radius: 6
    opacity: enabled ? 1 : 0.35
    color: hovered ? theme.bgHover : "transparent"
    border.width: 1
    border.color: hovered ? theme.borderStrong : theme.border

    Theme { id: theme }

    Text {
        anchors.centerIn: parent
        text: button.label
        color: button.hovered ? theme.text : theme.textMuted
        font.pixelSize: 12
    }

    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        enabled: button.enabled
        cursorShape: Qt.PointingHandCursor
        onEntered: button.hovered = true
        onExited: button.hovered = false
        onClicked: button.clicked()
    }
}
