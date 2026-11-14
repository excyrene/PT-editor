import QtQuick

QtObject {
    readonly property color bg: "#0e1014"
    readonly property color bgElevated: "#151922"
    readonly property color bgSunken: "#0a0c10"
    readonly property color bgHover: "#1c2130"
    readonly property color border: "#262c3a"
    readonly property color borderStrong: "#3a4256"

    readonly property color text: "#e6e9f0"
    readonly property color textMuted: "#8b93a7"
    readonly property color textDim: "#5f6779"

    readonly property color accent: "#f0b429"
    readonly property color accentSoft: "#22f0b429"   // #AARRGGBB：13% 琥珀
    readonly property color accentAlt: "#4dd4c0"
    readonly property color danger: "#ef6b73"
    readonly property color ok: "#5cd68a"

    readonly property int radius: 10
    readonly property int spacing: 12

    readonly property string monoFamily: "Cascadia Mono, Consolas, monospace"
    readonly property int bodySize: 13
    readonly property int smallSize: 11
}
