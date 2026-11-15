import QtQuick
import QtQuick.Controls

// 统一滚动条外观；用法：ScrollBar.vertical: AppScrollBar {}
// 内容超出时保持可见（半透明），鼠标靠近或拖动时变亮——否则用户不知道还能往下滚。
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
        opacity: bar.pressed || bar.hovered ? 1.0 : (bar.size < 1.0 ? 0.7 : 0.0)
    }

    background: Rectangle {
        color: "transparent"
    }
}
