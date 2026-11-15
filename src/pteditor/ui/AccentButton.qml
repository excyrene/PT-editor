import QtQuick

Rectangle {
    id: button

    property string label: "按钮"
    property bool primary: true
    property bool hovered: false

    signal clicked()

    implicitWidth: Math.max(88, labelText.implicitWidth + 28)
    implicitHeight: 32
    radius: 8
    opacity: enabled ? 1 : 0.45
    color: primary
           ? (hovered ? "#33f0b429" : "#22f0b429")
           : (hovered ? "#1c2130" : "transparent")
    border.width: 1
    border.color: primary ? theme.accent : theme.borderStrong

    Theme { id: theme }

    Text {
        id: labelText
        anchors.centerIn: parent
        text: button.label
        color: button.primary ? theme.accent : theme.text
        font.pixelSize: 12
        font.bold: true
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
