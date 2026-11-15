import QtQuick
import QtQuick.Controls

// 统一滚动条外观；用法：ScrollBar.vertical: AppScrollBar {}
ScrollBar {
    id: bar

    policy: ScrollBar.AsNeeded
    width: 10
    padding: 2

    Theme { id: theme }

    contentItem: Rectangle {
        implicitWidth: 6
        radius: 3
        color: bar.pressed
               ? theme.accent
               : (bar.hovered ? theme.borderStrong : theme.border)
        opacity: bar.active ? 1 : 0
    }

    background: Rectangle {
        color: "transparent"
    }
}
