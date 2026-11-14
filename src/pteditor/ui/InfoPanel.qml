import QtQuick
import QtQuick.Layouts

Rectangle {
    id: panel

    // 注意：不能叫 data —— 那是 Item 的默认属性，会吞掉所有子元素
    property var fileData: null

    color: theme.bgElevated
    radius: theme.radius
    border.width: 1
    border.color: theme.border

    Theme { id: theme }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 12

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: Math.round(panel.height * 0.40)
            color: theme.bgSunken
            radius: theme.radius
            border.width: 1
            border.color: theme.border
            clip: true

            Image {
                anchors.fill: parent
                anchors.margins: 10
                source: panel.fileData ? panel.fileData.imageUrl : ""
                fillMode: Image.PreserveAspectFit
                cache: false
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 6

            InfoRow {
                label: qsTr("尺寸")
                value: panel.fileData ? panel.fileData.width + " × " + panel.fileData.height + " px" : "—"
            }
            InfoRow {
                label: qsTr("类型")
                value: panel.fileData ? panel.fileData.bitDepth + " bit · " + panel.fileData.colorTypeName : "—"
            }
            InfoRow {
                label: qsTr("体积")
                value: panel.fileData ? panel.fileData.sizeText : "—"
            }
            InfoRow {
                label: qsTr("修改")
                value: panel.fileData ? panel.fileData.mtime : "—"
            }
            InfoRow {
                label: qsTr("块")
                value: panel.fileData ? panel.fileData.chunkCount + " 个（文本块 " + panel.fileData.textCount + "）" : "—"
            }
            InfoRow {
                label: "SHA-256"
                mono: true
                value: panel.fileData ? panel.fileData.sha256.slice(0, 34) + "…" : "—"
            }
        }

        Item { Layout.fillHeight: true }
    }
}
