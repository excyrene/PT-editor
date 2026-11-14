import QtQuick
import QtQuick.Layouts

Item {
    id: empty

    signal pickRequested()

    Theme { id: theme }

    ColumnLayout {
        anchors.centerIn: parent
        width: Math.min(parent.width - 120, 640)
        spacing: 14

        Item { Layout.fillHeight: true }

        Text {
            Layout.alignment: Qt.AlignHCenter
            text: "⇩"
            color: theme.accent
            font.pixelSize: 46
        }

        Text {
            Layout.alignment: Qt.AlignHCenter
            text: qsTr("把 PNG 拖到这里")
            color: theme.text
            font.pixelSize: 20
        }

        Text {
            Layout.alignment: Qt.AlignHCenter
            text: qsTr("支持 SillyTavern 角色卡，也能查看普通 PNG 的元数据")
            color: theme.textDim
            font.pixelSize: 12
        }

        AccentButton {
            Layout.alignment: Qt.AlignHCenter
            Layout.topMargin: 6
            label: qsTr("选择文件…")
            onClicked: empty.pickRequested()
        }

        Item { Layout.fillHeight: true }
    }
}
